"""Check public search results and thumbnail signatures without storing media."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from vidnav import normalize, public_search


def check_cover(item):
    url = item['cover']
    host = urlsplit(url).hostname or ''
    if host != 'i.ytimg.com' and not host.endswith('.hdslb.com'):
        return False
    try:
        with urlopen(url, timeout=8) as response:
            header = response.read(16)
            return (header.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n'))
                    or header[8:12] in (b'WEBP', b'avif'))
    except (OSError, ValueError):
        return False


def bilibili_api(query):
    params = urlencode({'search_type': 'video', 'keyword': query})
    url = 'https://api.bilibili.com/x/web-interface/search/type?' + params
    with urlopen(url, timeout=8) as response:
        data = json.load(response)
        status = response.status
    code = data.get('code')
    if code != 0:
        return dict(status=status, items=[], signals={'api_code': code})
    rows = []
    for video in (data.get('data') or {}).get('result') or []:
        pic = video.get('pic') or ''
        rows.append(dict(url='https://www.bilibili.com/video/' + video['bvid'],
                         title=video['title'], views=str(video.get('play', '')),
                         thumbnail={'src': 'https:' + pic if pic.startswith('//') else pic}))
    return dict(status=status, items=normalize('bilibili', rows))


def probe(site, query):
    try:
        result = (bilibili_api(query) if site == 'bilibili-api'
                  else public_search(site, query, diagnostics=True))
        if result.get('signals'):
            print(site, result['signals'], flush=True)
        items = result['items']
    except HTTPError as error:
        return f'HTTP {error.code}', 0, 0, 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        return type(error).__name__, 0, 0, 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        covers = sum(pool.map(check_cover, items))
    views = sum('views' in item for item in items)
    return f"HTTP {result['status']}", len(items), covers, views


if __name__ == '__main__':
    rows = ['|关键词|平台|搜索状态|视频|封面|播放量字段|', '|---|---|---|---|---|---|']
    for query in ('自动驾驶', '机器人路径规划'):
        for site in ('youtube', 'bilibili', 'bilibili-api'):
            status, count, covers, views = probe(site, query)
            row = f'|{query}|{site}|{status}|{count}|{covers}|{views}|'
            print(row, flush=True)
            rows.append(row)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as report:
            print('\n'.join(rows), file=report)
