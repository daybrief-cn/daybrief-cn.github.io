"""Build public articles and a separate public-service shelf."""

import argparse
import hashlib
import html
import json
import re
import sys
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser
from article_facts import CHECKED, EXPIRED, attach, extract
from open_stories import FEEDS, CREDITS, collect_stories, valid_story
from hot_topics import PLATFORMS, clean_boards, collect as collect_hot_boards, topic_events, valid_topic, select_topics


DATA = Path(__file__).resolve().parents[1] / "data"
CHINA = timezone(timedelta(hours=8))
AGENT = "DayBrief"
WINDOW_DAYS = 14
MISSING_ROBOTS = {
    "www.12306.cn": "https://www.12306.cn/mormhweb/logFiles/error.html",
    "kjs.mof.gov.cn": "http://www.mof.gov.cn/404.htm",
}
SOURCES = (
    ("rail", "铁路 12306", "社会热点",
     "https://www.12306.cn/mormhweb/zxdt/index_zxdt.html",
     r"/mormhweb/zxdt_news/\d{6}/t\d{8}_\d+\.html"),
    ("exam", "浙江省教育考试院", "浙江本地",
     "https://www.zjzs.net/col/col53/index.html",
     r"/art/\d{4}/\d{1,2}/\d{1,2}/art_53_\d+\.html"),
    ("admissions", "浙江省教育考试院", "浙江本地",
     "https://www.zjzs.net/col/col43/index.html",
     r"/art/\d{4}/\d{1,2}/\d{1,2}/art_43_\d+\.html"),
    ("registration", "浙江省教育考试院", "浙江本地",
     "https://www.zjzs.net/col/col156/index.html",
     r"/art/\d{4}/\d{1,2}/\d{1,2}/art_156_\d+\.html"),
    ("jobs", "泉州市人力资源和社会保障局", "社会热点",
     "https://rsj.quanzhou.gov.cn/zwgk/zxdt/syzk/",
     r"/zwgk/zxdt/syzk/\d{6}/t\d{8}_\d+\.htm"),
    ("mof", "财政部会计司", "财经",
     "https://kjs.mof.gov.cn/gongzuotongzhi/",
     r"/gongzuotongzhi/\d{6}/t\d{8}_\d+\.htm"),
    ("bus", "苏州市交通运输局", "社会热点",
     "https://jtj.suzhou.gov.cn/",
     r"/szjt/gongshi/\d{6}/[a-z0-9]+\.shtml"),
    ("policy", "国家发展改革委", "国家政策",
     "https://www.ndrc.gov.cn/xxgk/zcfb/tz/wap_index.html",
     r"/xxgk/zcfb/tz/\d{6}/t\d{8}_\d+\.html"),
)
PUBLISHERS = {publisher: category for _, publisher, category, *_ in SOURCES}
PUBLISHERS["武汉市政府门户网站"] = "社会热点"
REVIEWED = (
    ("国家发展改革委", "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202612/t20261217_1410678.html",
     "2026-12-17", "2027-01-01", "核电零碳电力证书制度将于 2027 年 1 月实施",
     "国家发展改革委发布发改能源〔2026〕1770号文件，明确证书核发、划转及管理制度。",
     [("生效日期", "2027 年 1 月 1 日。"),
      ("核算单位", "每份证书对应 1000 千瓦时核电电量，有效期两年。"),
      ("用途", "可用于非化石能源电力消费认证及产品碳足迹管理。现阶段随核电电量划转，暂不交易。")]),
    ("浙江省教育考试院", "https://www.zjzs.net/art/2026/12/16/art_43_12816.html",
     "2026-12-16", "2027-01-15", "浙江公布 2027 年 4 月自学考试报名安排",
     "2027 年 1 月 11 日开始办理报名。新考生先注册，已注册考生可直接报考科目。",
     CHECKED["https://www.zjzs.net/art/2026/12/16/art_43_12816.html"]),
    ("浙江省教育考试院", "https://www.zjzs.net/art/2026/12/18/art_156_12824.html",
     "2026-12-18", "2026-12-31", "浙江发布全国英语等级考试报名登记说明",
     "部分考生报考 2027 年上半年笔试前须提前登记，各地安排见当地考试机构公告。",
     CHECKED["https://www.zjzs.net/art/2026/12/18/art_156_12824.html"]),
    ("武汉市政府门户网站", "https://www.wuhan.gov.cn/zwgk/tzgg/202612/t20261219_2898932.shtml",
     "2026-12-19", "2026-12-20", "武汉新城快线 12 月 20 日停运",
     "武汉新城快线 12 月 20 日全线停运，月票顺延一天。",
     [("停运范围", "12 月 20 日新城快线全部列车停运。"),
      ("月票", "在用月票有效期顺延一天。后续车次可在新城快线小程序核对。")]),
    ("苏州市交通运输局", "https://jtj.suzhou.gov.cn/szjt/gongshi/202612/9dd5c47f6a0043bbab400ee1dc1a2227.shtml",
     "2026-12-18", "2026-12-20", "苏州太湖一号赛事期间 3 条公交线暂停",
     "12 月 20 日，苏州高新区公交 358、359、370 路在赛事临时管制期间停运。",
     [("涉及线路", "公交 358 路、359 路、370 路。"),
      ("恢复时间", "按赛事沿线路段的解封进度逐步恢复。")]),
)
ROW = re.compile(
    r'<li\b[^>]*>\s*<a\b[^>]*?\bhref\s*=\s*(["\'])([^"\']+)\1[^>]*>'
    r'(.*?)</a\s*>((?:(?!</li>).){0,500})</li\s*>',
    re.IGNORECASE | re.DOTALL,
)
ISO_DATE = re.compile(r"\b20\d\d[-/]\d\d[-/]\d\d\b")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def fetch(url, limit=1_000_000):
    request = Request(url, headers={"User-Agent": AGENT + "/1.0 (+https://github.com/lidangyao2005/daybrief/issues)"})
    with build_opener(NoRedirect()).open(request, timeout=12) as response:
        content = response.read(limit + 1)
        if len(content) > limit:
            raise ValueError("Unexpected response size")
        charset = response.headers.get_content_charset() or "utf-8"
        return content.decode(charset, errors="replace")


