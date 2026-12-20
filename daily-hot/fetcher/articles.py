"""抓四个权威网站的新闻正文（Python 标准库：re / html / json / urllib / time）。

用法：
    from articles import fetch_articles
    records = fetch_articles("中国政府网", ["https://...", "https://..."])
"""

import html as html_mod
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
import gzip
import json
import os
import re
import time
import urllib.request
import urllib.error


# ===== HTTP 请求 =====

_UA_CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/126.0 Safari/537.36")


def _http_get(url, timeout, *, opener=urllib.request.urlopen):
    """GET 请求，返回文字；失败或超时抛异常。自动处理 gzip 响应。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA_CHROME,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    try:
        with opener(req, timeout=timeout) as resp:
            limit = 4 * 1024 * 1024
            raw = resp.read(limit + 1)
            if len(raw) > limit:
                raise ValueError("页面过大")
            # gzip 解压
            ce = resp.headers.get("Content-Encoding", "").lower()
            if "gzip" in ce or (raw[:2] == b"\x1f\x8b"):
                from io import BytesIO
                with gzip.GzipFile(fileobj=BytesIO(raw)) as f:
                    body = f.read(limit+1)
                if len(body) > limit:
                    raise ValueError("页面过大")
            else:
                body = raw
    except urllib.error.URLError as e:
        raise Exception(f"请求失败: {e}") from e
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return body.decode("gbk")
        except Exception as e:
            raise Exception(f"解码失败: {e}") from e


def _strip_tags(s):
    if s is None:
        return ""
    s = re.sub(r"<[^>]+>", "", s)
    s = html_mod.unescape(s)
    return s.strip()


# ===== 属性解析 =====

def _parse_attrs(attrs_str):
    """从 'id="x" class="y z"' 这样的字符串解析出 dict。"""
    result = {}
    # 匹配 name="value" 或 name='value' 或 name（无值）
    pat = re.compile(r'([a-zA-Z_:][a-zA-Z0-9_:.-]*)\s*(?:=\s*(["\'])(.*?)\2)?',
                     re.DOTALL)
    for m in pat.finditer(attrs_str):
        name = m.group(1).lower()
        val = m.group(3) if m.group(3) is not None else ""
        result[name] = val
    return result


# ===== 容器提取（手动处理嵌套） =====

def _iter_blocks(html, tag, checker):
    """按文档顺序产出所有匹配 checker 的 tag 块内部 HTML。"""
    open_pat = re.compile(r"<" + tag + r"\b([^>]*)>", re.IGNORECASE)
    sub_open = re.compile(r"<" + tag + r"\b[^>]*>", re.IGNORECASE)
    sub_close = re.compile(r"</" + tag + r"\s*>", re.IGNORECASE)

    pos = 0
    while True:
        m = open_pat.search(html, pos)
        if not m:
            return
        if not checker(_parse_attrs(m.group(1))):
            pos = m.end()
            continue
        content_start = m.end()
        # 从 m.end() 开始计数嵌套深度
        depth = 1
        scan = content_start
        while depth > 0:
            next_open = sub_open.search(html, scan)
            next_close = sub_close.search(html, scan)
            if not next_close:
                raise ValueError(f"找不到配对的 </{tag}>")
            if next_open and next_open.start() < next_close.start():
                depth += 1
                scan = next_open.end()
            else:
                depth -= 1
                if depth == 0:
                    yield html[content_start:next_close.start()]
                    pos = next_close.end()
                    break
                scan = next_close.end()


def _find_block(html, tag, checker):
    """找到指定 tag 且 checker(attrs_dict) 为 True 的第一个块，返回块内部 HTML。
    checker 是 callable，接收属性字典返回 bool。"""
    for inner in _iter_blocks(html, tag, checker):
        return inner
    raise ValueError(f"找不到 <{tag}> 容器")


_SCRIPT_BLOCK = re.compile(
    r"<(script|style|noscript|template|iframe)\b[^>]*>.*?</\1\s*>",
    re.S | re.I,
)
_JS_CODE = re.compile(
    r"htmlVideoCode|datalist\s*\[|(?:document|window|player)\s*\.|"
    r"\b(?:var|let|const)\s+[\w$]+\s*=|\bfunction\s*\w*\s*\("
    r"|^\s*(?:\[!--|<!\[CDATA\[)|\{\{[^}]+\}\}",
    re.I,
)


def is_script(text):
    return bool(_JS_CODE.search(text))


# ===== <p> 段落提取 =====

def _find_p_contents(block_html):
    paras = []
    block_html = _SCRIPT_BLOCK.sub("", block_html)
    pat = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
    for m in pat.finditer(block_html):
        paras.append(_strip_tags(m.group(1)))
    return paras


# ===== 四个网站各自的容器定位 =====

def _extract_gov(body):
    """中国政府网：div class 含 TRS_UEDITOR"""
    def chk(a):
        return "class" in a and "TRS_UEDITOR" in a["class"]
    inner = _find_block(body, "div", chk)
    return _find_p_contents(inner)


def _cctv_region(body):
    """The 2026 template fills an empty content_area from a quoted HTML literal.
    Only read this field. Never execute page code, even for video or galleries.
    """
    literal = re.search(r"""\b(?:var|let|const)\s+contentdate\s*=\s*(['"])((?:\\.|(?!\1)[^\\\r\n])*)\1""", body)
    if literal:
        def decode(match):
            code = match[1]
            if code[0] in 'ux':
                return chr(int(code[1:],16))
            return {'n':'\n','r':'\r','t':'\t'}.get(code,code)
        region = re.sub(r"""\\(u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|[\\/'"nrt])""", decode, literal[2])
        if re.search(r'<p\b',region,re.I):
            return region
    def is_content(attrs):
        return (attrs.get("id", "").lower() in {"content_area", "contentarea", "text_area"}
                or bool({"content_area", "content-area", "article-content", "cnt_bd"}
                        .intersection(attrs.get("class", "").lower().split())))

    for tag in ("div", "article"):
        try:
            for region in _iter_blocks(body, tag, is_content):
                if region and re.search(r'<p\b', region, re.I):
                    return region
        except (ValueError, LookupError):
            continue
    return ''


def _extract_cctv(body):
    return _find_p_contents(re.sub(r'<br\s*/?>', '</p><p>', _cctv_region(body) or body, flags=re.I))


def _extract_xinhua(body):
    """新华网：span id=detailContent"""
    def chk(a):
        return a.get("id", "").lower() == "detailcontent"
    inner = _find_block(body, "span", chk)
    return _find_p_contents(inner)


def _region_81(body):
    """军网图文和文字稿使用相同的正文 ID，但外层元素不同。"""
    for tag in ('ul', 'div'):
        for inner in _iter_blocks(body, tag, lambda a: a.get('id','').lower() == 'main-news-list'):
            if inner.strip():
                return inner
    raise ValueError('未找到中国军网正文区域')


def _extract_81(body):
    paras = _find_p_contents(_region_81(body))
    h1 = re.search(r'<h1\b[^>]*>(.*?)</h1>', body, re.I | re.S)
    if paras and h1 and ''.join(paras[0].split()) == ''.join(_strip_tags(h1[1]).split()):
        paras.pop(0)
    return paras


def _extract_general(body):
    """通用：全页收集 <p> 段落，找不到就报错。"""
    paras = _find_p_contents(body)
    if not paras:
        raise Exception("提取不到任何正文段落")
    return paras


# ===== 过滤 =====

# 导航/版权/相关阅读关键词（短段落 + 有关键词 → 去掉）
_SKIP_KEYWORDS = [
    "责编", "责任编辑", "审核人", "校对", "初审", "终审",
    "相关阅读", "延伸阅读", "专题", "往期回顾", "更多",
    "扫描二维码", "扫码关注", "点击进入", "点击查看",
    "视频来源", "图片来源", "供图", "摄影",
    "【视频】", "【图片】", "【专题】",
    "ICP备", "版权所有",
    "调查问题加载中",
]


def _filter_paragraphs(paras):
    _DATE_START_RE = re.compile(r'^\d{4}-\d{2}-\d{2}\s+\d{1,2}:\d{2}')
    out = []
    for i, p in enumerate(paras):
        p = p.strip()
        if not p:
            continue
        if len(p) < 20:
            continue
        # 视频嵌入代码：含 htmlVideoCode 或以 [!-- 开头（script 注释）
        if is_script(p):
            continue
        # 短段落（<50 字）且含导航关键词 → 很可能是导航项
        if len(p) < 50 and any(kw in p for kw in _SKIP_KEYWORDS):
            continue
        # 正文前两段的日期发布元信息（2026-12-09 10:21发布于...）
        if i < 2:
            if _DATE_START_RE.match(p):
                continue
            head40 = p[:40]
            if "发布于" in head40:
                continue
        if p not in out:
            out.append(p)
    return out


def _trim_to_limit(paras, max_chars=1500):
    """累计到 max_chars 就停，整段舍去不截断。"""
    out = []
    total = 0
    for p in paras:
        if total + len(p) > max_chars:
            if not out:
                end = max(p.rfind(mark, 0, max_chars) for mark in "。！？")
                out.append(p[:end + 1] if end > 80 else p[:max_chars])
            break
        out.append(p)
        total += len(p)
        if total >= max_chars:
            break
    return out


# ===== 主入口 =====

_SITE_EXTRACTORS = {
    "中国政府网": _extract_gov,
    "央视网": _extract_cctv,
    "新华网": _extract_xinhua,
    "中国军网": _extract_81,
    "光明网": _extract_general,
    "央广网": _extract_general,
    "中国经济网": _extract_general,
    "环球网": _extract_general,
    "搜狐": _extract_general,
    "腾讯新闻": _extract_general,
    "新浪": _extract_general,
    "网易": _extract_general,
    "凤凰网": _extract_general,
}


_IMAGE_DOMAINS = ('cctvpic.com', 'cctv.com', 'news.cn', 'xinhuanet.com', '81.cn', 'gov.cn')


def _article_image(value, url):
    try:
        src = urlsplit(urljoin(url, value))
        host = src.hostname or ''
        if (src.scheme not in ('http','https') or src.username is not None or src.port is not None
                or not any(host == root or host.endswith('.'+root) for root in _IMAGE_DOMAINS)
                or not re.search(r'\.(?:png|webp|jpe?g)$',src.path,re.I)
                or any(k in src.path.lower() for k in _BAD_IMG_KW + ('/templet/', 'zxcode', 'ewm.', '/share/'))):
            return ''
        return src._replace(scheme='https',fragment='').geturl()
    except ValueError:
        return ''


class _ArticleHTML(HTMLParser):
    """Read paragraphs and media in source order. No HTML goes into the reader."""
    def __init__(self, url):
        super().__init__()
        self.url = url
        self.blocks = []
        self.seen = set()
        self.buffer = []
        self.in_text = self.bold = False
        self.heading = False

    def flush(self):
        text = ' '.join(''.join(self.buffer).split())
        self.buffer = []
        if (not text or text in self.seen or is_script(text)
                or re.search(r'^(?:责任编辑|编辑[：:]|更多新闻|相关阅读|扫码|扫二维码|原标题[：:])|ICP备|版权所有',text)):
            return
        self.seen.add(text)
        kind = 'heading' if self.heading and len(text)<=48 and not re.search('[。！？]$',text) else 'text'
        self.blocks.append(dict(kind=kind,text=text))

    def handle_starttag(self, tag, attrs):
        if tag in ('p','h2','h3','h4','figcaption'):
            self.flush()
            self.in_text = True
            self.bold = tag.startswith('h')
        elif tag == 'br':
            self.flush()
        elif tag in ('strong','b'):
            self.bold = True
        elif tag == 'img':
            a = dict(attrs)
            value = a.get('data-src') or a.get('data-original') or a.get('src')
            src = _article_image(value,self.url) if value else ''
            if src and src not in self.seen:
                self.flush()
                self.seen.add(src)
                self.blocks.append(dict(kind='image',src=src,alt=(a.get('alt') or '')[:140]))

    def handle_data(self, data):
        if self.in_text and data:
            if data.strip() and not ''.join(self.buffer).strip():
                self.heading = self.bold
            elif data.strip() and not self.bold:
                self.heading = False
            self.buffer.append(data)

    def handle_endtag(self, tag):
        if tag in ('p','h2','h3','h4','figcaption'):
            self.flush()
            self.in_text = self.bold = False
        elif tag in ('strong','b'):
            self.bold = False


def parse_document(name, url, body):
    if name == '央视网':
        region = _cctv_region(body)
    elif name == '中国政府网':
        region = _find_block(body,'div',lambda a:'TRS_UEDITOR' in a.get('class',''))
    elif name == '新华网':
        region = _find_block(body,'span',lambda a:a.get('id','').lower()=='detailcontent')
    elif name == '中国军网':
        region = _region_81(body)
    else:
        raise ValueError('未支持的正文来源')
    if not region:
        raise ValueError('缺少正文区域')
    video = bool(re.search(r'htmlVideoCode|<video\b|playerParas|id=["\x27]myFlash',region,re.I))
    region = re.sub(r'\[!--begin:htmlVideoCode--\].*?\[!--end:htmlVideoCode--\]', '', region, flags=re.S|re.I)
    parser = _ArticleHTML(url)
    parser.feed(_SCRIPT_BLOCK.sub('',region))
    parser.close()
    parser.flush()
    if not _filter_paragraphs([b['text'] for b in parser.blocks if b['kind']=='text']):
        raise ValueError('未找到有效正文段落')
    h1 = re.search(r'<h1\b[^>]*>(.*?)</h1>',body,re.I|re.S)
    title = ' '.join(_strip_tags(_SCRIPT_BLOCK.sub('',h1[1])).split()) if h1 else ''
    if name == '中国军网' and title and parser.blocks:
        first = parser.blocks[0].get('text','')
        if ''.join(first.split()) == ''.join(title.split()):
            parser.blocks.pop(0)
            if not _filter_paragraphs([b['text'] for b in parser.blocks if b['kind']=='text']):
                raise ValueError('仅找到标题')
    return dict(url=url,title=title,blocks=parser.blocks,video=video)


def fetch_article(name, url, timeout=20, *, cache_dir=None):
    """抓单个新闻页面的正文。成功返回段落列表，失败抛异常。"""
    if name not in _SITE_EXTRACTORS:
        raise Exception(f"未知权威网站: {name}")
    extractor = _SITE_EXTRACTORS[name]
    body = _http_get(url, timeout)
    if cache_dir and name in ('央视网','中国政府网','新华网','中国军网'):
        if __package__:
            from .reading import cache_document
        else:
            from reading import cache_document
        try:
            doc = parse_document(name,url,body)
        except ValueError:
            paras = extractor(body)
            clean = _filter_paragraphs(paras)
            if clean:
                h1 = re.search(r'<h1\b[^>]*>(.*?)</h1>',body,re.I|re.S)
                title = ' '.join(_strip_tags(_SCRIPT_BLOCK.sub('',h1[1])).split()) if h1 else ''
                try:
                    cache_document(cache_dir, dict(url=url,title=title,
                                                   blocks=[dict(kind='text',text=p) for p in clean],
                                                   video=False))
                except OSError:
                    pass
        else:
            paras = [b['text'] for b in doc['blocks'] if b['kind']=='text']
            try:
                cache_document(cache_dir,doc)
            except OSError:
                pass  # An unavailable reading cache must not block publication.
    else:
        paras = extractor(body)
    paras = _filter_paragraphs(paras)
    paras = _trim_to_limit(paras, 3500)
    if not paras:
        raise Exception("提取不到任何正文段落")
    return paras


def fetch_articles(name, urls, timeout=20, *, cache_dir=None):
    """对一组地址逐个抓正文。每两次请求间暂停 1 秒。
    返回 [{"url": .., "ok": True/False, "error": .., "paragraphs": [...]}]"""
    results = []
    for i, url in enumerate(urls):
        if i > 0:
            time.sleep(1)
        rec = {"url": url, "ok": False, "error": "", "paragraphs": []}
        try:
            paras = fetch_article(name, url, timeout,cache_dir=cache_dir)
            rec["ok"] = True
            rec["paragraphs"] = paras
        except Exception as e:
            rec["error"] = str(e)
        results.append(rec)
    return results


# ===== 原始字节下载 =====

def _http_get_bytes(url, timeout):
    """GET 请求，返回原始字节；自动处理 gzip。失败或超时抛异常。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA_CHROME,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            ce = resp.headers.get("Content-Encoding", "").lower()
            if "gzip" in ce or (raw[:2] == b"\x1f\x8b"):
                return gzip.decompress(raw)
            return raw
    except urllib.error.URLError as e:
        raise Exception(f"请求失败: {e}") from e


# ===== 正文配图提取 =====

_BAD_IMG_KW = ("logo", "icon", "qrcode", "avatar", "advert", "thumb",
               "default", "logo.", "logo_", "icon.", "icon_")  # 更严格的子串


def _image_size(data):
    """传入图片文件的字节，返回 (width, height)；读不出或不是 JPEG/PNG 返回 None。
    PNG：文件开头第 16 到 23 个字节是宽高。
    JPEG：逐段扫描，遇到 SOF0/SOF1/SOF2（标记 0xC0/0xC1/0xC2）时，段内第 5-8 字节为高宽。"""
    if not data or len(data) < 24:
        return None
    # PNG 签名：\x89PNG\r\n\x1a\n
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        try:
            # IHDR 块：第 8-11 字节是 13，第 12 字节是 'I', 16-23 是 宽(4) 高(4)
            w = int.from_bytes(data[16:20], 'big')
            h = int.from_bytes(data[20:24], 'big')
            if w > 0 and h > 0:
                return (w, h)
        except Exception:
            pass
        return None
    # JPEG 签名：\xff\xd8
    if data[:2] != b'\xff\xd8':
        return None
    i = 2
    while i + 4 < len(data):
        if data[i] != 0xff:
            i += 1
            continue
        marker = data[i + 1]
        if marker == 0xd9 or marker == 0xda:  # EOI / SOS 之后的熵编码段，跳过
            break
        # SOF0 = 0xC0, SOF1 = 0xC1, SOF2 = 0xC2
        if marker in (0xc0, 0xc1, 0xc2):
            # SOF 段：marker(2) + length(2) + precision(1) + height(2) + width(2) + ...
            if i + 10 > len(data):
                break
            h = int.from_bytes(data[i + 5:i + 7], 'big')
            w = int.from_bytes(data[i + 7:i + 9], 'big')
            if w > 0 and h > 0:
                return (w, h)
        # 其他段：length(2) 是段总长，跳过 length - 2 字节
        if marker in (0xd0, 0xd1, 0xd2, 0xd3, 0xd4, 0xd5, 0xd6, 0xd7,  # RST
                      0xd8, 0xd9, 0xda, 0xdb, 0xdc, 0xdd, 0xde, 0xdf):  # TEM/SOS/EOI/DQT/DRI/DNV
            i += 2
            continue
        seg_len = int.from_bytes(data[i + 2:i + 4], 'big')
        if seg_len < 2:
            break
        i += 2 + seg_len
    return None


def _find_body_image(body, first_paras_text=None):
    """在网页源代码里找正文第一张配图地址。找不到返回 ""。
    - 只取 img src，必须以 http(s) 或 // 开头（// 补 https:）
    - src 里含 logo/icon/qrcode/avatar/advert 之一的跳过
    - 只取"正文第一段文字之后"的第一张（如果 first_paras_text 给了，
      就只在它之后的 body 片段里找；否则从头找）
    """
    if not body:
        return ""
    search_in = body
    if first_paras_text:
        needle = first_paras_text[:20]
        idx = body.find(needle)
        if idx >= 0:
            search_in = body[idx:]

    pat = re.compile(r'<img\b[^>]*\bsrc=(["\'])([^"\']+)\1', re.IGNORECASE)
    for m in pat.finditer(search_in):
        src = m.group(2).strip()
        if not src:
            continue
        if src.startswith("//"):
            src = "https:" + src
        if not (src.startswith("http://") or src.startswith("https://")):
            continue
        low = src.lower()
        if any(k in low for k in _BAD_IMG_KW):
            continue
        return src
    return ""
