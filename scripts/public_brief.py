"""Build DayBrief editions from first-party public service notices."""

import argparse
import hashlib
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser


DATA = Path(__file__).resolve().parents[1] / "data"
CHINA = timezone(timedelta(hours=8))
AGENT = "DayBrief"
WINDOW_DAYS = 14
MISSING_ROBOTS = {
    "www.12306.cn": "https://www.12306.cn/mormhweb/logFiles/error.html",
    "kjs.mof.gov.cn": "http://www.mof.gov.cn/404.htm",
}
SOURCES = (
    ("rail", "铁路 12306", "交通出行",
     "https://www.12306.cn/mormhweb/zxdt/index_zxdt.html",
     r"/mormhweb/zxdt_news/\d{6}/t\d{8}_\d+\.html"),
    ("exam", "浙江省教育考试院", "考试考证",
     "https://www.zjzs.net/col/col53/index.html",
     r"/art/\d{4}/\d{1,2}/\d{1,2}/art_53_\d+\.html"),
    ("jobs", "泉州市人力资源和社会保障局", "实习就业",
     "https://rsj.quanzhou.gov.cn/zwgk/zxdt/syzk/",
     r"/zwgk/zxdt/syzk/\d{6}/t\d{8}_\d+\.htm"),
    ("mof", "财政部会计司", "考试考证",
     "https://kjs.mof.gov.cn/gongzuotongzhi/",
     r"/gongzuotongzhi/\d{6}/t\d{8}_\d+\.htm"),
)
ROW = re.compile(
    r'<li\b[^>]*>\s*<a\b[^>]*?\bhref\s*=\s*(["\'])([^"\']+)\1[^>]*>'
    r'(.*?)</a\s*>((?:(?!</li>).){0,500})</li\s*>',
    re.IGNORECASE | re.DOTALL,
)
ISO_DATE = re.compile(r"\b20\d\d-\d\d-\d\d\b")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def fetch(url, limit=1_000_000):
    request = Request(url, headers={"User-Agent": AGENT})
    with build_opener(NoRedirect()).open(request, timeout=12) as response:
        content = response.read(limit + 1)
        if len(content) > limit:
            raise ValueError("Unexpected response size")
        charset = response.headers.get_content_charset() or "utf-8"
        return content.decode(charset, errors="replace")


def permitted(url):
    root = urlsplit(url)
    try:
        rules = fetch(f"{root.scheme}://{root.netloc}/robots.txt")
    except HTTPError as error:
        if error.code in (404, 410) or (
                error.code in (301, 302) and MISSING_ROBOTS.get(root.netloc)
                and error.headers.get("Location") == MISSING_ROBOTS[root.netloc]):
            return True
        raise
    robots = RobotFileParser()
    robots.parse(rules.splitlines())
    return robots.can_fetch(AGENT, url)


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
                published = date.fromisoformat(match[0])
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
    for url, title, published in rows:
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
        events.append(event_record(publisher, category, url, published.isoformat(), headline, summary))
    return kind, bool(rows), events


def forecast(today):
    data = json.loads(fetch("https://data.weather.gov.hk/weatherAPI/opendata/weather.php?dataType=fnd&lang=sc"))
    updated = datetime.fromisoformat(data["updateTime"]).astimezone(CHINA)
    if updated.date() != today:
        return []
    rows = []
    for day in data["weatherForecast"]:
        when = datetime.strptime(day["forecastDate"], "%Y%m%d").date()
        if when != today + timedelta(days=1):
            continue
        low, high = day["forecastMintemp"]["value"], day["forecastMaxtemp"]["value"]
        if not -20 <= low <= high <= 55:
            continue
        rows.append(event_record(
            "香港天文台", "天气出行", "https://www.hko.gov.hk/sc/wxinfo/currwx/fnd.htm",
            today.isoformat(), f"香港明天气温预计在 {low} 至 {high}℃ 之间",
            f"香港天文台 {updated:%H:%M} 更新了 {when.month} 月 {when.day} 日的预测。九天预报可查逐日温度、风力和湿度。",
            key="hk-weather-" + when.isoformat(),
        ))
    return rows


def programmes(today):
    page = fetch("https://www.lcsd.gov.hk/datagovhk/event/events.xml", 5_000_000)
    if "<!DOCTYPE" in page.upper():
        raise ValueError("Unexpected document type")
    events = []
    for item in ET.fromstring(page).findall("event"):
        link = item.findtext("urlc", "").strip()
        if not re.fullmatch(r"https://www\.lcsd\.gov\.hk/CE/CulturalService/Programme/tc/[\w/-]+\.html", link):
            continue
        time = re.match(r"^(\d{1,2}/\d{1,2}/\d{4})(?!\d)", item.findtext("predateC", "").strip())
        title = plain(item.findtext("titlec", ""))
        if not time or not 3 <= len(title) <= 65:
            continue
        try:
            when = datetime.strptime(time[1], "%d/%m/%Y").date()
            listed = date.fromisoformat(item.findtext("submitdate", "")[:10])
        except ValueError:
            continue
        if today < when <= today + timedelta(days=30) and listed <= today:
            events.append(event_record(
                "香港康乐及文化事务署", "文体休闲", link, listed.isoformat(), title,
                f"香港 · {when.month} 月 {when.day} 日有演出安排。场馆、场次和票务信息可在节目页查看。"))
        if len(events) == 8:
            break
    return events


SOFTWARE = {
    "microsoft/vscode": ("VS Code", "代码编辑器"),
    "microsoft/PowerToys": ("PowerToys", "Windows 实用工具集"),
    "desktop/desktop": ("GitHub Desktop", "桌面版代码管理工具"),
    "nodejs/node": ("Node.js", "JavaScript 运行环境"),
}


