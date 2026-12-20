"""给只有标题的新闻补充权威网站报道（Python 标准库）。

用法（在 main.py 里被调用）：
    result, report = build(date_str)
    from enrich import enrich_items
    result = enrich_items(result, date_str, cfg)   # cfg 里要有 enrich_* 字段
"""

import datetime
from identity import compatible
import html as html_mod
import json
import os
import re
import time
import urllib.parse
import urllib.request
import urllib.error

from articles import (fetch_article as _fetch_article,
                     _http_get as _articles_http_get,
                     _http_get_bytes as _articles_http_get_bytes,
                     _find_body_image,
                     _image_size as _articles_image_size,
                     _trim_to_limit)


_UA_CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0 Safari/537.36")


# ===== Bing 搜索结果解析 =====

def _bing_search(title, timeout=12):
    """用 Bing 搜标题，返回前十条结果的 [{title, url}]。
    空结果自动重试 3 次，每次间隔 3 秒；都空才返回 []。"""
    q = urllib.parse.quote(title)
    url = f"https://cn.bing.com/search?q={q}"

    for attempt in range(3):
        if attempt > 0:
            time.sleep(3)
        try:
            body = _articles_http_get(url, timeout)
        except Exception as e:
            print(f"  [Bing] 请求失败(第{attempt+1}次): {e}")
            continue

        results = []
        li_pat = re.compile(r'<li\s+class="b_algo"[^>]*>(.*?)</li>',
                            re.IGNORECASE | re.DOTALL)
        h2_pat = re.compile(r'<h2[^>]*>(.*?)</h2>', re.IGNORECASE | re.DOTALL)
        a_pat = re.compile(
            r'<a\b[^>]*\bhref=(["\'])([^"\']+)\1[^>]*>(.*?)</a>',
            re.IGNORECASE | re.DOTALL)

        for li_m in li_pat.finditer(body):
            li_inner = li_m.group(1)
            h2_m = h2_pat.search(li_inner)
            if not h2_m:
                continue
            h2_inner = h2_m.group(1)
            a_m = a_pat.search(h2_inner)
            if not a_m:
                continue
            href = a_m.group(2)
            a_text_raw = a_m.group(3)
            a_text = re.sub(r'<[^>]+>', '', a_text_raw)
            a_text = html_mod.unescape(a_text).strip()
            if href and a_text:
                results.append({"title": a_text, "url": href})
        if results:
            return results
        print(f"  [Bing] 第{attempt+1}次返回空，重试...")
    return []


# ===== 域名匹配 =====

def _domain_of(url):
    try:
        parsed = urllib.parse.urlparse(url)
        netloc = parsed.netloc.lower()
        # 去掉端口号
        if ':' in netloc:
            netloc = netloc.split(':')[0]
        return netloc
    except Exception:
        return ""


def _match_site(url, enrich_sites):
    """url 域名在 enrich_sites 里（子域也算）→ 返回对应的网站名；否则返回 None。"""
    domain = _domain_of(url)
    if not domain:
        return None
    for root, name in enrich_sites.items():
        root_l = root.lower()
        if domain == root_l or domain.endswith("." + root_l):
            return name
    return None


# ===== 视频页面判断 =====

def _is_video(url):
    domain = _domain_of(url)
    if domain.endswith("tv.cctv.com"):
        return True
    upper = url.upper()
    if "VIDE" in upper:
        return True
    return False


# ===== 标题相似度：4 个连续相同字符 =====

def _strip_html(s):
    s = re.sub(r'<[^>]+>', '', s)
    return html_mod.unescape(s).strip()


def _normalize_title(s):
    """去掉所有 HTML 标签、标点、空格、数字；只保留中文字符。
    这样避免年份、比分等数字在无关标题间造成假命中。"""
    s = _strip_html(s)
    out = []
    for ch in s:
        if '\u4e00' <= ch <= '\u9fff':  # 只保留中文字
            out.append(ch)
    return ''.join(out)


def _has_4_same_zh(a, b):
    """两个标题（normalize 后只剩中文）是否有连续 4 个相同中文字。"""
    a = _normalize_title(a)
    b = _normalize_title(b)
    if len(a) < 4 or len(b) < 4:
        return False
    if a == b:
        return True
    if len(a) > len(b):
        a, b = b, a
    for i in range(len(a) - 3):
        chunk = a[i:i + 4]
        if chunk in b:
            return True
    return False


_JS_NOISE_HINTS = ("var ", "function ", "window.", "document.",
                   "typeof ", "=> ", "\nreturn ", "location.")


