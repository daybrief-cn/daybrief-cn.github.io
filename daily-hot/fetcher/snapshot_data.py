"""Build file-protocol snapshots from the same versioned data the server reads."""
import json
from datetime import date, timedelta
from uuid import uuid4

if __package__:
    from .licensed_media import embed_media
else:
    from licensed_media import embed_media


def recent_index(index, days=5):
    refs = index['editions']
    if not refs or not all(r.get('date') for r in refs):
        return index
    cutoff = (date.fromisoformat(refs[0]['date']) - timedelta(days=days - 1)).isoformat()
    refs = [r for r in refs if r['date'] >= cutoff]
    return dict(index, editions=refs, days=list(dict.fromkeys(r['date'] for r in refs)))


def collect_snapshot(base):
    def read(file, default=None):
        path = base / file
        return json.loads(path.read_text(encoding='utf8')) if path.is_file() else default

    index = read('index.json')
    if not index or not index.get('editions'):
        return {'index.json': {'editions': [], 'archive': ''}}
    index = recent_index(index)
    content = {'index.json': index}
    for name in ('corrections.json', 'editorial.json', 'legacy.json', 'status.json', 'notices.json'):
        content[name] = read(name)
    files = [r['file'] for r in index['editions']]
    if index.get('archive'):
        files.append(index['archive'])
    for name in files:
        content[name] = read(name)
        if content[name] is None:
            raise ValueError('归档索引缺少数据文件')
    return content


def literal(data):
    return json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')


def export_file_snapshot(base):
    content = collect_snapshot(base)
    temporary = base / ('.' + uuid4().hex + '.tmp')
    media = embed_media(base.parent, content.values())
    temporary.write_text('window.SNAPSHOT=' + literal(content) + ';window.V4_MEDIA=' + literal(media) + ';\n', encoding='utf8')
    temporary.replace(base / 'snapshot-data.js')
