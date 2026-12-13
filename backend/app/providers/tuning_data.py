"""Export locally labeled provider evidence for a supervised fine-tuning pilot."""
import argparse
import json

from app.db.session import engine
from app.providers.evidence import SYSTEM, checked_ids, read_evidence, selection_prompt

# Reviewed against the catalogue notes. Keep entire providers together across splits.
EXAMPLES = {
    'training': {
        'PRV-R-0001': ('Fine art moving', 'Custom timber crates', 'Foam lining', 'Photographed condition report'),
        'PRV-R-0002': ('Specialised artwork courier', 'Made-to-measure', 'White-glove', 'Climate-controlled'),
        'PRV-R-0004': ('Specialised piano removals.',),
        'PRV-R-0005': ('Office and IT equipment relocation', 'Anti-static packing', 'Shock-resistant', 'Cable labelling'),
        'PRV-R-0006': ('Server and data-centre relocation', 'Anti-static packaging', 'Dismantling and reinstallation'),
        'PRV-R-0007': ('On-site industrial packaging', 'Custom-dimension', 'Domestic packing'),
        'PRV-R-0009': ('Custom packaging and shipment services', 'Custom packaging lists foam'),
    },
    'validation': {
        'PRV-R-0003': ('Instrument packing and courier service', 'Custom wood crates', 'Reinforced cartons', 'Fine-art packing'),
        'PRV-R-0008': ('On-site industrial equipment packaging', 'Wooden crates built', 'EPE foam', 'Seaworthy vacuum'),
    },
}


def example(connection, provider_id, prefixes):
    candidates, _, _ = read_evidence(connection, provider_id)
    selections = []
    for prefix in prefixes:
        matches = [item for item in candidates if item['text'].startswith(prefix)]
        if len(matches) != 1:
            raise ValueError(f'Review the label for {provider_id}: {prefix!r} matches {len(matches)} excerpts')
        selections.append({'evidence_id': matches[0]['id'], 'excerpt': matches[0]['text']})
    answer = json.dumps({'selections': selections}, ensure_ascii=False)
    if len(checked_ids(answer, candidates)) != len(selections):
        raise ValueError(f'At least one label failed citation validation for {provider_id}')
    return {'systemInstruction': {'parts': [{'text': SYSTEM}]},
            'contents': [{'role': 'user', 'parts': [{'text': selection_prompt(candidates)}]},
                         {'role': 'model', 'parts': [{'text': answer}]}]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('split', choices=EXAMPLES.keys())
    args = parser.parse_args()
    with engine.connect() as connection:
        records = [example(connection, provider_id, labels) for provider_id, labels in EXAMPLES[args.split].items()]
    for record in records:
        print(json.dumps(record, ensure_ascii=True))


if __name__ == '__main__':
    main()
