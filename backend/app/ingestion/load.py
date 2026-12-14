"""Validate all selected input before writing; atomic snapshot per provider."""
import argparse, hashlib, json
from datetime import datetime, time, timezone
from pathlib import Path
from uuid import uuid4
from sqlalchemy import select, delete, text
from sqlalchemy.dialects.postgresql import insert
from app.db.base import metadata
from app.db import data_models as m
from app.ingestion.schema import ProviderRecord, normalize, stale
UTC=timezone.utc
def dt(d): return datetime.combine(d,time.min,UTC)
def read(path): return json.loads(path.read_text(encoding='utf-8'))
def validate(root,mode='real',limit=None):
    if mode != 'real':
        raise ValueError('Only real provider records are accepted.')
    ref=read(root/'reference/taxonomy.json')
    if (root/'sources.json').exists(): ref['sources']+=read(root/'sources.json')
    sets={k:{r[{'zone':'zone_id','locality':'locality_id','city':'city_id'}.get(k,'code')] for r in ref[k]} for k in ('cargo_category','handling_capability','vehicle_category','zone','locality','city')}
    if any(r['city_id'] not in sets['city'] for r in ref['locality']):
        raise ValueError('unknown reference city')
    sources={r['source_id']:r for r in ref['sources']}
    if len(sources)!=len(ref['sources']): raise ValueError('duplicate source IDs')
    paths=sorted((root/'processed'/'providers').glob('*.json'))
    records=[]; errors=[]; ids=set(); names=set(); hashes=set()
    for path in paths:
        try:
            raw=read(path)
            # Normalize documented codes and locality aliases before schema validation.
            for key in ('cargo_support','capabilities','vehicles'):
                for row in raw.get(key,[]):
                    field='category' if key=='vehicles' else 'code'; row[field]=row[field].strip().upper()
            aliases={normalize(a):r['locality_id'] for r in ref['locality'] for a in [r['locality_id'],r['name'],*r['aliases']]}
            if raw.get('base_locality'): raw['base_locality']=aliases.get(normalize(raw['base_locality']),raw['base_locality'])
            for a in raw.get('service_areas',[]):
                a['id']=aliases.get(normalize(a['id']),a['id']) if a['type']=='locality' else a['id'].lower()
            p=ProviderRecord.model_validate(raw)
            if p.data_status == 'synthetic': raise ValueError('Only real provider records are accepted.')
            if p.provider_id in ids or normalize(p.name) in names: raise ValueError('duplicate provider ID/name')
            for sid in p.source_ids:
                if sid not in sources or sources[sid]['source_type']=='synthetic': raise ValueError('unknown or incompatible source')
            if p.base_locality and p.base_locality not in sets['locality']: raise ValueError('unknown base locality')
            for rows,key,attr in [(p.cargo_support,'cargo_category','code'),(p.capabilities,'handling_capability','code'),(p.vehicles,'vehicle_category','category')]:
                if any(getattr(r,attr) not in sets[key] for r in rows): raise ValueError('unknown taxonomy code')
            if any(a.id not in sets[a.type] for a in p.service_areas): raise ValueError('unknown area')
            for route in p.routes:
                cities = {route.origin_city_id, route.destination_city_id}
                if len(cities) != 2 or not cities <= sets['city']:
                    raise ValueError('invalid intercity route endpoints')
                if route.cargo_code is not None and route.cargo_code not in sets['cargo_category']:
                    raise ValueError('unknown route cargo code')
            hs=[hashlib.sha256(d.text.encode()).hexdigest() for d in p.documents]
            if len(set(hs))!=len(hs) or hashes.intersection(hs): raise ValueError('duplicate document content')
            hashes.update(hs); ids.add(p.provider_id); names.add(normalize(p.name)); records.append(p)
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            errors.append({'file':path.name,'error':str(e).split('\n')[0]})
    if errors: raise ValueError(json.dumps(errors))
    return ref,records[:limit]
def rows(p):
    pid=p.provider_id
    def fact(x): return dict(provider_id=pid,source_id=x.source_id,data_status=p.data_status,observed_at=dt(x.observed_at))
    yield m.provider,dict(provider_id=pid,name=p.name,normalized_name=normalize(p.name),description=p.description,base_locality_id=p.base_locality,record_status=p.record_status,data_status=p.data_status,source_id=p.source_ids[0],last_updated_at=p.last_updated_at,contact_phone=p.contact.phone,contact_email=p.contact.email,website=p.contact.website)
    for sid in p.source_ids: yield m.provider_source,dict(provider_id=pid,source_id=sid)
    for x in p.cargo_support: yield m.cargo,dict(**fact(x),cargo_code=x.code,supported=x.supported,evidence_note=x.evidence_note)
    for x in p.capabilities: yield m.capability,dict(**fact(x),id=f'{pid}:{x.code}:{x.source_id}',capability_code=x.code,available=x.available,valid_until=dt(x.valid_until) if x.valid_until else None)
    for x in p.service_areas: yield m.area,dict(**fact(x),area_type=x.type,area_id=x.id,zone_id=x.id if x.type=='zone' else None,locality_id=x.id if x.type=='locality' else None)
    for x in p.routes:
        route_id = ':'.join((pid, x.origin_city_id, x.destination_city_id, x.cargo_code or '-', x.source_id))
        yield m.provider_route, dict(**fact(x), route_id=route_id, origin_city_id=x.origin_city_id,
                                    destination_city_id=x.destination_city_id, cargo_code=x.cargo_code, scope=x.scope)
    for x in p.vehicles:
        l,w,h=x.cargo_dims_cm or (None,None,None)
        yield m.vehicle,dict(**fact(x),vehicle_id=x.vehicle_id,vehicle_category=x.category,enclosed=x.enclosed,air_suspension=x.air_suspension,payload_kg=x.payload_kg,cargo_len_cm=l,cargo_wid_cm=w,cargo_hgt_cm=h)
    for x in p.documents: yield m.document,dict(**fact(x),document_id=x.document_id,title=x.title,document_type=x.document_type,text=x.text,chunk_tags=x.chunk_tags,content_hash=hashlib.sha256(x.text.encode()).hexdigest())
