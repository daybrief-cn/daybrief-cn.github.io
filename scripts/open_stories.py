"""Public articles built from open data. Keep private editions out of this process."""
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode, quote

CREDITS = {
    'screen': ('中文维基百科', '娱乐'),
    'football': ('OpenLigaDB', '体育'),
    'space': ('NASA / JPL', '科技与AI'),
}
FILM = 'https://zh.wikipedia.org/'
SPORT = 'https://www.openligadb.de/'
SPACE = 'https://ssd.jpl.nasa.gov/'
HOSTS = {'screen': FILM, 'football': SPORT, 'space': SPACE}


def valid_story(item):
    kind = item.get('story')
    source = item['sources'][0]
    return (kind in CREDITS and (source['platform'], item['category']) == CREDITS[kind]
            and source['url'].startswith(HOSTS[kind]) and len(item.get('briefing', [])) >= 3)


def screen(get, today):
    # Rank works, never people, criminal cases or current-affairs articles.
    for offset in (0, 1):
        when = today - timedelta(days=offset)
        try:
            feed = get(FILM + 'api/rest_v1/feed/featured/' + when.strftime('%Y/%m/%d'))['mostread']
            stats = date.fromisoformat(feed['date'][:10])
            if today - timedelta(days=2) <= stats < today:
                break
        except (OSError, KeyError, ValueError):
            continue
    else:
        return
    works = {}
    for row in feed['articles']:
        if row.get('type') != 'standard' or not re.search(
                r'(电影|電影|电视剧|電視劇|动画片|動畫片|剧集|劇集)', row.get('description', '') + row.get('extract', '')[:135]):
            continue
        if not row.get('extract', '').startswith('《'):
            continue
        works[int(row['pageid'])] = row
        if len(works) == 10:
            break
    if not works:
        return
    query = urlencode(dict(action='query', format='json', prop='extracts', exintro=1,
                           explaintext=1, exlimit=10, variant='zh-cn', redirects=1,
                           pageids='|'.join(map(str, works))))
    pages = get(FILM + 'w/api.php?' + query)['query']['pages']
    seen = set()
    for pageid, row in works.items():
        entry = pages.get(str(pageid), {})
        intro = entry.get('extract', '').strip()
        name = re.match(r'^《([^《》\n]{1,35})》', intro)
        if not name or not re.search(r'(电影|电视剧|剧集|动画片)', intro[:160]):
            continue
        if re.search(r'未上映|未播映|需要补充|缺乏来源|传闻|版权侵犯|不允许转载|<[^>]+>|[\x00-\x08]', intro):
            continue
        if len(intro) < 115 or len(intro) > 3400 or name[1][:4] in seen:
            continue
        seen.add(name[1][:4])
        history = {p['date'][:10]: int(p['views']) for p in row.get('view_history', [])}
        views = int(row['views'])
        history[stats.isoformat()] = views
        prev = history.get((stats - timedelta(days=1)).isoformat())
        if views <= 0:
            continue
        label = f'{stats.month} 月 {stats.day} 日'
        title = f'《{name[1]}》单日浏览量达 {views:,} 次'
        summary = f'{label}，这部作品的条目获得 {views:,} 次浏览。'
        if prev and prev != views:
            pct = (views - prev) / prev * 100
            if abs(pct) >= 1:
                summary = summary[:-1] + f'，比前一天{"增加" if pct > 0 else "减少"} {abs(pct):.0f}%。'
                if pct >= 15 and prev >= 1000:
                    title = f'《{name[1]}》关注度上升，条目浏览量增长 {pct:.0f}%'
        if int(row['rank']) <= 5:
            title = f'《{name[1]}》登上中文维基百科热读榜第 {int(row["rank"])} 位'
        detail = f'按世界时统计，该条目当天在中文维基百科的浏览量排名第 {int(row["rank"])}。'
        if len(history) > 1:
            peak = max(history, key=history.get)
            detail += f'在有记录的最近 {len(history)} 天里，最高值出现在 {peak[5:]}，达到 {history[peak]:,} 次。'
        detail += '浏览量反映读者关注度，不代表票房或收视率。'
        url = FILM + '?curid=' + str(pageid)
        body = [summary + detail, *intro.splitlines(),
                '背景资料取自中文维基百科该条目贡献者，节选导言并转为简体。按 CC BY-SA 4.0 共享，原文与作者记录见条目历史。https://creativecommons.org/licenses/by-sa/4.0/']
        yield url, stats, title, summary, list(filter(str.strip, body))


TEAMS = dict(zip(
    'Bayern Bremen Leverkusen Frankfurt Augsburg Paderborn Mainz Köln Elversberg HSV Leipzig Dortmund Freiburg Stuttgart Union_Berlin Hoffenheim S04 Gladbach Wolfsburg Bochum Heidenheim St._Pauli'.split(),
    '拜仁慕尼黑 不来梅 勒沃库森 法兰克福 奥格斯堡 帕德博恩 美因茨 科隆 埃尔弗斯贝格 汉堡 莱比锡 多特蒙德 弗赖堡 斯图加特 柏林联合 霍芬海姆 沙尔克04 门兴格拉德巴赫 沃尔夫斯堡 波鸿 海登海姆 圣保利'.split(),
))


