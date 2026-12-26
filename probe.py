"""Check public search results and thumbnail signatures without storing media."""
import os
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import urlopen

from vidnav import public_search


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


def probe(site, query):
    try:
        items = public_search(site, query)['items']
    except HTTPError as error:
        return f'HTTP {error.code}', 0, 0, 0
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        return type(error).__name__, 0, 0, 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        covers = sum(pool.map(check_cover, items))
    views = sum('views' in item for item in items)
    return 'HTTP 200', len(items), covers, views


if __name__ == '__main__':
    rows = ['|关键词|平台|搜索状态|视频|封面|播放量字段|', '|---|---|---|---|---|---|']
    for query in ('自动驾驶', '机器人路径规划'):
        for site in ('youtube', 'bilibili'):
            status, count, covers, views = probe(site, query)
            row = f'|{query}|{site}|{status}|{count}|{covers}|{views}|'
            print(row, flush=True)
            rows.append(row)
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as report:
            print('\n'.join(rows), file=report)
