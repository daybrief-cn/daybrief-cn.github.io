"""Stable source identity and conservative event linking, independent of board position."""
import hashlib
import json
import re
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def digest(*parts):
    packed = json.dumps(parts, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(packed.encode()).hexdigest()[:24]


def normalize(text):
    return re.sub(r'[\W_]+', '', text.casefold())


def canonical(url):
    parts = urlsplit(url.strip())
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        return ''
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith('utm_') and k.lower() not in ('spm', 'from_source')]
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, urlencode(sorted(query)), ''))


def source_id(source, title):
    url = canonical(source['url'])
    # Search and board links sometimes point to a rotating page.
    if not url or urlsplit(url).path in ('', '/', '/hot', '/hot榜'):
        url += '#' + normalize(title)
    return 'n-' + digest(source['platform'], url)


def compatible(a, b):
    """Require substantial overlap. Never infer identity from a generic 4-character phrase."""
    x, y = normalize(a), normalize(b)
    if not x or not y:
        return False
    if x == y:
        return True
    if min(len(x), len(y)) < 8:
        return False
    numbers = lambda s: set(re.findall(r'\d+(?:\.\d+)?', s))
    if numbers(a) and numbers(b) and numbers(a) != numbers(b):
        return False
    # Reject conflicts in explicit geographic and personal subjects.
    for pattern in (r'[\u4e00-\u9fff]{2,4}(?:省|市|县|区)', r'^.{2,4}(?=宣布|表示|回应|发布|通报)'):
        left, right = set(re.findall(pattern, a)), set(re.findall(pattern, b))
        if left and right and left.isdisjoint(right):
            return False
    if min(len(x), len(y)) >= 12 and (x in y or y in x):
        return True
    return SequenceMatcher(None, x, y, autojunk=False).ratio() >= .86 and x[:3] == y[:3]
