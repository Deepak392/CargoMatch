from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from app.core.accounts import require_site_origin
from app.db.base import metadata
from app.db import data_models as m
from app.db.session import engine
from app.providers.catalogue import list_providers, route_details
from app.providers.evidence import provider_evidence, read_evidence
router=APIRouter(prefix='/api/v1',tags=['data'])
@router.get('/reference/{kind}')
def reference(kind:str):
    names={'cargo':'cargo_category','capabilities':'handling_capability','vehicles':'vehicle_category','zones':'zone','cities':'city','localities':'locality','guidance':'cargo_handling_guidance'}
    if kind not in names: raise HTTPException(404)
    t=metadata.tables[names[kind]]
    with engine.connect() as c: return [dict(r) for r in c.execute(select(t).order_by(*t.primary_key)).mappings()]
@router.get('/providers')
def providers(mode:str=Query('real',pattern='^real$'),limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0),
              origin:str|None=Query(None,max_length=64),destination:str|None=Query(None,max_length=64)):
    with engine.connect() as c:
        if origin is not None or destination is not None:
            cities = set(c.execute(select(m.city.c.city_id).where(m.city.c.city_id.in_([origin, destination]))).scalars())
            if len(cities) != 2:
                raise HTTPException(422, detail={'code': 'INVALID_INTERCITY_ROUTE',
                                                 'message': 'Select two different supported cities.'})
        return list_providers(c, limit, offset, origin, destination)
@router.get('/providers/{provider_id}')
def detail(provider_id:str):
    with engine.connect() as c:
        p=c.execute(select(m.provider).where(m.provider.c.provider_id==provider_id,m.listed_provider())).mappings().first()
        if p is None: raise HTTPException(404)
        out={k:v for k,v in p.items() if k not in ('contact_phone','contact_email')}
        for t in (m.cargo,m.capability,m.area,m.vehicle,m.document,m.provider_source): out[t.name]=[dict(r) for r in c.execute(select(t).where(t.c.provider_id==provider_id).order_by(*t.primary_key)).mappings()]
        out['routes'] = route_details(c, [provider_id])
        source = metadata.tables['data_source']
        out['sources'] = [dict(r) for r in c.execute(
            select(source.c.source_id, source.c.title, source.c.url)
            .join(m.provider_source, m.provider_source.c.source_id == source.c.source_id)
            .where(m.provider_source.c.provider_id == provider_id)
            .order_by(source.c.source_id)
        ).mappings()]
        return out


@router.post('/providers/{provider_id}/evidence', dependencies=[Depends(require_site_origin)])
def evidence(provider_id: str):
    with engine.connect() as c:
        if c.execute(select(m.provider.c.provider_id).where(
            m.provider.c.provider_id == provider_id, m.listed_provider()
        )).scalar_one_or_none() is None:
            raise HTTPException(404, detail={'code': 'PROVIDER_NOT_FOUND', 'message': 'Provider not found.'})
        evidence = read_evidence(c, provider_id)
    return provider_evidence(*evidence)
