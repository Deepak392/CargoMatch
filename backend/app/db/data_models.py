"""Phase 2 relational metadata; no network activity on import."""
import sqlalchemy as s
from app.db.base import metadata
T=s.Text; D=s.DateTime(timezone=True)
def col(n,t=T,**kw): return s.Column(n,t,**kw)
def pk(n): return col(n,primary_key=True)
def req(n,t=T): return col(n,t,nullable=False)
def fk(n,target,nullable=False,primary_key=False): return s.Column(n,T,s.ForeignKey(target),nullable=nullable,primary_key=primary_key)
def table(n,*cols): return s.Table(n,metadata,*cols)
def choice(n,values): return s.CheckConstraint(n+' IN ('+','.join(repr(v) for v in values)+')')
tri=('yes','no','unknown'); statuses=('synthetic','source_listed','provider_supplied','stale')
def facts(): return [fk('source_id','data_source.source_id'),req('data_status'),req('observed_at',D),choice('data_status',statuses)]
zone=table('zone',pk('zone_id'),req('name'))
city=table('city',pk('city_id'),req('name'))
locality=table('locality',pk('locality_id'),req('name'),req('aliases',s.JSON),fk('zone_id','zone.zone_id'),fk('city_id','city.city_id'),col('lat',s.Float),col('lon',s.Float),fk('source_id','data_source.source_id'),s.CheckConstraint('(lat IS NULL AND lon IS NULL) OR (lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180 AND lat IS NOT NULL AND lon IS NOT NULL)'))
provider=table('provider',pk('provider_id'),req('name'),col('normalized_name',unique=True,nullable=False),req('description'),fk('base_locality_id','locality.locality_id',True),req('record_status'),req('data_status'),fk('source_id','data_source.source_id'),req('last_updated_at',D),col('last_verified_at',D),col('contact_phone'),col('contact_email'),col('website'),choice('record_status',('active','inactive','pending_review')),choice('data_status',statuses),s.CheckConstraint("(provider_id LIKE 'PRV-S-%' AND data_status = 'synthetic') OR (provider_id LIKE 'PRV-R-%' AND data_status <> 'synthetic')"))
provider_source=table('provider_source',fk('provider_id','provider.provider_id',primary_key=True),fk('source_id','data_source.source_id',primary_key=True))
provider_route=table('provider_route',pk('route_id'),fk('provider_id','provider.provider_id'),
                     fk('origin_city_id','city.city_id'),fk('destination_city_id','city.city_id'),
                     req('scope'),fk('cargo_code','cargo_category.code',True),*facts(),
                     s.CheckConstraint('origin_city_id <> destination_city_id'))


def listed_provider():
    return s.and_(provider.c.record_status == 'active', provider.c.data_status.in_(('source_listed', 'provider_supplied')))


def recommendable_provider():
    return s.and_(provider.c.record_status == 'active', provider.c.data_status == 'provider_supplied')


cargo=table('provider_cargo_support',fk('provider_id','provider.provider_id',primary_key=True),fk('cargo_code','cargo_category.code',primary_key=True),req('supported'),col('evidence_note'),*facts(),choice('supported',tri))
capability=table('provider_capability',pk('id'),fk('provider_id','provider.provider_id'),fk('capability_code','handling_capability.code'),req('available'),col('valid_until',D),*facts(),choice('available',tri),s.UniqueConstraint('provider_id','capability_code','source_id'))
area=table('provider_service_area',fk('provider_id','provider.provider_id',primary_key=True),col('area_type',primary_key=True),col('area_id',primary_key=True),fk('zone_id','zone.zone_id',True),fk('locality_id','locality.locality_id',True),*facts(),s.CheckConstraint("(area_type='zone' AND zone_id IS NOT NULL AND zone_id=area_id AND locality_id IS NULL) OR (area_type='locality' AND locality_id IS NOT NULL AND locality_id=area_id AND zone_id IS NULL)"))
vehicle=table('vehicle',pk('vehicle_id'),fk('provider_id','provider.provider_id'),fk('vehicle_category','vehicle_category.code'),req('enclosed'),req('air_suspension'),*[col(n,s.Float) for n in ('payload_kg','cargo_len_cm','cargo_wid_cm','cargo_hgt_cm')],*facts(),choice('enclosed',tri),choice('air_suspension',tri),*[s.CheckConstraint(n+' > 0') for n in ('payload_kg','cargo_len_cm','cargo_wid_cm','cargo_hgt_cm')])
document=table('service_document',pk('document_id'),fk('provider_id','provider.provider_id'),req('title'),req('document_type'),req('text'),req('chunk_tags',s.JSON),col('content_hash',nullable=False,unique=True),*facts())
quote=table('quote_availability',pk('record_id'),fk('provider_id','provider.provider_id'),req('kind'),col('amount_inr',s.Numeric(12,2)),req('scope',s.JSON),col('window_start',D),col('window_end',D),req('expires_at',D),*facts(),choice('kind',('quote','availability')),s.CheckConstraint("data_status <> 'synthetic'"),s.CheckConstraint('amount_inr >= 0'))
guidance=table('cargo_handling_guidance',fk('cargo_code','cargo_category.code',primary_key=True),fk('capability_code','handling_capability.code',primary_key=True),fk('source_id','data_source.source_id'))
job=table('ingestion_job',pk('job_id'),req('job_type'),req('status'),req('attempts',s.Integer),req('stats',s.JSON),col('error'),req('created_at',D),req('finished_at',D),choice('status',('succeeded','failed')))
NEW=(zone,city,locality,provider,provider_source,cargo,capability,area,vehicle,document,quote,guidance,job,provider_route)
for t in (capability,vehicle,document,quote): s.Index('ix_'+t.name+'_provider',t.c.provider_id)