def releases(project, today):
    name, kind = SOFTWARE[project]
    page = fetch(f"https://github.com/{project}/releases.atom", 4_000_000)
    if "<!DOCTYPE" in page.upper():
        raise ValueError("Unexpected document type")
    for entry in ET.fromstring(page).findall("{*}entry"):
        link = entry.find("{*}link")
        if link is None:
            continue
        url = link.get("href", "")
        match = re.fullmatch(re.escape(f"https://github.com/{project}/releases/tag/")
                             + r"(?:release-|v)?(\d+\.\d+\.\d+)", url)
        if not match:
            continue
        changed = datetime.fromisoformat(entry.findtext("{*}updated")).astimezone(CHINA).date()
        if today - timedelta(days=14) <= changed <= today:
            return [event_record(
                project.split("/")[0], "科技数码", url, changed.isoformat(),
                f"{name} 更新至 {match[1]} 版",
                f"{kind} {name} 的版本页于 {changed.month} 月 {changed.day} 日更新。可在项目官方页面查看变更说明和下载选项。")]
    return []


def safe_collect(source, today):
    try:
        kind = source[0]
        if kind in SOFTWARE:
            return kind, True, releases(kind, today)
        if kind in ("forecast", "programmes"):
            rows = forecast(today) if kind == "forecast" else programmes(today)
            return kind, bool(rows), rows
        return collect(source, today)
    except (OSError, HTTPError, URLError, ValueError, LookupError, TypeError, ET.ParseError) as error:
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
    source = item["sources"][0]
    published = date.fromisoformat(source["published"][:10])
    if source["platform"] == "铁路 12306":
        dates = re.findall(r"(\d+) 月 (\d+) 日", item["title"])
        if not dates:
            return False
        month, day = map(int, dates[-1])
        end = date(published.year + (month < published.month), month, day)
        if end < today:
            return False
    limit = 30 if item["category"] == "实习就业" else WINDOW_DAYS
    return today - timedelta(days=limit) <= published <= today


def publish(slot, now):
    today = now.date()
    sources = [*SOURCES, ("forecast",), ("programmes",), *((name,) for name in SOFTWARE)]
    with ThreadPoolExecutor(max_workers=5) as workers:
        results = list(workers.map(lambda source: safe_collect(source, today), sources))
    by_id = {item["id"]: item for _, _, rows in results for item in rows}
    available = [kind for kind, ok, _ in results if ok]
    failed = [kind for kind, ok, _ in results if not ok]
    if not by_id:
        sys.exit("No fresh source data. Keeping the last published edition.")
    fallback = {publisher for kind, publisher, *_ in SOURCES if kind in failed}
    old_index = read(DATA / "index.json", {"editions": []})
    for event in read(DATA / "archive.json", []):
        if event["sources"][0]["platform"] in fallback and still_current(event, today):
            by_id.setdefault(event["id"], dict(event, carried=True))
    ordered = sorted(by_id.values(), key=lambda e: e["sources"][0]["published"], reverse=True)
    by_notice = {}
    for event in ordered:
        by_notice.setdefault((event["title"], event["sources"][0]["platform"]), event)
    events = balanced(list(by_notice.values()))
    if len(events) < 3 or len({item["category"] for item in events}) < 2:
        sys.exit("Too few approved sources. Keeping the last published edition.")
    date_key = today.isoformat()
    issue_key = f"{date_key}-{0 if slot == 'noon' else 1}"
    updated_at = now.strftime("%Y-%m-%d %H:%M")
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
            if old and old["title"] != event["title"]:
                event["change"] = "updated"
    relative_path = f"editions/{issue_key}.json"
    ref = {"date": date_key, "slot": slot, "key": issue_key,
           "file": relative_path, "updated_at": updated_at, "incomplete": bool(failed)}
    picks = []
    for event in events:
        if sum(pick["category"] == event["category"] for pick in picks) < 3:
            picks.append(event)
        if len(picks) == 10:
            break
    edition = {**ref, "events": events, "top": [e["id"] for e in picks],
               "boards": {}, "has_noon": slot == "evening" and noon is not None,
               "sources_checked": len(available), "sources_unavailable": len(failed)}
    write(DATA / relative_path, edition)
    editions = sorted([ref, *previous], key=lambda entry: entry["key"], reverse=True)
    archive = {}
    for entry in editions:
        for item in read(DATA / entry["file"], {"events": []})["events"]:
            archive.setdefault(item["id"], item)
    write(DATA / "archive.json", list(archive.values()))
    write(DATA / "status.json", {"ok": True, "at": updated_at, "count": len(events)})
    write(DATA / "index.json", {"days": list(dict.fromkeys(e["date"] for e in editions)),
                              "archive": "archive.json", "editions": editions})
    active = {e["file"] for e in editions}
    for path in (DATA / "editions").glob("????-??-??-[01].json"):
        if f"editions/{path.name}" not in active:
            path.unlink()
    print(f"{issue_key}: {len(events)} public items. Read {', '.join(available)}. Unavailable {', '.join(failed) or 'none'}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("slot", choices=["noon", "evening", "schedule"])
    requested = parser.parse_args().slot
    now = datetime.now(CHINA)
    slot = scheduled_slot(now) if requested == "schedule" else requested
    if requested == "schedule" and slot:
        for ref in read(DATA / "index.json", {"editions": []})["editions"]:
            if ref["date"] == now.date().isoformat() and ref["slot"] == slot:
                due = "11:35" if slot == "noon" else "19:55"
                if ref["updated_at"][-5:] >= due and not ref.get("incomplete"):
                    slot = None
                break
    if slot:
        publish(slot, now)
        print("publish=yes")
    else:
        print("publish=no")
