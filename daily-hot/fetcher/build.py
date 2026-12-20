"""把 raw/ 里的抓取结果整理成网页能用的 day/YYYY-MM-DD.json。"""

import datetime
import json
import os
import re
import shutil
from identity import source_id, canonical, digest
from collections import OrderedDict


def _load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _day_diff(date_str, published):
    """返回 published 距离 date_str 的天数差。published 解析不了返回 None。"""
    if not published:
        return None
    try:
        base = datetime.date.fromisoformat(date_str)
        # 尝试多种格式
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y年%m月%d日"):
            try:
                d = datetime.datetime.strptime(published.strip(), fmt).date()
                return (base - d).days
            except ValueError:
                continue
        # 含时分秒
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                d = datetime.datetime.strptime(published.strip(), fmt).date()
                return (base - d).days
            except ValueError:
                continue
        return None
    except Exception:
        return None


# ===== 4. 读取原始内容（不混入旧日报） =====

def load_raw(source_name, kind, date_str):
    """读 raw/date_str/source_name.json。不使用前一天结果。"""
    here = os.path.dirname(__file__)
    raw_root = os.path.join(here, "output", "raw")
    for back in range(1):
        try:
            d = (datetime.date.fromisoformat(date_str) - datetime.timedelta(days=back)).isoformat()
        except Exception:
            break
        folder = os.path.join(raw_root, d)
        path = os.path.join(folder, source_name + ".json")
        if not os.path.isfile(path):
            continue
        try:
            data = _load_json(path)
        except Exception:
            continue
        if data.get("ok") and isinstance(data.get("items"), list) and data["items"]:
            return {"items": data["items"], "used_date": d}
    return {"items": [], "used_date": None}


def load_articles(site_name, date_str):
    """读 raw/date_str/site_name_正文.json。仅使用当天原始结果。
    返回 dict: {url: paragraphs_string}（只含 ok=true 的）。"""
    here = os.path.dirname(__file__)
    raw_root = os.path.join(here, "output", "raw")
    for back in range(1):
        try:
            d = (datetime.date.fromisoformat(date_str) - datetime.timedelta(days=back)).isoformat()
        except Exception:
            break
        folder = os.path.join(raw_root, d)
        path = os.path.join(folder, site_name + "_正文.json")
        if not os.path.isfile(path):
            continue
        try:
            data = _load_json(path)
        except Exception:
            continue
        records = data.get("records", [])
        if not isinstance(records, list):
            continue
        out = {}
        for r in records:
            if r.get("ok") and r.get("url"):
                paras = r.get("paragraphs", [])
                if paras:
                    out[r["url"]] = "\n\n".join(paras)
        if out:
            return out
    return {}


# ===== 5. 生成 boards =====

def _build_boards(cfg, raw_root_info):
    board_limit = cfg["board_limit"]
    sources_order = list(cfg["platform_routes"].keys()) + cfg["site_list"]
    boards = OrderedDict()
    for name in sources_order:
        info = raw_root_info.get(name, {"items": [], "used_date": None})
        arr = []
        for it in info["items"][:board_limit]:
            arr.append({
                "rank": it.get("rank") or (info["items"].index(it) + 1),
                "title": it.get("title", ""),
                "url": it.get("url", ""),
            })
        boards[name] = arr
    return boards


# ===== 6+7. 生成并分类新闻 =====

_EN_KW_RE_CACHE = {}


def _kw_hit(text, kw):
    """单个关键词在 text 里是否命中。
    英文关键词（纯英文字母）必须单词边界匹配；中文关键词直接子串匹配。
    """
    if not text or not kw:
        return False
    # 判断是否纯英文字母（中文关键词不可能 isalpha 全部 True 因为有汉字）
    if kw.isalpha() and kw.isascii():
        key = kw.lower()
        if key not in _EN_KW_RE_CACHE:
            _EN_KW_RE_CACHE[key] = re.compile(
                r"(?<![A-Za-z])" + re.escape(key) + r"(?![A-Za-z])", re.IGNORECASE)
        return bool(_EN_KW_RE_CACHE[key].search(text))
    else:
        return kw.lower() in text.lower()


def _has_kw(text, kws):
    if not text or not kws:
        return False
    return any(_kw_hit(text, k) for k in kws)


# 第二步（desc-only）时排除这三个太泛的词
_DESC_BLACKLIST = {"公司", "企业", "行业"}


