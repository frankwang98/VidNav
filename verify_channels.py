"""Offline browser regression for the two curated channels and existing search."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright, expect

from collect import publish, read_curated


def verify_header(page, width):
    header = page.locator('header.site-header')
    expect(header.get_by_role('link', name='WebNav', exact=True)).to_have_attribute('href', 'https://frankwang98.asia/webnav/')
    expect(header.get_by_role('link', name='VidNav', exact=True).last).to_be_visible()
    for name in ('视频搜索', '电影剧集', '学习纪录'):
        expect(header.get_by_role('link', name=name)).to_be_visible()
    for name in ('白天', '黑夜', '系统'):
        expect(header.get_by_role('button', name=name)).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
    assert header.bounding_box()['height'] < 160, (width, header.bounding_box())
    if width >= 1200:
        assert header.locator('.site-channels').bounding_box()['x'] > width / 2
        assert header.locator('.site-theme').bounding_box()['x'] > header.locator('.site-channels').bounding_box()['x']


def verify_sources(page, rows, channel):
    for row in (r for r in rows if r['channel'] == channel):
        card = page.locator(f'article[data-id="{row["id"]}"]')
        choices = card.locator('.source')
        expect(choices).to_have_count(len(row['sources']))
        assert 0 <= choices.count() <= 1
        expected = page.evaluate('(urls) => urls.map(u => new URL(u).href)',
                                 [s['url'] for s in row['sources']])
        assert choices.evaluate_all('(els) => els.map(a => a.href)') == expected, row['id']
        if row['sources']:
            expect(card.locator('.featured-cover')).to_have_attribute('href', row['sources'][0]['url'])
            expect(card.locator('.source-unavailable')).to_have_count(0)
        else:
            expect(card.locator('a.featured-cover')).to_have_count(0)
            expect(card.locator('.source-unavailable')).to_have_text(row['availability_note'])
        assert card.evaluate('(el) => el.scrollWidth <= el.clientWidth + 1'), row['id']


def verify():
    rows = read_curated()
    fixture = {
        'updated': '2026-12-28T00:00:00Z',
        'topics': {'ROS2': {'youtube': {'items': [{'id': 'v8jSsPYyukA', 'title': 'ROS2 demo'}]},
                            'bilibili': {'items': []}}},
    }
    with TemporaryDirectory() as tmp:
        out = Path(tmp)
        publish(fixture, out)
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(SimpleHTTPRequestHandler, directory=out))
        Thread(target=server.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{server.server_port}/'
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                for width, height in [(1440, 900), (768, 1024), (390, 844), (320, 568)]:
                    page = browser.new_page(viewport={'width': width, 'height': height})
                    errors = []
                    page.on('pageerror', lambda e: errors.append(str(e)))
                    page.route('https://**/*', lambda route: route.abort())
                    page.route('https://i.ytimg.com/vi/PLl99DlL6b4/hqdefault.jpg', lambda route: route.fulfill(
                        status=200, content_type='image/svg+xml',
                        body='<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90"><rect width="160" height="90" fill="blue"/></svg>'))
                    page.goto(base + '#q=ROS2')
                    expect(page.locator('main article')).to_have_count(1)
                    verify_header(page, width)
                    assert page.locator('.content-heading form').count() == 1
                    assert page.locator('header form').count() == 0
                    expect(page.locator('main article')).to_contain_text('ROS2 demo')
                    page.get_by_role('link', name='电影剧集').click()
                    verify_header(page, width)
                    expect(page.locator('h1')).to_have_text('电影剧集')
                    expect(page.locator('main article')).to_have_count(sum(r['channel'] == 'film' for r in rows))
                    verify_sources(page, rows, 'film')
                    expect(page.get_by_role('link', name='电影剧集')).to_have_attribute('aria-current', 'page')
                    page.get_by_role('button', name='电影', exact=True).click()
                    expect(page.locator('main article')).to_have_count(sum(r['kind'] == '电影' for r in rows))
                    page.get_by_role('searchbox').fill('肖申克')
                    expect(page.locator('main article')).to_have_count(1)
                    expect(page.locator('main article')).to_contain_text('肖申克的救赎')
                    expect(page.locator('main article .featured-cover img.loaded')).to_be_visible()
                    expect(page.locator('main article .featured-cover')).to_have_attribute('target','_blank')
                    expect(page.locator('main article a').first).to_have_attribute('target','_blank')
                    page.get_by_role('searchbox').fill('不存在')
                    expect(page.locator('main article')).to_have_count(0)
                    page.get_by_role('link', name='学习纪录').click()
                    verify_header(page, width)
                    expect(page.locator('h1')).to_have_text('学习纪录')
                    expect(page.locator('main article')).to_have_count(sum(r['channel'] == 'learn' for r in rows))
                    verify_sources(page, rows, 'learn')
                    page.get_by_role('button', name='英语频道', exact=True).click()
                    expect(page.locator('main article')).to_have_count(1)
                    expect(page.locator('main article')).to_contain_text('VibeEnglish')
                    expect(page.locator('main article .featured-cover .cover-fallback')).to_be_visible()
                    expect(page.locator('main article .featured-cover img')).to_have_count(0)
                    page.get_by_role('button', name='黑夜').click()
                    expect(page.locator('html')).to_have_attribute('data-theme','dark')
                    page.get_by_role('button', name='全部', exact=True).click()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
                    page.get_by_role('link', name='视频搜索').click()
                    expect(page.locator('html')).to_have_attribute('data-theme','dark')
                    expect(page.locator('main article')).to_have_count(1)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
                    assert not errors, errors
                    page.close()
                    print(f'Passed {width}x{height}')
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    verify()
