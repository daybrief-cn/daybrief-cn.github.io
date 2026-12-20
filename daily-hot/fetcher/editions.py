"""Versioned, atomic static publication. The index is the only commit point."""
from datetime import date, timedelta
import re
from pathlib import Path
from uuid import uuid4

from brief import BYLINE, PUBLIC, OUTPUT, SLOTS, read, write, now, groups, event_for, analyse
from identity import canonical, normalize
from licensed_media import approved_media


def catalog(base=PUBLIC):
    return read(base / 'index.json', dict(days=[], editions=[], archive=''))


def key(day, slot):
    return day + '-' + str(SLOTS.index(slot))


def completed(day, slot, base=PUBLIC):
    return any(r['key'] == key(day, slot) and (base/r['file']).is_file() for r in catalog(base)['editions'])


def archives(index, base):
    return read(base/index['archive'], []) if index['archive'] else []


def rank(e, sites, day):
    published = [s.get('published','') for s in e['sources']]
    fresh = any(str(d).startswith(day) for d in published)
    trusted = any(s['platform'] in sites for s in e['sources'])
    breadth = len({s['platform'] for s in e['sources']})
    return (bool(e['summary']), e['importance'] + int(fresh) + int(trusted) + int(bool(e['update'])),
            e['category'] != '娱乐', min(breadth,3), e['heat'])


def priority(title, category):
    if re.search(r"救灾|震区|地震|洪灾|台风|紧急|预警", title):
        return 4
    if re.search(r"峰会|中央经济工作会议|养老金|电力负荷|工业增加值|社融|就业|政策|医疗", title):
        return 3
    return {"时政大事":2,"军事":2,"国家政策":2,"财经":2,"社会热点":1,"科技与AI":1,"浙江本地":1}.get(category,0)


def shortlist(items, sites, day, limit=18):
    """Select a mixed set of sourced stories before requesting full articles or model calls."""
    def priority_key(item):
        authoritative = [s for s in item['sources'] if s['platform'] in sites]
        stamps = [s.get('published') or '' for s in authoritative]
        dated = [stamp for stamp in stamps if stamp[:10].count('-') == 2]
        if dated and max(dated)[:10] < (date.fromisoformat(day)-timedelta(days=1)).isoformat():
            return None
        if not authoritative:
            return None
        return (priority(item['title'],item['category']),any(s.startswith(day) for s in stamps),
                len({s['platform'] for s in authoritative}),max(stamps,default=''))
    candidates = [(priority_key(item),item) for item in items]
    candidates = [pair for pair in candidates if pair[0] is not None]
    candidates.sort(key=lambda pair:pair[0],reverse=True)
    return [item for _,item in candidates[:limit]]


def select_top(events, sites, day):
    """Select only supported facts and suppress obvious same-topic duplicates."""
    result=[]
    fingerprints=[]
    categories={}
    themes={}
    def theme(e):
        title=e['original']
        material=title+' '+e['summary']
        if ('会宁' in material or '甘肃' in material) and re.search(r'救灾|地震|震区|抗震',material):
            return '会宁震后救助'
        if re.search(r'G20|二十国集团',title,re.I):
            return '二十国集团峰会'
        if '国民经济运行' in title:return '国民经济运行'
        return ''
    def order(e):
        return (min(4,max(priority(e['original'],e['category']),e['importance'])),
                rank(e,sites,day)[1],max((s.get('published') or '' for s in e['sources']),default=''))
    for event in sorted(shortlist(events,sites,day,80),key=order,reverse=True):
        if not event['summary'] or event['sources'][0]['platform'] not in sites:
            continue
        title=normalize(event['original'])
        chunks={title[i:i+8] for i in range(max(0,len(title)-7))}
        topic=theme(event)
        prior_count=themes.get(topic,0)
        if topic=='会宁震后救助' and prior_count and not re.search(r'返校|复课|停课|板房|物资|资金|捐赠|医疗|通水|供电|安置点',event['original']):
            continue
        if any(chunks.intersection(other) for other in fingerprints) or (topic and prior_count>=2):
            continue
        category=event['category']
        if categories.get(category,0)>=4 and event['importance']<3:
            continue
        result.append(event['id'])
        categories[category]=categories.get(category,0)+1
        fingerprints.append(chunks)
        if topic:
            themes[topic]=themes.get(topic,0)+1
        if len(result)==10:
            break
    return result