@lru_cache(maxsize=16)
def robots_for(origin):
    try:
        rules = fetch(origin + "/robots.txt")
    except HTTPError as error:
        host = urlsplit(origin).netloc
        if error.code in (404, 410) or (
                error.code in (301, 302) and MISSING_ROBOTS.get(host)
                and error.headers.get("Location") == MISSING_ROBOTS[host]):
            rules = ""
        else:
            raise
    robots = RobotFileParser()
    robots.parse(rules.splitlines())
    return robots


def permitted(url):
    root = urlsplit(url)
    return robots_for(f"{root.scheme}://{root.netloc}").can_fetch(AGENT, url)


def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value)).split())


def parse_rows(page, listing, path_rule):
    allowed_host = urlsplit(listing).hostname
    for _, href, raw_title, tail in ROW.findall(page):
        url = urljoin(listing, html.unescape(href))
        parts = urlsplit(url)
        if (parts.scheme != "https" or parts.netloc != allowed_host or parts.query
                or parts.fragment or not re.fullmatch(path_rule, parts.path)):
            continue
        match = ISO_DATE.search(plain(tail))
        if match:
            try:
                published = date.fromisoformat(match[0].replace("/", "-"))
            except ValueError:
                continue
            yield url, plain(raw_title), published


def notice_text(kind, text, today):
    """Use standardized copy with factual fields, without exporting source text."""
    if kind == "rail":
        match = re.search(
            r"中国铁路([\u4e00-\u9fff]{2,5})局集团.*?"
            r"(20\d\d)年(\d{1,2})月(\d{1,2})日"
            r"(?:至(?:(\d{1,2})月)?(\d{1,2})日)?[^。]{0,12}(加开|停运).*?公告", text,
        )
        if not match:
            return None
        bureau, year, month, day, end_month, end_day, action = match.groups()
        start = date(int(year), int(month), int(day))
        last_month = int(end_month or month)
        end = date(start.year + (last_month < start.month), last_month, int(end_day or day))
        if end < today or start > end:
            return None
        span = f"{start.month} 月 {start.day} 日"
        if end != start:
            span += f"至 {end.month} 月 {end.day} 日"
        return (f"{bureau}局 {span}部分列车{action}",
                "铁路 12306 已列出涉及的列车和运行区间。请按出行日期核对始发站和车次。")
    if kind == "admissions" and "高等教育自学考试" in text and "报名" in text:
        match = re.search(r"(20\d\d)年(\d{1,2})月", text)
        if match:
            return (f"浙江公布 {match[1]} 年 {match[2]} 月自学考试报名安排",
                    "省教育考试院发布了注册及报考安排，新考生和已注册考生按各自时间办理。")
    if kind == "registration" and "全国英语等级考试" in text and "报名信息登记" in text:
        return ("浙江发布全国英语等级考试报名登记说明",
                "部分拟报考者须提前完成信息登记，各地日期和办理方式由当地考试机构公布。")
    if kind == "exam" and "浙江省成人高校招生" in text and "征求志愿" in text:
        match = re.search(r"第([一二三四])批（(本科|专科)）", text)
        if match:
            batch, level = match.groups()
            return (f"浙江成招第{batch}批{level}征集志愿",
                    "适用于浙江成人高校招生相应批次的考生。填报时间、条件和入口见考试院原公告。")
    if (kind == "jobs" and "公办学校" in text and "新任教师" in text and "招聘" in text
            and text.endswith("公告")):
        return ("泉州部分公办学校招聘教师",
                "关注泉州公办学校教师岗位的读者，可查看人社部门公告核对招聘对象、岗位和报名时间。")
    if kind == "mof" and "会计专业技术资格考试" in text and "考务日程" in text:
        year = re.search(r"20\d\d", text)
        if year:
            return (f"{year[0]} 年会计资格考试公布考务安排",
                    "全国会计专业技术资格考试的日期和报名安排已公布，具体要求请以财政部及考区公告为准。")
    if kind == "bus" and "公交" in text:
        match = re.search(r"公交([\d、，,]{1,35})路(?:.+)?(停运|恢复|调整)", text)
        if match:
            routes, action = match.groups()
            return (f"苏州公交 {routes} 路运行{action}",
                    f"苏州市交通运输局公告涉及 {routes} 路。出发前可对照原公告核对生效日期和停靠站。")
    if kind == "policy":
        match = re.search(r"关于印发《([^《》]{4,55})》的通知", text)
        if match:
            return (f"发改委发布《{match[1]}》",
                    "国家发展改革委公开了此政策文件。具体适用范围、实施要求和生效日期见正式文件。")
    return None


