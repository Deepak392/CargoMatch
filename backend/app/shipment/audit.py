"""Read-only consistency audit; does not rewrite synthetic evidence."""
import json
from sqlalchemy import select
from app.db import data_models as m

def audit(capabilities,vehicles):
    enclosed={v['provider_id'] for v in vehicles if v['enclosed']=='yes'}
    return sorted({c['provider_id'] for c in capabilities if c['capability_code']=='ENCLOSED_TRANSPORT' and c['available']=='yes' and c['provider_id'] not in enclosed})

def main():
    from app.db.session import engine
    with engine.connect() as c:
        print(json.dumps({'enclosure_not_confirmed':audit(c.execute(select(m.capability)).mappings().all(),c.execute(select(m.vehicle)).mappings().all())}))
if __name__=='__main__': main()
