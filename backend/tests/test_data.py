import copy,json,shutil
from pathlib import Path
from datetime import date
import pytest
from app.ingestion.schema import ProviderRecord,normalize,stale
from app.ingestion.load import validate,rows
ROOT=Path(__file__).resolve().parents[2]/'data'
if not ROOT.exists(): ROOT=Path('/app/data')
@pytest.fixture
def raw(): return json.loads((ROOT/'synthetic/providers/PRV-S-0001.json').read_text())
def test_dataset():
    ref,ps=validate(ROOT); v1=[p for p in ps if int(p.provider_id[-4:])<=30]; assert len(v1)==30 and sum(len(p.vehicles) for p in v1)==90; assert len(ps)==90 and sum(len(p.vehicles) for p in ps)==186; assert len(ref['locality'])==40
@pytest.mark.parametrize('field,value',[('provider_id','PRV-R-0001'),('name','Real Company'),('data_status','verified'),('record_status','bad'),('source_ids',[]),('base_locality',123),('last_updated_at','2026-11-28'),('description',None)])
def test_invalid_fields(raw,field,value):
    raw[field]=value
    with pytest.raises(ValueError): ProviderRecord.model_validate(raw)
@pytest.mark.parametrize('field,value',[('payload_kg',0),('payload_kg',-1),('payload_kg',float('inf')),('enclosed','maybe'),('air_suspension',True),('vehicle_id','VEH-S-9999-01'),('cargo_dims_cm',[1,2]),('cargo_dims_cm',[1,2,0]),('source_id','MISSING')])
def test_invalid_vehicle(raw,field,value):
    raw['vehicles'][0][field]=value
    with pytest.raises(ValueError): ProviderRecord.model_validate(raw)
@pytest.mark.parametrize('name,expected',[('Example Pvt. Ltd.','example'),('EXAMPLE LTD','example'),('A-B','a b')])
def test_normalize(name,expected): assert normalize(name)==expected
@pytest.mark.parametrize('observed,expected',[(date(2026,1,1),True),(date(2026,11,28),False)])
def test_stale(observed,expected): assert stale(observed,today=date(2026,11,29))==expected
def test_limit(): assert len(validate(ROOT,limit=3)[1])==3
def test_real_empty(): assert validate(ROOT,'real')[1]==[]
def test_rows(raw):
    p=ProviderRecord.model_validate(raw); assert all(r.get('data_status','synthetic')=='synthetic' for _,r in rows(p))
@pytest.mark.parametrize('change',['duplicate','unknown_code','unknown_area','malformed','unknown_source'])
def test_invalid_batch(tmp_path,raw,change):
    shutil.copytree(ROOT/'reference',tmp_path/'reference'); folder=tmp_path/'synthetic/providers'; folder.mkdir(parents=True)
    (folder/'a.json').write_text(json.dumps(raw)); p=copy.deepcopy(raw)
    if change=='unknown_code': p['cargo_support'][0]['code']='INVALID'
    if change=='unknown_area': p['service_areas'][0]['id']='INVALID'
    if change=='unknown_source': p['source_ids'].append('INVALID')
    if change!='duplicate': (folder/'a.json').unlink()
    (folder/'b.json').write_text('{' if change=='malformed' else json.dumps(p))
    with pytest.raises(ValueError): validate(tmp_path)
