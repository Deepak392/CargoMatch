import json
from pathlib import Path
import pytest
from app.shipment.parser import parse, ParseRequest
ROOT=Path(__file__).resolve().parents[2]/'data'
if not ROOT.exists(): ROOT=Path('/app/data')
REF=json.loads((ROOT/'reference/taxonomy.json').read_text())
GOLD=json.loads((ROOT/'evaluation/gold_parse.json').read_text())
@pytest.mark.parametrize('case',GOLD)
def test_gold(case):
    result=parse(ParseRequest(text=case['text']),REF)
    assert result['status']=='validated'
    for k,v in case['expected'].items(): assert result['shipment'][k]==v
@pytest.mark.parametrize('text,field,value',[('Move hazardous chemicals','status','out_of_scope'),('Move 2 servers from T. Nagar to Guindy','status','clarification_required'),('Compare providers','intent','comparison'),('Request status','intent','status_lookup'),('How to pack monitors','intent','clarification')])
def test_status(text,field,value): assert parse(ParseRequest(text=text),REF)[field]==value

def test_alias(): assert parse(ParseRequest(text='Move 2 servers from T. Nagar to Guindy'),REF)['shipment']['pickup_locality_id']=='t_nagar'
def test_unknown(): assert parse(ParseRequest(text='Move servers'),REF)['shipment']['total_weight_kg'] is None
def test_override(): assert parse(ParseRequest(text='Move 2 servers',fields={'quantity':3}),REF)['shipment']['quantity']==3
def test_preference(): assert parse(ParseRequest(text='Anti-static packing preferred'),REF)['shipment']['preferred_capabilities']==['ANTISTATIC_PACKING']
def test_grams(): assert parse(ParseRequest(text='Move 2 monitors. Each weighs 500 grams.'),REF)['shipment']['total_weight_kg']==1

def test_enclosure_audit():
    from app.shipment.audit import audit
    caps=[{'provider_id':'P','capability_code':'ENCLOSED_TRANSPORT','available':'yes'}]
    assert audit(caps,[{'provider_id':'P','enclosed':'no'}])==['P']
    assert audit(caps,[{'provider_id':'P','enclosed':'yes'}])==[]
