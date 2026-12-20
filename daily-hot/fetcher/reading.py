"""Personal reading cache. Never copied to public/ or to the portable snapshot."""
import hashlib
import json
from pathlib import Path
import re
from threading import BoundedSemaphore
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
from uuid import uuid4

if __package__:
    from .articles import _http_get, parse_document
else:
    from articles import _http_get, parse_document


CACHE = Path(__file__).resolve().parent/'output/v2/reading'
HOSTS = {
    '央视网': {'news.cctv.com', 'jingji.cctv.com', 'photo.cctv.com'},
    '新华网': {'www.news.cn','sh.news.cn','jjckb.xinhuanet.com'},
    '中国政府网': {'www.gov.cn'},
    '中国军网': {'www.81.cn'},
}
_downloads = BoundedSemaphore(3)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _cache_path(folder, url):
    return folder / (hashlib.sha256(url.encode()).hexdigest() + '.json')


def cache_document(folder, doc):
    folder.mkdir(exist_ok=True, parents=True)
    temp = folder / (uuid4().hex+'.tmp')
    temp.write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':')),encoding='utf8')
    temp.replace(_cache_path(folder,doc['url']))


def lookup_event(base, issue, event_id):
    """The browser can only select an event from a published issue, never a URL."""
    index = json.loads((base/'index.json').read_text('utf8'))
    ref = next((r for r in index['editions'] if r['key']==issue),None)
    if not ref:
        return None
    items = json.loads((base/ref['file']).read_text('utf8'))['events']
    return next((e for e in items if e['id']==event_id),None)


def get_document(event, folder=CACHE):
    source = event['sources'][0]
    name, url = source['platform'],source['url']
    parts = urlsplit(url)
    if (parts.scheme not in ('https','http') or parts.netloc not in HOSTS.get(name,())
            or not re.fullmatch(r'/[\w./-]+\.s?html?',parts.path,re.I)):
        return None
    file = _cache_path(folder,url)
    try:
        doc = json.loads(file.read_text('utf8'))
        if doc.get('url') == url and doc.get('blocks'):
            return doc
    except (ValueError,OSError):
        pass
    if not _downloads.acquire(blocking=False):
        return None
    try:
        html = _http_get(url,7,opener=build_opener(_NoRedirect).open)
        doc = parse_document(name,url,html)
        try:
            cache_document(folder,doc)
        except OSError:
            pass
        return doc
    finally:
        _downloads.release()
