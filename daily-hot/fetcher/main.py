"""每日热点抓取程序入口。

用法：
    python main.py --mock                         # 生成离线演示
    python main.py --skip-platforms               # 只抓 4 个权威网站
    python main.py --build --check                # 整理 + 检查（不发布）
    python main.py --no-fetch --build --check     # 跳过抓取，只用已有 raw 做整理
    python main.py --only 抖音                    # 只抓一个来源（平台或网站）
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
import urllib.request
import urllib.error

from platforms import fetch_platform
from sites import fetch_site
from build import build, check
from articles import fetch_articles as _fetch_articles
from enrich import enrich_items
from trend import compute_trends, save_snapshot
from brief import Usage, OUTPUT, PUBLIC, now, write
from editions import catalog, prepare, publish, completed, validate, shortlist
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def _load_config():
    cfg_path = os.path.join(os.path.dirname(__file__), "config.json")
    with open(cfg_path, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_mock(route):
    mock_dir = os.path.join(os.path.dirname(__file__), "mock")
    path = os.path.join(mock_dir, route + ".json")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"假数据文件不存在: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_result(raw_dir, date_str, source_name, kind, ok, items, error):
    folder = os.path.join(raw_dir, date_str)
    os.makedirs(folder, exist_ok=True)
    out = {
        "source": source_name,
        "kind": kind,
        "fetched_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "ok": bool(ok),
        "error": error if not ok else None,
        "items": items if ok else [],
    }
    out_path = os.path.join(folder, source_name + ".json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


def _local_boards(cfg, routes):
    """Try the in-process board application before the HTTP fallback."""
    from pathlib import Path
    import shutil
    node = shutil.which("node")
    if not node:
        print("[INFO] Node 不可用，跳过本地榜单应用")
        return None
    for attempt in (1, 2):
        try:
            proc = subprocess.run([node, str(Path(__file__).with_name("boards.mjs")),
                                   *routes],
                                  cwd=cfg["api_dir"], capture_output=True, timeout=60,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            answer = proc.stdout.rsplit(b"DAILY_RESULT=",1)[-1].splitlines()[0]
            data = json.loads(answer)
            if proc.returncode == 0 and isinstance(data, dict) and any(data.values()):
                if attempt == 2:
                    print("[RETRY] 本地榜单第 2 次尝试成功")
                return data
            # 有 DAILY_RESULT 但全空：Express 起了但各 route 内部出错
            print(f"[INFO] 本地榜单第 {attempt} 次无可用结果 (exit={proc.returncode})")
        except subprocess.TimeoutExpired:
            print(f"[INFO] 本地榜单第 {attempt} 次超时 (60s)")
        except (OSError, ValueError, IndexError) as e:
            print(f"[INFO] 本地榜单第 {attempt} 次异常: {type(e).__name__}")
        if attempt == 2:
            print("[INFO] 两次尝试均失败，走 HTTP fallback")
            return None
        time.sleep(3)
    return None


def transient_error(error):
    """Recognize temporary transport errors even when a source wraps them."""
    while error is not None:
        if isinstance(error, HTTPError):
            return error.code in {408, 429, 500, 502, 503, 504}
        if isinstance(error, (TimeoutError, ConnectionError)):
            return True
        if isinstance(error, OSError) and error.errno in {-3, 11001, 11002, 10060, 10061}:
            return True
        error = error.__cause__ or (error.reason if isinstance(error, URLError) and isinstance(error.reason, Exception) else None)
    return False


def retry_source(name, fetch, *args):
    for attempt in range(3):
        try:
            return fetch(*args)
        except Exception as error:
            if attempt == 2 or not transient_error(error):
                raise
            print(f"[RETRY] {name}: 第 {attempt + 1} 次失败 ({type(error).__name__})")
            time.sleep((2, 5)[attempt])


def _run_platforms(raw_dir, date_str, cfg, args):
    platform_routes = cfg["platform_routes"]
    api_base = cfg["api_base"]
    limit = cfg["board_limit"]
    timeout = cfg["timeout_seconds"]

    if args.only:
        if args.only not in platform_routes:
            return []
        targets = [(args.only, platform_routes[args.only])]
    else:
        targets = list(platform_routes.items())

    boards_file = os.environ.get("DAILYHOT_BOARDS_FILE")
    if not args.mock and boards_file and Path(boards_file).is_file():
        boards = json.loads(Path(boards_file).read_bytes())
    else:
        boards = _local_boards(cfg, [route for _, route in targets]) if args.ensure_api and not args.mock else None
    results = []
    for name, route in targets:
        try:
            if args.mock:
                raw_data = _load_mock(route)
                items = fetch_platform(name, route, api_base, limit, timeout, raw_data=raw_data)
            else:
                cached = (boards or {}).get(route)
                items = []
                if cached:
                    try:
                        items = fetch_platform(name, route, api_base, limit, timeout, raw_data=cached)
                    except ValueError:
                        print(f"[INFO] {name}: 内置榜单结果不可解析")
                    except Exception as error:
                        print(f"[INFO] {name}: 内置榜单未采用 ({type(error).__name__})")
                if not items:
                    items = retry_source(name, fetch_platform, name, route, api_base, limit, timeout)
            if not items:
                raise ValueError("来源无可用条目")
            _save_result(raw_dir, date_str, name, "platform", True, items, None)
            results.append((name, True, len(items), None))
            print(f"[OK]   {name}: {len(items)} 条")
        except Exception as e:
            _save_result(raw_dir, date_str, name, "platform", False, [], str(e))
            results.append((name, False, 0, str(e)))
            print(f"[FAIL] {name}: {e}")
    return results


def _run_sites(raw_dir, date_str, cfg, args):
    site_list = cfg["site_list"]
    limit = cfg["board_limit"]
    timeout = cfg["timeout_seconds"]

    if args.mock:
        print("假数据模式：跳过权威网站")
        return []

    if args.only:
        if args.only not in site_list:
            return []
        targets = [args.only]
    else:
        targets = site_list

    results = []
    for name in targets:
        try:
            items = retry_source(name, fetch_site, name, limit, timeout)
            if not items:
                raise ValueError("来源无可用条目")
            _save_result(raw_dir, date_str, name, "site", True, items, None)
            results.append((name, True, len(items), None))
            print(f"[OK]   {name}: {len(items)} 条")
        except Exception as e:
            _save_result(raw_dir, date_str, name, "site", False, [], str(e))
            results.append((name, False, 0, str(e)))
            print(f"[FAIL] {name}: {e}")
    return results


def _run_articles(raw_dir, date_str, cfg, items):
    sites = cfg["site_list"]
    groups = {name:[] for name in sites}
    for row in shortlist(items,sites,date_str):
        source = next((s for s in row["sources"] if s["platform"] in groups and s.get("url")),None)
        if source:
            urls = groups[source["platform"]]
            if source["url"] not in urls:
                urls.append(source["url"])

    def fetch_group(name, urls):
        records = _fetch_articles(name,urls,min(12,cfg["timeout_seconds"]),cache_dir=OUTPUT/'reading')
        file = Path(raw_dir)/date_str/(name+"_正文.json")
        old = {}
        if file.is_file():
            try:
                old = {r["url"]:r for r in json.loads(file.read_text(encoding="utf8")).get("records",[])}
            except (OSError, ValueError, KeyError, TypeError):
                pass
        for record in records:
            # A failed refresh must not erase today's usable copy.
            if record["ok"] or not old.get(record["url"],{}).get("ok"):
                old[record["url"]] = record
        write(file,dict(fetched_at=now().strftime("%Y-%m-%d %H:%M"),records=list(old.values())))
        return name,sum(r["ok"] for r in records),len(records)

    with ThreadPoolExecutor(max_workers=max(1,len(sites))) as pool:
        jobs = [pool.submit(fetch_group,name,urls) for name,urls in groups.items() if urls]
        for job in jobs:
            name,ok,total = job.result()
            print(f"[正文] {name}: {ok}/{total}")


def main(usage):
    parser = argparse.ArgumentParser(description="每日热点抓取程序")
    parser.add_argument("--date", default=None, help="日期 YYYY-MM-DD，默认当天")
    parser.add_argument("--mock", action="store_true", help="使用假数据，不联网（仅平台）")
    parser.add_argument("--only", default=None, help="只抓这一个来源（平台或权威网站）")
    parser.add_argument("--skip-platforms", action="store_true", help="跳过五个平台")
    parser.add_argument("--build", action="store_true", help="抓取后执行整理，输出到 output/day/")
    parser.add_argument("--no-fetch", action="store_true", help="跳过抓取，只用已有 raw 做整理")
    parser.add_argument("--check", action="store_true", help="整理后检查结果是否合规")
    parser.add_argument("--publish", action="store_true", help="整理并检查后发布到 data/（带 --build 时才生效）")
    parser.add_argument("--if-needed", action="store_true", help="data 文件夹里已存在当天数据时跳过")
    parser.add_argument("--ensure-api", action="store_true", help="抓取前确保榜单程序在运行")
    parser.add_argument("--no-ai", action="store_true", help="跳过模型摘要")
    parser.add_argument("--edition", choices=("noon","evening"), help="北京时间午间版或晚间版")
    parser.add_argument("--no-enrich", action="store_true", help="跳过补充搜索")
    args = parser.parse_args()
    if args.publish and (args.mock or args.only or not args.build or not args.check):
        parser.error("正式发布须使用 --build --check 且不能使用 --mock 或 --only")
    slot = args.edition or ("evening" if now().hour >= 18 else "noon")
    if args.mock or args.no_fetch:
        args.no_ai = True

    cfg = _load_config()

    date_str = datetime.date.fromisoformat(args.date).isoformat() if args.date else now().date().isoformat()
    if args.publish and (date_str != now().date().isoformat() or args.no_fetch):
        raise ValueError("历史数据只能回放，不能作为当前简报发布")
    if date_str != now().date().isoformat() and not args.no_fetch and not args.mock:
        parser.error("回放历史日期需使用 --no-fetch，避免用当前内容覆盖旧记录")
    if args.publish:
        usage.publishing = True
    if args.if_needed and completed(date_str, slot):
        print("该期已生成")
        return
    if args.publish and slot == "noon" and (completed(date_str, "evening") or (args.if_needed and now().hour>=20)):
        print("晚间版已发布，跳过午间补跑")
        return

    platform_routes = cfg["platform_routes"]
    site_list = cfg["site_list"]

    if args.only:
        if args.only not in platform_routes and args.only not in site_list:
            print(f"[错误] 未知来源: {args.only}")
            print(f"  平台: {', '.join(platform_routes.keys())}")
            print(f"  权威网站: {', '.join(site_list)}")
            sys.exit(1)

    raw_dir = os.path.join(os.path.dirname(__file__), cfg["raw_dir"])

    if args.mock:
        from demo import build_demo
        build_demo()
        return
    print(f"日期: {date_str}")
    if args.no_fetch:
        print("模式: no-fetch（跳过抓取，只用已有原始内容）")
    elif args.mock:
        print("模式: mock（假数据，不联网）")
    else:
        print("模式: 真实网络")
    print("-" * 50)

    results = []

    if not args.no_fetch:
        if not args.skip_platforms and not (args.only and args.only in site_list):
            results.extend(_run_platforms(raw_dir, date_str, cfg, args))
        if not (args.only and args.only in platform_routes):
            results.extend(_run_sites(raw_dir, date_str, cfg, args))

    print("-" * 50)
    ok_count = sum(1 for _, ok, _, _ in results if ok)
    print(f"抓取: {ok_count}/{len(results)} 个来源成功")

    # ===== 榜单变化标注 =====
    trend_data = None
    if cfg.get("trend_enabled", False) and not args.no_fetch and not args.mock:
        try:
            now_hhmm = datetime.datetime.now().strftime("%H%M")
            platforms_for_trend = {}
            for name in platform_routes:
                src = os.path.join(raw_dir, date_str, name + ".json")
                data = None
                if os.path.isfile(src):
                    try:
                        with open(src, "r", encoding="utf-8") as f:
                            data = json.load(f)
                    except Exception:
                        data = None
                items = data.get("items", []) if data and data.get("ok") else []
                platforms_for_trend[name] = [
                    {"rank": it.get("rank"), "title": it.get("title", ""),
                     "url": it.get("url", "")}
                    for it in items
                ]

            trend_data = compute_trends(raw_dir, date_str, now_hhmm,
                                        platforms_for_trend)
            save_snapshot(raw_dir, date_str, now_hhmm, platforms_for_trend)

            has_prev = trend_data.get("has_previous", False)
            if not has_prev:
                print("[榜单变化] 没有上一次快照，跳过标注（首次运行？）")
            else:
                print("-" * 40)
                for name, arr in trend_data.get("platforms", {}).items():
                    n_new = sum(1 for x in arr if x["trend"] == "新")
                    n_up = sum(1 for x in arr if x["trend"] == "上升")
                    n_dn = sum(1 for x in arr if x["trend"] == "下降")
                    n_flat = sum(1 for x in arr if x["trend"] == "持平")
                    print(f"  榜单变化 {name}: 新{n_new} 上{n_up} 下{n_dn} 平{n_flat}")
        except Exception as e:
            print(f"榜单变化计算失败: {e}")
            trend_data = None

    if args.build:
        print("-" * 50)
        print("整理中...")
        result, report = build(date_str)
        if not args.no_fetch:
            _run_articles(raw_dir,date_str,cfg,result['items'])
            result, report = build(date_str)

        # 只为入选的候选补齐材料，榜单标题保留原始来源。
        if cfg.get("enrich_enabled", False) and not args.no_enrich and not args.no_fetch and not args.mock:
            try:
                candidates = shortlist(result['items'], site_list, date_str)
                enrich_items({'items':candidates}, date_str, cfg)
            except Exception as e:
                print(f"补充内容失败: {e}")

        # 榜单变化标注：合并进 result.boards
        if trend_data and trend_data.get("has_previous"):
            boards = result.setdefault("boards", {})
            for name, arr in trend_data.get("platforms", {}).items():
                blist = boards.get(name, [])
                for entry, tinfo in zip(blist, arr):
                    entry["trend"] = {"type": tinfo["trend"],
                                      "delta": tinfo["delta"]}
                    entry["days"] = tinfo["days"]

        ok, messages = check(result)
        if args.check and not ok:
            raise ValueError(str(messages[:5]))
        if args.publish:
            live = [name for name, status in report.items() if status == '正常']
            if len(live) < 3 or not set(live).intersection(site_list):
                raise ValueError("有效来源不足，保留上一期")
            if args.no_fetch:
                raise ValueError("禁止将回放数据作为当日新抓取结果发布")
        base = OUTPUT / "replay" / date_str if args.no_fetch else PUBLIC
        destination = base if args.no_fetch else OUTPUT / "day"
        if args.publish and not args.no_ai and os.environ.get("DAILYHOT_MODEL_KEY"):
            baseline = prepare(result, slot, cfg, usage, False, base=base)
            if len(baseline["top"]) != 10:
                raise ValueError("有效要闻不足十条，保留上一期")
        edition = prepare(result, slot, cfg, usage, not args.no_ai, base=base)
        edition["unavailable"] = [n for n, status in report.items() if status != "正常"]
        if args.check:
            validate(edition)
        usage.stats["top_new_ai"] = len(set(edition["top"]) & usage.generated_ids)
        write(destination / (date_str + "-" + slot + ".json"), edition)
        write(destination / (date_str + "-" + slot + "-report.json"), report)
        if args.publish:
            publish(edition, cfg)
            usage.stats["edition_file"] = catalog()["editions"][0]["file"]
            write(PUBLIC / "status.json", dict(ok=True, at=edition['updated_at'], slot=slot,
                                              count=len(edition["top"]), unavailable=edition["unavailable"],
                                              degraded=edition["degraded"]))
        print("处理完成", date_str, slot, len(edition['events']), "个事件")


@contextmanager
def exclusive():
    """The OS releases the lock even on an interrupted fetch."""
    OUTPUT.mkdir(exist_ok=True, parents=True)
    with (OUTPUT/"run.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                print("[SKIP] 已有运行中的实例 (run.lock)，跳过本次执行", file=sys.stderr)
                sys.exit(0)
        else:
            import fcntl
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                print("[SKIP] 已有运行中的实例 (run.lock)，跳过本次执行", file=sys.stderr)
                sys.exit(0)
        yield


if __name__ == "__main__":
    usage = Usage()
    with exclusive():
        try:
            main(usage)
        except (Exception, SystemExit) as exc:
            if getattr(usage, "publishing", False):
                write(PUBLIC/"status.json", dict(ok=False, at=now().strftime("%Y-%m-%d %H:%M")))
            usage.stats["error"] = type(exc).__name__
            raise
        finally:
            usage.save(OUTPUT)
