"""Run from repo root: python -m research.evaluate [--transformer]."""
import argparse,csv,json,time,hashlib,platform
from datetime import datetime,timezone
from pathlib import Path
from sklearn.metrics import precision_recall_fscore_support, confusion_matrix, accuracy_score
from app.nlp import cues,baseline,semantic
p=argparse.ArgumentParser();p.add_argument('--transformer',action='store_true');args=p.parse_args()
ROOT=Path(__file__).resolve().parent
with (ROOT/'test.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
y=[int(r['label']) for r in rows]; texts=[r['text'] for r in rows]
models={'always_neutral':lambda t:0,'phrase_rules':lambda t:int(bool(cues(t))),'tfidf_logistic':lambda t:int(baseline().predict([t])[0])}
if args.transformer:
 def nli(t):
  s=semantic(t)
  if s['status']!='ok' or s['label']=='uncertain':return None
  return int(s['label'].startswith('pressuring'))
 models['zero_shot_nli']=nli
report={'measured_at_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),'dataset':'24 hand-authored synthetic examples; not independent or representative','dataset_sha256':hashlib.sha256((ROOT/'test.csv').read_bytes()).hexdigest(),'positive_label':'intended pressure/manipulation cue in synthetic context','n':len(y),'results':{}}
for name,fn in models.items():
 start=time.perf_counter();pred=[fn(t) for t in texts];elapsed=time.perf_counter()-start; pairs=[(a,b) for a,b in zip(y,pred) if b is not None];r={'coverage':len(pairs)/len(y),'elapsed_ms':round(elapsed*1000,1),'abstained':len(y)-len(pairs)}
 if pairs:
  a,b=zip(*pairs);pr,re,f,_=precision_recall_fscore_support(a,b,average='binary',zero_division=0);r.update(precision=float(pr),recall=float(re),f1=float(f),accuracy=accuracy_score(a,b),confusion_matrix=confusion_matrix(a,b,labels=[0,1]).tolist())
 report['results'][name]=r
(ROOT/'results.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
