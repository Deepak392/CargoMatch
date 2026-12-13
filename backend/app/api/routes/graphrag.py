"""POST /api/v1/graphrag/explain and GET /api/v1/explanations/{id} (FR-RAG-03/04)."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.accounts import current_account, require_run_access, visible
from app.core.config import settings
from app.db.explanation_models import explanation_record
from app.db.recommendation_models import recommendation_run
from app.db.session import engine
from app.db.shipment_models import shipment
from app.graphrag.service import ProviderNotInRun, RunNotFound, explain, public

router = APIRouter(prefix='/api/v1', tags=['graphrag'])


class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    run_id: str = Field(min_length=1, max_length=64)
    provider_ids: list[str] = Field(min_length=1, max_length=3)
    mode: Literal['explain', 'compare'] = 'explain'
    question: str | None = Field(None, max_length=500)


@router.post('/graphrag/explain', status_code=201)
def create_explanation(req: ExplainRequest, user=Depends(current_account)):
    ids = list(dict.fromkeys(req.provider_ids))
    if req.mode == 'compare' and len(ids) < 2:
        raise HTTPException(422, detail={'code': 'COMPARE_NEEDS_TWO', 'message': 'Comparison needs 2 or 3 providers.'})
    with engine.connect() as c:
        require_run_access(c, req.run_id, user)
    try:
        return explain(engine, req.run_id, ids, req.mode, req.question, timeout_s=settings.llm_timeout_s)
    except RunNotFound:
        raise HTTPException(404, detail={'code': 'RUN_NOT_FOUND', 'message': 'Recommendation run not found.'})
    except ProviderNotInRun as exc:
        raise HTTPException(422, detail={'code': 'PROVIDER_NOT_IN_RUN', 'message': 'Provider is not part of this run.',
                                         'details': [{'provider_ids': exc.args[0]}]})


@router.get('/explanations/{explanation_id}')
def get_explanation(explanation_id: str, user=Depends(current_account)):
    with engine.connect() as c:
        rec = c.execute(select(explanation_record).join(
            recommendation_run, recommendation_run.c.run_id == explanation_record.c.run_id
        ).join(shipment, shipment.c.shipment_id == recommendation_run.c.shipment_id).where(
            explanation_record.c.explanation_id == explanation_id, visible(shipment.c.owner_id, user))).mappings().first()
        if rec is None:
            raise HTTPException(404, detail={'code': 'EXPLANATION_NOT_FOUND', 'message': 'Explanation not found.'})
        run = c.execute(select(recommendation_run.c.result).where(recommendation_run.c.run_id == rec['run_id'])).scalar_one()
    return public(dict(rec), run)
