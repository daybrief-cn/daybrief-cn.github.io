"""榜单变化计算：快照保存 + 对比上一次名次 + 已上榜天数。
只处理五个平台的榜单（抖音/微博/知乎/B站/百度），权威网站榜单不对比。
"""

import datetime
import json
import os


def _load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_snapshot(raw_dir, date_str, run_time_hhmm, platforms, keep_days=3):
    """保存本次榜单快照。
    platforms: {平台名: [ {rank, title, url}, ... ]}
    返回写入的文件路径。
    """
    snap_folder = os.path.join(raw_dir, date_str, "快照")
    os.makedirs(snap_folder, exist_ok=True)

    out = {"date": date_str, "run_time": run_time_hhmm, "platforms": {}}
    for name, items in platforms.items():
        out["platforms"][name] = [
            {"rank": it.get("rank"), "title": it.get("title", ""),
             "url": it.get("url", "")}
            for it in items
        ]

    path = os.path.join(snap_folder, run_time_hhmm + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # 同日期快照文件夹超过 keep_days * 3 ≈ 最多 9 个文件（假设 3 天 × 3 次/天）？
    # 用户没提清理快照，这里就不清理了，raw 目录整体由 cleanup_old_data 管
    return path


def _snapshot_equals(snap_platforms, cur_platforms):
    """判断快照 platforms 和本次 cur_platforms 是否完全相同。
    平台名单相同、每个平台条数相同、每条 rank/title/url 按顺序相同 → True。"""
    if set(snap_platforms.keys()) != set(cur_platforms.keys()):
        return False
    for name in cur_platforms:
        s_items = snap_platforms.get(name, [])
        c_items = cur_platforms[name]
        if len(s_items) != len(c_items):
            return False
        for s, c in zip(s_items, c_items):
            if (s.get("rank") != c.get("rank")
                    or (s.get("title") or "") != (c.get("title") or "")
                    or (s.get("url") or "") != (c.get("url") or "")):
                return False
    return True


def _find_previous_snapshot(raw_dir, date_str, run_time_hhmm, platforms=None):
    """找"上一次的快照"。
    先收集候选（从新到旧）：
      当天"快照"文件夹里文件名 < run_time_hhmm 的全部；
      再往前最多 29 天，每天"快照"文件夹里的全部快照（每天内部从新到旧）。
    然后从新到旧逐个加载跳过和本次 platforms 完全相同的，
    第一个不一样的才是"上一次快照"。全部相同或没候选时返回 None。
    platforms 传 None 时不做相同判断，返回第一个候选（兼容旧调用）。
    """
    # 收集候选路径 + 时间戳（用于排序）
    candidates = []

    # 1) 当天
    today_folder = os.path.join(raw_dir, date_str, "快照")
    if os.path.isdir(today_folder):
        for fn in os.listdir(today_folder):
            if fn.endswith(".json") and not fn.startswith("~"):
                hhmm = fn[:-5]
                if hhmm < run_time_hhmm:
                    candidates.append((hhmm, os.path.join(today_folder, fn)))

    # 2) 更早日期（往前最多 29 天）
    today = datetime.date.fromisoformat(date_str)
    for offset in range(1, 30):
        d = today - datetime.timedelta(days=offset)
        ds = d.isoformat()
        folder = os.path.join(raw_dir, ds, "快照")
        if not os.path.isdir(folder):
            continue
        for fn in os.listdir(folder):
            if fn.endswith(".json") and not fn.startswith("~"):
                hhmm = fn[:-5]
                candidates.append((hhmm, os.path.join(folder, fn)))

    if not candidates:
        return None

    # 从新到旧排序（日期文件夹靠后 offset 已经让"更近的日期"排前面，
    # 同日期内部的 hhmm 也要从大到小排）
    # 为了正确跨日期排序，用文件修改时间更稳
    candidates.sort(key=lambda p: os.path.getmtime(p[1]), reverse=True)

    if platforms is None:
        return candidates[0][1]

    # 逐个加载，跳过完全相同的
    for _, path in candidates:
        try:
            snap = _load_json(path)
        except Exception:
            continue
        snap_platforms = snap.get("platforms", {})
        if not _snapshot_equals(snap_platforms, platforms):
            return path

    return None


def _same_news(a, b):
    """判断是不是同一条新闻：url 相同优先；url 都空时比标题。"""
    a_url = (a.get("url") or "").strip()
    b_url = (b.get("url") or "").strip()
    if a_url and b_url:
        return a_url == b_url
    a_title = (a.get("title") or "").strip()
    b_title = (b.get("title") or "").strip()
    return bool(a_title) and a_title == b_title


def _days_on_list(raw_dir, date_str, run_time_hhmm, platform, entry, keep_days=3):
    """遍历保留的日期快照文件夹，统计这条新闻出现了几天（同一天出现多次只算 1 天）。"""
    today = datetime.date.fromisoformat(date_str)
    seen_dates = set()  # 当天 + keep_days-1 天
    for offset in range(keep_days):
        ds = (today - datetime.timedelta(days=offset)).isoformat()
        seen_dates.add(ds)

    present_days = set()
    for ds in seen_dates:
        folder = os.path.join(raw_dir, ds, "快照")
        if not os.path.isdir(folder):
            continue
        files = [fn for fn in os.listdir(folder) if fn.endswith(".json")]
        for fn in files:
            try:
                snap = _load_json(os.path.join(folder, fn))
            except Exception:
                continue
            items = (snap.get("platforms") or {}).get(platform, [])
            for it in items:
                if _same_news(it, entry):
                    present_days.add(ds)
                    break
            # 当天只考虑 run_time_hhmm 这次和更早的快照——但已上榜天数是累积，
            # 所以即使 run_time_hhmm 还没存（我们在 save_snapshot 之前调用 compute），
            # 这里统计的是"截至目前为止"的天数。本次还没存的 run_time 不计入，
            # 因为要等 save 完才会存在。
    return len(present_days)


def compute_trends(raw_dir, date_str, run_time_hhmm, platforms):
    """计算五个平台榜单的变化。
    返回 dict:
        {"has_previous": bool,  # 是否找到了上一次快照
         "platforms": {平台名: [ {"trend": str, "delta": int, "days": int}, ... ]}}
    trend: "新" / "上升" / "下降" / "持平"
    首次运行（没有上一次快照）时 has_previous=False，调用方可以选择不加字段。
    """
    result = {}
    prev_path = _find_previous_snapshot(raw_dir, date_str, run_time_hhmm, platforms)

    prev = None
    if prev_path and os.path.isfile(prev_path):
        try:
            prev = _load_json(prev_path)
        except Exception:
            prev = None

    has_previous = prev is not None
    prev_platforms = prev.get("platforms", {}) if prev else {}

    for platform, items in platforms.items():
        prev_items = prev_platforms.get(platform, []) if prev else []

        # 构建 prev 的查找表
        prev_lookup = {}  # 用 url 做 key（优先）、title 做 fallback
        for pi in prev_items:
            p_url = (pi.get("url") or "").strip()
            p_title = (pi.get("title") or "").strip()
            if p_url:
                prev_lookup[("url", p_url)] = pi
            if p_title and not p_url:
                prev_lookup[("title", p_title)] = pi

        entry_trends = []
        for cur in items:
            cur_url = (cur.get("url") or "").strip()
            cur_title = (cur.get("title") or "").strip()
            cur_rank = cur.get("rank")

            match = None
            if cur_url:
                match = prev_lookup.get(("url", cur_url))
            if match is None and cur_title:
                match = prev_lookup.get(("title", cur_title))

            if match is None:
                t = "新"
                delta = 0
            else:
                prev_rank = match.get("rank")
                if prev_rank is None or cur_rank is None:
                    t = "新"
                    delta = 0
                elif cur_rank < prev_rank:  # rank 数字变小 = 名次上升
                    t = "上升"
                    delta = prev_rank - cur_rank
                elif cur_rank > prev_rank:
                    t = "下降"
                    delta = cur_rank - prev_rank
                else:
                    t = "持平"
                    delta = 0

            days = _days_on_list(raw_dir, date_str, run_time_hhmm, platform, cur)
            entry_trends.append({"trend": t, "delta": delta, "days": days})

        result[platform] = entry_trends

    return {"has_previous": has_previous, "platforms": result}
