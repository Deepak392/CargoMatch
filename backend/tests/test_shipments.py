import json
from pathlib import Path
import pytest
from app.shipment.parser import parse, ParseRequest
ROOT=Path(__file__).resolve().parents[2]/'data'
if not ROOT.exists(): ROOT=Path('/app/data')
REF=json.loads((ROOT/'reference/taxonomy.json').read_text())
GOLD=json.loads((ROOT/'evaluation/gold_parse.json').read_text())
REGRESSION=json.loads((ROOT/'evaluation/parse_regression_v1.json').read_text())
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


# --- Phase 3.1 regression: hand-written phrasings incl. the PRD headline example ---
@pytest.mark.parametrize('case',REGRESSION,ids=[c['id'] for c in REGRESSION])
def test_regression(case):
    result=parse(ParseRequest(text=case['text']),REF)
    assert result['status']==case['expected_status'], result['clarifications']
    for k,v in case['expected'].items(): assert result['shipment'][k]==v, k

def test_prd_example():
    r=parse(ParseRequest(text='I need to transport two computer servers from Taramani to Guindy tomorrow morning. Both require careful handling and protection from physical shocks.'),REF)
    s=r['shipment']
    assert (s['cargo_category'],s['quantity'],s['pickup_locality_id'],s['destination_locality_id'])==('SERVER',2,'taramani','guindy')
    assert s['required_capabilities']==['SHOCK_PROTECTION'] and s['time_window_text']=='tomorrow morning'
    assert s['total_weight_kg'] is None and s['dimensions_cm'] is None  # never invented
    assert r['status']=='clarification_required'

@pytest.mark.parametrize('text',['Shock-absorbing transport required.','Static-sensitive, please be careful.'])
def test_handling_never_silently_dropped(text):
    r=parse(ParseRequest(text='Move 2 servers from Guindy to Adyar. Each weighs 25 kg. 30 x 40 x 50 cm. '+text),REF)
    assert r['shipment']['required_capabilities'] or r['status']=='clarification_required'

@pytest.mark.parametrize('text,expected',[('two servers',2),('Twenty laptops',20),('3 fragile monitors',3),('a server',None)])
def test_quantity_words(text,expected):
    assert parse(ParseRequest(text='Move '+text),REF)['shipment']['quantity']==expected

@pytest.mark.parametrize('place,loc',[('T. Nagar','t_nagar'),('T Nagar','t_nagar'),('Thyagaraya Nagar','t_nagar'),('Annanagar','anna_nagar')])
def test_dotted_and_alias_localities(place,loc):
    r=parse(ParseRequest(text=f'Move 2 servers from {place} to Guindy. Each weighs 25 kg. 30 x 40 x 50 cm.'),REF)
    assert r['shipment']['pickup_locality_id']==loc and r['shipment']['destination_locality_id']=='guindy'

def test_reverse_route_order():
    s=parse(ParseRequest(text='Send 6 laptops to Velachery from Anna Nagar'),REF)['shipment']
    assert (s['pickup_locality_id'],s['destination_locality_id'])==('anna_nagar','velachery')

def test_fuzzy_locality_requires_confirmation():
    r=parse(ParseRequest(text='Move 2 servers from Guindy to Tharamani'),REF)
    assert r['shipment']['destination_locality_id'] is None and any('taramani' in c for c in r['clarifications'])

def test_parser_version():
    assert parse(ParseRequest(),REF)['parser_version']=='rules-1.2'


def test_intercity_aliases():
    text = 'Move 2 servers from Bangalore to Delhi NCR. 50 kg total. 60 x 45 x 20 cm.'
    result = parse(ParseRequest(text=text), REF)
    assert result['status'] == 'validated'
    assert result['shipment']['pickup_locality_id'] == 'bengaluru'
    assert result['shipment']['destination_locality_id'] == 'new_delhi'


@pytest.mark.parametrize('text,cargo,required,total', [
    ('Move 2 framed paintings from Nungambakkam to Adyar. 18 kg total. 90 x 12 x 65 cm. '
     'Custom crates and upright transport required. Pickup photos preferred.',
     'FRAMED_ARTWORK', ['CRATING', 'UPRIGHT_TRANSPORT'], 18),
    ('Move 1 veena from Mylapore to Velachery. 12 kg total. 145 x 48 x 30 cm. '
     'Shock protection required. Pickup photos preferred.',
     'PORTABLE_INSTRUMENT', ['SHOCK_PROTECTION'], 12),
])
def test_specialised_demo_shipment(text, cargo, required, total):
    result = parse(ParseRequest(text=text), REF)
    assert result['status'] == 'validated', result['clarifications']
    assert result['shipment']['cargo_category'] == cargo
    assert result['shipment']['total_weight_kg'] == total
    assert result['shipment']['required_capabilities'] == required
    assert result['shipment']['preferred_capabilities'] == ['CONDITION_PHOTOS']
