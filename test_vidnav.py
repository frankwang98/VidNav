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
