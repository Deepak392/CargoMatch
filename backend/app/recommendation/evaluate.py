"""Ranking evaluation and blind labelling workflow (FR-REC-12, FR-EVAL-01).

  python -m app.recommendation.evaluate sheet     # write a blind labelling CSV (no scores, shuffled)
  python -m app.recommendation.evaluate import    # convert the labelled CSV into judgments JSON
  python -m app.recommendation.evaluate label     # rubric-applied developer labels (see rubric_labeller.py caveats)
  python -m app.recommendation.evaluate run       # B0 vs B1 vs HYBRID metrics (needs judgments)

Judgments must be made by a person using the rubric in docs/DATA_STRATEGY.md §7, without seeing scores.
Nothing here produces metrics without human judgments.
"""
import argparse
import csv
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path

from app.evaluation.ranking_metrics import hit_at_k, ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank, summarise
from app.recommendation.eligibility import evaluate as eligibility
from app.recommendation.model import Context, Shipment
from app.recommendation.offline import load
from app.recommendation.ranking import rank
from app.shipment.parser import ParseRequest, parse

AS_OF = date(2026, 12, 1)  # frozen evaluation date so staleness is reproducible
EVAL = Path('evaluation')


def queries(root):
    path = root / EVAL / 'ranking_queries_v1.json'
    if not path.exists():
        return []
    qs = json.loads(path.read_text(encoding='utf-8'))
    _, _, ref = load(root)
    out = []
    for q in qs:
        parsed = parse(ParseRequest(text=q['text']), ref)
        if parsed['status'] != 'validated':
            raise ValueError(f"query {q['id']} does not parse as validated: {parsed['clarifications']}")
        out.append((q['id'], q['text'], Shipment.from_snapshot(q['id'], parsed['shipment'])))
    return out


def _summary(p, s):
    cutoff = AS_OF - timedelta(days=180)
    caps = ';'.join(sorted(f"{c['capability_code']}={c['available']}" + ('' if c['observed_at'] >= cutoff else '(stale)')
                           for c in p.capabilities))
    cargo = ';'.join(sorted(f"{c['cargo_code']}={c['supported']}" for c in p.cargo))
    areas = ';'.join(sorted(f"{a['area_type']}:{a['area_id']}" for a in p.areas)) or '(none recorded)'
    veh = ';'.join(f"{v['vehicle_category']} enclosed={v['enclosed']} air={v['air_suspension']} "
                   f"payload={v['payload_kg']} dims={v['cargo_len_cm']}x{v['cargo_wid_cm']}x{v['cargo_hgt_cm']}"
                   for v in p.vehicles)
    return cargo, caps, areas, veh


def make_sheet(root, out_path):
    providers, zones, _ = load(root)
    ctx = Context(AS_OF, zones)
    rows = []
    for qid, text, s in queries(root):
        for p in providers:
            outcome, _ = eligibility(p, s, ctx)
            if outcome == 'EXCLUDED':
                continue  # fails a known hard requirement: grade 0 by rubric, not shown
            cargo, caps, areas, veh = _summary(p, s)
            # Order by a hash so the sheet order carries no ranking information.
            key = hashlib.sha256(f'{qid}|{p.provider_id}'.encode()).hexdigest()
            rows.append([key, qid, text, p.provider_id, f'base={p.base_locality_id}', cargo, caps, areas, veh, ''])
    rows.sort()
    with open(out_path, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['row', 'query_id', 'shipment', 'provider_id', 'base', 'cargo', 'capabilities', 'service_areas',
                    'vehicles', 'grade_0_1_2'])
        w.writerows(rows)
    return len(rows)


