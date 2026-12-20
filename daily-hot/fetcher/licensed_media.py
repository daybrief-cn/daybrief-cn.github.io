"""Resolve locally approved news images and carry the permission metadata with each item."""
import base64
import re
from pathlib import PurePosixPath


MIME = {'.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}
MAX_BYTES = 2_000_000


def media_file(site, name):
    path = PurePosixPath(name)
    if path.parts[:2] != ('assets', 'news') or len(path.parts) < 3 or '..' in path.parts:
        return None
    if path.suffix.lower() not in MIME or not re.fullmatch(r'assets/news/[a-zA-Z0-9_/-]+\.[a-zA-Z]+', name):
        return None
    directory = (site / 'assets/news').resolve()
    candidate = (site / name).resolve()
    if directory not in candidate.parents or not candidate.is_file() or candidate.stat().st_size > MAX_BYTES:
        return None
    return candidate


def approved_media(site, entry):
    if not isinstance(entry, dict):
        return None
    fields = ('path', 'alt', 'credit', 'license')
    labels = {key: entry.get(key) for key in fields}
    if any(not isinstance(value, str) or not value.strip() for value in labels.values()):
        return None
    return labels if media_file(site, labels['path']) else None


def embed_media(site, documents):
    assets = {}
    for doc in documents:
        if not isinstance(doc, dict):
            continue
        for event in doc.get('events', []):
            item = approved_media(site, event.get('licensed_media'))
            if not item or item['path'] in assets:
                continue
            file = media_file(site, item['path'])
            if file:
                payload = base64.b64encode(file.read_bytes()).decode('ascii')
                assets[item['path']] = 'data:' + MIME[file.suffix.lower()] + ';base64,' + payload
    return assets
