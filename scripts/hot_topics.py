"""A link index of the five platforms. No posts, descriptions or article bodies."""
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = {
    '抖音': ('douyin', ('douyin.com',)),
    '微博': ('weibo', ('weibo.com', 'weibo.cn')),
    '知乎': ('zhihu', ('zhihu.com',)),
    'B站': ('bilibili', ('bilibili.com', 'b23.tv')),
    '百度': ('baidu', ('baidu.com',)),
}
RULES = json.loads((ROOT/'scripts/topic_rules.json').read_bytes())


def normalize(title):
    return re.sub(r'[^\w\u4e00-\u9fff]', '', title.casefold())


def allowed_url(name, url):
    try:
        parts = urlsplit(url)
        host = parts.hostname or ''
        return (parts.scheme == 'https' and not parts.username and not parts.password
                and any(host == root or host.endswith('.'+root) for root in PLATFORMS[name][1]))
    except (ValueError, KeyError, TypeError):
        return False


def clean_boards(raw, captured):
    boards = {}
    for name in PLATFORMS:
        entries = raw.get(name) or []
        items, seen = [], set()
        for position, entry in enumerate(entries[:30], 1):
            if not isinstance(entry, dict):
                continue
            title = ' '.join(str(entry.get('title') or '').split()).strip('# ')
            url = str(entry.get('url') or entry.get('mobileUrl') or '')
            key = normalize(title)
            if not key or len(title) > 120 or key in seen or not allowed_url(name, url):
                continue
            rank = entry.get('rank', position)
            if not isinstance(rank, int) or not 1 <= rank <= 30:
                rank = position
            stamp = entry.get('captured_at', captured)
            if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', stamp):
                stamp = captured
            items.append(dict(rank=rank, title=title, url=url, captured_at=stamp))
            seen.add(key)
        if items:
            boards[name] = sorted(items, key=lambda x:x['rank'])
    return boards


def collect(captured, adapter):
    try:
        proc = subprocess.run(
            ['node', str(ROOT/'scripts/boards.mjs'), *[r for r,_ in PLATFORMS.values()]],
            cwd=adapter, capture_output=True, encoding='utf8', timeout=70, check=True)
        result = json.loads(proc.stdout.rsplit('DAILY_RESULT=', 1)[1])
        raw = {name: result.get(route, {}).get('data', []) for name,(route,_) in PLATFORMS.items()}
        return clean_boards(raw, captured)
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as exc:
        print('Platform collector:', type(exc).__name__)
        return {}


def category_for(title):
    if re.search(r'考研|高考|四级|六级|考试|报名|就业|社保|医保|养老|公积金|补贴', title):
        return '国家政策' if re.search(r'政策|通知|新规|报名|补贴|社保|医保|公积金', title) else '社会热点'
    if re.search(r'足球|篮球|斯诺克|乒乓|羽毛球|德甲|英超|晋级|夺冠|马拉松|希金斯|吴宜泽|[0-9]+[:：][0-9]+', title):
        return '体育'
    if re.fullmatch(r'《[^》]+》', title):
        return '娱乐'
    for category in RULES['order']:
        if any(word.casefold() in title.casefold() for word in RULES['rules'][category]):
            return category
    return '社会热点'


def topic_events(boards, make_event):
    groups = []
    for name, entries in boards.items():
        for item in entries:
            key = normalize(item['title'])
            group = next((g for g in groups if key == g[0] or (
                min(len(key), len(g[0])) >= 9 and key[:3] == g[0][:3]
                and SequenceMatcher(None, key, g[0], autojunk=False).ratio() >= .88)), None)
            if group is None:
                group = (key, [])
                groups.append(group)
            group[1].append((name, item))
    events = []
    for key, group in groups:
        # One best position per platform. Ranked attention is a fact about the list.
        best = {}
        for name, item in sorted(group, key=lambda pair:pair[1]['rank']):
            best.setdefault(name, item)
        name, item = min(best.items(), key=lambda pair:pair[1]['rank'])
        stamp = item['captured_at']
        event = make_event(name, category_for(item['title']), item['url'],
                           stamp[:10], item['title'], '', key='topic:'+key)
        event.update(hot_topic=True, captured_at=stamp, original=item['title'])
        event['sources'] = [{'platform':n,'url':x['url'],'rank':x['rank'],
                             'captured_at':x['captured_at']} for n,x in best.items()]
        event['history'] = []
        events.append(event)
    return events


def valid_topic(event):
    return bool(event.get('hot_topic') and event.get('sources') and all(
        allowed_url(s.get('platform'), s.get('url','')) for s in event['sources']))


def upgrade_topic(event):
    if not valid_topic(event):
        return None
    if event.get('reading_source') and event.get('briefing'):
        return event
    return dict(event, title=event.get('original',event['title']), summary='', history=[])


def match_headlines(left, right):
    a,b = normalize(left),normalize(right)
    if not a or not b:
        return False
    if a == b:
        return True
    if min(len(a),len(b)) < 10 or a[:4] != b[:4]:
        return False
    if set(re.findall(r'\d+',left)) != set(re.findall(r'\d+',right)):
        return False
    return SequenceMatcher(None,a,b,autojunk=False).ratio() >= .89


def connect_topics(topics, articles, today):
    """Match articles to the day's topics without transferring the platform post."""
    comparable = [e for e in articles if e.get('summary') and (e.get('briefing') or e.get('facts'))
                  and e.get('last_seen','') >= today.isoformat()]
    for topic in topics:
        matches = [e for e in comparable if match_headlines(topic['original'],e['title'])]
        if len(matches) != 1:
            continue
        article = matches[0]
        source = article.get('reading_source') or article['sources'][0]
        body = article.get('briefing') or [
            f"{item['label']}。{item['text']}" for item in article.get('facts',[])]
        topic.update(reading_key=source['url'], reading_source=source, title=article['title'],
                     category=article['category'], summary=article['summary'], briefing=body,
                     history=[dict(date=today.isoformat(), source=source['url'], platform=source['platform'],
                                   summary=article['summary'], title=article['title'])])
        for key in ('reading_photos','reading_credit','story'):
            if key in article:
                topic[key] = article[key]
