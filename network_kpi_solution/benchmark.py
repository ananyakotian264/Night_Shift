import json
from pathlib import Path
from pipeline import run_pipeline
ROOT=Path(__file__).resolve().parent
results=[]
for w in (1,4):
    stats=run_pipeline(workers=w,db_file=ROOT/'output'/f'bench_{w}.db')
    results.append(stats)
(ROOT/'output'/'benchmarks.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
