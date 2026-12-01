import json
from pathlib import Path
from app.shipment.parser import parse,ParseRequest

def main():
    root=Path('data'); ref=json.loads((root/'reference/taxonomy.json').read_text()); cases=json.loads((root/'evaluation/gold_parse.json').read_text()); tp=fp=fn=0
    for case in cases:
        actual=parse(ParseRequest(text=case['text']),ref)['shipment']
        for k,v in case['expected'].items():
            if actual[k]==v: tp+=1
            else:
                fn+=1
                if actual[k] is not None: fp+=1
    print(json.dumps({'queries':len(cases),'evaluated_fields':tp+fn,'precision':tp/(tp+fp) if tp+fp else 0,'recall':tp/(tp+fn) if tp+fn else 0,'scope':'annotated fields only; templated fixtures'}))
if __name__=='__main__': main()
