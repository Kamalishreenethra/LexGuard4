import os, secrets, sqlite3, time, threading, json, logging
from collections import defaultdict, deque
from pathlib import Path
from contextlib import asynccontextmanager, contextmanager
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from .nlp import analyze, compare, baseline
from .evidence import search, verify_quote

ROOT=Path(__file__).resolve().parent
DB=os.getenv('LEXGUARD_DB','lexguard.sqlite3')
TOKEN=os.getenv('LEXGUARD_TOKEN','')
PUBLIC=os.getenv('PUBLIC_DEMO','0')=='1'
LIMIT=30
hits=defaultdict(deque); lock=threading.Lock(); slots=threading.BoundedSemaphore(2)
log=logging.getLogger('lexguard')

@contextmanager
def db():
    con=sqlite3.connect(DB,timeout=5)
    try:
        con.execute('PRAGMA busy_timeout=5000')
        with con: yield con
    finally: con.close()
@asynccontextmanager
async def lifespan(app):
    if not TOKEN and not PUBLIC: raise RuntimeError('Set LEXGUARD_TOKEN or explicitly opt into PUBLIC_DEMO=1')
    with db() as c:
        c.execute('CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, created INTEGER, kind TEXT, duration_ms INTEGER)')
    baseline(); yield
app=FastAPI(title='LexGuard Intelligence API',version='3.0.0',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)

class Guard:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        if scope['path'].startswith('/api/') and scope['method']=='POST':
            body=b''
            while True:
                msg=await receive()
                if msg['type']=='http.disconnect': return
                body+=msg.get('body',b'')
                if len(body)>32768: return await JSONResponse({'detail':'Request too large'},413)(scope,receive,send)
                if not msg.get('more_body',False): break
            delivered=False
            async def replay():
                nonlocal delivered
                if not delivered: delivered=True; return {'type':'http.request','body':body,'more_body':False}
                return await receive()
            receive2=replay
        else: receive2=receive
        async def secure(message):
            if message['type']=='http.response.start':
                message.setdefault('headers',[]).extend([(b'x-content-type-options',b'nosniff'),(b'referrer-policy',b'no-referrer'),(b'x-frame-options',b'DENY'),(b'cache-control',b'no-store'),(b'content-security-policy',b"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")])
            await send(message)
        return await self.app(scope,receive2,secure)
app.add_middleware(Guard)

def authorize(request:Request):
    if not PUBLIC or TOKEN:
        if not TOKEN or not secrets.compare_digest(request.headers.get('authorization',''),'Bearer '+TOKEN): raise HTTPException(401,'Access token required')
    key=request.client.host if request.client else 'unknown'; now=time.monotonic()
    with lock:
        for k in list(hits):
            if not hits[k] or now-hits[k][-1]>60: del hits[k]
        if key not in hits and len(hits)>=10000: raise HTTPException(503,'Rate limiter capacity')
        q=hits[key]
        while q and now-q[0]>60: q.popleft()
        if len(q)>=LIMIT: raise HTTPException(429,'Too many requests')
        q.append(now)

def execute(kind,fn):
    if not slots.acquire(blocking=False): raise HTTPException(503,'Busy; retry later')
    start=time.monotonic()
    try:
        result=fn()
        with db() as c: c.execute('INSERT INTO audit(created,kind,duration_ms) VALUES (?,?,?)',(int(time.time()),kind,int((time.monotonic()-start)*1000))); c.execute('DELETE FROM audit WHERE created < ?',(int(time.time())-7*86400,))
        return result
    finally: slots.release()
class Analysis(BaseModel):
    text:str=Field(min_length=1,max_length=12000); contextual:bool=True
class Search(BaseModel):
    claim:str=Field(min_length=3,max_length=300); consent:bool=False
class Comparison(BaseModel):
    claim:str=Field(min_length=3,max_length=300); evidence:str=Field(min_length=3,max_length=8000)
@app.get('/healthz')
def health(): return {'status':'ok','transformer_configured':os.getenv('ENABLE_TRANSFORMER','0')=='1','version':'3.0.0'}
@app.post('/api/analyze',dependencies=[Depends(authorize)])
def analysis(data:Analysis):
    if not data.text.strip(): raise HTTPException(422,'Enter text')
    return execute('analyze',lambda:analyze(data.text,data.contextual))
@app.post('/api/evidence',dependencies=[Depends(authorize)])
def evidence(data:Search):
    if not data.consent: raise HTTPException(400,'Explicit consent required to send claim to Wikimedia')
    try: return execute('search',lambda:{'sources':search(data.claim),'verdict':'No truth verdict; verify primary sources independently.'})
    except HTTPException: raise
    except Exception: raise HTTPException(502,'Evidence provider unavailable')
@app.post('/api/compare',dependencies=[Depends(authorize)])
def comparison(data:Comparison): return execute('compare',lambda:compare(data.claim,data.evidence))
class Verification(BaseModel):
    page_id:int=Field(gt=0,le=2_147_483_647); quotation:str=Field(min_length=10,max_length=1000); consent:bool=False
@app.post('/api/verify',dependencies=[Depends(authorize)])
def verification(data:Verification):
    if not data.consent: raise HTTPException(400,'Explicit consent required for Wikipedia lookup')
    if len(' '.join(data.quotation.split()))<10: raise HTTPException(422,'Quotation needs at least ten non-padding characters')
    try: return execute('verify',lambda:verify_quote(data.page_id,data.quotation))
    except HTTPException: raise
    except Exception: raise HTTPException(502,'Citation provider unavailable')
@app.get('/api/metrics',dependencies=[Depends(authorize)])
def metrics():
    with db() as c: rows=c.execute('SELECT kind,duration_ms FROM audit WHERE created >= ? ORDER BY id DESC LIMIT 5000',(int(time.time())-7*86400,)).fetchall()
    grouped=defaultdict(list)
    for kind,duration in rows: grouped[kind].append(duration)
    operations=[]
    for kind,values in sorted(grouped.items()):
        ordered=sorted(values)
        pick=lambda p: round(ordered[min(len(ordered)-1,int((len(ordered)-1)*p))],1)
        operations.append({'kind':kind,'count':len(values),'mean_ms':round(sum(values)/len(values),1),'p50_ms':pick(.50),'p95_ms':pick(.95),'max_ms':round(max(values),1)})
    return {'operations':operations,'sample_limit':5000,'retention':'7 days; metadata only; pruned on successful requests'}
@app.get('/')
def home(): return FileResponse(ROOT/'static/index.html')
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