def _looks_like_js(text):
    low = text[:80].lower()
    return any(h in low for h in _JS_NOISE_HINTS)


# ===== 候选搜索结果列表 =====

def _list_candidates(sresults, news_title, enrich_sites, portal_sites):
    """从 Bing 结果里列出最多候选，按"权威网站优先 + 门户网站其次"的顺序。
    每个候选必须满足：域名在白名单里、有 4+ 连续相同汉字、不是视频页面。
    返回 [{"site_name", "report_title", "url"}]。"""
    out = []

    def _try_domain_map(site_map):
        for r in sresults:
            url = r.get("url", "")
            title = r.get("title", "")
            if _is_video(url):
                continue
            site = _match_site(url, site_map)
            if not site:
                continue
            if not _has_4_same_zh(news_title, title):
                continue
            out.append({"site_name": site, "report_title": title, "url": url})

    _try_domain_map(enrich_sites or {})
    _try_domain_map(portal_sites or {})
    return out


# ===== 主入口 =====

_CACHE_FILENAME = "补充内容.json"


def _load_cache(raw_dir, date_str):
    path = os.path.join(raw_dir, date_str, _CACHE_FILENAME)
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}
    cache = {}
    for rec in data.get("records", []):
        nid = rec.get("id")
        if nid:
            cache[nid] = rec
    return cache


