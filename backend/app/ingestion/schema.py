from datetime import datetime, date, timezone
from typing import Literal, Annotated
import re
from pydantic import BaseModel, ConfigDict, Field, model_validator, AwareDatetime
Tri=Literal['yes','no','unknown']
Positive=Annotated[float,Field(gt=0,allow_inf_nan=False)]
class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
class Fact(Strict):
    source_id:str
    observed_at:date
class Cargo(Fact):
    code:str
    supported:Tri
    evidence_note:str|None=None
class Capability(Fact):
    code:str
    available:Tri
    valid_until:date|None=None
class Area(Fact):
    type:Literal['zone','locality']
    id:str
class Route(Fact):
    origin_city_id:str
    destination_city_id:str
    scope:str=Field(min_length=1)
    cargo_code:str|None=None
class Vehicle(Fact):
    vehicle_id:str
    category:str
    enclosed:Tri
    air_suspension:Tri
    payload_kg:Positive|None=None
    cargo_dims_cm:tuple[Positive,Positive,Positive]|None=None
class Document(Fact):
    document_id:str
    title:str=Field(min_length=1)
    document_type:str
    text:str=Field(min_length=1)
    chunk_tags:list[dict]=Field(default_factory=list)
class Contact(Strict):
    phone:str|None=None
    email:str|None=None
    website:str|None=None
class ProviderRecord(Strict):
    provider_id:str=Field(pattern=r'^PRV-[RS]-\d{4,}$')
    name:str=Field(min_length=1)
    description:str
    record_status:Literal['active','inactive','pending_review']
    data_status:Literal['synthetic','source_listed','provider_supplied','stale']
    source_ids:list[str]=Field(min_length=1)
    contact:Contact=Field(default_factory=Contact)
    base_locality:str|None=None
    service_areas:list[Area]=Field(default_factory=list)
    routes:list[Route]=Field(default_factory=list)
    cargo_support:list[Cargo]=Field(default_factory=list)
    capabilities:list[Capability]=Field(default_factory=list)
    vehicles:list[Vehicle]=Field(default_factory=list)
    documents:list[Document]=Field(default_factory=list)
    last_updated_at:AwareDatetime
    @model_validator(mode='after')
    def consistency(self):
        synthetic=self.data_status=='synthetic'
        if synthetic != self.provider_id.startswith('PRV-S-'): raise ValueError('ID/status mismatch')
        if synthetic and (not self.name.startswith('Synthetic ') or any(self.contact.model_dump().values())): raise ValueError('Synthetic name/contact policy')
        if len(set(self.source_ids))!=len(self.source_ids): raise ValueError('duplicate source')
        for records,key in [(self.service_areas,lambda x:(x.type,x.id)),(self.routes,lambda x:(x.origin_city_id,x.destination_city_id,x.cargo_code,x.source_id)),(self.cargo_support,lambda x:x.code),(self.capabilities,lambda x:(x.code,x.source_id)),(self.vehicles,lambda x:x.vehicle_id),(self.documents,lambda x:x.document_id)]:
            keys=[key(x) for x in records]
            if len(set(keys))!=len(keys): raise ValueError('duplicate fact')
            for x in records:
                if x.source_id not in self.source_ids: raise ValueError('undeclared source')
                if x.observed_at>self.last_updated_at.date(): raise ValueError('observation after update')
        for records,attr,prefix in [(self.vehicles,'vehicle_id','VEH'),(self.documents,'document_id','DOC')]:
            for x in records:
                if not re.fullmatch(prefix+'-'+self.provider_id[4:]+r'-\d{2,}',getattr(x,attr)): raise ValueError('child ID mismatch')
        if not normalize(self.name): raise ValueError('empty normalized name')
        return self

def normalize(name):
    name=re.sub(r'[^\w]+',' ',name.casefold()).strip()
    return re.sub(r'\s+(?:private limited|pvt ltd|limited|ltd)$','',name).strip()

def stale(observed_at,valid_until=None,today=None):
    today=today or datetime.now(timezone.utc).date()
    return (today-observed_at).days>180 or (valid_until is not None and today>valid_until)