def football(get, today):
    matches = get('https://api.openligadb.de/getmatchdata/bl1')
    for match in reversed(matches):
        if not match['matchIsFinished']:
            continue
        kickoff = datetime.fromisoformat(match['matchDateTimeUTC'].replace('Z', '+00:00'))
        played = kickoff.astimezone(timezone(timedelta(hours=8))).date()
        if not today - timedelta(days=2) <= played <= today:
            continue
        teams = [match[k] for k in ('team1', 'team2')]
        home, away = [TEAMS.get(t['shortName'].replace(' ', '_'), t['teamName']) for t in teams]
        scores = {s['resultTypeID']: (int(s['pointsTeam1']), int(s['pointsTeam2'])) for s in match['matchResults']}
        if 2 not in scores or 1 not in scores:
            continue
        h, a = scores[2]
        x, y = scores[1]
        if not (0 <= x <= h <= 30 and 0 <= y <= a <= 30):
            continue
        title = f'德甲｜{home} {h} 比 {a} {away}'
        summary = f'半场比分为 {x} 比 {y}，下半场双方共打进 {h+a-x-y} 球。'
        result = f'{home}和{away}各得一分' if h == a else f'{home if h > a else away}拿到三分'
        body = [f'北京时间 {played.month} 月 {played.day} 日开球的德甲比赛中，{home}主场迎战{away}。终场比分定格在 {h} 比 {a}，{result}。',
                f'上半场结束时，{home} {x} 比 {y} {away}。下半场，主队打进 {h-x} 球，客队打进 {a-y} 球。']
        goals = []
        last = (0, 0)
        for goal in match.get('goals', []):
            score = (int(goal['scoreTeam1']), int(goal['scoreTeam2']))
            minute = goal.get('matchMinute')
            if not minute or (score[0]-last[0], score[1]-last[1]) not in ((1, 0), (0, 1)):
                break
            who = goal.get('goalGetterName') or (home if score[0] > last[0] else away)
            action = '自摆乌龙' if goal.get('isOwnGoal') else '点球破门' if goal.get('isPenalty') else '进球'
            goals.append(f'第 {int(minute)} 分钟，{who} {action}，比分改写为 {score[0]} 比 {score[1]}。')
            last = score
        if last == (h, a) and goals:
            body.extend(''.join(goals[i:i+3]) for i in range(0, len(goals), 3))
        body.append('比赛数据来自 OpenLigaDB（ODbL 1.0）。')
        season, group = int(match['leagueSeason']), int(match['group']['groupOrderID'])
        yield f"{SPORT}Matches/bl1/{season}/{group}#match-{int(match['matchID'])}", played, title, summary, body


def space(get, today):
    until = today + timedelta(days=3)
    data = get(f'https://ssd-api.jpl.nasa.gov/cad.api?date-min={today}&date-max={until}')
    close = sorted((dict(zip(data['fields'], r)) for r in data.get('data', [])),
                   key=lambda r: float(r['dist']))
    if not close:
        return
    first = close[0]
    name = first['des']
    if not re.fullmatch(r'[\w .()-]{1,45}', name):
        return
    km = float(first['dist']) * 149597870.7
    if not math.isfinite(km) or km <= 0:
        return
    title = f'小行星 {name} 近地飞掠，距离约为地月平均距离的 {km/384400:.1f} 倍'
    summary = f'在 NASA 喷气推进实验室列出的这批近地天体中，{name} 的预计交会距离最近，约 {km/10000:.1f} 万公里。'
    body = [f'从 {today.month} 月 {today.day} 日起的三天内，NASA 喷气推进实验室的近地交会表列出 {len(close)} 条记录。' + summary,
            f'按当前轨道解，{name} 最接近地球的时刻约为 {first["cd"]}（太阳系质心动力学时）。届时相对地球的速度约为每秒 {float(first["v_rel"]):.2f} 公里。',
            f'以地球到月球的平均距离约 38.44 万公里计算，这次交会距离约为它的 {km/384400:.1f} 倍。距离从地心算起。交会表给出轨道预测，不能据此推断撞击风险。']
    yield SPACE + 'tools/sbdb_lookup.html#/?sstr=' + quote(name), today, title, summary, body


FEEDS = {'screen': screen, 'football': football, 'space': space}


def collect_stories(kind, today, fetch, make_event):
    def get(url):
        return json.loads(fetch(url, 2_000_000))

    events = []
    try:
        for url, published, title, summary, body in FEEDS[kind](get, today):
            event = make_event(*CREDITS[kind], url, published.isoformat(), title, summary)
            event.update(story=kind, briefing=body, valid_through=(published + timedelta(days=2)).isoformat())
            if valid_story(event):
                events.append(event)
    except (OSError, LookupError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        print(f'{kind}: {type(exc).__name__}')
        return kind, False, events
    return kind, True, events
