from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from app.core.accounts import current_account, owner_id, visible
from app.db.base import metadata
from app.db.session import engine
from app.db.shipment_models import shipment
from app.shipment.parser import ParseRequest, parse
router=APIRouter(prefix='/api/v1',tags=['shipments'])
def reference(c):
    return {k:[dict(r) for r in c.execute(select(metadata.tables[k])).mappings()] for k in ('cargo_category','handling_capability','locality','cargo_handling_guidance')}
@router.post('/shipments/parse')
def preview(req:ParseRequest):
    with engine.connect() as c: return parse(req,reference(c))
@router.post('/shipments',status_code=201)
def create(req:ParseRequest, user=Depends(current_account)):
    with engine.begin() as c:
        result=parse(req,reference(c))
        if result['status']!='validated':
            raise HTTPException(422,detail={'code':'SHIPMENT_NOT_VALIDATED','message':'Shipment needs confirmation before it can be saved.',
                                            'details':[{'status':result['status'],'clarifications':result['clarifications'],'out_of_scope_codes':result['out_of_scope_codes']}]})
        row={'shipment_id':str(uuid4()),'created_at':datetime.now(timezone.utc),'result':result}
        c.execute(shipment.insert().values(**row, owner_id=owner_id(user)))
        return row
@router.get('/shipments/{shipment_id}')
def get(shipment_id:str, user=Depends(current_account)):
    with engine.connect() as c:
        row=c.execute(select(shipment.c.shipment_id, shipment.c.created_at, shipment.c.result).where(
            shipment.c.shipment_id==shipment_id, visible(shipment.c.owner_id, user))).mappings().first()
        if row is None: raise HTTPException(404,detail={'code':'SHIPMENT_NOT_FOUND','message':'Shipment not found.'})
        return dict(row)
