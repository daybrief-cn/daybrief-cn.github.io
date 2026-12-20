"""影响人群标签：对重点分类内的新闻，判断可能影响哪些人群。"""

import datetime
import json
import os
import time

from llm import chat, extract_json
from summarize import _material, _make_groups

_CACHE_FILENAME = "人群标签.json"

_AUDIENCE_LIST = [
    "上班族", "公务员和事业单位人员", "个体户", "企业主", "自由职业者",
    "学生", "家长", "老年人", "租房和购房者", "车主", "农民", "投资者",
]

_SYSTEM = "你是新闻编辑。只输出 JSON 数组，不要输出其他文字。"

_INSTRUCTION = (
    "判断下面每条新闻可能影响或值得哪些人群关注。每条最多选 3 个人群，"
    "只能从给定清单里选。\n"
    "只在材料明确说明某项政策、规定、措施、价格或服务的变化，"
    "会直接影响某个人群的工作、收入、支出、教育、医疗、住房、出行或养老时，才选这个人群。\n"
    "不要因为新闻里的人物属于某个人群就选它。娱乐、体育、明星八卦类新闻一律输出空数组。"
    "找不到明确依据时输出空数组。\n"
    "明星、演员、运动员等人物的个人新闻和八卦，一律输出空数组。\n"
    "公司内部管理、人事调整、企业经营相关的新闻，一律输出空数组。\n"
    "行业趋势、市场预测、统计数据的发布，如果没有直接说明对个人收入、支出、缴费、贷款、税费的影响，输出空数组。\n"
    "'投资者'只在材料明确提到个人投资、理财、股市、基金、黄金等个人投资品种的价格或规则变化时才选；"
    "'车主'只在材料明确提到用车、油价、停车、牌照、交通规则时才选。\n"
    "只输出 JSON 数组，每一项是 {\"id\": 组的id, \"audience\": [\"人群名\", ...]}。"
    f"人群清单：{', '.join(_AUDIENCE_LIST)}。"
)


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
    out = {
        "fetched_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "records": records,
    }
    path = os.path.join(folder, _CACHE_FILENAME)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"  [人群标签] 写缓存失败: {e}")


def tag_audience(result, date_str, cfg):
    try:
        if not cfg.get("ai_audience_enabled", False):
            return
        items = result.get("items", [])
        events = result.get("events") or []
        if not items:
            return

        allowed = cfg.get("ai_audience_categories", [])
        max_chars = int(cfg.get("ai_max_chars", 600))
        timeout = float(cfg.get("ai_timeout_sec", 120))
        batch_size = max(1, int(cfg.get("ai_batch_size", 10)))
        raw_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               cfg.get("raw_dir", "output/raw"))

        cache = _load_cache(raw_dir, date_str)

        groups = _make_groups(items, events)
        for g in groups:
            g["material"] = _material(g["items"], max_chars)
            g["category"] = g["items"][0].get("category", "")
            g["title"] = (g["items"][0].get("title") or "").strip()

        # 候选：分类在允许名单里且有 material
        groups_to_tag = [g for g in groups
                         if g["category"] in allowed and g["material"]]
        # 缓存直接填
        for g in groups_to_tag:
            rec = cache.get(g["key"])
            if rec:
                aud = [a for a in (rec.get("audience") or [])
                       if a in _AUDIENCE_LIST][:3]
                for it in g["items"]:
                    it["audience"] = aud

        todo = [g for g in groups_to_tag if g["key"] not in cache]
        if not todo:
            done = sum(1 for it in items if it.get("audience"))
            print(f"[人群标签] 缓存命中 {len(groups_to_tag)} 组（给 {done} 条新闻）")
            return

        calls = 0
        ok = 0
        for start in range(0, len(todo), batch_size):
            batch = todo[start:start + batch_size]
            lines = []
            for g in batch:
                lines.append(
                    f"【{g['key']}】\n原标题：{g['title']}\n材料：\n{g['material'][:600]}"
                )
            user = _INSTRUCTION + "\n\n" + "\n\n".join(lines)
            if calls > 0:
                time.sleep(1)
            calls += 1
            try:
                text = chat([{"role": "system", "content": _SYSTEM},
                             {"role": "user", "content": user}], timeout)
                arr = extract_json(text)
            except Exception as e:
                print(f"  [人群标签] 本批调用失败: {e}")
                continue
            if not isinstance(arr, list):
                print("  [人群标签] 模型回答不是数组")
                continue
            keys = {g["key"]: g for g in batch}
            for rec in arr:
                if not isinstance(rec, dict):
                    continue
                gid = rec.get("id")
                if gid not in keys:
                    continue
                raw = rec.get("audience") or []
                if not isinstance(raw, list):
                    continue
                aud = [a for a in raw if isinstance(a, str) and a in _AUDIENCE_LIST][:3]
                g = keys[gid]
                for it in g["items"]:
                    it["audience"] = aud
                cache[gid] = {"id": gid, "audience": aud}
                ok += 1
            _save_cache(raw_dir, date_str, list(cache.values()))

        done = sum(1 for it in items if it.get("audience"))
        print(f"[人群标签] 候选 {len(groups_to_tag)} 组，调模型 {calls} 次，"
              f"本次新增 {ok} 组（合计 {done} 条新闻带标签）")
    except Exception as e:
        print(f"人群标签失败: {e}")