def _classify(title, desc, rules, sources=None):
    """三步分类：
    1. 标题 → 按 order 顺序查关键词
    2. desc（排除公司/企业/行业）→ 按 order 顺序查关键词
    3. 都没命中且来源是权威网站 → 按来源归类
    4. 以上都没命中 → 社会热点
    """
    order = rules["order"]
    kw_all = rules["rules"]

    # Narrow headline rules prevent secondary details from overriding the main subject.
    if re.search(r"流感季|疾病防控|防护指南|就医指南|食品安全|寒潮预警|气象预警|降雪预警", title):
        return "社会热点"
    if re.search(r"中央宣讲团|中央全会|五中全会|中央经济工作会议", title):
        return "时政大事"
    if re.search(r"救灾|地震灾区|震区|电力负荷|机场正式通航|抗震救灾|气象局|气象高质量发展|天气预警|消协|消费纠纷", title):
        return "社会热点"
    if re.search(r"社融|工业增加值|养老金|产业.{0,8}(总规模|规模)", title):
        return "财经"
    if re.match(r"^(杭州|浙江|温州|绍兴|宁波|金华|嘉兴|台州|衢州|湖州|舟山).{0,12}(推进|举办|启动|发布|开通)", title):
        return "浙江本地"

    # 第一步：标题
    for cat in order:
        if _has_kw(title, kw_all.get(cat, [])):
            return cat

    # 第二步：desc（先去掉黑名单词）
    desc_clean = desc or ""
    for w in _DESC_BLACKLIST:
        desc_clean = desc_clean.replace(w, "")
    if desc_clean:
        for cat in order:
            if _has_kw(desc_clean, kw_all.get(cat, [])):
                return cat

    # 第三步：权威网站来源归类
    site_to_cat = {
        "中国军网": "军事",
        "中国政府网": "国家政策",
        "新华网": "时政大事",
        "央视网": "时政大事",
    }
    if re.search(r"中央宣讲团|中央全会|五中全会|中央经济工作会议", desc_clean):
        return "时政大事"
    if sources:
        for s in sources:
            cat = site_to_cat.get(s.get("platform"))
            if cat:
                return cat

    return "社会热点"


def _classify_sub(title, desc, category, rules):
    subs = rules["subs"].get(category, {})
    if not subs:
        return None
    text = (title or "") + " " + (desc or "")
    for sub_name, kws in subs.items():
        if not kws:
            continue  # 不设关键词的子栏目不自动归类
        if _has_kw(text, kws):
            return sub_name
    return None


_CATEGORY_TO_SUBS = {
    "浙江本地": "浙江本地",
    "军事": "军事",
    "科技与AI": "科技与AI",
    "财经": "财经",
    "娱乐": "娱乐",
    "国家政策": "国家政策",
    "时政大事": "时政大事",
    "社会热点": "社会热点",
}


def _normalize_title(s):
    s = s.strip()
    if s.startswith("#") and s.endswith("#") and len(s) >= 2:
        s = s[1:-1]
    return s.strip()


_PUNCT_RE = re.compile(r"[^\w\u4e00-\u9fff]+")


def _event_key(title):
    s = _normalize_title(title)
    s = s.lower()
    s = _PUNCT_RE.sub("", s)
    return s


