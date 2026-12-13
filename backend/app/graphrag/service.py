"""GraphRAG explanation pipeline (FR-RAG-01..08). Reads the ranking run; never writes or reorders it.

run -> evidence (Phase 5 graph facts + passages) -> bounded package -> LLM (JSON) -> validator -> stored record.
LLM unavailable or invalid output -> deterministic fallback, status 'fallback'.
"""
import hashlib
import time
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import cast, literal, select
from sqlalchemy.dialects.postgresql import JSONB

from app.db.explanation_models import explanation_record
from app.db.recommendation_models import recommendation_run
from app.graphrag.context import build_package, render_prompt
from app.graphrag.fallback import LABEL as FALLBACK_LABEL, fallback
from app.graphrag.schema import LLMExplanation
from app.graphrag.validator import validate
from app.llm.base import LLMUnavailable

PROMPT_FILE = Path(__file__).resolve().parents[1] / 'llm' / 'prompts' / 'explain_v1.md'
SYSTEM_PROMPT = PROMPT_FILE.read_text(encoding='utf-8')
PROMPT_VERSION = 'explain_v1:' + hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()[:12]


class RunNotFound(Exception):
    pass


class ProviderNotInRun(Exception):
    pass


def cached_explanation(engine, run_id, model, mode, question, package):
    with engine.connect() as conn:
        record = conn.execute(select(explanation_record).where(
            explanation_record.c.run_id == run_id,
            explanation_record.c.model == model,
            explanation_record.c.mode == mode,
            explanation_record.c.question == question,
            explanation_record.c.prompt_version == PROMPT_VERSION,
            explanation_record.c.status == 'grounded',
            cast(explanation_record.c.evidence_package, JSONB) == literal(package, type_=JSONB),
        ).order_by(explanation_record.c.created_at.desc()).limit(1)).mappings().first()
    if record is None or not record['raw_output']:
        return None
    output, report = validate(record['raw_output'], package)
    if output is not None and report['status'] == 'grounded':
        return {**record, 'output': output, 'validation_report': report}
    return None


def explain(engine, run_id, provider_ids, mode='explain', question=None, llm_factory=None, evidence_fn=None,
            timeout_s=20.0) -> dict:
    timings = {}
    t0 = time.perf_counter()
    with engine.connect() as conn:
        row = conn.execute(select(recommendation_run).where(recommendation_run.c.run_id == run_id)).mappings().first()
    if row is None:
        raise RunNotFound(run_id)
    run = row['result']
    in_run = {e['provider_id'] for e in run['eligible'] + run['unconfirmed'] + run['excluded']}
    missing = [p for p in provider_ids if p not in in_run]
    if missing:
        raise ProviderNotInRun(missing)
    if evidence_fn is None:
        from app.retrieval.evidence import retrieve as evidence_fn
    evidence = evidence_fn(engine, row['shipment_id'], provider_ids, 3)
    from app.recommendation.service import load_shipment
    with engine.connect() as conn:
        shipment = load_shipment(conn, row['shipment_id']).__dict__
    as_of = row['as_of'] if isinstance(row['as_of'], date) else date.fromisoformat(str(row['as_of']))
    package = build_package(run, shipment, evidence, provider_ids, as_of)
    prompt = render_prompt(package, mode, question)
    timings['context_ms'] = round((time.perf_counter() - t0) * 1000, 1)

    raw, model, output, report = None, None, None, {'issues': []}
    try:
        if llm_factory is None:
            from app.llm.factory import get_llm as llm_factory
        llm = llm_factory()
        model = llm.model
        cached = cached_explanation(engine, run_id, model, mode, question, package)
        if cached:
            return public(cached, run)
        t1 = time.perf_counter()
        result = llm.generate_json(system=SYSTEM_PROMPT, prompt=prompt, schema=LLMExplanation, timeout_s=timeout_s)
        timings['llm_ms'] = round((time.perf_counter() - t1) * 1000, 1)
        raw = result.text
        output, report = validate(raw, package)
        fallback_reason = 'validation failed' if output is None else None
    except LLMUnavailable as exc:
        fallback_reason = str(exc)
        report = {'issues': [{'code': 'LLM_UNAVAILABLE', 'detail': str(exc)[:200]}], 'status': 'fallback'}
    if output is None:
        output = fallback(package, fallback_reason)
        status = 'fallback'
    else:
        status = report['status']
    timings['total_ms'] = round((time.perf_counter() - t0) * 1000, 1)

    record = {'explanation_id': str(uuid4()), 'run_id': run_id, 'created_at': datetime.now(timezone.utc),
              'provider_ids': provider_ids, 'mode': mode, 'question': question, 'prompt_version': PROMPT_VERSION,
              'model': model, 'status': status, 'evidence_package': package, 'raw_output': raw, 'output': output,
              'validation_report': report, 'latency_ms': timings}
    with engine.begin() as conn:
        conn.execute(explanation_record.insert().values(**record))
    return public(record, run)


def public(record, run) -> dict:
    order = {e['provider_id']: e.get('rank') for e in run['eligible']}
    report = record['validation_report']
    validation = {key: report[key] for key in ('claims_in', 'claims_kept', 'cited_in', 'cited_valid') if key in report}
    validation['issues'] = [{'code': issue['code'].split(':', 1)[0]} for issue in report['issues']]
    using_fallback = record['status'] == 'fallback'
    return {'explanation_id': record['explanation_id'], 'run_id': record['run_id'], 'status': record['status'],
            'label': FALLBACK_LABEL if using_fallback else 'AI-generated explanation, checked against evidence',
            'mode': record['mode'], 'question': record['question'],
            'providers': [{'provider_id': p, 'rank': order.get(p)} for p in record['provider_ids']],
            'summary': FALLBACK_LABEL + '.' if using_fallback else record['output']['summary'],
            'claims': record['output']['claims'],
            'missing_information': record['output']['missing_information'],
            'evidence': record['evidence_package']['items'],
            'validation': validation,
            'degraded': record['evidence_package'].get('degraded', []),
            'notes': ['Provider order is determined by the ranking engine.'],
            'latency_ms': record['latency_ms'], 'created_at': str(record['created_at'])}