def upsert(conn,t,row,*,preserve_operator_edits=False):
    keys=[c.name for c in t.primary_key]; q=select(t).where(*(t.c[k]==row[k] for k in keys))
    if preserve_operator_edits and t is m.provider:
        q = q.with_for_update()
    old=conn.execute(q).mappings().first()
    if preserve_operator_edits and t is m.provider and old is not None and old['last_updated_at'] > row['last_updated_at']:
        row = {**row, **{field: old[field] for field in ('description', 'record_status', 'last_updated_at')}}
    if old is not None and all(old[k]==v for k,v in row.items()): return 0
    stmt=insert(t).values(**row); changes={k:stmt.excluded[k] for k in row if k not in keys}
    conn.execute(stmt.on_conflict_do_update(index_elements=keys,set_=changes) if changes else stmt.on_conflict_do_nothing(index_elements=keys)); return 1
def ingest(root,mode='real',limit=None,*,preserve_operator_edits=False):
    from app.db.session import engine
    started=datetime.now(UTC); jid=str(uuid4()); stats={'changed':0,'deleted':0,'providers':0}
    try:
        ref,records=validate(root,mode,limit)
        with engine.begin() as conn:
            conn.execute(text('SELECT pg_advisory_xact_lock(20261129)'))
            for key in ('sources','cargo_category','handling_capability','vehicle_category','zone','city','locality','cargo_handling_guidance'):
                t=metadata.tables['data_source' if key=='sources' else key]
                for row in ref[key]:
                    row=dict(row)
                    if key=='sources': row['collected_at']=datetime.fromisoformat(row['collected_at'])
                    stats['changed']+=upsert(conn,t,row)
            for p in records:
                grouped={}
                for t,row in rows(p): grouped.setdefault(t,[]).append(row)
                for t in (m.provider,m.provider_source,m.cargo,m.capability,m.area,m.provider_route,m.vehicle,m.document):
                    incoming=grouped.get(t,[])
                    if t is not m.provider:
                        keys=[c.name for c in t.primary_key]; keep={tuple(r[k] for k in keys) for r in incoming}
                        for old in conn.execute(select(t).where(t.c.provider_id==p.provider_id)).mappings():
                            if preserve_operator_edits and (
                                (t is m.provider_source and old['source_id'].startswith('SRC-OPS-')) or
                                (t is m.vehicle and old['vehicle_id'].startswith('VEH-OPS-'))
                            ):
                                continue
                            if tuple(old[k] for k in keys) not in keep:
                                conn.execute(delete(t).where(*(t.c[k]==old[k] for k in keys))); stats['deleted']+=1
                    for row in incoming: stats['changed']+=upsert(conn,t,row,preserve_operator_edits=preserve_operator_edits)
                stats['providers']+=1
            conn.execute(m.job.insert().values(job_id=jid,job_type=mode,status='succeeded',attempts=1,stats=stats,created_at=started,finished_at=datetime.now(UTC)))
    except Exception as exc:
        with engine.begin() as conn: conn.execute(m.job.insert().values(job_id=jid,job_type=mode,status='failed',attempts=1,stats={},error=type(exc).__name__,created_at=started,finished_at=datetime.now(UTC)))
        raise
    return stats

def main():
    p=argparse.ArgumentParser(); p.add_argument('action',choices=['validate','seed','check']); p.add_argument('--root',type=Path,default=Path('/app/data')); p.add_argument('--mode',choices=['real'],default='real'); p.add_argument('--limit',type=int)
    p.add_argument('--preserve-operator-edits', action='store_true')
    a=p.parse_args()
    if a.limit is not None and a.limit<1: p.error('limit must be positive')
    if a.action=='validate': print(json.dumps({'valid':len(validate(a.root,a.mode,a.limit)[1])}))
    elif a.action=='seed': print(json.dumps(ingest(a.root,a.mode,a.limit,preserve_operator_edits=a.preserve_operator_edits)))
    else:
        from app.db.session import engine
        with engine.connect() as c:
            counts={t.name:c.execute(select(__import__('sqlalchemy').func.count()).select_from(t)).scalar_one() for t in m.NEW}; print(json.dumps(counts,indent=2))
if __name__=='__main__': main()