def event_record(publisher, category, url, published, headline, summary, key=None):
    identity = key or url
    return {
        "id": "public-" + hashlib.sha256(identity.encode()).hexdigest()[:16],
        "title": headline, "summary": summary, "category": category, "last_seen": published,
        "sources": [{"platform": publisher, "url": url, "published": published}],
        "history": [{"date": published, "source": url, "platform": publisher,
                     "summary": summary, "title": headline}],
    }


def collect(source, today):
    kind, publisher, category, listing, path_rule = source
    if not permitted(listing):
        return kind, False, []
    rows = list(parse_rows(fetch(listing), listing, path_rule))
    events = []
    for url, title, published in sorted(rows, key=lambda row: row[2], reverse=True):
        window = 30 if kind == "jobs" else WINDOW_DAYS
        if not today - timedelta(days=window) <= published <= today:
            continue
        try:
            copy = notice_text(kind, title, today)
        except ValueError:
            continue
        if not copy:
            continue
        headline, summary = copy
        event = event_record(publisher, category, url, published.isoformat(), headline, summary)
        facts = CHECKED.get(url)
        if facts is None and len(events) < 5:
            try:
                if permitted(url):
                    facts = extract("exam" if kind in ("admissions", "registration") else kind, fetch(url))
            except (OSError, ValueError):
                pass
        events.append(attach(event, facts))
    return kind, bool(rows), events


def safe_collect(source, today):
    if isinstance(source, str) and source in FEEDS:
        return collect_stories(source, today, fetch, event_record)
    try:
        kind = source[0]
        return collect(source, today)
    except (OSError, HTTPError, URLError, ValueError, LookupError, TypeError) as error:
        print(f"{source[0]}: {type(error).__name__}")
        return source[0], False, []


def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def balanced(rows):
    groups = {}
    for event in rows:
        groups.setdefault(event["category"], []).append(event)
    return [group[i] for i in range(max(map(len, groups.values()), default=0))
            for group in groups.values() if i < len(group)]


def scheduled_slot(now):
    minute = now.hour * 60 + now.minute
    if minute >= 19 * 60 + 55:
        return "evening"
    if minute >= 11 * 60 + 35:
        return "noon"
    return None


def still_current(item, today):
    if valid_topic(item):
        return item.get("captured_at", "")[:10] == today.isoformat()
    source = item["sources"][0]
    published = date.fromisoformat(source["published"][:10])
    if source["url"] in EXPIRED and EXPIRED[source["url"]] < today:
        return False
    if item.get("valid_through", today.isoformat()) < today.isoformat():
        return False
    if source["platform"] == "铁路 12306":
        dates = re.findall(r"(\d+) 月 (\d+) 日", item["title"])
        if not dates:
            return False
        month, day = map(int, dates[-1])
        end = date(published.year + (month < published.month), month, day)
        if end < today:
            return False
    limit = 30 if source["platform"] == "泉州市人力资源和社会保障局" else WINDOW_DAYS
    return today - timedelta(days=limit) <= published <= today


