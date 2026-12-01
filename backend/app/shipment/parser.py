"""Conservative bounded English parser; no inferred physical facts."""
import re
from difflib import get_close_matches
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat
from typing import Literal

CARGO={'LAPTOP_DESKTOP':r'laptops?|desktops?|computers?|pcs?', 'SERVER':r'servers?', 'MONITOR':r'monitors?|displays?', 'NETWORKING':r'routers?|switches|networking equipment', 'PRECISION_ELECTRONICS':r'precision electronics|precision instruments', 'HAZARDOUS':r'hazardous|chemicals?|explosives?', 'BIOMEDICAL':r'biomedical|medical equipment', 'HOUSEHOLD_MOVE':r'household|furniture', 'COLD_CHAIN':r'cold chain|refrigerated', 'INTERNATIONAL':r'international|overseas'}
CAP={'PROTECTIVE_PACKING':r'protective packing|bubble wrap', 'ANTISTATIC_PACKING':r'anti[- ]?static packing|esd packing', 'CRATING':r'crating|wooden crates?', 'SHOCK_PROTECTION':r'shock protection', 'ENCLOSED_TRANSPORT':r'enclosed (?:vehicle|transport|truck)', 'TRAINED_HANDLERS':r'trained handlers', 'RACK_EQUIPMENT_HANDLING':r'rack equipment handling', 'LOADING_ASSISTANCE':r'loading assistance', 'SECURE_CUSTODY':r'secure custody'}
class Fields(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    cargo_category:str|None=None
    quantity:int|None=Field(None,gt=0,le=1000000)
    unit_weight_kg:FiniteFloat|None=Field(None,gt=0)
    total_weight_kg:FiniteFloat|None=Field(None,gt=0)
    dimensions_cm:tuple[FiniteFloat,FiniteFloat,FiniteFloat]|None=None
    pickup_locality_id:str|None=None
    destination_locality_id:str|None=None
    fragility:Literal['fragile','non_fragile']|None=None
    declared_value_band:Literal['low','medium','high']|None=None
    declared_value_inr:FiniteFloat|None=Field(None,ge=0)
    time_window_text:str|None=Field(None,max_length=200)
    required_capabilities:list[str]=Field(default_factory=list,max_length=9)
    preferred_capabilities:list[str]=Field(default_factory=list,max_length=9)
class ParseRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    text:str=Field('',max_length=4000)
    fields:Fields=Field(default_factory=Fields)

def norm(s): return re.sub(r'[^a-z0-9]+',' ',s.lower()).strip()
def match(p,s): return re.search(r'\b(?:'+p+r')\b',s,re.I)
def parse(req,ref):
    s=req.text.lower(); f={}; issues={}; warnings=[]; intent='recommendation'
    if match(r'compare|comparison',s): intent='comparison'
    elif match(r'request status|booking status|track my request',s): intent='status_lookup'
    elif match(r'what handling|what packing|how to pack',s): intent='clarification'
    hits=[k for k,p in CARGO.items() if match(p,s)]
    unsupported=[k for k in hits if k in {r['code'] for r in ref['cargo_category'] if not r['in_scope']}]
    if len(hits)==1: f['cargo_category']=hits[0]
    elif hits: issues['cargo_category']='Which single cargo category is being shipped?'
    q=re.search(r'\b(\d+)\s+(?:'+ '|'.join(CARGO.values())+r')\b',s)
    if q: f['quantity']=int(q[1])
    aliases={}
    for r in ref['locality']:
        for a in [r['name'],r['locality_id'],*r['aliases']]: aliases.setdefault(norm(a),set()).add(r['locality_id'])
    for key,pat in [('pickup_locality_id',r'\bfrom\s+(.+?)(?=\s+to\b|[;,]|$)'),('destination_locality_id',r'\bto\s+(.+?)(?=[.;,]|\s+(?:with|on|by|at|each|weighing|requiring|and)\b|$)')]:
        m=re.search(pat,s)
        if m:
            a=norm(m[1]); ids=aliases.get(a,set())
            if len(ids)==1: f[key]=next(iter(ids))
            else:
                near=get_close_matches(a,list(aliases),n=3,cutoff=.75)
                issues[key]='Confirm locality '+m[1]+(' (possible: '+', '.join(near)+')' if near else '')
    weights=list(re.finditer(r'\b(\d+(?:\.\d+)?)\s*(kg|kilograms?|g|grams?|tonnes?)\b',s))
    for w in weights:
        value=float(w[1])*(.001 if w[2] in ('g','gram','grams') else 1000 if w[2].startswith('tonne') else 1)
        context=s[max(0,w.start()-25):w.end()+15]
        key='unit_weight_kg' if match('each|per item|per unit',context) else 'total_weight_kg' if match('total|combined',context) else None
        if key is None: issues['total_weight_kg']='Is the stated weight per item or total?'
        elif value<=0: issues[key]='Weight must be positive.'
        elif key in f and f[key]!=value: issues[key]='Confirm conflicting weights.'
        else: f[key]=value
    d=re.search(r'(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)\b',s)
    if d: f['dimensions_cm']=[float(d[i])*{'mm':.1,'cm':1,'m':100}[d[4]] for i in (1,2,3)]
    if match('non[- ]fragile|not fragile',s): f['fragility']='non_fragile'
    elif match('fragile',s): f['fragility']='fragile'
    v=re.search(r'\b(low|medium|high)[ -]value\b',s)
    if v: f['declared_value_band']=v[1]
    v=re.search(r'(?:declared value|worth)\s*(?:inr|rs\.?|₹)\s*(\d[\d,]*(?:\.\d+)?)',s)
    if v: f['declared_value_inr']=float(v[1].replace(',',''))
    t=match(r'today|tomorrow|next week|morning|afternoon|evening|\d{4}-\d{2}-\d{2}',s)
    if t: f['time_window_text']=t[0]
    hard=[]; soft=[]
    for clause in re.split(r'[.;,]',s):
        for code,p in CAP.items():
            if not match(p,clause): continue
            if match(r'not|no|without|optional',clause): issues['required_capabilities']='Confirm negated or optional handling requirements.'; continue
            if match(r'preferred|prefer|ideally|nice to have',clause) and match(r'must|required|mandatory|need|require',clause): issues['required_capabilities']='Confirm mixed mandatory and preferred handling requirements.'; continue
            if match(r'preferred|prefer|ideally|nice to have',clause): soft.append(code)
            elif match(r'must|required|mandatory|need|require',clause): hard.append(code)
            else: issues['required_capabilities']='Confirm whether mentioned handling is mandatory or preferred.'
    f['required_capabilities']=sorted(set(hard)); f['preferred_capabilities']=sorted(set(soft))
    if match('insurance|insured|guaranteed delivery',s): issues['unsupported_requirement']='Insurance and guaranteed delivery are not supported.'
    for k,v in req.fields.model_dump(exclude_unset=True).items():
        if k in f and f[k]!=v: warnings.append('Explicit form overrides '+k)
        f[k]=v; issues.pop(k,None)
    try: fields=Fields.model_validate(f)
    except ValueError: fields=Fields(); issues['invalid_fields']='Confirm positive, finite shipment measurements and quantities.'
    f=fields.model_dump(); cats={r['code']:r['in_scope'] for r in ref['cargo_category']}; caps={r['code'] for r in ref['handling_capability']}; locs={r['locality_id'] for r in ref['locality']}
    if f['cargo_category'] not in cats: issues['cargo_category']='Select a supported cargo category.'
    for k in ('pickup_locality_id','destination_locality_id'):
        if f[k] not in locs: issues.setdefault(k,'Select a Chennai locality.')
    if f['pickup_locality_id'] and f['pickup_locality_id']==f['destination_locality_id']: issues['destination_locality_id']='Confirm distinct pickup and destination.'
    if f['quantity'] is None: issues['quantity']='How many items?'
    if f['unit_weight_kg'] is not None and f['quantity'] is not None:
        total=f['unit_weight_kg']*f['quantity']
        if f['total_weight_kg'] is None: f['total_weight_kg']=total
        elif abs(f['total_weight_kg']-total)>1e-6: issues['total_weight_kg']='Confirm inconsistent total and unit weight.'
    if f['total_weight_kg'] is None: issues.setdefault('total_weight_kg','What is the total shipment weight?')
    if not f['dimensions_cm'] or any(x<=0 for x in f['dimensions_cm']): issues['dimensions_cm']='Provide packed dimensions (length, width, height).'
    if (set(f['required_capabilities'])|set(f['preferred_capabilities']))-caps or set(f['required_capabilities'])&set(f['preferred_capabilities']): issues['required_capabilities']='Confirm valid, non-overlapping handling codes.'
    status='out_of_scope' if unsupported or cats.get(f['cargo_category']) is False else 'clarification_required' if issues or intent!='recommendation' else 'validated'
    return {'intent':intent,'status':status,'shipment':f,'clarifications':list(issues.values()),'warnings':warnings,'out_of_scope_codes':unsupported,'guidance':[r for r in ref['cargo_handling_guidance'] if r['cargo_code']==f['cargo_category']], 'parser_version':'rules-1'}