def _build_items(cfg, rules, raw_items, date_str, articles_info):
    """raw_items 是 dict: source_name -> {items, kind, used_date}。
    articles_info 是 dict: site_name -> {url: paragraphs_string}。"""
    platform_routes = cfg["platform_routes"]
    platform_order = list(platform_routes.keys())
    site_list = cfg["site_list"]
    site_limit = cfg["site_item_limit"]
    platform_limit = cfg["platform_item_limit"]
    site_max_age = cfg["site_max_age_days"]

    # 每个平台的全部原始记录里的最大热度（用于比例换算）
    platform_max = _compute_platform_max(cfg, raw_items)

    # 收集候选：每条带 platform / rank / title / url / heat / desc / published / kind
    candidates = []

    for name in platform_order:
        info = raw_items.get(name, {"items": [], "kind": "platform"})
        for it in info["items"][:platform_limit]:
            candidates.append({
                "platform": name,
                "kind": "platform",
                "rank": it["rank"],
                "title": it.get("title", ""),
                "url": it.get("url", ""),
                "heat": it.get("heat"),
                "desc": it.get("desc", ""),
                "published": "",
            })

    for idx, name in enumerate(site_list, start=1):
        info = raw_items.get(name, {"items": [], "kind": "site"})
        picked = 0
        for it in info["items"]:
            if picked >= site_limit:
                break
            # 年龄过滤
            pub = it.get("published") or ""
            diff = _day_diff(date_str, pub)
            if diff is not None and (diff < 0 or diff > site_max_age):
                continue
            candidates.append({
                "platform": name,
                "kind": "site",
                "rank": it["rank"],
                "title": it.get("title", ""),
                "url": it.get("url", ""),
                "heat": None,
                "desc": it.get("desc", ""),
                "published": pub,
                "_site_idx": idx,
            })
            picked += 1

    # 合并同一个事件
    merged = OrderedDict()  # key -> 主条目
    for c in candidates:
        c["title"] = _normalize_title(c["title"])
        key = _event_key(c["title"])
        if not key or not canonical(c["url"]):
            continue
        if key not in merged:
            merged[key] = {
                "title": c["title"],
                "_main": c,
                "sources": [{"platform": c["platform"], "rank": c["rank"], "url": c["url"], "heat": c["heat"], "desc": c["desc"], "published": c.get("published", "")}],
                "heat": c["heat"] if c["kind"] == "platform" else None,
                "desc": c["desc"],
                "kind": c["kind"],
            }
        else:
            exist = merged[key]
            if c["kind"] == "platform":
                exist["kind"] = "platform"
                exist["heat"] = c["heat"]
            exist["sources"].append({"platform": c["platform"], "rank": c["rank"], "url": c["url"], "heat": c["heat"], "desc": c["desc"], "published": c.get("published", "")})

    # 生成 id / 分类 / sub / 计算最终热度
    out = []
    seen_ids = set()
    for idx, (key, m) in enumerate(merged.items(), start=1):
        main = m["_main"]
        nid = source_id(main, m["title"])
        if nid in seen_ids:
            nid += "-" + digest(m["title"])
        seen_ids.add(nid)

        # 分类
        category = _classify(m["title"], m["desc"], rules, m["sources"])
        sub = _classify_sub(m["title"], m["desc"], category, rules)

        # 热度（第 8 步：platform 来源按比例换算取最大值，只有权威来源则不写 heat）
        heat_val = _final_heat(m["sources"], cfg, main["kind"], platform_max)

        item = {
            "id": nid,
            "category": category,
            "title": m["title"],
            "summary": "",
            "sources": m["sources"],
        }
        if sub:
            item["sub"] = sub
        if heat_val is not None:
            item["heat"] = heat_val

        # 填 content：有权威网站来源且正文抓取成功
        site_set = set(site_list)
        for src in m["sources"]:
            p = src["platform"]
            if p not in site_set:
                continue
            url = src.get("url", "")
            if not url:
                continue
            site_arts = articles_info.get(p, {})
            if url in site_arts:
                item["content"] = site_arts[url]
                item["content_url"] = url
                break  # 第一个匹配的就够了

        out.append(item)

    # P5：分类内排序 + 每类截断到 category_item_limit 条
    cat_limit = cfg.get("category_item_limit", 10)
    site_names = set(site_list)  # 权威网站名集合
    bucket = {}
    for it in out:
        bucket.setdefault(it["category"], []).append(it)

    def _cat_sort_key(it):
        # 有权威来源 → 0；无 → 1。组内按 heat 降序（None 排最后）
        has_site = any(s.get("platform") in site_names for s in it.get("sources", []))
        h = it.get("heat")
        heat_key = 0 if (h is not None and isinstance(h, (int, float))) else 1
        heat_val = -h if (h is not None and isinstance(h, (int, float))) else 0
        return (0 if has_site else 1, heat_key, heat_val)

    pruned = []
    for cat, arr in bucket.items():
        arr.sort(key=_cat_sort_key)
        # Keep eligible reporting for editorial selection even when a category is busy.
        reported = [item for item in arr if _cat_sort_key(item)[0] == 0]
        pruned.extend(reported)
        pruned.extend(item for item in arr[:cat_limit] if _cat_sort_key(item)[0] != 0)
    return pruned


# ===== 8. 计算热度 =====

def _compute_platform_max(cfg, raw_info):
    """对每个平台，找出它全部原始记录里最大的数字热度。"""
    platform_max = {}
    for name in cfg["platform_routes"]:
        info = raw_info.get(name, {"items": []})
        mx = 0
        for it in info["items"]:
            h = it.get("heat")
            if isinstance(h, (int, float)) and h > mx:
                mx = h
        platform_max[name] = mx
    return platform_max


