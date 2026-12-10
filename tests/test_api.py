import os
from pathlib import Path
import tempfile
os.environ['LEXGUARD_TOKEN']='test-operator-key'
os.environ['PUBLIC_DEMO']='0'
os.environ['ENABLE_TRANSFORMER']='0'
_tmp=tempfile.TemporaryDirectory()
os.environ['LEXGUARD_DB']=str(Path(_tmp.name)/'audit.db')
from fastapi.testclient import TestClient
from app import main
from app.nlp import cues, lexical, compare
import pytest
AUTH={'Authorization':'Bearer test-operator-key'}
@pytest.fixture
def client():
    main.hits.clear()
    with TestClient(main.app) as c: yield c

def test_health(client): assert client.get('/healthz').json()['status']=='ok'
def test_root(client):
    r=client.get('/'); assert 'LexGuard' in r.text and "script-src 'self'" in r.headers['content-security-policy']
def test_auth(client): assert client.post('/api/analyze',json={'text':'act now'}).status_code==401
def test_wrong_auth(client): assert client.get('/api/metrics',headers={'Authorization':'Bearer wrong'}).status_code==401
def test_analysis(client):
    r=client.post('/api/analyze',headers=AUTH,json={'text':'Act now. Everyone knows.'}); assert r.status_code==200; x=r.json(); assert len(x['matches'])==2 and x['semantic']['status']=='unavailable'
def test_validation(client): assert client.post('/api/analyze',headers=AUTH,json={'text':' '}).status_code==422
def test_body_cap(client): assert client.post('/api/analyze',headers=AUTH,content=b'x'*33000).status_code==413
def test_consent(client): assert client.post('/api/evidence',headers=AUTH,json={'claim':'Earth orbit'}).status_code==400
def test_retrieval_mock(client,monkeypatch):
    monkeypatch.setattr(main,'search',lambda q:[{'title':'Earth','url':'https://en.wikipedia.org/wiki/Earth'}]); assert client.post('/api/evidence',headers=AUTH,json={'claim':'Earth orbit','consent':True}).json()['sources'][0]['title']=='Earth'
def test_provider_failure(client,monkeypatch):
    def fail(q): raise RuntimeError('provider failure')
    monkeypatch.setattr(main,'search',fail); assert client.post('/api/evidence',headers=AUTH,json={'claim':'Earth orbit','consent':True}).status_code==502
def test_comparison_abstains(client): assert client.post('/api/compare',headers=AUTH,json={'claim':'Earth orbits Sun','evidence':'Earth orbits Sun'}).json()['relation']=='unassessed'
def test_verify_consent(client): assert client.post('/api/verify',headers=AUTH,json={'page_id':123,'quotation':'Some quotation here'}).status_code==400
def test_verify_mock(client,monkeypatch):
    monkeypatch.setattr(main,'verify_quote',lambda p,q:{'status':'quote matched in lead extract'}); assert client.post('/api/verify',headers=AUTH,json={'page_id':123,'quotation':'Some quotation here','consent':True}).json()['status'].startswith('quote matched')
def test_verify_limits(client):
    short=client.post('/api/verify',headers=AUTH,json={'page_id':123,'quotation':'tiny','consent':True})
    assert short.status_code==422
    bad_page=client.post('/api/verify',headers=AUTH,json={'page_id':0,'quotation':'A sufficiently long quotation','consent':True})
    assert bad_page.status_code==422
def test_ui_exposes_separate_claim_evidence_and_quote_views(client):
    r=client.get('/')
    assert 'LexGuard 4.0' in r.text and 'id="claim"' in r.text and 'id="evidenceText"' in r.text and 'id="quotation"' in r.text
    assert client.get('/static/ui.js').status_code==200
def test_rate_limit(client):
    for _ in range(30): assert client.get('/api/metrics',headers=AUTH).status_code==200
    assert client.get('/api/metrics',headers=AUTH).status_code==429
def test_metadata_only(client):
    client.post('/api/analyze',headers=AUTH,json={'text':'private content 123'}); assert 'private content' not in Path(main.DB).read_bytes().decode(errors='ignore'); assert client.get('/api/metrics',headers=AUTH).status_code==200
def test_metrics_report_percentiles(client):
    client.post('/api/analyze',headers=AUTH,json={'text':'The library opens on Monday.'})
    op=next(x for x in client.get('/api/metrics',headers=AUTH).json()['operations'] if x['kind']=='analyze')
    assert op['count']>=1 and op['mean_ms']>=0 and op['p50_ms']>=0 and op['p95_ms']>=op['p50_ms'] and op['max_ms']>=op['p95_ms']
def test_wikipedia_search_cache_is_bounded_and_reused(monkeypatch):
    from app import evidence
    evidence._search_cache.clear()
    calls=[]
    monkeypatch.setattr(evidence,'_search_uncached',lambda claim:(calls.append(claim) or [{'title':'Example'}]))
    assert evidence.search('Earth orbit')==evidence.search(' earth   ORBIT ')
    assert calls==['Earth orbit'] and len(evidence._search_cache)==1
    evidence._search_cache.clear()
def test_quote_checker_matches_current_lead_and_returns_revision(monkeypatch):
    from app import evidence
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def raise_for_status(self): pass
        def iter_bytes(self):
            yield b'{"query":{"pages":[{"pageid":123,"title":"Example","extract":"A sample quotation appears here.","revisions":[{"revid":456,"timestamp":"2026-12-09T10:00:00Z"}]}]}}'
    class Client:
        def __init__(self,**kwargs): self.kwargs=kwargs; self.url=None
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def stream(self,method,url,**kwargs): self.url=url; return Response()
    made=[]
    def factory(**kwargs):
        client=Client(**kwargs); made.append(client); return client
    monkeypatch.setattr(evidence.httpx,'Client',factory)
    result=evidence.verify_quote(123,'A sample quotation appears here.')
    assert result['status']=='quote matched in lead extract'
    assert result['revision_id']==456 and len(result['extract_sha256'])==64
    assert made[0].url=='https://en.wikipedia.org/w/api.php'
    assert made[0].kwargs['headers']['User-Agent']==evidence.USER_AGENT
def test_quote_checker_does_not_claim_absence_means_fabrication(monkeypatch):
    from app import evidence
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def raise_for_status(self): pass
        def iter_bytes(self):
            yield b'{"query":{"pages":[{"pageid":123,"title":"Example","extract":"Different page lead text.","revisions":[{"revid":457,"timestamp":"2026-12-09T10:00:00Z"}]}]}}'
    class Client:
        def __init__(self,**kwargs): pass
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def stream(self,*args,**kwargs): return Response()
    monkeypatch.setattr(evidence.httpx,'Client',lambda **kwargs:Client(**kwargs))
    result=evidence.verify_quote(123,'A quotation absent from this page.')
    assert result['status']=='quote not found in lead extract'
    assert 'does not establish fabrication' in result['limitation']
def test_cue_offsets():
    s='Please act now.'; h=cues(s)[0]; assert s[h['start']:h['end']]=='act now'
def test_baseline_score(): assert 0<=lexical('the report describes results')['score']<=1