def reviewed_rows(today):
    for publisher, url, published, valid_through, title, summary, facts in REVIEWED:
        if published <= today.isoformat() <= valid_through:
            item = event_record(publisher, PUBLISHERS[publisher], url, published, title, summary)
            item["valid_through"] = valid_through
            yield attach(item, facts)


def restore_item(event):
    if event.get("hot_topic"):
        return event if valid_topic(event) else None
    if event.get("story"):
        return event if valid_story(event) else None
    source = event["sources"][0]
    if source["platform"] not in PUBLISHERS:
        return None
    event["category"] = PUBLISHERS[source["platform"]]
    facts = CHECKED.get(source["url"]) or [(row["label"], row["text"]) for row in event.get("facts", [])]
    return attach(event, facts)


def choose_top(events, today):
    topics = select_topics([e for e in events if still_current(e, today)])
    if topics:
        return topics
    stories = [e for e in events if valid_story(e) and still_current(e, today)]
    if stories:
        stories.sort(key=lambda e: (bool(e.get("carried")), -date.fromisoformat(e["last_seen"]).toordinal()))
        picked = []
        counts = {}
        for event in balanced(stories):
            kind = event["story"]
            if counts.get(kind, 0) >= 3:
                continue
            counts[kind] = counts.get(kind, 0) + 1
            picked.append(event["id"])
        return picked[:10]
    # Preserve earlier service-only issues as historical editions.
    ranked = sorted(events, key=lambda event: (
        today.isoformat() != event.get("valid_through"),
        bool(event.get("carried")), not event.get("facts"),
        -date.fromisoformat(event["last_seen"][:10]).toordinal(),
    ))
    picks = []
    for event in balanced(ranked):
        if not still_current(event, today):
            continue
        if sum(pick["sources"][0]["platform"] == event["sources"][0]["platform"] for pick in picks) >= 2:
            continue
        picks.append(event)
        if len(picks) == 10:
            break
    return [item["id"] for item in picks]


