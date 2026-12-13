import copy,json,shutil
from pathlib import Path
from datetime import date
import pytest
from app.ingestion.schema import ProviderRecord,normalize,stale
from app.ingestion.load import validate,rows
ROOT=Path(__file__).resolve().parents[2]/'data'
if not ROOT.exists(): ROOT=Path('/app/data')
@pytest.fixture
def raw():
    record = json.loads((ROOT/'processed/providers/PRV-R-0001.json').read_text(encoding='utf-8'))
    record['vehicles'] = [{
        'vehicle_id': 'VEH-R-0001-01', 'category': 'LCV_CLOSED', 'enclosed': 'yes',
        'air_suspension': 'no', 'payload_kg': 500, 'cargo_dims_cm': [180, 140, 130],
        'source_id': record['source_ids'][0], 'observed_at': '2026-12-12',
    }]
    return record
def test_dataset():
    ref, providers = validate(ROOT)
    assert len(providers) == 12
    assert all(p.provider_id.startswith('PRV-R-') and p.data_status == 'source_listed' for p in providers)
    assert all(p.record_status == 'active' and not p.vehicles for p in providers)
    assert len(ref['locality']) == 46
    assert len(ref['city']) == 6
    assert sum(len(provider.routes) for provider in providers) == 60
@pytest.mark.parametrize('field,value',[('provider_id','PRV-S-0001'),('name',''),('data_status','verified'),('record_status','bad'),('source_ids',[]),('base_locality',123),('last_updated_at','2026-11-28'),('description',None)])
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
def test_synthetic_mode_rejected():
    with pytest.raises(ValueError, match='Only real provider'):
        validate(ROOT, 'synthetic')
def test_rows(raw):
    p=ProviderRecord.model_validate(raw); assert all(r.get('data_status','source_listed')=='source_listed' for _,r in rows(p))
@pytest.mark.parametrize('change',['duplicate','unknown_code','unknown_area','malformed','unknown_source'])
def test_invalid_batch(tmp_path,raw,change):
    shutil.copytree(ROOT/'reference',tmp_path/'reference')
    shutil.copyfile(ROOT/'sources.json',tmp_path/'sources.json')
    folder=tmp_path/'processed/providers'; folder.mkdir(parents=True)
    (folder/'a.json').write_text(json.dumps(raw)); p=copy.deepcopy(raw)
    if change=='unknown_code': p['cargo_support'][0]['code']='INVALID'
    if change=='unknown_area': p['service_areas'][0]['id']='INVALID'
    if change=='unknown_source': p['source_ids'].append('INVALID')
    if change!='duplicate': (folder/'a.json').unlink()
    (folder/'b.json').write_text('{' if change=='malformed' else json.dumps(p))
    with pytest.raises(ValueError): validate(tmp_path)
