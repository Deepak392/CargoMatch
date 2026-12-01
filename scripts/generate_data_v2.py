"""Synthetic dataset v2: 60 additional fictional providers (PRV-S-0031..0090) for meaningful ranking and
retrieval evaluation. Deterministic (fixed seed). Does not modify PRV-S-0001..0030 or the taxonomy.

Design (see data/synthetic/SCENARIOS_V2.md):
- five profiles (IT specialist, general mover, light courier, precision mover, budget) spread over all six zones;
- realistic multi-zone or locality-level coverage; vehicles with mostly known fictional specs;
- deliberate hard cases: explicit 'no', unknowns, stale facts, conflicting second source, a document that
  describes a capability the structured record does not list, inactive and pending-review records;
- one multi-paragraph service document per provider; chunk_tags say which capabilities/cargo each paragraph
  describes (paragraphs are separated by a blank line). Phrasing varies so retrieval is not pure keyword match.

Every name starts with "Synthetic Carrier", every record is data_status=synthetic, no contact details.
Run from the repository root: python scripts/generate_data_v2.py
"""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'data'
SEED = 2026_12_01
FRESH, STALE, UPDATED = '2026-11-28', '2025-03-01', '2026-11-28T12:00:00Z'

IN_SCOPE = ['LAPTOP_DESKTOP', 'SERVER', 'MONITOR', 'NETWORKING', 'PRECISION_ELECTRONICS']
NEIGHBOURS = {'central': ['north', 'west', 'south'], 'north': ['central', 'west'], 'west': ['central', 'north', 'gst'],
              'south': ['central', 'omr', 'gst'], 'omr': ['south', 'gst'], 'gst': ['south', 'west', 'omr']}

VEHICLES = {  # fictional synthetic specs: payload kg, cargo space cm, enclosed, air suspension
    'AIR_SUSPENSION_VAN': (800, (300, 170, 170), 'yes', 'yes'),
    'LCV_CLOSED': (1500, (320, 180, 180), 'yes', 'unknown'),
    'MINI_TRUCK': (750, (220, 140, 130), 'no', 'no'),
    'PICKUP': (1200, (250, 160, 60), 'no', 'no'),
    'TRUCK_14_17FT': (4000, (500, 200, 200), 'yes', 'no'),
    'TWO_WHEELER': (20, (50, 40, 40), 'no', 'no'),
    'THREE_WHEELER_CARGO': (300, (150, 120, 110), 'unknown', 'no'),
}

PROFILES = {
    'it_specialist': dict(cargo=['SERVER', 'NETWORKING', 'LAPTOP_DESKTOP', 'MONITOR'],
                          yes=['PROTECTIVE_PACKING', 'ANTISTATIC_PACKING', 'SHOCK_PROTECTION', 'ENCLOSED_TRANSPORT',
                               'TRAINED_HANDLERS', 'RACK_EQUIPMENT_HANDLING'],
                          maybe=['SECURE_CUSTODY', 'LOADING_ASSISTANCE'], vehicles=['AIR_SUSPENSION_VAN', 'LCV_CLOSED']),
    'general_mover': dict(cargo=['LAPTOP_DESKTOP', 'MONITOR', 'SERVER'], yes=['PROTECTIVE_PACKING', 'LOADING_ASSISTANCE'],
                          maybe=['ENCLOSED_TRANSPORT', 'SHOCK_PROTECTION', 'TRAINED_HANDLERS'],
                          vehicles=['MINI_TRUCK', 'LCV_CLOSED', 'PICKUP']),
    'light_courier': dict(cargo=['LAPTOP_DESKTOP', 'MONITOR'], yes=['PROTECTIVE_PACKING', 'SECURE_CUSTODY'],
                          maybe=['ANTISTATIC_PACKING'], vehicles=['TWO_WHEELER', 'THREE_WHEELER_CARGO']),
    'precision': dict(cargo=['PRECISION_ELECTRONICS', 'SERVER', 'MONITOR'],
                      yes=['CRATING', 'SHOCK_PROTECTION', 'TRAINED_HANDLERS', 'PROTECTIVE_PACKING'],
                      maybe=['ENCLOSED_TRANSPORT', 'ANTISTATIC_PACKING'], vehicles=['TRUCK_14_17FT', 'AIR_SUSPENSION_VAN']),
    'budget': dict(cargo=['LAPTOP_DESKTOP', 'NETWORKING'], yes=['LOADING_ASSISTANCE'],
                   maybe=['PROTECTIVE_PACKING', 'ENCLOSED_TRANSPORT'], vehicles=['PICKUP', 'MINI_TRUCK']),
}
ORDER = ['it_specialist', 'general_mover', 'light_courier', 'precision', 'budget']