def publish(slot, now, refresh=True, snapshot=None):
    today = now.date()
    updated_at = now.strftime("%Y-%m-%d %H:%M")
    old_index = read(DATA / "index.json", {"editions": []})
    if snapshot is not None:
        if snapshot["date"] != today.isoformat() or snapshot["slot"] != slot:
            raise ValueError("Hot board snapshot must match the current date and slot")
        boards = clean_boards(snapshot["boards"], snapshot["updated_at"])
    elif refresh:
        boards = collect_hot_boards(updated_at, DATA.parent/"boards-api")
        if not boards:
            sys.exit("No live platform responses. Keeping the previous edition.")
    else:
        boards = {}
    # Retain today's last successful snapshot per platform if a request failed.
    # Each entry carries its actual capture time, independent of edition time.
    for ref in old_index["editions"]:
        if ref["date"] != today.isoformat():
            continue
        previous_boards = read(DATA / ref["file"], {}).get("boards", {})
        for name, rows in clean_boards(previous_boards, ref["updated_at"]).items():
            if name not in boards:
                boards[name] = rows
    platform_count = len(boards)
    hot_events = topic_events(boards, event_record)
    if refresh or snapshot is not None:
        if len(select_topics(hot_events)) != 10:
            sys.exit("Fewer than ten current hot topics. Keeping the previous edition.")
    if refresh:
        with ThreadPoolExecutor(max_workers=5) as workers:
            results = list(workers.map(lambda source: safe_collect(source, today), (*FEEDS, *SOURCES)))
    else:
        results = []
    by_id = {item["id"]: item for _, _, rows in results for item in rows}
    available = [kind for kind, ok, _ in results if ok]
    failed = [kind for kind, ok, _ in results if not ok]
    fallback = {publisher for kind, publisher, *_ in SOURCES if kind in failed or not refresh}
    fallback.update(pub for kind, (pub, _) in CREDITS.items() if kind in failed or not refresh)
    for event in read(DATA / "archive.json", []):
        if (event["sources"][0]["platform"] in fallback
                and restore_item(event) and still_current(event, today)):
            by_id.setdefault(event["id"], dict(event, carried=True))
    for item in reviewed_rows(today):
        by_id[item["id"]] = item
    by_id.update({item["id"]:item for item in hot_events})
    by_id = {key: item for key, item in by_id.items() if still_current(item, today)}
    ordered = sorted(by_id.values(), key=lambda e: e["sources"][0].get("published", e.get("captured_at","")), reverse=True)
    by_notice = {}
    for event in ordered:
        by_notice.setdefault((event["title"], event["sources"][0]["platform"]), event)
    events = balanced(list(by_notice.values()))
    date_key = today.isoformat()
    issue_key = f"{date_key}-{0 if slot == 'noon' else 1}"
    cutoff = (today - timedelta(days=4)).isoformat()
    previous = [ref for ref in old_index["editions"]
                if ref["file"].startswith("editions/") and ref["date"] >= cutoff and ref["key"] != issue_key]
    noon = next((ref for ref in previous if ref["date"] == date_key and ref["slot"] == "noon"), None)
    noon_data = read(DATA / noon["file"], {"events": []}) if noon else {"events": []}
    if slot == "evening" and noon:
        before = {event["id"]:event for event in noon_data["events"]}
        for event in events:
            old = before.get(event["id"])
            event["change"] = "new" if not old else "unchanged"
            if old and any(old.get(k) != event.get(k) for k in ("title", "summary", "briefing")):
                event["change"] = "updated"
    relative_path = f"editions/{issue_key}.json"
    ref = {"date": date_key, "slot": slot, "key": issue_key,
           "file": relative_path, "updated_at": updated_at,
           "incomplete": platform_count != len(PLATFORMS) or any(
               rows[0]["captured_at"][:10] != today.isoformat()
               or rows[0]["captured_at"][-5:] < ("11:35" if slot=="noon" else "19:55")
               for rows in boards.values())}
    edition = {**ref, "events": events, "top": choose_top(events, today),
               "boards": boards, "has_noon": slot == "evening" and noon is not None,
               "sources_checked": len(available), "sources_unavailable": len(failed)}
    write(DATA / relative_path, edition)
    editions = sorted([ref, *previous], key=lambda entry: entry["key"], reverse=True)
    archive = {}
    for entry in editions:
        document = read(DATA / entry["file"], {"events": []})
        items = [item for item in document["events"] if restore_item(item)]
        if entry != ref:
            document["events"] = items
            document["top"] = choose_top(items, date.fromisoformat(entry["date"]))
            write(DATA / entry["file"], document)
        for item in items:
            archive.setdefault(item["id"], item)
    write(DATA / "archive.json", list(archive.values()))
    write(DATA / "status.json", {"ok": True, "at": updated_at, "count": len(edition["top"]),
                                 "platforms": {name:len(rows) for name,rows in boards.items()}})
    write(DATA / "index.json", {"days": list(dict.fromkeys(e["date"] for e in editions)),
                              "archive": "archive.json", "editions": editions})
    active = {e["file"] for e in editions}
    for path in (DATA / "editions").glob("????-??-??-[01].json"):
        if f"editions/{path.name}" not in active:
            path.unlink()
    print(f"{issue_key}: {len(events)} public items, {len(edition['top'])} selected. Boards: "
          + ", ".join(f"{name}={len(rows)}" for name,rows in boards.items())
          + f". Read {', '.join(available)}. Unavailable {', '.join(failed) or 'none'}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("slot", choices=["noon", "evening", "schedule", "restore"])
    parser.add_argument("--board-snapshot", type=Path, help="Seed the current issue from a verified current-day snapshot")
    args = parser.parse_args()
    requested = args.slot
    now = datetime.now(CHINA)
    slot = scheduled_slot(now) if requested == "schedule" else requested
    if requested == "schedule" and slot:
        for ref in read(DATA / "index.json", {"editions": []})["editions"]:
            if ref["date"] == now.date().isoformat() and ref["slot"] == slot:
                due = "11:35" if slot == "noon" else "19:55"
                if ref["updated_at"][-5:] >= due and not ref.get("incomplete"):
                    slot = None
                break
    if requested == "restore":
        current = read(DATA / "index.json", {"editions": []})["editions"][0]
        issue_time = datetime.fromisoformat(current["updated_at"]).replace(tzinfo=CHINA)
        publish(current["slot"], issue_time, refresh=False)
    elif slot:
        publish(slot, now, refresh=args.board_snapshot is None,
                snapshot=read(args.board_snapshot, {}) if args.board_snapshot else None)
        print("publish=yes")
    else:
        print("publish=no")
