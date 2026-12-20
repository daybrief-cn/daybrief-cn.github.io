"""四个权威网站的抓取函数（Python 3.13 标准库，仅用 re / json / urllib / html / time）。"""

import html
import json
import re
import time
import urllib.parse
import urllib.request
import urllib.error


# ===== 通用请求 =====

_UA_CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0 Safari/537.36")


def http_get(url, timeout):
    """GET 请求，返回文字内容；失败或超时抛异常。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA_CHROME,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
    except urllib.error.URLError as e:
        raise Exception(f"请求失败: {e}") from e

    # 先按 UTF-8 解，解不了再试 GBK
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return body.decode("gbk")
        except Exception as e:
            raise Exception(f"解码失败: {e}") from e


def _strip_tags(s):
    """去掉一段文字里的 HTML 标签，还原实体，去掉首尾空白。"""
    if s is None:
        return ""
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    return s.strip()


def _dedupe_by_url(records):
    """按 url 去重，保留第一条，同时 url 为空的不去掉。"""
    seen = set()
    out = []
    for r in records:
        u = r.get("url", "")
        if u and u in seen:
            continue
        if u:
            seen.add(u)
        out.append(r)
    return out


# ===== 四个网站各自的解析 =====

def fetch_gov(timeout):
    """中国政府网：直接返回 JSON 数组。"""
    url = "https://www.gov.cn/pushinfo/v150203/pushinfo.json"
    text = http_get(url, timeout)
    try:
        data = json.loads(text)
    except Exception as e:
        raise Exception(f"返回不是合法 JSON: {e}") from e
    if not isinstance(data, list):
        raise Exception("返回不是数组")
    out = []
    for item in data:
        out.append({
            "title": _strip_tags(item.get("title", "")),
            "url": item.get("link", "") or "",
            "desc": item.get("description", "") or "",
            "published": item.get("pubDate", "") or "",
        })
    return out


def fetch_cctv(timeout):
    """央视网：JSONP，外层 china(...) 包裹。"""
    url = "https://news.cctv.com/2019/07/gaiban/cmsdatainterface/page/china_1.jsonp"
    text = http_get(url, timeout)
    # 去掉外层 china( 和 )
    start = text.find("(")
    end = text.rfind(")")
    if start < 0 or end <= start:
        raise Exception("JSONP 格式不对：找不到外层括号")
    inner = text[start + 1:end]
    try:
        data = json.loads(inner)
    except Exception as e:
        raise Exception(f"去掉外层后不是合法 JSON: {e}") from e
    d = data.get("data", {})
    lst = d.get("list", []) if isinstance(d, dict) else []
    if not isinstance(lst, list):
        raise Exception("data.list 不是数组")
    out = []
    for item in lst:
        out.append({
            "title": _strip_tags(item.get("title", "")),
            "url": item.get("url", "") or "",
            "desc": item.get("brief", "") or "",
            "published": item.get("focus_date", "") or "",
        })
    return out


def fetch_xinhua(timeout):
    """新华网：首页 HTML，找 href 含 /c.html 的链接。"""
    url = "https://www.news.cn/"
    text = http_get(url, timeout)
    base = "https://www.news.cn"

    # 提取所有 <a href="...">...</a>
    pat = re.compile(r'<a\s+[^>]*?href=(["\'])([^"\']+)\1[^>]*>(.*?)</a>',
                     re.DOTALL | re.IGNORECASE)
    out = []
    for _quote, href, inner in pat.findall(text):
        if "/c.html" not in href:
            continue
        title = _strip_tags(inner)
        if len(title) < 8:
            continue
        # 补全相对地址
        if href.startswith("/"):
            full = base + href
        elif not href.startswith("http"):
            full = urllib.parse.urljoin(url, href)
        else:
            full = href
        out.append({
            "title": title,
            "url": full,
            "desc": "",
            "published": "",
        })
    return out


def fetch_81(timeout):
    """中国军网：首页 HTML，找 class 含 news-list 的区域内的链接。"""
    url = "http://www.81.cn/"
    text = http_get(url, timeout)

    # 先找到所有 class 含 "news-list" 的块的内部内容
    block_pat = re.compile(
        r'<([a-zA-Z0-9]+)[^>]*?class=(["\'])[^"\']*news-list[^"\']*\2[^>]*>(.*?)</\1>',
        re.DOTALL | re.IGNORECASE)

    link_pat = re.compile(r'<a\s+[^>]*?href=(["\'])([^"\']+)\1[^>]*>(.*?)</a>',
                          re.DOTALL | re.IGNORECASE)

    base = "http://www.81.cn"
    out = []
    for _tag, _q, block_html in block_pat.findall(text):
        for _qq, href, inner in link_pat.findall(block_html):
            title = _strip_tags(inner)
            if len(title) < 8:
                continue
            if href.startswith("/"):
                full = base + href
            elif not href.startswith("http"):
                full = urllib.parse.urljoin(url, href)
            else:
                full = href
            out.append({
                "title": title,
                "url": full,
                "desc": "",
                "published": "",
            })
    return out


# ===== 统一入口 =====

_SITE_FUNCS = {
    "中国政府网": fetch_gov,
    "央视网": fetch_cctv,
    "新华网": fetch_xinhua,
    "中国军网": fetch_81,
}


def fetch_site(name, limit, timeout):
    """抓取单个权威网站，返回统一格式的记录数组。"""
    if name not in _SITE_FUNCS:
        raise Exception(f"未知权威网站: {name}")

    time.sleep(1)  # 每次真实请求之间暂停 1 秒
    raw = _SITE_FUNCS[name](timeout)

    # 去重 + 编号 + 截断
    raw = _dedupe_by_url(raw)
    out = []
    for i, r in enumerate(raw[:limit], start=1):
        out.append({
            "rank": i,
            "title": r["title"],
            "url": r["url"],
            "heat": None,
            "desc": r["desc"],
            "published": r.get("published", ""),
        })
    return out