def _final_heat(sources, cfg, overall_kind, platform_max):
    """返回最终热度数字或 None（只有权威网站来源）。

    新规则：比例 * heat_scale * heat_weight - rank。
    - heat 是 >0 数字且 platform_max > 0 时：ratio = heat / platform_max
    - 其他情况：ratio = (board_limit + 1 - rank) / board_limit
    """
    if overall_kind != "platform":
        return None  # 只有权威来源时不写 heat
    board_limit = cfg["board_limit"]
    heat_scale = cfg["heat_scale"]
    weights = cfg["heat_weight"]
    routes = cfg["platform_routes"]

    best = 0
    for src in sources:
        p = src["platform"]
        if p not in routes:
            continue  # 权威来源不参与换算
        w = weights.get(p, 1.0)
        rank = src.get("rank") or 999
        raw_heat = src.get("heat")
        pmax = platform_max.get(p, 0)

        if raw_heat is not None and isinstance(raw_heat, (int, float)) and raw_heat > 0 and pmax > 0:
            ratio = raw_heat / pmax
        else:
            ratio = (board_limit + 1 - rank) / board_limit

        val = ratio * heat_scale * w - rank
        if val > best:
            best = val
    return int(best) if best > 0 else None


# ===== 主入口 =====

def build(date_str):
    here = os.path.dirname(__file__)
    cfg = _load_json(os.path.join(here, "config.json"))
    rules = _load_json(os.path.join(here, "rules.json"))

    platform_names = list(cfg["platform_routes"].keys())
    site_names = cfg["site_list"]
    all_names = platform_names + site_names

    raw_root = os.path.join(here, "output", "raw")

    raw_info = {}  # name -> {items, kind, used_date, status}
    report = {}

    for name in platform_names:
        res = load_raw(name, "platform", date_str)
        raw_info[name] = {"items": res["items"], "kind": "platform"}
        if res["used_date"] is None:
            report[name] = "没有数据"
        elif res["used_date"] == date_str:
            report[name] = "正常"
        else:
            report[name] = f"失败后用了 {res['used_date']} 的旧数据"

    for name in site_names:
        res = load_raw(name, "site", date_str)
        raw_info[name] = {"items": res["items"], "kind": "site"}
        if res["used_date"] is None:
            report[name] = "没有数据"
        elif res["used_date"] == date_str:
            report[name] = "正常"
        else:
            report[name] = f"失败后用了 {res['used_date']} 的旧数据"

    # 加载正文（四个权威网站）
    articles_info = {}
    for name in site_names:
        articles_info[name] = load_articles(name, date_str)

    boards = _build_boards(cfg, raw_info)
    items = _build_items(cfg, rules, raw_info, date_str, articles_info)

    result = {
        "date": date_str,
        "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "items": items,
        "boards": boards,
    }
    return result, report


def check(result):
    """返回 (ok, messages)。"""
    cats = {"浙江本地", "军事", "科技与AI", "财经", "娱乐", "国家政策", "时政大事", "社会热点"}
    msgs = []
    ids = set()
    # boards 正好九个键（5 平台 + 4 网站）
    if len(result["boards"]) != 9:
        msgs.append(f"boards 键数不对: {len(result['boards'])}（应 9）")
    for it in result["items"]:
        if it["category"] not in cats:
            msgs.append(f"分类不在 8 类里: {it['id']} {it['category']}")
        if it["id"] in ids:
            msgs.append(f"id 重复: {it['id']}")
        ids.add(it["id"])
        if not it.get("sources"):
            msgs.append(f"无来源: {it['id']}")
        for s in it.get("sources", []):
            if not s.get("url"):
                msgs.append(f"来源 url 为空: {it['id']} -> {s['platform']}")
    return (len(msgs) == 0, msgs)


def write_day(result, date_str):
    here = os.path.dirname(__file__)
    out_dir = os.path.join(here, "output", "day")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, date_str + ".json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return out_path


def write_report(report, date_str):
    here = os.path.dirname(__file__)
    out_dir = os.path.join(here, "output", "day")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, date_str + "_report.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return out_path


