"""Recommendation API (SRS §5.3 path, D-01). Ranking is deterministic and LLM-free."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.accounts import current_account, require_shipment_access, visible
from app.db.recommendation_models import recommendation_run
from app.db.session import engine
from app.db.shipment_models import shipment
from app.recommendation.service import ShipmentNotFound, recommend

router = APIRouter(prefix='/api/v1', tags=['recommendations'])


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    shipment_id: str = Field(min_length=1, max_length=64)
    strategy: Literal['B0', 'B1', 'HYBRID'] = 'HYBRID'
    mode: Literal['real'] = 'real'
    as_of: date | None = Field(None, description='Evaluation date for staleness; defaults to today (UTC).')


@router.post('/providers/recommendations', status_code=201)
def create_recommendation(req: RecommendationRequest, user=Depends(current_account)):
    with engine.connect() as c:
        require_shipment_access(c, req.shipment_id, user)
    try:
        run = recommend(engine, req.shipment_id, req.strategy, req.mode, req.as_of)
    except ShipmentNotFound:
        raise HTTPException(404, detail={'code': 'SHIPMENT_NOT_FOUND', 'message': 'Shipment not found.'})
    run['created_at'] = run['created_at'].isoformat()
    return run


@router.get('/recommendations/{run_id}')
def get_recommendation(run_id: str, user=Depends(current_account)):
    with engine.connect() as c:
        row = c.execute(select(recommendation_run).join(shipment).where(
            recommendation_run.c.run_id == run_id, visible(shipment.c.owner_id, user))).mappings().first()
    if row is None:
        raise HTTPException(404, detail={'code': 'RUN_NOT_FOUND', 'message': 'Recommendation run not found.'})
    return {**row['result'], 'created_at': row['created_at'].isoformat()}
