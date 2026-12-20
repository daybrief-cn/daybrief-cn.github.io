"""调用 DeepSeek 模型的最小封装（Python 标准库）。

密钥只从同目录的 .env 读取，内容是三行：
    MODEL_BASE_URL=https://api.deepseek.com
    MODEL_API_KEY=...
    MODEL_NAME=deepseek-fast
本文件的任何报错信息都不带密钥。
"""

import json
import os
import re
import time
import urllib.error
import urllib.request

_MAX_ATTEMPTS = 3
_RETRY_WAIT_SEC = 5


def load_env(path=None):
    """读取 .env，返回 {名字: 值}。文件不存在返回空字典。"""
    if os.environ.get("DAILYHOT_MODEL_KEY"):
        return {"MODEL_BASE_URL": "https://api.deepseek.com", "MODEL_NAME": "deepseek-flash",
                "MODEL_API_KEY": os.environ["DAILYHOT_MODEL_KEY"]}
    if path is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    env = {}
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return env


def chat(messages, timeout=120, usage=None):
    """调用模型，返回回答文字。失败抛异常（异常信息不含密钥）。"""
    env = load_env()
    base = (env.get("MODEL_BASE_URL") or "").strip().rstrip("/")
    key = (env.get("MODEL_API_KEY") or "").strip()
    model = (env.get("MODEL_NAME") or "").strip()
    if not (base and key and model):
        raise Exception("没有配置模型接口：请在 fetcher/.env 里填写 "
                        "MODEL_BASE_URL、MODEL_API_KEY、MODEL_NAME")

    url = base + "/chat/completions"
    payload = json.dumps({
        "model": model,
        "messages": messages,
        "stream": False,
        "temperature": 0.2,
        "max_tokens": 4096,
        "thinking": {"type": "disabled"},
    }).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + key,
    }

    last_err = None
    attempts = 1 if os.environ.get("DAILYHOT_MODEL_KEY") else _MAX_ATTEMPTS
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if usage is not None:
                usage(data.get("usage") or {})
            return data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            code = e.code
            last_err = f"模型接口返回 {code}"
            if code < 500:
                raise Exception(last_err)
        except Exception as e:
            last_err = f"模型接口请求失败: {type(e).__name__}"
        if attempt < attempts:
            time.sleep(_RETRY_WAIT_SEC)
    raise Exception(last_err)


def extract_json(text):
    """从模型回答里取出 JSON（去掉代码块标记，或截取最外层的 {} / []）。"""
    s = (text or "").strip()
    s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE).strip()
    s = re.sub(r"\s*```$", "", s).strip()
    try:
        return json.loads(s)
    except Exception:
        pass
    starts = [i for i in (s.find("["), s.find("{")) if i >= 0]
    end = max(s.rfind("]"), s.rfind("}"))
    if not starts or end < 0:
        raise Exception("模型回答里没有找到 JSON")
    return json.loads(s[min(starts):end + 1])
