"""POST /api/v1/evidence/retrieve (SRS §5.3)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.core.accounts import current_account, require_shipment_access
from app.db.session import engine
from app.recommendation.service import ShipmentNotFound
from app.retrieval.evidence import retrieve

router = APIRouter(prefix='/api/v1', tags=['evidence'])


class EvidenceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    shipment_id: str = Field(min_length=1, max_length=64)
    provider_ids: list[str] = Field(min_length=1, max_length=5)
    k: int = Field(3, ge=1, le=10)


@router.post('/evidence/retrieve')
def evidence(req: EvidenceRequest, user=Depends(current_account)):
    with engine.connect() as c:
        require_shipment_access(c, req.shipment_id, user)
    try:
        return retrieve(engine, req.shipment_id, list(dict.fromkeys(req.provider_ids)), req.k)
    except ShipmentNotFound:
        raise HTTPException(404, detail={'code': 'SHIPMENT_NOT_FOUND', 'message': 'Shipment not found.'})
    except LookupError as exc:
        raise HTTPException(404, detail={'code': 'PROVIDER_NOT_FOUND', 'message': 'Unknown provider id.',
                                         'details': [{'provider_ids': exc.args[0]}]})
