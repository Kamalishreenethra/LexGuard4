"""Fixed-host retrieval; no arbitrary URL fetching or LLM instruction execution."""
import re, html, hashlib
import threading, time
from collections import OrderedDict
from datetime import datetime, timezone
from urllib.parse import quote
import httpx
from .nlp import compare
BASE='https://en.wikipedia.org/w/rest.php/v1/search/page'
USER_AGENT='LexGuard/3.0 (https://github.com/Kamalishreenethra)'
_search_lock=threading.Lock()
_search_cache=OrderedDict()
_SEARCH_TTL=300
_SEARCH_LIMIT=128

def search(claim):
    key=' '.join(claim[:300].split()).casefold()
    now=time.monotonic()
    with _search_lock:
        cached=_search_cache.get(key)
        if cached and now-cached[0]<_SEARCH_TTL:
            _search_cache.move_to_end(key)
            return cached[1]
        _search_cache.pop(key,None)
    result=_search_uncached(claim)
    with _search_lock:
        _search_cache[key]=(now,result)
        _search_cache.move_to_end(key)
        while len(_search_cache)>_SEARCH_LIMIT:
            _search_cache.popitem(last=False)
    return result

def _search_uncached(claim):
    # Users explicitly opt in; query goes to Wikimedia, no full private article.
    with httpx.Client(timeout=30.0,follow_redirects=False,trust_env=False,headers={'User-Agent':USER_AGENT,'Accept':'application/json'}) as client:
        with client.stream('GET',BASE,params={'q':claim[:300],'limit':3}) as response:
            response.raise_for_status(); chunks=[]; size=0
            for part in response.iter_bytes():
                size+=len(part)
                if size>500_000: raise ValueError('Response too large')
                chunks.append(part)
            import json
            data=json.loads(b''.join(chunks))
    sources=[]
    for p in data.get('pages',[])[:3]:
        key=str(p.get('key','')); title=str(p.get('title',''))[:300]
        if not key: continue
        excerpt=html.unescape(re.sub('<[^>]*>','',str(p.get('excerpt',''))))[:1800]
        if not excerpt: continue
        sources.append({'title':title,'url':'https://en.wikipedia.org/wiki/'+quote(key,safe=''),'source':'Wikipedia search excerpt','page_id':p.get('id'),'retrieved_at':datetime.now(timezone.utc).isoformat(),'excerpt':excerpt,'excerpt_sha256':hashlib.sha256(excerpt.encode()).hexdigest(),'citation_status':'retrieved from provider; article and original citations not independently verified','comparison':compare(claim,excerpt)})
    return sources

def verify_quote(page_id, quotation):
    """Check a quotation against the returned Wikipedia lead extract and revision ID."""
    with httpx.Client(timeout=30.0,follow_redirects=False,trust_env=False,headers={'User-Agent':USER_AGENT,'Accept':'application/json'}) as client:
        with client.stream('GET','https://en.wikipedia.org/w/api.php',params={'action':'query','format':'json','formatversion':2,'pageids':str(page_id),'prop':'extracts|revisions','exintro':1,'explaintext':1,'rvprop':'ids|timestamp'}) as r:
            r.raise_for_status(); buf=bytearray()
            for chunk in r.iter_bytes():
                buf.extend(chunk)
                if len(buf)>500000: raise ValueError('Response too large')
            import json
            p=json.loads(buf).get('query',{}).get('pages',[])[0]
    if p.get('missing') or not p.get('extract'): return {'status':'unavailable','reason':'No lead extract returned'}
    normalize=lambda s:' '.join(s.split()).casefold()
    revision=p.get('revisions',[{}])[0]
    return {'status':'quote matched in lead extract' if normalize(quotation) in normalize(p['extract']) else 'quote not found in lead extract','title':p.get('title'),'url':'https://en.wikipedia.org/?curid='+str(page_id),'revision_id':revision.get('revid'),'revision_timestamp':revision.get('timestamp'),'retrieved_at':datetime.now(timezone.utc).isoformat(),'extract_sha256':hashlib.sha256(p['extract'].encode()).hexdigest(),'limitation':'Only current lead extract checked; revision metadata and extract fetched together, not an archival snapshot. Absence does not establish fabrication; presence does not establish truth.'}
