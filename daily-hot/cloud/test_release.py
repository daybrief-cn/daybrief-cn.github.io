"""Offline checks for the five-day window, cloud scheduling and data boundaries."""
from datetime import datetime
import gzip
import json
from pathlib import Path
import tempfile
from unittest import TestCase, main
from unittest.mock import patch

import release
from brief import excerpt
from snapshot_data import recent_index


class CloudTest(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=release.ROOT)
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.state = self.root/'history.json.gz'

    def test_slots(self):
        for h,m,s in ((0,0,None),(12,9,None),(12,10,'noon'),(13,20,'noon'),
                      (19,59,'noon'),(20,0,'evening'),(23,59,'evening')):
            self.assertEqual(release.due(datetime(2026,12,19,h,m)),s)

    def test_calendar_days_with_missing_dates(self):
        index = {'editions':[{'date':d} for d in (
            '2027-01-02','2027-01-02','2027-01-01','2026-12-29','2026-12-28','2026-12-21')]}
        recent = recent_index(index)
        self.assertEqual(recent['days'],['2027-01-02','2027-01-01','2026-12-29'])
        self.assertEqual(len(recent['editions']),4)
        self.assertEqual(len(index['editions']),6)

    def test_exclude_metadata(self):
        line='来源 ： 央视网 2026年12月19日 11:39'
        sentence='市图书馆本周起延长工作日开放时间至晚上九点。'
        self.assertEqual(excerpt(dict(original='公告',material=line)),'')
        self.assertEqual(excerpt(dict(original='公告',material=line+'\n'+sentence)),sentence)

    def test_no_duplicate_and_next_day(self):
        data={'index.json':{'editions':[{'date':'2026-12-19','slot':'noon'}]}}
        self.state.write_bytes(gzip.compress(release.dump(data)))
        for mode,day,h,expected in [('auto',19,13,False),('auto',19,20,True),
                                    ('auto',20,9,False),('auto',20,12,True),
                                    ('redeploy',19,13,False),('test',19,13,True)]:
            self.assertEqual(release.plan(mode,datetime(2026,12,day,h,30),self.state),expected)

    def test_only_reading_data(self):
        with self.assertRaises(ValueError):
            release.restore(gzip.compress(release.dump({'index.json':{},'../extra.json':{}})),self.root/'data')
        self.assertFalse((self.root/'extra.json').exists())

    def test_article_collection_keeps_source_link_when_download_fails(self):
        source = {'platform':'央视网', 'url':'https://news.cctv.com/story.shtml'}
        good = {'id':'one', 'sources':[source]}
        missing = {'id':'two', 'sources':[dict(source, url='https://news.cctv.com/missing.shtml')]}
        doc = dict(url=source['url'], blocks=[{'kind':'text','text':'正文'}])
        content = {'index.json':{'editions':[{'file':'issue'}]},
                   'issue':{'top':['one','two'], 'events':[good,missing]}}
        with patch.object(release, 'get_document', side_effect=[doc, Exception('502')]):
            release.add_articles(content, self.root)
        self.assertEqual(good.get('article'), doc)
        self.assertNotIn('article', missing)
        self.assertTrue(missing['sources'][0]['url'].endswith('missing.shtml'))

    def test_excerpt_followup(self):
        from editions import source_update
        source = dict(platform='央视网',url='https://example.org/story',published='2026-12-19 12:00')
        old = dict(original='图书馆开放通知', summary='从今天起延长至晚九点。', sources=[source],
                   history=[dict(summary='从今天起延长至晚九点。')])
        new = dict(old,summary='从今天起延长至晚十点。',sources=[dict(source,published='2026-12-19 16:00')])
        compare = lambda item: source_update(item,old,['央视网'])
        self.assertIn('晚十点',compare(new))
        self.assertFalse(compare(dict(old,sources=[dict(source,rank=1)])))
        self.assertFalse(compare(dict(new,summary='从今天起，延长至晚九点！')))
        self.assertFalse(compare(dict(new,sources=[source])))
        self.assertFalse(compare(dict(new,summary='网传延长至晚十点。')))
        self.assertFalse(compare(dict(new,summary='市图书馆在当地很受欢迎。')))

    def test_classification_before_publisher(self):
        from build import _classify
        rules = json.loads((release.ROOT/'fetcher/rules.json').read_bytes())
        self.assertEqual(_classify('凝心铸魂固根本——中央宣讲团活动深入开展','',rules,[{'platform':'中国军网'}]),'时政大事')
        self.assertEqual(_classify('流感季来袭，请查收科学防护指南','医疗政策',rules),'社会热点')
        self.assertEqual(_classify('震区紧急调拨救灾物资','基金',rules),'社会热点')

    def test_failed_fetch_does_not_commit(self):
        self.state.write_bytes(gzip.compress(release.dump({'index.json':{'editions':[]}})))
        before = self.state.read_bytes()
        with patch('builtins.print'), patch.object(release,'STATE',self.state), patch.object(release,'datetime') as clock, \
             patch.object(release.subprocess,'run',side_effect=RuntimeError('offline')):
            clock.now.return_value=datetime(2026,12,19,12,10)
            with self.assertRaises(RuntimeError):
                release.run('auto',self.root/'site',self.root)
        self.assertEqual(before,self.state.read_bytes())
        self.assertFalse((self.root/'site').exists())


if __name__=='__main__':
    main()
