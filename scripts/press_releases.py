"""Read authorized text and attached photos from the official open-data feed."""
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree

from hot_topics import category_for


FEED = 'https://sc.isd.gov.hk/TuniS/www.info.gov.hk/gia/rss/general_zh.xml'
FALLBACK_FEED = 'https://www.info.gov.hk/gia/rss/general_zh.xml'
DATASET = 'https://data.gov.hk/sc-data/dataset/hk-isd-gnmis-gnmis'
TERMS = 'https://data.gov.hk/sc/terms-and-conditions'
PUBLISHER = '香港特区政府新闻处'
OPEN = ('社会热点','国家政策','时政大事','财经','科技与AI','娱乐','体育')
ARTICLE_PATH = re.compile(r'(?:/TuniS/www\.info\.gov\.hk)?/gia/general/\d{6}/\d{2}/(P\d{13})\.htm')
PHOTO_PATH = re.compile(r'/general/\d{6}/\d{2}/(P\d{13})_photo_\d+\.(?:jpg|jpeg|png)', re.I)
SKIP = re.compile(r'失[踪蹤]|[寻尋]人|遇害|被捕|[缉緝]捕|涉嫌|拘捕|[怀懷]疑非法|[检檢][获獲]|六合彩|[赛賽][车車]投注|只有英文')
SERVICE = re.compile(r'交通|[运運][输輸]|足球|[亚亞][运運]|[体體]育|行政[长長]官|比[赛賽]|科技|文[创創]|消[费費]|音[乐樂]|教育|就[业業]|社[区區]|[经經][济濟]|[财財]政|文化|展[览覽]|航班|[赛賽]事|[计計][划劃]|避寒中心|[开開]放|跨境|[铁鐵]路|房屋|服[务務]|[艺藝][术術]|青年')


class ReleaseHTML(HTMLParser):
    def __init__(self, article_id):
        super().__init__(convert_charrefs=True)
        self.article_id = article_id
        self.buffer, self.paragraphs, self.photos = [], [], []
        self.skip = False

    def flush(self):
        line = ' '.join(''.join(self.buffer).split()).strip('\u200b')
        self.buffer.clear()
        if line and not re.fullmatch(r'(完|附件|图片|照片|附图|电台及电视台当值宣布员注意[:：]?)', line):
            self.paragraphs.append(line)

    def handle_starttag(self, tag, attrs):
        if tag in ('script','style'):
            self.skip = True
        elif tag in ('p','br','li','div','h2','h3','tr'):
            self.flush()
        elif tag == 'img':
            img = dict(attrs)
            url = img.get('src') or ''
            try:
                parts = urlsplit(url)
            except ValueError:
                return
            match = PHOTO_PATH.fullmatch(parts.path)
            if (parts.scheme == 'https' and parts.netloc == 'gia.info.gov.hk'
                    and not parts.query and not parts.fragment and match
                    and match[1] == self.article_id and url not in self.photos):
                self.photos.append(url)

    def handle_endtag(self, tag):
        if tag in ('script','style'):
            self.skip = False
        elif tag in ('p','li','div','h2','h3','tr'):
            self.flush()

    def handle_data(self, value):
        if not self.skip:
            self.buffer.append(value)


def collect_releases(text, today, make_event, now):
    if '<!DOCTYPE' in text.upper():
        raise ValueError('Unexpected XML declaration')
    rss = ElementTree.fromstring(text)
    if not rss.findall('./channel/item'):
        raise ValueError('Press feed returned no items')
    result, seen = [], set()
    for row in rss.findall('./channel/item'):
        title = row.findtext('title','').strip().strip('\u200b')
        if SKIP.search(title) or not SERVICE.search(title):
            continue
        url = row.findtext('link','')
        address = urlsplit(url)
        match = ARTICLE_PATH.fullmatch(address.path)
        if (address.scheme != 'https' or address.netloc not in ('sc.isd.gov.hk','www.info.gov.hk')
                or not match or match[1] in seen):
            continue
        try:
            published = parsedate_to_datetime(row.findtext('pubDate','')).astimezone(timezone(timedelta(hours=8)))
        except (TypeError, ValueError):
            continue
        if not today-timedelta(days=2) <= published.date() <= today or published > now:
            continue
        parser = ReleaseHTML(match[1])
        parser.feed(row.findtext('description',''))
        parser.flush()
        body = parser.paragraphs
        if not 100 <= sum(map(len,body)) <= 7000 or len(body) < 2:
            continue
        summary = next((part for part in body if len(part)>=35 and not part.startswith(('以下是','下稿代','各位'))), '')
        if not summary:
            continue
        summary = re.split(r'(?<=[。！？])',summary,maxsplit=1)[0]
        if len(summary)>144:
            summary = summary[:143] + '…'
        headline = re.sub(r'（(?:只有中文|附图(?:／短片)?|附短片)）','',title).strip()
        category = category_for(headline)
        if category not in OPEN:
            category = '社会热点'
        event = make_event(PUBLISHER, category, url, published.strftime('%Y-%m-%d %H:%M'),
                           headline, summary, key=match[1])
        event.update(story='hk-press', briefing=body, reading_source=event['sources'][0],
                     reading_photos=parser.photos[:2],
                     reading_credit=dict(dataset=DATASET,terms=TERMS),
                     valid_through=(published.date()+timedelta(days=2)).isoformat())
        result.append(event)
        seen.add(match[1])
        if len(result) == 24:
            break
    return result
