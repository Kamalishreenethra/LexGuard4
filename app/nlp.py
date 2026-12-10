"""Transparent rules + context-sensitive lexical classifier + optional NLI model."""
import os, re, threading
from functools import lru_cache
from pathlib import Path
import csv
from sklearn.pipeline import make_pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

ROOT=Path(__file__).resolve().parents[1]
RULES={
'urgency':r'act now|last chance|before it[’\']s too late|limited time only|don[’\']t wait|do not wait',
'authority':r'experts agree|scientists say|studies prove|doctors recommend|according to experts',
'certainty':r'100% guaranteed|guaranteed results|zero risk|never fails|always works|proven beyond doubt|no doubt whatsoever',
'social':r'everyone knows|everyone is doing it|everybody knows|millions can[’\']t be wrong|all smart people',
'fear':r'you will regret|your only hope|you have everything to lose|catastrophic consequences|you are in danger',
'binary':r'with us or against us|no other choice|only two options|there is no alternative|the only solution',
'personal':r'only an idiot|you are stupid|what a moron|too stupid to|only fools',
'secret':r'they don[’\']t want you to know|they do not want you to know|secret truth|hidden truth|the truth they hide'}
MODEL='MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli'
LOCK=threading.Lock()

def cues(text):
    return sorted([{'category':k,'phrase':m.group(),'start':m.start(),'end':m.end()} for k,p in RULES.items() for m in re.finditer(r'\b(?:'+p+r')\b',text,re.I)],key=lambda x:x['start'])

@lru_cache(maxsize=1)
def baseline():
    with (ROOT/'research/train.csv').open(encoding='utf-8', newline='') as f: rows=list(csv.DictReader(f))
    return make_pipeline(TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True),LogisticRegression(random_state=42,max_iter=1000)).fit([r['text'] for r in rows],[int(r['label']) for r in rows])

def lexical(text):
    p=float(baseline().predict_proba([text])[0,1]); return {'label':'cue-like' if p>=.6 else 'neutral-like' if p<=.4 else 'uncertain','score':round(p,4),'method':'TF-IDF + logistic regression (synthetic training data; uncalibrated)'}

@lru_cache(maxsize=1)
def transformer():
    if os.getenv('ENABLE_TRANSFORMER','0')!='1': raise RuntimeError('disabled')
    from transformers import AutoTokenizer, AutoModelForSequenceClassification, pipeline
    local=os.getenv('MODEL_PATH',MODEL)
    revision=os.getenv('MODEL_REVISION')
    opts={'trust_remote_code':False,'local_files_only':True}
    if revision: opts['revision']=revision
    tok=AutoTokenizer.from_pretrained(local,**opts)
    model=AutoModelForSequenceClassification.from_pretrained(local,**opts)
    return pipeline('zero-shot-classification',model=model,tokenizer=tok,device=-1)

def semantic(text):
    labels=['pressuring the reader to accept a claim','reporting or quoting a claim without endorsement','neutral factual description']
    try:
        with LOCK: out=transformer()(text[:1800],candidate_labels=labels,hypothesis_template='This passage is {}.',multi_label=False)
        scores=[{'label':l,'score':round(float(s),4)} for l,s in zip(out['labels'],out['scores'])]
        return {'status':'ok','model':MODEL,'revision':os.getenv('MODEL_REVISION','local snapshot, unspecified'),'label':scores[0]['label'] if scores[0]['score']>=.65 and scores[0]['score']-scores[1]['score']>=.15 else 'uncertain','scores':scores,'truncated':len(text)>1800,'warning':'Uncalibrated zero-shot scores; not proof of intent.'}
    except Exception: return {'status':'unavailable','label':'abstain','reason':'Local transformer disabled or unavailable; no fabricated scores.'}

def compare(claim,evidence):
    try:
        if os.getenv("ENABLE_TRANSFORMER","0")!="1": raise RuntimeError("disabled")
        import torch
        with LOCK:
            pipe=transformer()
            # Direct NLI: evidence is premise; claim is hypothesis.
            encoded=pipe.tokenizer(evidence[:1800],claim[:300],return_tensors='pt',truncation=True,max_length=512)
            with torch.inference_mode(): probs=pipe.model(**encoded).logits.softmax(dim=-1)[0].tolist()
            mapping={str(k):str(v).lower() for k,v in pipe.model.config.id2label.items()}
        scores={mapping[str(i)]:round(float(p),4) for i,p in enumerate(probs)}
        if not {'entailment','neutral','contradiction'}<=set(scores): raise ValueError('Unrecognized NLI labels')
        ranked=sorted(scores.items(),key=lambda x:x[1],reverse=True); label,top=ranked[0]
        relation={'entailment':'supports claim within supplied excerpt','contradiction':'contradicts claim within supplied excerpt','neutral':'excerpt does not establish claim'}[label] if top>=.7 and top-ranked[1][1]>=.2 else 'insufficient confidence'
        return {'status':'ok','relation':relation,'score':top,'scores':scores,'method':'experimental direct natural-language inference; not a truth verdict','truncated':len(evidence)>1800 or len(claim)>300,'model':MODEL,'revision':os.getenv('MODEL_REVISION','local snapshot, unspecified')}
    except Exception: return {'status':'unavailable','relation':'unassessed','method':'Transformer required; semantic relation not inferred from overlap.'}

def analyze(text,context=True):
    hits=cues(text)
    return {'matches':hits,'baseline':lexical(text),'semantic':semantic(text) if context else {'status':'skipped','label':'abstain'},'disclaimer':'Language cues and experimental model scores are not proof of manipulation, truth or intent.'}
