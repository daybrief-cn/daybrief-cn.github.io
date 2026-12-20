"""给有文字材料的新闻生成"一句话摘要"和"正常标题"（调用 DeepSeek 模型）。

用法（在 main.py 里被调用）：
    from summarize import summarize_items
    result = summarize_items(result, date_str, cfg)   # cfg 里要有 ai_* 字段

同一事件的多条新闻算一组，共用同一个标题和摘要。
结果写入每条新闻的 ai_title / ai_summary 两个字段，并缓存到 raw/日期/AI摘要.json。
"""

import datetime
import json
import os
import time

from llm import chat, extract_json

_CACHE_FILENAME = "AI摘要.json"
_MIN_DESC_CHARS = 30

_SYSTEM = ("你是新闻编辑。只根据我给的材料写摘要，不许补充材料里没有的信息，"
           "不许推测。只输出 JSON 数组，不要输出其他文字。")

_INSTRUCTION = ("请为下面每条新闻输出：id（原样返回）、title（不超过 30 个字的客观标题，"
                "去掉感叹号、夸张说法和话题符号；原标题已经客观时保持不变）、"
                "summary（不超过 80 个字，一句话说清发生了什么事，直接陈述事实，"
                "不要出现\"材料\"\"文中\"\"标题\"这类字样；"
                "材料不足以判断发生了什么时，title 和 summary 都输出空字符串）。")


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
        gid = rec.get("id")
        if gid:
            cache[gid] = rec
    return cache


def _save_cache(raw_dir, date_str, records):
    folder = os.path.join(raw_dir, date_str)
    os.makedirs(folder, exist_ok=True)
    out = {"fetched_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "records": records}
    path = os.path.join(folder, _CACHE_FILENAME)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


def _material(group, max_chars):
    """一组新闻的材料：正文 > 摘要 > 补充报道 > 不少于 30 个字的来源介绍。"""
    for key in ("content", "summary", "related_content"):
        for it in group:
            v = (it.get(key) or "").strip()
            if v:
                return v[:max_chars]
    for it in group:
        for s in it.get("sources") or []:
            d = (s.get("desc") or "").strip()
            if len(d) >= _MIN_DESC_CHARS:
                return d[:max_chars]
    return ""


def _make_groups(items, events):
    by_id = {it.get("id"): it for it in items if it.get("id")}
    groups = []
    used = set()
    for ev in events or []:
        ids = [i for i in (ev.get("item_ids") or []) if i in by_id]
        if len(ids) < 2:
            continue
        used.update(ids)
        groups.append({"key": sorted(ids)[0], "items": [by_id[i] for i in ids]})
    for it in items:
        if it.get("id") and it["id"] not in used:
            groups.append({"key": it["id"], "items": [it]})
    return groups


def summarize_items(result, date_str, cfg):
    try:
        if not cfg.get("ai_summary_enabled", False):
            return result
        items = result.get("items", [])
        if not items:
            return result

        batch_size = max(1, int(cfg.get("ai_batch_size", 10)))
        max_chars = int(cfg.get("ai_max_chars", 600))
        timeout = float(cfg.get("ai_timeout_sec", 120))
        raw_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               cfg.get("raw_dir", "output/raw"))
        cache = _load_cache(raw_dir, date_str)

        groups = _make_groups(items, result.get("events") or [])
        for g in groups:
            g["title"] = (g["items"][0].get("title") or "").strip()
            g["material"] = _material(g["items"], max_chars)

        # 1) 缓存命中：直接填
        for g in groups:
            rec = cache.get(g["key"])
            if rec:
                _apply(g["items"], rec.get("title"), rec.get("summary"))

        # 2) 没有缓存的组，合并成批调用模型
        todo = [g for g in groups if g["key"] not in cache and g["material"]]
        no_material = sum(1 for g in groups if not g["material"])

        calls = 0
        ok = 0
        for start in range(0, len(todo), batch_size):
            batch = todo[start:start + batch_size]
            lines = []
            for g in batch:
                lines.append(f"【{g['key']}】\n原标题：{g['title']}\n材料：\n{g['material']}")
            user = _INSTRUCTION + "\n\n" + "\n\n".join(lines)
            if calls > 0:
                time.sleep(1)
            calls += 1
            try:
                text = chat([{"role": "system", "content": _SYSTEM},
                             {"role": "user", "content": user}], timeout)
                arr = extract_json(text)
            except Exception as e:
                print(f"  [AI摘要] 本批调用失败: {e}")
                continue
            if not isinstance(arr, list):
                print("  [AI摘要] 模型回答不是数组，跳过本批")
                continue
            keys = {g["key"]: g for g in batch}
            for rec in arr:
                if not isinstance(rec, dict):
                    continue
                gid = rec.get("id")
                if gid not in keys:
                    continue
                title = str(rec.get("title") or "").strip().strip('"“”')[:60]
                summary = str(rec.get("summary") or "").strip()[:200]
                _apply(keys[gid]["items"], title, summary)
                cache[gid] = {"id": gid, "title": title, "summary": summary}
                ok += 1
            _save_cache(raw_dir, date_str, list(cache.values()))

        done = sum(1 for it in items if (it.get("ai_summary") or "").strip())
        print(f"[AI摘要] 共 {len(groups)} 组，有材料 {len(groups) - no_material} 组，"
              f"无材料跳过 {no_material} 组；调用模型 {calls} 次，"
              f"生成摘要 {done} 条新闻（本次新增 {ok} 组）")
    except Exception as e:
        print(f"AI 摘要失败: {e}")
    return result


def _apply(group_items, title, summary):
    title = (title or "").strip()
    summary = (summary or "").strip()
    for it in group_items:
        if title:
            it["ai_title"] = title
        if summary:
            it["ai_summary"] = summary
