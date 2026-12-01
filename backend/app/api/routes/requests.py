"""Transport requests: POST /api/v1/requests, GET /api/v1/requests/{reference},
POST /api/v1/requests/{reference}/status (admin)."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.security import require_admin
from app.db.request_models import STATUSES
from app.db.session import engine
from app.requests import service
from app.requests.service import RequestError

router = APIRouter(prefix='/api/v1', tags=['requests'])


class Contact(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str | None = Field(None, max_length=80)
    email: str | None = Field(None, max_length=120, pattern=r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
    phone: str | None = Field(None, pattern=r'^\+?[0-9 ()-]{7,20}$')


class CreateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    run_id: str = Field(min_length=1, max_length=64)
    provider_id: str = Field(min_length=1, max_length=32)
    explanation_id: str | None = Field(None, max_length=64)
    contact: Contact | None = None
    consent: bool = False
    note: str | None = Field(None, max_length=500)
    acknowledge_unconfirmed: bool = False

    @model_validator(mode='after')
    def consent_for_contact(self):
        if self.contact and any(self.contact.model_dump().values()) and not self.consent:
            raise ValueError('consent is required when contact details are given')
        return self


class StatusChange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    status: Literal[STATUSES]  # type: ignore[valid-type]
    note: str | None = Field(None, max_length=500)


def _err(e: RequestError):
    detail = {'code': e.code, 'message': e.message}
    if e.details:
        detail['details'] = e.details
    return HTTPException(e.status, detail=detail)


@router.post('/requests', status_code=201)
def create_request(req: CreateRequest):
    contact = {k: v for k, v in (req.contact.model_dump() if req.contact else {}).items() if v}
    try:
        return service.create(engine, req.run_id, req.provider_id, contact or None, req.note, req.explanation_id,
                              req.acknowledge_unconfirmed)
    except RequestError as e:
        raise _err(e)


@router.get('/requests/{reference}')
def get_request(reference: str):
    try:
        return service.get(engine, reference)
    except RequestError as e:
        raise _err(e)


@router.post('/requests/{reference}/status', dependencies=[Depends(require_admin)])
def change_status(reference: str, body: StatusChange):
    try:
        return service.transition(engine, reference, body.status, body.note)
    except RequestError as e:
        raise _err(e)
