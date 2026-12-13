import json

from app.providers.evidence import checked_ids


def test_only_the_entire_excerpt_matches_its_citation():
    items = [
        {'id': 'E1', 'text': 'Protective packing is listed.'},
        {'id': 'E2', 'text': 'Crates are built after an item survey.'},
    ]
    raw = json.dumps({'selections': [
        {'evidence_id': 'E1', 'excerpt': 'Anti-static packing is listed.'},
        {'evidence_id': 'E2', 'excerpt': 'Protective packing is listed.'},
        {'evidence_id': 'E2', 'excerpt': 'Crates are built'},
        {'evidence_id': 'E2', 'excerpt': 'Crates are built after an item survey.'},
    ]})
    assert checked_ids(raw, items) == ['E2']


def test_unknown_citations_and_invalid_output_never_render():
    items = [{'id': 'E1', 'text': 'Protective packing is listed.'}]
    assert checked_ids('invalid JSON', items) == []
    assert checked_ids(json.dumps({'selections': [
        {'evidence_id': 'E404', 'excerpt': items[0]['text']},
    ]}), items) == []