def publish(result, date_str):
    """复制到 data/YYYY-MM-DD.json，更新 data/index.json，同时发布配图到 data/img/。"""
    here = os.path.dirname(__file__)
    data_dir = os.path.abspath(os.path.join(here, "..", "data"))
    os.makedirs(data_dir, exist_ok=True)

    # 配图目录
    raw_img_dir = os.path.join(here, "output", "raw", date_str, "图片")
    img_pub_dir = os.path.join(data_dir, "img")
    os.makedirs(img_pub_dir, exist_ok=True)

    # 为每条带 related_image 的新闻复制配图
    for it in result.get("items", []):
        related_img = it.get("related_image") or ""
        if not related_img:
            continue
        src_path = os.path.join(raw_img_dir, related_img)
        if not os.path.isfile(src_path):
            continue
        # 构造发布文件名：date-id.ext
        dot = related_img.rfind(".")
        ext = related_img[dot:] if dot >= 0 else ".jpg"
        pub_name = date_str + "-" + (it.get("id") or "") + ext
        dst_path = os.path.join(img_pub_dir, pub_name)
        try:
            shutil.copyfile(src_path, dst_path)
            it["image"] = "data/img/" + pub_name
        except Exception:
            pass

    # 写 data/YYYY-MM-DD.json
    day_file = os.path.join(data_dir, date_str + ".json")
    with open(day_file, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    # 更新 data/index.json
    index_path = os.path.join(data_dir, "index.json")
    if os.path.isfile(index_path):
        idx = _load_json(index_path)
    else:
        idx = {"days": []}
    days = idx.setdefault("days", [])
    if date_str not in days:
        days.insert(0, date_str)
    # 只保留数据文件确实存在的日期（防止 days 里列着已被删除的日期）
    days[:] = [d for d in days
               if _DATE_NAME_RE.match(d)
               and os.path.isfile(os.path.join(data_dir, d + ".json"))]
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False, indent=2)
    return day_file


# ===== 9. 清理旧数据 =====

_DATE_NAME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATE_FILE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json$")


def cleanup_old_data(today_str, keep_days):
    """删除早于 today_str 前 keep_days-1 天的旧数据。
    返回 (删除的文件数, 删除的文件夹数) 两个整数。
    只处理 data/、raw/、day/ 三类，名字严格匹配日期格式。
    """
    import datetime as _dt

    if keep_days < 1:
        keep_days = 1

    today = _dt.date.fromisoformat(today_str)
    cutoff = today - _dt.timedelta(days=keep_days - 1)  # cutoff 当天及之后保留

    here = os.path.dirname(__file__)
    data_dir = os.path.abspath(os.path.join(here, "..", "data"))
    raw_root = os.path.join(here, "output", "raw")
    day_root = os.path.join(here, "output", "day")

    removed_files = 0
    removed_dirs = 0

    def _delete_dir(path):
        nonlocal removed_dirs
        try:
            for root, dirs, files in os.walk(path, topdown=False):
                for fn in files:
                    try: os.remove(os.path.join(root, fn))
                    except: pass
                for dn in dirs:
                    try: os.rmdir(os.path.join(root, dn))
                    except: pass
            try:
                os.rmdir(path)
                removed_dirs += 1
                return True
            except:
                return False
        except Exception:
            return False

    # 1) data/*.json（只删日期文件，保留 index.json 等）
    if os.path.isdir(data_dir):
        for fn in os.listdir(data_dir):
            m = _DATE_FILE_RE.match(fn)
            if not m:
                continue
            d = _dt.date.fromisoformat(m.group(1))
            if d < cutoff:
                fp = os.path.join(data_dir, fn)
                try:
                    os.remove(fp)
                    removed_files += 1
                except Exception:
                    pass

    # 2) raw/ 下的日期文件夹
    if os.path.isdir(raw_root):
        for name in os.listdir(raw_root):
            if not _DATE_NAME_RE.match(name):
                continue
            try:
                d = _dt.date.fromisoformat(name)
            except Exception:
                continue
            if d < cutoff:
                _delete_dir(os.path.join(raw_root, name))

    # 3) day/ 下的日期文件夹
    if os.path.isdir(day_root):
        for name in os.listdir(day_root):
            if not _DATE_NAME_RE.match(name):
                continue
            try:
                d = _dt.date.fromisoformat(name)
            except Exception:
                continue
            if d < cutoff:
                _delete_dir(os.path.join(day_root, name))

    # 4) data/img/ 里的日期前缀配图（删日期 < cutoff 的文件）
    img_dir = os.path.join(data_dir, "img")
    if os.path.isdir(img_dir):
        for fn in os.listdir(img_dir):
            m = _DATE_NAME_RE.match(fn.split("-")[0])
            if not m:
                continue
            try:
                d = _dt.date.fromisoformat(m.group(0))
            except Exception:
                continue
            if d < cutoff:
                fp = os.path.join(img_dir, fn)
                try:
                    os.remove(fp)
                    removed_files += 1
                except Exception:
                    pass

    return removed_files, removed_dirs
