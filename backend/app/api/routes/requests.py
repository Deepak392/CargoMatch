"""Transport requests: POST /api/v1/requests, GET /api/v1/requests/{reference},
GET /api/v1/admin/requests/{reference} and POST /api/v1/requests/{reference}/status (admin)."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.accounts import TOKEN, current_account, owner_id, require_run_access, signed_in
from app.core.security import require_admin
from app.db.request_models import STATUSES
from app.db.session import engine
from app.requests import service
from app.requests.push import notify_request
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


class ProviderReply(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    decision: Literal['accept', 'decline']
    note: str = Field(min_length=10, max_length=500)
    quote_inr: int | None = Field(None, gt=0, le=100000000)
    available_from: date | None = None

    @model_validator(mode='after')
    def quote_on_acceptance(self):
        if self.decision == 'decline' and (self.quote_inr is not None or self.available_from is not None):
            raise ValueError('Only accepted requests can include a quote or availability.')
        return self


def provider_token(authorization: str | None = Header(None)):
    scheme, _, token = (authorization or '').partition(' ')
    if scheme.lower() != 'bearer' or not TOKEN.fullmatch(token):
        raise HTTPException(401, detail={'code': 'PROVIDER_LINK_REQUIRED', 'message': 'Open the private link from CargoMatch.'})
    return token


def _err(e: RequestError):
    detail = {'code': e.code, 'message': e.message}
    if e.details:
        detail['details'] = e.details
    return HTTPException(e.status, detail=detail)


@router.post('/requests', status_code=201)
def create_request(req: CreateRequest, user=Depends(current_account)):
    contact = {k: v for k, v in (req.contact.model_dump() if req.contact else {}).items() if v}
    with engine.connect() as c:
        require_run_access(c, req.run_id, user)
    try:
        return service.create(engine, req.run_id, req.provider_id, contact or None, req.note, req.explanation_id,
                              req.acknowledge_unconfirmed, owner_id=owner_id(user))
    except RequestError as e:
        raise _err(e)


@router.get('/requests/{reference}')
def get_request(reference: str, user=Depends(current_account)):
    try:
        return service.get(engine, reference, owner_id=owner_id(user))
    except RequestError as e:
        raise _err(e)


@router.get('/admin/requests/{reference}', dependencies=[Depends(require_admin)])
def get_admin_request(reference: str):
    try:
        return service.get(engine, reference, admin=True)
    except RequestError as e:
        raise _err(e)


@router.post('/requests/{reference}/confirm-quote')
def confirm_quote(reference: str, user=Depends(signed_in)):
    try:
        return service.confirm_provider_quote(engine, reference, owner_id(user))
    except RequestError as e:
        raise _err(e)


@router.get('/admin/requests', dependencies=[Depends(require_admin)])
def list_admin_requests(status: Literal[STATUSES] | None = None, offset: int = Query(0, ge=0)):  # type: ignore[valid-type]
    return service.work_queue(engine, status, offset)


@router.post('/admin/requests/{reference}/provider-link', dependencies=[Depends(require_admin)])
def create_provider_link(reference: str):
    try:
        return service.create_provider_invitation(engine, reference)
    except RequestError as e:
        raise _err(e)


@router.get('/provider-response')
def provider_response(token=Depends(provider_token)):
    try:
        return service.provider_invitation_view(engine, token)
    except RequestError as e:
        raise _err(e)


@router.post('/provider-response', status_code=204)
def respond(body: ProviderReply, background: BackgroundTasks, token=Depends(provider_token)):
    try:
        reference = service.record_provider_reply(engine, token, body.model_dump(mode='json'))
    except RequestError as e:
        raise _err(e)
    background.add_task(notify_request, reference, 'A provider replied to your shipment request.')


@router.post('/requests/{reference}/status', dependencies=[Depends(require_admin)])
def change_status(reference: str, body: StatusChange, background: BackgroundTasks):
    try:
        result = service.transition(engine, reference, body.status, body.note)
    except RequestError as e:
        raise _err(e)
    background.add_task(notify_request, reference, 'There is an update to your shipment request.')
    return result