def source_update(event, prior, sites):
    """Conservative non-model fallback. Quote a newly dated change from the same publisher."""
    if not prior or not prior.get('summary') or not event['summary']:
        return ''
    source, old = event['sources'][0], prior['sources'][0]
    if source['platform'] not in sites or source['platform'] != old['platform']:
        return ''
    if canonical(source['url']) != canonical(old['url']) and normalize(event['original']) != normalize(prior['original']):
        return ''
    stamps = [(s.get('published') or '')[:16] for s in (source, old)]
    if not all(re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d', stamp) for stamp in stamps) or stamps[0] <= stamps[1]:
        return ''
    text = event['summary']
    if not re.search(r'新增|调整为|延长至|提前至|推迟至|改为|上调至|下调至|恢复通行|恢复开放|重新开放|已完成|已解除|已恢复|临时关闭', text):
        return ''
    if re.search(r'网传|疑似|尚未证实|未经证实', event['original']+text):
        return ''
    if any(normalize(text)==normalize(step.get('summary','')) for step in prior['history']):
        return ''
    return '来源更新 · '+text


def prepare(result, slot, cfg, usage, ai=True, base=PUBLIC, output=OUTPUT):
    day = result['date']
    index = catalog(base)
    stamp = key(day, slot)
    if index['editions'] and stamp < index['editions'][0]['key']:
        raise ValueError('不允许倒序写入，历史回放请用独立数据目录')
    history = archives(index, base)
    # A forced replacement compares to the preceding edition, never to itself.
    same = next((r for r in index['editions'] if r['key'] == stamp), None)
    if same:
        history = read(base/same['previous'], []) if same.get('previous') else []
    cutoff = (date.fromisoformat(day)-timedelta(days=cfg['archive_lookback_days'])).isoformat()
    previous = [e for e in history if e['last_seen'] >= cutoff]
    noon = next((r for r in index['editions'] if slot == 'evening' and r['key'] == key(day,'noon')), None)
    noon_events = {e['id']:e for e in read(base/noon['file'], {})['events']} if noon else {}
    used = set()
    pairs = [event_for(g, previous, used, cfg) for g in groups(result['items'],cfg['site_list'])]
    candidates = shortlist([e for e, _ in pairs], cfg['site_list'], day)
    analyse(pairs, cfg, output/'cache', usage, ai, eligible={e['id'] for e in candidates})
    events = []
    for e, old in pairs:
        if old and old['fingerprint'] == e['fingerprint'] and not e['summary'] and old['summary'] and not BYLINE.fullmatch(old['summary']):
            for k in ('summary','title','deck','audience','impact','ai','importance','engine'):
                if k in old:
                    e[k]=old[k]
        if old and old['fingerprint'] == e['fingerprint']:
            e['update'] = ''
        elif not ai and old:
            e['update'] = source_update(e, old, cfg['site_list'])
        # Preserve a morning update in the full-day view, not the afternoon differences.
        e['change'] = ('updated' if e['update'] else 'same') if e['id'] in noon_events else 'new'
        if e['change']=='same':
            e['update'] = noon_events[e['id']]['update']
        e['first_seen'] = old['first_seen'] if old else day
        e['last_seen'] = day
        if not old or old['fingerprint'] != e['fingerprint'] or old['summary'] != e['summary']:
            e['history'].append(dict(date=day, slot=slot, title=e['title'], summary=e['summary'],
                                     update=e['update'], source=e['sources'][0]['url']))
        e.pop("material", None)
        media = approved_media(base.parent, cfg.get('news_media', {}).get(e['sources'][0]['url']))
        if media:
            e['licensed_media'] = media
        events.append(e)
    for eid, e in noon_events.items():
        if eid not in used:
            events.append(dict(e, change='same', carried=True))
    events.sort(key=lambda e:rank(e,cfg['site_list'],day),reverse=True)
    return dict(date=day, slot=slot, updated_at=now().strftime('%Y-%m-%d %H:%M'),
                has_noon=bool(noon), events=events, boards=result['boards'],
                top=select_top(events,cfg['site_list'],day),
                diff_top=select_top([e for e in events if e['change'] in ('new','updated')],cfg['site_list'],day) if noon else [],
                degraded=bool(usage.stats['failed']), ai=ai)


def validate(edition):
    events = edition['events']
    ids = {e['id'] for e in events}
    top = edition['top']
    if (not events or len(events)!=len(ids) or not 1 <= len(top) <= 10
            or len(top)!=len(set(top)) or not set(top)<=ids
            or any(e['id'] in top and not e.get('summary') for e in events)):
        raise ValueError('简报为空、重复或缺少有效要闻')
    for e in events:
        if not e['title'] or not e['sources'] or any(not canonical(s['url']) for s in e['sources']):
            raise ValueError('标题或来源不完整')
        if e['change']=='updated' and not e['update']:
            raise ValueError('进展没有依据')


def publish(edition, cfg, base=PUBLIC):
    validate(edition)
    index = catalog(base)
    day, slot = edition['date'],edition['slot']
    stamp = key(day,slot)
    if index['editions'] and index['editions'][0]['key'] > stamp:
        raise ValueError('已有较新的简报')
    version = stamp + '-' + uuid4().hex[:10]
    previous = index['archive']
    if index['editions'] and index['editions'][0]['key']==stamp:
        previous = index['editions'][0]['previous']
    records = {r['id']:r for r in read(base/previous,[]) } if previous else {}
    for e in edition['events']:
        records[e['id']] = {k:v for k,v in e.items() if k not in ('excerpt','carried')}
    cutoff = (date.fromisoformat(day)-timedelta(days=cfg['archive_keep_days']-1)).isoformat()
    recent = [e for e in records.values() if e['last_seen'] >= cutoff]
    recent.sort(key=lambda e:e['last_seen'], reverse=True)
    archive = 'archive/'+version+'.json'
    file = 'editions/'+version+'.json'
    write(base/file, edition)
    write(base/archive, recent[:cfg['archive_max_events']])
    ref = dict(date=day,slot=slot,key=stamp,file=file,previous=previous,updated_at=edition['updated_at'])
    keep = (date.fromisoformat(day)-timedelta(days=cfg.get('edition_keep_days', cfg['keep_days'])-1)).isoformat()
    refs = [ref]+[r for r in index['editions'] if r['key']!=stamp and r['date']>=keep]
    write(base/'index.json',dict(days=list(dict.fromkeys(r['date'] for r in refs)),editions=refs,archive=archive))
    if base == PUBLIC:
        from snapshot_data import export_file_snapshot
        try:
            export_file_snapshot(base)
        except (OSError, ValueError) as exc:
            print('直接打开版需要重新导出',type(exc).__name__)