PHRASES = {  # two phrasings per capability; plainly fictional
    'PROTECTIVE_PACKING': ['{n} wraps every item in bubble wrap and foam and packs it in double-walled cartons.',
                           'Items handled by {n} are cushioned with foam sheets and boxed before they leave the premises.'],
    'ANTISTATIC_PACKING': ['{n} seals circuit boards, drives and network devices in anti-static bags.',
                           'Electrostatic-sensitive electronics are placed in ESD-safe pouches by the {n} crew.'],
    'CRATING': ['{n} builds custom wooden crates for delicate instruments.',
                'For precision equipment, {n} fabricates made-to-measure timber cases.'],
    'SHOCK_PROTECTION': ['{n} secures sensitive equipment on cushioned mounts to absorb shocks and vibration.',
                         'Loads carried by {n} ride on air-cushioned suspension that dampens bumps on rough roads.'],
    'ENCLOSED_TRANSPORT': ['{n} moves consignments only in closed-body vehicles that keep out rain and dust.',
                           'Every {n} vehicle used for electronics has a fully covered cargo box.'],
    'TRAINED_HANDLERS': ['The {n} loading team is trained to handle computers and other fragile IT hardware.',
                         '{n} staff complete an in-house course on lifting and carrying delicate electronics.'],
    'RACK_EQUIPMENT_HANDLING': ['{n} can de-rack servers at the origin and re-rack them at the destination.',
                                'Rack-mounted units are dismounted, moved and remounted by {n} technicians.'],
    'LOADING_ASSISTANCE': ['{n} provides loading and unloading staff, trolleys and help with stairs.',
                           'Porters from {n} carry items to and from upper floors.'],
    'SECURE_CUSTODY': ['{n} seals each consignment at pickup and records a signed handover at every stage.',
                       'A chain-of-custody log is kept by {n} from collection to delivery.'],
}
CARGO_WORDS = {'LAPTOP_DESKTOP': 'laptops and desktop computers', 'SERVER': 'servers and storage units',
               'MONITOR': 'monitors and displays', 'NETWORKING': 'switches, routers and other network gear',
               'PRECISION_ELECTRONICS': 'test instruments and other precision electronics'}


