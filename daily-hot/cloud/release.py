"""Build the Pages site in isolation. No access to the local model key or raw history."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'fetcher'))
from snapshot_data import collect_snapshot
from editions import validate
from reading import HOSTS, get_document

CN = timezone(timedelta(hours=8))
ASSETS = ['reader.html', 'css/reader.css', 'js/briefing.js', 'js/scenes.js', 'js/follow.js', 'js/reader.js']
ASSETS += ['assets/v4/' + p.name for p in sorted((ROOT / 'assets/v4').glob('*.webp'))]
FETCH = ['fetcher/' + x + '.py' for x in (
    'articles audience brief build editions enrich identity licensed_media llm main '
    'platforms reading sites snapshot_data summarize trend').split()] + ['fetcher/boards.mjs','fetcher/rules.json']
SUPPLEMENTS = ('corrections.json', 'editorial.json', 'notices.json')
STATE = ROOT / 'cloud/history.json.gz'


def due(t):
    minute = t.hour * 60 + t.minute
    if minute >= 1200:
        return 'evening'
    if minute >= 730:
        return 'noon'
    return None


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf8')


def copy_files(files, target):
    for name in files:
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, dest)


def data_file(name):
    return name in ('status.json', 'index.json') or re.fullmatch(
        r'(editions|archive)/\d{4}-\d{2}-\d{2}-[01]-[a-f0-9]+\.json', name)


def restore(blob, base):
    records = json.loads(gzip.decompress(blob))
    if 'index.json' not in records or not all(data_file(p) for p in records):
        raise ValueError('Invalid history')
    for path, value in records.items():
        dest = base / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(dump(value))


def add_articles(content, reading):
    documents = {}
    targets = []
    for i, ref in enumerate(content['index.json']['editions']):
        issue = content[ref['file']]
        selected = set(issue['top']) | set(issue.get('diff_top', []))
        for event in issue['events']:
            source = event['sources'][0]
            if (i == 0 or event['id'] in selected) and source['platform'] in HOSTS:
                targets.append(event)
                saved = documents.get(source['url'])
                if not saved or event.get('article'):
                    documents[source['url']] = event

    def read(event):
        try:
            return event.get('article') or get_document(event, reading)
        except Exception:
            # An unavailable or changed source must leave the site's link and summary usable.
            return None

    with ThreadPoolExecutor(max_workers=3) as pool:
        articles = dict(zip(documents, pool.map(read, documents.values())))
    for event in targets:
        source = event['sources'][0]
        article = articles[source['url']]
        if article and article.get('url') == source['url']:
            event['article'] = article
    print('Reading:', sum(doc is not None for doc in articles.values()), '/', len(articles))


def stage(data, site, reading=None):
    content = collect_snapshot(data)
    idx = content['index.json']
    if not idx['editions'] or not idx.get('archive'):
        raise ValueError('No edition to deploy')
    if not all(data_file(p) or p in SUPPLEMENTS or p == 'legacy.json' for p in content):
        raise ValueError('Unexpected snapshot file')
    for ref in idx['editions']:
        day = content[ref['file']]
        if (day['date'],day['slot']) != (ref['date'],ref['slot']):
            raise ValueError('Index mismatch')
        ref['updated_at'] = day['updated_at']
        # Replacing a published issue is disabled. Historical archives are not copied.
        ref['previous'] = ''
    # Reader and event matching use extracts, IDs and history, never raw source descriptions.
    for name, entry in content.items():
        if not name.startswith(('editions/', 'archive/')):
            continue
        rows = entry['events'] if name.startswith('editions/') else entry
        for event in rows:
            for source in event['sources']:
                source.pop('desc', None)
    validate(content[idx['editions'][0]['file']])
    if reading is not None:
        add_articles(content, reading)
    site.mkdir(parents=True, exist_ok=False)
    copy_files(ASSETS[1:],site)
    html = (ROOT/'reader.html').read_text(encoding='utf8').replace('<html lang="zh-CN">','<html lang="zh-CN" data-static="true">')
    for file in ('index.html','category.html','archive.html','detail.html'):
        (site/file).write_text(html,encoding='utf8')
    for name,obj in content.items():
        if obj is None:
            continue
        dest = site/'data'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(dump(obj))
    print('Staged',idx['days'],len(idx['editions']),'editions')
    return gzip.compress(dump({p:v for p,v in content.items() if data_file(p)}),mtime=0)


def clean_config():
    cfg = json.loads((ROOT/'fetcher/config.json').read_text(encoding='utf8'))
    cfg.update(api_dir='../boards-api',news_media={},edition_keep_days=5,trend_enabled=False)
    return cfg


def pack(output):
    files = ASSETS + FETCH + ['public/data/'+p for p in SUPPLEMENTS] + [
        'cloud/release.py','cloud/test_release.py','cloud/package-lock.json','.github/workflows/daily-hot.yml',
        'tests/scenes.test.js','tests/briefing.test.js']
    with ZipFile(output,'x',ZIP_DEFLATED) as z:
        for file in files:
            z.write(ROOT/file,file)
        z.write(ROOT/'cloud/README.md','README.md')
        z.writestr('fetcher/config.json',json.dumps(clean_config(),ensure_ascii=False,indent=2))
        z.writestr('.gitignore','**/.env*\n**/__pycache__/\nfetcher/output/\n_site/\nboards-api/\n')
    print('Created',output)


def plan(mode, now, state=STATE):
    # Read the previous state only on the runner. Don't install the adapter for retries.
    if mode=='test':
        return True
    if mode!='auto' or due(now) is None:
        return False
    if not state.exists():
        return True
    rows = json.loads(gzip.decompress(state.read_bytes()))['index.json']['editions']
    return not any(r['date']==now.date().isoformat() and r['slot']==due(now) for r in rows)


def run(mode, site, boards, reading=None):
    if mode=='local':
        stage(ROOT/'public/data',site,reading)
        return
    with tempfile.TemporaryDirectory(prefix='dailyhot-',dir=ROOT) as work:
        folder = Path(work)
        base = folder/'public/data'
        copy_files(['public/data/'+name for name in SUPPLEMENTS],folder)
        if STATE.is_file() and mode!='test':
            restore(STATE.read_bytes(),base)
        idx = json.loads((base/'index.json').read_bytes()) if (base/'index.json').exists() else {'editions':[]}
        now = datetime.now(CN)
        slot = due(now)
        if mode=='test':
            slot = slot or 'noon'
        refresh = plan(mode,now,STATE)
        if refresh:
            copy_files(FETCH,folder)
            cfg = clean_config()
            cfg['api_dir'] = str(boards.resolve())
            (folder/'fetcher/config.json').write_bytes(dump(cfg))
            board_data = os.environ.get('DAILYHOT_BOARDS_FILE')
            if board_data and Path(board_data).is_file():
                flags = []
            elif (boards/'dist/app.js').is_file() and not os.environ.get('DAILYHOT_MODEL_KEY'):
                flags = ['--ensure-api']
            else:
                flags = ['--skip-platforms']
                print('::warning::热榜程序不可用，单独检查四个新闻来源',flush=True)
            model_flags = [] if mode == 'auto' and os.environ.get('DAILYHOT_MODEL_KEY') else ['--no-ai']
            # --publish writes exclusively into this temporary directory, even on test runs.
            subprocess.run([sys.executable,'-B','-X','utf8','main.py','--build','--check','--publish',
                            '--if-needed','--no-enrich','--edition',slot,*model_flags,*flags],
                           cwd=folder/'fetcher',check=True,timeout=720)
            latest = json.loads((base/'index.json').read_bytes())['editions'][0]
            if latest['date']!=now.date().isoformat() or latest['slot']!=slot:
                raise ValueError('Wrong edition or midnight rollover')
            day = json.loads((base/latest['file']).read_bytes())
            if len(day['top']) != 10 or not any(e['id'] in day['top'] and not e.get('carried') for e in day['events']):
                raise ValueError('Too few current stories, previous edition retained')
            if day.get('unavailable'):
                print('::warning::部分来源不可用',day['unavailable'])
            reading = folder/'fetcher/output/v2/reading'
            for file in sorted((folder/'fetcher/output/v2/usage').glob('*.json')):
                stats = json.loads(file.read_bytes())
                print('Model calls:', stats['calls'], 'reused:', stats['reused'],
                      'estimated CNY:', round(stats['estimated_yuan'], 4), flush=True)
        elif not idx['editions']:
            raise ValueError('首次出刊请在北京时间 12:10 后选择 auto。试跑请选 test。')
        else:
            print('Existing issue retained. No requests sent.')
        blob = stage(base,site,reading)
        if refresh and mode=='auto':
            temp = STATE.with_suffix('.tmp')
            temp.write_bytes(blob)
            temp.replace(STATE)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=('pack','local','test','auto','redeploy','plan'))
    parser.add_argument('--output',type=Path)
    parser.add_argument('--boards',type=Path,default=ROOT/'boards-api')
    parser.add_argument('--reading',type=Path)
    args=parser.parse_args()
    if args.mode=='plan':
        mode = os.environ.get('MODE','test')
        fetch = plan(mode,datetime.now(CN))
        print('fetch='+('yes' if fetch else 'no'))
        print('update='+('yes' if mode=='auto' else 'no'))
    elif args.mode=='pack':
        pack(args.output or Path('daily-hot-github.zip'))
    else:
        run(args.mode,args.output or Path('_site'),args.boards,args.reading)
