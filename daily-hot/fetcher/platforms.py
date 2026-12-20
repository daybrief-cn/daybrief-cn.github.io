"""平台榜单抓取函数（Python 3.13 标准库）。"""

import json
import re
import urllib.request
import urllib.error


def _parse_hot(value):
    """把热度字符串转成整数，转不了返回 None。

    支持：纯数字 "1234567"、带"万" "234万"、带"亿" "1.2亿"。
    """
    if value is None:
        return None
    s = str(value).strip()
    # 纯数字
    if re.fullmatch(r"\d+", s):
        return int(s)
    # 带"亿"（支持小数）
    m = re.fullmatch(r"([\d.]+)\s*亿", s)
    if m:
        return int(float(m.group(1)) * 100_000_000)
    # 带"万"（支持小数）
    m = re.fullmatch(r"([\d.]+)\s*万", s)
    if m:
        return int(float(m.group(1)) * 10_000)
    return None


def _normalize(items, limit):
    """把接口返回的记录整理成统一格式，最多取 limit 条。"""
    out = []
    for i, raw in enumerate(items[:limit], start=1):
        url = raw.get("url") or raw.get("mobileUrl") or raw.get("mobile_url") or ""
        out.append({
            "rank": i,
            "title": raw.get("title") or "",
            "url": url,
            "heat": _parse_hot(raw.get("hot")),
            "desc": raw.get("desc") or raw.get("description") or "",
        })
    return out


def fetch_platform(name, route, api_base, limit, timeout, raw_data=None):
    """抓取单个平台榜单。

    Args:
        name: 平台中文名（如 "抖音"）。
        route: API 路径段（如 "douyin"）。
        api_base: 接口基础地址。
        limit: 最多取多少条。
        timeout: 请求超时秒数。
        raw_data: 如果传入，直接当作接口返回内容处理，不请求网络（mock 模式）。

    Returns:
        list[dict]：整理后的记录数组。

    Raises:
        Exception: 请求失败、返回非 JSON、找不到数组时抛异常。
    """
    if raw_data is not None:
        data = raw_data
    else:
        url = api_base.rstrip("/") + "/" + route
        req = urllib.request.Request(url, headers={"User-Agent": "DailyHotFetcher/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
        except urllib.error.URLError as e:
            raise Exception(f"请求失败: {e}") from e
        except Exception as e:
            raise Exception(f"请求异常: {e}") from e

        try:
            data = json.loads(body.decode("utf-8"))
        except Exception as e:
            raise Exception(f"返回内容不是合法 JSON: {e}") from e

    if not isinstance(data, dict):
        raise Exception("返回内容不是对象")

    arr = data.get("data")
    if not isinstance(arr, list):
        arr = data.get("list")
    if not isinstance(arr, list):
        raise Exception("返回内容里找不到 data 或 list 数组")

    return _normalize(arr, limit)
