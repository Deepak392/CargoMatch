"""Parser evaluation on two fixture sets; prints measured numbers only.

- gold_parse.json: 50 templated development fixtures (Phase 3).
- parse_regression_v1.json: 26 hand-written phrasings (Phase 3.1), written before the
  3.1 parser fix by the same developer -- a regression set, not an independent benchmark.
"""
import json
from pathlib import Path
from app.shipment.parser import parse,ParseRequest

def score(cases,ref):
    tp=fp=fn=0; status_ok=0
    for case in cases:
        result=parse(ParseRequest(text=case['text']),ref); actual=result['shipment']
        status_ok+=result['status']==case.get('expected_status','validated')
        for k,v in case['expected'].items():
            if actual[k]==v: tp+=1
            else:
                fn+=1
                if actual[k] is not None: fp+=1
    return {'queries':len(cases),'evaluated_fields':tp+fn,'precision':round(tp/(tp+fp),4) if tp+fp else 0,
            'recall':round(tp/(tp+fn),4) if tp+fn else 0,'status_accuracy':round(status_ok/len(cases),4) if cases else 0}

def main(root=Path('data')):
    ref=json.loads((root/'reference/taxonomy.json').read_text())
    out={'parser_version':parse(ParseRequest(),ref)['parser_version']}
    for name,label in (('gold_parse','templated_fixtures'),('parse_regression_v1','handwritten_regression')):
        path=root/'evaluation'/f'{name}.json'
        if path.exists(): out[label]=score(json.loads(path.read_text()),ref)
    out['scope']='annotated fields only; development fixtures, not an independent benchmark'
    print(json.dumps(out))
if __name__=='__main__': main()
