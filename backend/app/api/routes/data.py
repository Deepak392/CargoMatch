from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from app.db.base import metadata
from app.db import data_models as m
from app.db.session import engine
router=APIRouter(prefix='/api/v1',tags=['data'])
@router.get('/reference/{kind}')
def reference(kind:str):
    names={'cargo':'cargo_category','capabilities':'handling_capability','vehicles':'vehicle_category','zones':'zone','localities':'locality','guidance':'cargo_handling_guidance'}
    if kind not in names: raise HTTPException(404)
    t=metadata.tables[names[kind]]
    with engine.connect() as c: return [dict(r) for r in c.execute(select(t).order_by(*t.primary_key)).mappings()]
@router.get('/providers')
def providers(mode:str=Query('real',pattern='^(real|synthetic)$'),limit:int=Query(50,ge=1,le=100),offset:int=Query(0,ge=0)):
    t=m.provider; cols=[t.c[k] for k in ('provider_id','name','description','record_status','data_status','base_locality_id','last_updated_at')]
    condition=t.c.data_status=='synthetic' if mode=='synthetic' else t.c.data_status!='synthetic'
    with engine.connect() as c: return [dict(r) for r in c.execute(select(*cols).where(condition,t.c.record_status=='active').order_by(t.c.provider_id).limit(limit).offset(offset)).mappings()]
@router.get('/providers/{provider_id}')
def detail(provider_id:str):
    with engine.connect() as c:
        p=c.execute(select(m.provider).where(m.provider.c.provider_id==provider_id,m.provider.c.record_status=='active')).mappings().first()
        if p is None: raise HTTPException(404)
        out={k:v for k,v in p.items() if k not in ('contact_phone','contact_email','website')}
        for t in (m.cargo,m.capability,m.area,m.vehicle,m.document,m.provider_source): out[t.name]=[dict(r) for r in c.execute(select(t).where(t.c.provider_id==provider_id).order_by(*t.primary_key)).mappings()]
        return out