def _save_cache(raw_dir, date_str, records):
    folder = os.path.join(raw_dir, date_str)
    os.makedirs(folder, exist_ok=True)
    out = {"fetched_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "records": records}
    path = os.path.join(folder, _CACHE_FILENAME)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


def enrich_items(result, date_str, cfg):
    """给 result['items'] 里"只有标题"的新闻补充权威网站报道。
    改好的 result 字典返回。
    全程用 try/except 包住，任何异常不往上抛——失败就跳过。
    """
    try:
        enabled = bool(cfg.get("enrich_enabled", False))
        if not enabled:
            return result

        items = result.get("items", [])
        if not items:
            return result

        max_items = int(cfg.get("enrich_max_items", 30))
        delay = float(cfg.get("enrich_delay_sec", 1.5))
        enrich_sites = cfg.get("enrich_sites", {})
        portal_sites = cfg.get("enrich_portal_sites", {})
        min_desc_chars = int(cfg.get("enrich_min_desc_chars", 30))

        here = os.path.dirname(__file__)
        raw_dir = os.path.join(here, cfg.get("raw_dir", "output/raw"))
        cache = _load_cache(raw_dir, date_str)

        # 1) 挑需要补充的新闻：无 content、无 summary、所有来源 desc 都空
        # （纯话题标签 #xxx# 形式、或去掉首尾空格后不足 min_desc_chars 个字，也算空）
        def _desc_effectively_empty(s):
            d = (s.get("desc") or "").strip()
            if not d:
                return True
            # 纯话题标签：#内容# 格式
            if re.match(r'^#[^#]+#$', d):
                return True
            if len(d) < min_desc_chars:
                return True
            return False

        candidates = []
        for it in items:
            if it.get("content") and it["content"].strip():
                continue
            if it.get("summary") and it["summary"].strip():
                continue
            sources = it.get("sources") or []
            all_desc_empty = all(_desc_effectively_empty(s) for s in sources)
            if not all_desc_empty:
                continue
            candidates.append(it)

        # 按热度降序，无热度排最后
        def _h_key(it):
            h = it.get("heat")
            return (0 if (h is not None and isinstance(h, (int, float))) else 1,
                    -(h or 0))
        candidates.sort(key=_h_key)
        candidates = candidates[:max_items]

        # 配图保存文件夹
        img_raw_dir = os.path.join(raw_dir, date_str, "图片")
        os.makedirs(img_raw_dir, exist_ok=True)

        need_search = []
        for it in candidates:
            nid = it.get("id")
            if nid and nid in cache and cache[nid].get("title") == it["title"] and compatible(it["title"], cache[nid].get("report_title", "")):
                rec = cache[nid]
                content = rec.get("content", "")
                if content:
                    it["related_content"] = content
                    it["related_source"] = {
                        "name": rec.get("site_name", ""),
                        "title": rec.get("report_title", ""),
                        "url": rec.get("url", ""),
                    }
                    if cfg.get("enrich_download_images") and rec.get("image"):
                        it["related_image"] = rec["image"]
            else:
                need_search.append(it)

        attempted = len(candidates)
        success = sum(1 for it in candidates
                      if it.get("related_content") and it.get("related_source"))
        records = list(cache.values())
        new_records = []

        def _download_image(news_id, article_html_body, ext_hint=None):
            """从文章网页源代码里找配图并下载。
            过滤条件：文件大小 >= 20KB；宽 >= 500、高 >= 250、宽 > 高；是 JPEG 或 PNG。
            返回 (filename_or_empty, (w,h)_or_None, reason_string)。
            """
            try:
                src = _find_body_image(article_html_body)
            except Exception:
                return ("", None, "找图地址时报错")
            if not src:
                return ("", None, "没有找到合适的图地址")
            try:
                data = _articles_http_get_bytes(src, timeout=15)
            except Exception:
                return ("", None, "下载时报错")
            if len(data) > 3 * 1024 * 1024:
                return ("", None, "超过 3MB")
            if len(data) < 20000:
                return ("", None, f"文件太小({len(data)}字节)")
            size = _articles_image_size(data)
            if not size:
                return ("", None, "读不出尺寸(不是 JPEG/PNG)")
            w, h = size
            if w < 500:
                return ("", size, f"宽度不够({w}<500)")
            if h < 250:
                return ("", size, f"高度不够({h}<250)")
            if w <= h:
                return ("", size, f"宽高方向不对({w}x{h}, 要宽>高)")
            ext = "jpg"
            url_low = src.lower().split("?", 1)[0]
            for e in ("jpg", "jpeg", "png"):
                if url_low.endswith("." + e):
                    ext = e
                    break
            fn = f"{news_id}.{ext}"
            fp = os.path.join(img_raw_dir, fn)
            try:
                with open(fp, "wb") as f:
                    f.write(data)
            except Exception:
                return ("", size, "写入文件失败")
            return (fn, size, "")

        for i, it in enumerate(need_search):
            if i > 0:
                time.sleep(delay)

            nid = it.get("id")
            title = it.get("title", "")
            print(f"  [enrich] 搜索 #{i+1}: {title[:40]}")

            sresults = _bing_search(title, timeout=12)
            if not sresults:
                continue

            picks = _list_candidates(sresults, title, enrich_sites, portal_sites)
            if not picks:
                continue

            done = False
            for picked in picks[:3]:
                if not compatible(title, picked["report_title"]):
                    continue
                try:
                    paras = _fetch_article(picked["site_name"], picked["url"], timeout=12)
                except Exception as e:
                    print(f"    [skip] {picked['site_name']} 正文抓取失败: {e}")
                    continue
                if not paras:
                    continue
                full = "\n\n".join(paras).strip()
                if len(full) < 60:
                    print(f"    [skip] 正文过短 ({len(full)}字)")
                    continue
                if _looks_like_js(full):
                    print(f"    [skip] 正文含明显 JS 代码特征")
                    continue

                # 尝试配图（下载页面源代码 → 找图 → 下载图片）
                saved_img = ""
                saved_size = None
                saved_reason = ""
                try:
                    html_body = _articles_http_get(picked["url"], timeout=12)
                    if cfg.get("enrich_download_images"):
                        saved_img, saved_size, saved_reason = _download_image(nid, html_body)
                except Exception:
                    saved_reason = "下载页面时报错"

                # 写入新闻
                it["related_content"] = full
                it["related_source"] = {
                    "name": picked["site_name"],
                    "title": picked["report_title"],
                    "url": picked["url"],
                }
                if saved_img:
                    it["related_image"] = saved_img

                rec = {
                    "id": nid,
                    "title": title,
                    "site_name": picked["site_name"],
                    "report_title": picked["report_title"],
                    "url": picked["url"],
                    "content": full,
                }
                if saved_img:
                    rec["image"] = saved_img
                new_records.append(rec)
                if saved_img:
                    w, h = saved_size or (0, 0)
                    print(f"    [ok] {picked['site_name']}: {picked['report_title'][:30]}" +
                          f" (配图 ✓ {w}x{h})")
                else:
                    print(f"    [ok] {picked['site_name']}: {picked['report_title'][:30]}" +
                          f" (配图 ✗: {saved_reason})")
                done = True
                break
            if not done:
                continue

        if new_records:
            # 合并并去重（以 id 为 key）
            merged = {r.get("id"): r for r in records}
            for r in new_records:
                merged[r.get("id")] = r
            _save_cache(raw_dir, date_str, list(merged.values()))

        success = sum(1 for it in items
                      if it.get("related_content") and it.get("related_source"))
        not_found = attempted - success
        print(f"补充内容: 需补充 {attempted} 条, 成功 {success} 条, 未找到 {not_found} 条")

    except Exception as e:
        print(f"补充内容失败: {e}")
    return result
