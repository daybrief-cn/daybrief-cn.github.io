from datetime import datetime
from unittest import TestCase, main
from xml.sax.saxutils import escape

from hot_topics import clean_boards, connect_topics, match_headlines, topic_events
from press_releases import collect_releases
from public_brief import CHINA, choose_top, event_record, retail_facts


class ReadingTest(TestCase):
    now = datetime(2026,12,20,12,tzinfo=CHINA)

    def test_open_feed_imports_readable_text_and_only_its_own_photos(self):
        title = '香港青年文化交流计划发布'
        url = 'https://sc.isd.gov.hk/TuniS/www.info.gov.hk/gia/general/202612/20/P2026122000123.htm'
        image = 'https://gia.info.gov.hk/general/202612/20/P2026122000123_photo_42.jpg'
        text = ('计划由当地文化机构举办，向青年提供展览、艺术交流和参加工作坊的机会，具体项目安排分别公布。'
                '<br>报名分为多个阶段，主办单位将按场地容量公布具体活动安排和参加方式。各活动的安排以主办单位发布为准，其中部分工作坊将在周末举办。'
                f'<img src="{image}"><img src="https://evil.example/image.jpg">')
        xml = (f'<rss><channel><item><title>{title}</title><link>{url}</link>'
               f'<description>{escape(text)}</description><pubDate>Sun, 20 Dec 2026 11:40:00 +0800</pubDate>'
               '</item></channel></rss>')
        articles = collect_releases(xml,self.now.date(),event_record,self.now)
        self.assertEqual(len(articles),1)
        self.assertEqual(articles[0]['reading_photos'],[image])
        self.assertEqual(len(articles[0]['briefing']),2)
        boards = clean_boards({'微博':[{'title':title,'url':'https://s.weibo.com/weibo?q=example'}]},'2026-12-20 12:00')
        topics = topic_events(boards,event_record)
        self.assertEqual(choose_top(topics,self.now.date()),[])
        connect_topics(topics,articles,self.now.date())
        self.assertEqual(topics[0]['briefing'],articles[0]['briefing'])
        self.assertEqual(len(choose_top([*topics,*articles],self.now.date())),1)
        self.assertEqual(collect_releases(xml,self.now.date(),event_record,self.now.replace(hour=10)),[])

    def test_conflicting_numbers_never_attach_a_match(self):
        self.assertFalse(match_headlines('香港公布青年体育中心将在20日启用','香港公布青年体育中心将在22日启用'))

    def test_retail_uses_the_source_month(self):
        title='2026年1—11月份社会消费品零售总额增长1.0%'
        source='1—11月份，社会消费品零售总额460560亿元，同比增长1.0%。11月份，社会消费品零售总额44096亿元，同比增长0.5%。'
        self.assertIn('44096 亿元',retail_facts(source,title)[1])
        self.assertIsNone(retail_facts(source,'明年1月份消费或增长'))


if __name__=='__main__':
    main()
