import unittest
from vidnav import normalize, video_id


class SearchTest(unittest.TestCase):
    def test_examples(self):
        for site, path, key in [
            ('youtube', 'watch?v=', 'v8jSsPYyukA'),
            ('bilibili', 'video/', 'BV1d2N16KE8s'),
            ('douyin', 'video/', '7719928463683144987')
        ]:
            row = dict(url=f'https://www.{site}.com/{path}{key}', title='<b>测试</b>')
            self.assertEqual(normalize(site, [row, row]), [dict(id=key, title='测试', cover='')])

    def test_invalid_links(self):
        self.assertIsNone(video_id('youtube', 'https://fake.com/watch?v=v8jSsPYyukA'))
        self.assertIsNone(video_id('douyin', 'https://douyin.com/video/abc'))

    def test_public_pages(self):
        from vidnav import bilibili_rows, youtube_rows
        page = ('<div class="bili-video-card__wrap"><a href="//www.bilibili.com/video/BV1d2N16KE8s/">'
                '<img src="//i0.hdslb.com/a.jpg@672w" alt="测试">')
        self.assertEqual(normalize('bilibili', bilibili_rows(page))[0]['cover'],
                         'https://i0.hdslb.com/a.jpg')
        page = ('var ytInitialData = {"contents":[{"videoRenderer":'
                '{"videoId":"v8jSsPYyukA","title":{"runs":[{"text":"测试"}]}}}]};')
        self.assertEqual(normalize('youtube', youtube_rows(page))[0]['title'], '测试')

    def test_views(self):
        from vidnav import parse_views
        for raw, expected in [('1.2万', 12000), ('1,234 views', 1234),
                              ('2.1M views', 2100000), ('0', 0), ('直播', None), (None, None)]:
            self.assertEqual(parse_views(raw), expected)

    def test_bilibili_absolute_urls(self):
        from vidnav import bilibili_rows
        page = ('<div class="bili-video-card__wrap"><a href="https://www.bilibili.com/video/BV1d2N16KE8s">'
                '<img alt="视频" loading="lazy" src="https://i1.hdslb.com/bfs/archive/a.jpg@672w">'
                '<span class="bili-video-card__stats--item"><svg></svg><span>1.2万</span>')
        self.assertEqual(normalize('bilibili', bilibili_rows(page)), [
            dict(id='BV1d2N16KE8s', title='视频', cover='https://i1.hdslb.com/bfs/archive/a.jpg', views=12000)])

    def test_catalog_fallback(self):
        from collect import collect
        old = {'Rust': {'youtube': {'items': [{'id': 'old'}], 'updated': 'before'}}}

        def lookup(site, word):
            return {'error': 'timeout'} if site == 'youtube' else {'items': [{'id': 'new'}]}

        topic = collect(['Rust'], old, lookup)['topics']['Rust']
        self.assertTrue(topic['youtube']['stale'])
        self.assertEqual(topic['youtube']['updated'], 'before')
        self.assertEqual(topic['bilibili']['items'][0]['id'], 'new')
        with self.assertRaises(RuntimeError):
            collect(['Rust'], old, lambda *_: {'items': []})


class CuratedTest(unittest.TestCase):
    def test_catalog_and_publishing(self):
        import json
        import tempfile
        from pathlib import Path
        from collect import read_curated, publish
        rows = read_curated()
        self.assertTrue(any(r['channel'] == 'film' and r['kind'] == '电影' for r in rows))
        self.assertTrue(any(r['channel'] == 'film' and r['kind'] == '电视剧' for r in rows))
        self.assertTrue(any(r['channel'] == 'learn' and r['kind'] == '纪录片' for r in rows))
        self.assertTrue(any(r['channel'] == 'learn' and r['kind'] == '英语频道' for r in rows))
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'dist'
            publish({'updated': '2026-12-28T00:00:00Z', 'topics': {}}, out)
            self.assertEqual(json.loads((out / 'curated.json').read_text()), rows)
            self.assertIn('const libraryMode=true', (out / 'index.html').read_text())
            self.assertIn('channels.html?channel=film', (out / 'index.html').read_text())
            self.assertTrue((out / 'channels.html').is_file())

    def test_invalid_curated(self):
        import json
        import tempfile
        from pathlib import Path
        from collect import read_curated
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rows = read_curated()
            rows[0]['sources'][0]['url'] = 'javascript:alert(1)'
            (root / 'curated.json').write_text(json.dumps(rows))
            with self.assertRaises(ValueError):
                read_curated(root)

    def test_invalid_cover(self):
        import json
        import tempfile
        from pathlib import Path
        from collect import read_curated
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rows = read_curated()
            rows[0]['cover'] = 'javascript:alert(1)'
            (root / 'curated.json').write_text(json.dumps(rows))
            with self.assertRaises(ValueError):
                read_curated(root)

    def test_source_policy(self):
        import copy
        import json
        import tempfile
        from pathlib import Path
        from collect import read_curated
        rows = read_curated()
        for row in rows:
            self.assertLessEqual(len(row['sources']), 2, row['id'])
        cases = []
        too_many = copy.deepcopy(rows)
        too_many[0]['sources'].append(dict(provider='Extra', scope='正片',
                                           access='会员', url='https://example.com/movie'))
        cases.append(too_many)
        episode = copy.deepcopy(rows)
        episode[0]['sources'][0]['scope'] = '第 2 集'
        cases.append(episode)
        wrong_order = copy.deepcopy(rows)
        wrong_order[0]['sources'][0]['access'] = '地区限制'
        wrong_order[0]['sources'][1]['access'] = '免费'
        cases.append(wrong_order)
        paid_with_public = copy.deepcopy(rows)
        paid_with_public[0]['sources'][0]['access'] = '公开入口'
        paid_with_public[0]['sources'][1]['access'] = '会员'
        cases.append(paid_with_public)
        provider_order = copy.deepcopy(rows)
        provider_order[0]['sources'] = [
            dict(provider='央视网', access='公开入口', scope='正片', url='https://tv.cctv.com/film'),
            dict(provider='YouTube', access='公开入口', scope='正片', url='https://www.youtube.com/watch?v=example')]
        cases.append(provider_order)
        duplicate = copy.deepcopy(rows)
        duplicate[0]['sources'][1]['provider'] = duplicate[0]['sources'][0]['provider']
        duplicate[0]['sources'][1]['scope'] = duplicate[0]['sources'][0]['scope']
        cases.append(duplicate)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for bad in cases:
                (root / 'curated.json').write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    read_curated(root)
