"""Coordinator catalogue review and provider-confirmed fleet intake."""
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import select

from app.core.security import require_admin
from app.db import data_models as m
from app.db.base import source
from app.db.session import engine

router = APIRouter(prefix='/api/v1/admin/catalogue', dependencies=[Depends(require_admin)], tags=['admin'])


class Review(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    description: str = Field(min_length=1, max_length=500)
    record_status: Literal['active', 'inactive', 'pending_review']


class VehicleIntake(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    vehicle_category: str = Field(min_length=1, max_length=80)
    confirmation: str = Field(min_length=12, max_length=500)
    enclosed: Literal['yes', 'no']
    payload_kg: float = Field(gt=0, le=35000)
    cargo_len_cm: float = Field(gt=0, le=2500)
    cargo_wid_cm: float = Field(gt=0, le=500)
    cargo_hgt_cm: float = Field(gt=0, le=600)


class PublicSource(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    title: str = Field(min_length=3, max_length=200)
    url: HttpUrl


def real_provider(provider_id):
    return (m.provider.c.provider_id == provider_id) & m.provider.c.provider_id.startswith('PRV-R-')


@router.get('')
def review_list():
    with engine.connect() as c:
        return [dict(row) for row in c.execute(select(m.provider.c.provider_id, m.provider.c.name,
            m.provider.c.description, m.provider.c.record_status, m.provider.c.data_status
        ).where(m.provider.c.provider_id.startswith('PRV-R-')).order_by(m.provider.c.name)).mappings()]


@router.post('/{provider_id}')
def review_provider(provider_id: str, body: Review):
    with engine.begin() as c:
        updated = c.execute(m.provider.update().where(real_provider(provider_id))
                            .values(**body.model_dump(), last_updated_at=datetime.now(timezone.utc)))
        if not updated.rowcount:
            raise HTTPException(404, detail={'code': 'PROVIDER_NOT_FOUND', 'message': 'Provider not found.'})
    return review_list()


@router.post('/{provider_id}/vehicles', status_code=201)
def intake_vehicle(provider_id: str, body: VehicleIntake):
    identifier = uuid4().hex
    source_id, vehicle_id = 'SRC-OPS-' + identifier, 'VEH-OPS-' + identifier
    now = datetime.now(timezone.utc)
    with engine.begin() as c:
        if c.execute(select(m.provider.c.provider_id).where(real_provider(provider_id), m.listed_provider())
                     .with_for_update()).scalar_one_or_none() is None:
            raise HTTPException(404, detail={'code': 'PROVIDER_NOT_FOUND', 'message': 'Choose an active provider.'})
        category = m.metadata.tables['vehicle_category']
        if c.execute(select(category.c.code).where(category.c.code == body.vehicle_category)).scalar_one_or_none() is None:
            raise HTTPException(422, detail={'code': 'VEHICLE_CATEGORY_UNKNOWN', 'message': 'Choose a listed vehicle category.'})
        c.execute(source.insert().values(source_id=source_id, source_type='operator_confirmation',
                                         title='Vehicle specifications confirmed by operator',
                                         collected_at=now, usage_basis=body.confirmation))
        c.execute(m.vehicle.insert().values(vehicle_id=vehicle_id, provider_id=provider_id,
                  **body.model_dump(exclude={'confirmation'}), source_id=source_id, observed_at=now,
                  air_suspension='unknown', data_status='provider_supplied'))
    return {'vehicle_id': vehicle_id}


@router.post('/{provider_id}/sources', status_code=201)
def add_source(provider_id: str, body: PublicSource):
    if body.url.username or body.url.password:
        raise HTTPException(422, detail={'code': 'PUBLIC_LINK_REQUIRED', 'message': 'Use a public source link.'})
    source_id = 'SRC-OPS-' + uuid4().hex
    with engine.begin() as c:
        if c.execute(select(m.provider.c.provider_id).where(real_provider(provider_id))
                     .with_for_update()).scalar_one_or_none() is None:
            raise HTTPException(404, detail={'code': 'PROVIDER_NOT_FOUND', 'message': 'Provider not found.'})
        c.execute(source.insert().values(source_id=source_id, source_type='provider_website', title=body.title,
                  url=str(body.url), collected_at=datetime.now(timezone.utc), usage_basis='Added by the catalogue coordinator.'))
        c.execute(m.provider_source.insert().values(provider_id=provider_id, source_id=source_id))
    return {'source_id': source_id}