def build(i: int, rng: random.Random, localities_by_zone: dict) -> tuple[dict, list[str]]:
    pid, n = f'PRV-S-{i:04d}', f'{i:04d}'
    name = f'Synthetic Carrier {i:02d}'
    profile_name = ORDER[(i - 31) % len(ORDER)]
    prof = PROFILES[profile_name]
    zone = sorted(NEIGHBOURS)[(i - 31) // len(ORDER) % len(NEIGHBOURS)]
    notes = [profile_name, f'home zone {zone}']
    fact = dict(source_id='SRC-SYN-001', observed_at=FRESH)
    sources = ['SRC-SYN-001']

    # Coverage: 75% zone-level (home + 0-2 neighbours), 25% locality-level (3-5 home localities)
    if i % 4 == 0:
        locs = rng.sample(localities_by_zone[zone], k=min(len(localities_by_zone[zone]), rng.randint(3, 5)))
        areas = [dict(type='locality', id=loc, **fact) for loc in sorted(locs)]
        notes.append('locality-level coverage')
    else:
        extra = rng.sample(NEIGHBOURS[zone], k=rng.randint(0, min(2, len(NEIGHBOURS[zone]))))
        areas = [dict(type='zone', id=z, **fact) for z in [zone, *sorted(extra)]]
    base = rng.choice(localities_by_zone[zone])

    cargo = []
    for code in IN_SCOPE:
        if code in prof['cargo']:
            cargo.append(dict(code=code, supported='yes', **fact))
        elif rng.random() < 0.35:
            cargo.append(dict(code=code, supported=rng.choice(['no', 'unknown']), **fact))

    caps = {}
    for code in prof['yes']:
        caps[code] = 'yes'
    for code in prof['maybe']:
        caps[code] = rng.choice(['yes', 'yes', 'unknown', 'no'])
    # Hard cases
    if i % 9 == 0 and 'SHOCK_PROTECTION' in caps:
        caps['SHOCK_PROTECTION'] = 'no'; notes.append('explicit no: shock protection')
    capabilities = [dict(code=c, available=v, **fact) for c, v in sorted(caps.items())]
    if i % 11 == 0 and capabilities:
        capabilities[0]['observed_at'] = STALE; notes.append(f'stale fact: {capabilities[0]["code"]}')
    if i % 13 == 0 and 'PROTECTIVE_PACKING' in caps and caps['PROTECTIVE_PACKING'] == 'yes':
        capabilities.append(dict(code='PROTECTIVE_PACKING', available='no', source_id='SRC-SYN-002', observed_at=FRESH))
        sources.append('SRC-SYN-002'); notes.append('conflicting second source: protective packing')

    vehicles = []
    for j, cat in enumerate(prof['vehicles'][:rng.randint(1, len(prof['vehicles']))], start=1):
        payload, dims, enclosed, air = VEHICLES[cat]
        v = dict(vehicle_id=f'VEH-S-{n}-{j:02d}', category=cat, enclosed=enclosed, air_suspension=air,
                 payload_kg=payload, cargo_dims_cm=list(dims), **fact)
        if i % 7 == 0 and j == 1:
            v.update(payload_kg=None, cargo_dims_cm=None, enclosed='unknown'); notes.append('vehicle specs unknown')
        vehicles.append(v)

    # Document: intro + one paragraph per (most) yes capabilities + cargo paragraph
    yes_caps = sorted(c for c, v in caps.items() if v == 'yes')
    described = [c for c in yes_caps if rng.random() < 0.75]
    if i % 10 == 0:  # a passage describes a capability the structured record does not have
        missing = sorted(set(PHRASES) - set(caps))
        if missing:
            described.append(missing[0]); notes.append(f'document-only claim: {missing[0]}')
    paras = [f'{name} is a fictional logistics provider created for CargoMatch testing; none of these statements '
             f'describe a real company.']
    tags = [dict(passage=0, capabilities=[], cargo=[])]
    for code in described:
        paras.append(rng.choice(PHRASES[code]).format(n=name))
        tags.append(dict(passage=len(paras) - 1, capabilities=[code], cargo=[]))
    yes_cargo = [c['code'] for c in cargo if c['supported'] == 'yes']
    paras.append(f'{name} regularly moves ' + ', '.join(CARGO_WORDS[c] for c in yes_cargo) + '.')
    tags.append(dict(passage=len(paras) - 1, capabilities=[], cargo=yes_cargo))
    documents = [dict(document_id=f'DOC-S-{n}-01', title=f'{name} service overview', document_type='service_description',
                      text='\n\n'.join(paras), chunk_tags=tags, **fact)]

    status = 'active'
    if i in (45, 78):
        status = 'pending_review'; notes.append('pending review')
    if i in (52, 83):
        status = 'inactive'; notes.append('inactive')
    record = dict(provider_id=pid, name=name, description='Fictional development scenario; not a commercial provider.',
                  record_status=status, data_status='synthetic', source_ids=sources, base_locality=base,
                  last_updated_at=UPDATED, service_areas=areas, cargo_support=cargo, capabilities=capabilities,
                  vehicles=vehicles, documents=documents)
    return record, notes


def main():
    ref = json.loads((ROOT / 'reference/taxonomy.json').read_text(encoding='utf-8'))
    by_zone = {}
    for loc in ref['locality']:
        by_zone.setdefault(loc['zone_id'], []).append(loc['locality_id'])
    rng = random.Random(SEED)
    lines = ['# Synthetic dataset v2 scenarios (PRV-S-0031..0090)', '',
             'Generated by `scripts/generate_data_v2.py` (seed fixed). All records are fictional.', '',
             '| Provider | Notes |', '|---|---|']
    for i in range(31, 91):
        record, notes = build(i, rng, {z: sorted(v) for z, v in by_zone.items()})
        path = ROOT / 'synthetic/providers' / f'{record["provider_id"]}.json'
        path.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
        lines.append(f'| {record["provider_id"]} | {"; ".join(notes)} |')
    (ROOT / 'synthetic/SCENARIOS_V2.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('wrote PRV-S-0031..0090')


if __name__ == '__main__':
    main()