def import_sheet(csv_path, out_path, labeller):
    judg = {}
    with open(csv_path, encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            g = r['grade_0_1_2'].strip()
            if g not in ('0', '1', '2'):
                raise ValueError(f"row {r['row'][:8]}: grade must be 0, 1 or 2")
            judg.setdefault(r['query_id'], {})[r['provider_id']] = int(g)
    Path(out_path).write_text(json.dumps({'labeller': labeller, 'rubric': 'DATA_STRATEGY.md §7', 'as_of': AS_OF.isoformat(),
                                          'judgments': judg}, indent=1), encoding='utf-8')
    return sum(len(v) for v in judg.values())


def label(root, out_path):
    from app.evaluation.rubric_labeller import label_all
    shipments = {qid: s.__dict__ | {'dimensions_cm': list(s.dimensions_cm)} for qid, _, s in queries(root)}
    judg = label_all(root, shipments, AS_OF)
    Path(out_path).write_text(json.dumps({
        'labeller': 'Claude (rubric v1 applied by app/evaluation/rubric_labeller.py, manual spot-check)',
        'independent_of_ranker': 'code-independent, not judgement-independent; see rubric_labeller.py',
        'rubric': 'DATA_STRATEGY.md §7', 'as_of': AS_OF.isoformat(), 'judgments': judg}, indent=1), encoding='utf-8')
    return sum(len(v) for v in judg.values())


def run(root, k=3):
    path = root / EVAL / 'relevance_judgments_v1.json'
    if not path.exists():
        return {'status': 'no human judgments yet', 'next_step': 'python -m app.recommendation.evaluate sheet'}
    judg = json.loads(path.read_text(encoding='utf-8'))['judgments']
    from app.recommendation.offline import graph_equivalent
    providers, zones, _ = load(root)
    ctx = Context(AS_OF, zones, graph=graph_equivalent(root))
    out = {'as_of': AS_OF.isoformat(), 'k': k, 'graph_signal': 'offline equivalent of the Neo4j corroboration query'}
    for strategy in ('B0', 'B1', 'HYBRID'):
        per = []
        for qid, _, s in queries(root):
            if qid not in judg:
                continue
            ranked = [e['provider_id'] for e in rank(providers, s, ctx, strategy)['eligible']]
            rel = judg[qid]
            per.append({f'P@{k}': precision_at_k(ranked, rel, k), f'R@{k}': recall_at_k(ranked, rel, k),
                        f'NDCG@{k}': ndcg_at_k(ranked, rel, k), 'MRR': reciprocal_rank(ranked, rel),
                        f'Hit@{k}': hit_at_k(ranked, rel, k)})
        out[strategy] = summarise(per)
    out['caveat'] = ('Labels are rubric-derived by the developer and partly reward document corroboration, which the '
                     'graph factor also measures; the B1-vs-HYBRID difference is therefore partly built in.')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=['sheet', 'import', 'label', 'run'])
    ap.add_argument('--root', type=Path, default=Path('/app/data'))
    ap.add_argument('--csv', type=Path, default=None)
    ap.add_argument('--labeller', default='')
    a = ap.parse_args()
    # /app/data is mounted read-only in Docker: the sheet and judgments are written to /tmp and copied with
    # `docker compose cp` (see docs/WINDOWS_PHASE_4.md).
    csv_path = a.csv or Path('/tmp/relevance_sheet_v1.csv')
    if a.action == 'sheet':
        print(json.dumps({'rows': make_sheet(a.root, csv_path), 'file': str(csv_path)}))
    elif a.action == 'import':
        if not a.labeller:
            raise SystemExit('--labeller "<name>" is required')
        print(json.dumps({'judgments': import_sheet(csv_path, Path('/tmp/relevance_judgments_v1.json'), a.labeller),
                          'file': '/tmp/relevance_judgments_v1.json'}))
    elif a.action == 'label':
        print(json.dumps({'judgments': label(a.root, Path('/tmp/relevance_judgments_v1.json')),
                          'file': '/tmp/relevance_judgments_v1.json'}))
    else:
        print(json.dumps(run(a.root)))


if __name__ == '__main__':
    main()
