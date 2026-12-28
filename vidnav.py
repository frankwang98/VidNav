import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen

SITES = {"youtube": "youtube.com/watch", "bilibili": "bilibili.com/video/",
         "douyin": "douyin.com/video/"}
POOL = ThreadPoolExecutor(max_workers=2)


def video_id(site, url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    domain = SITES[site].split('/')[0]
    if parts.hostname not in (domain, 'www.' + domain, 'm.' + domain):
        return None
    if site == 'youtube':
        value = parse_qs(parts.query).get('v', [''])[0]
        if parts.path == '/watch' and re.fullmatch(r'[A-Za-z0-9_-]{11}', value):
            return value
    else:
        pattern = r'BV[A-Za-z0-9]{10}' if site == 'bilibili' else r'[0-9]{15,22}'
        match = re.fullmatch('/video/(' + pattern + ')/?', parts.path)
        if match:
            return match[1]


def normalize(site, rows):
    items = {}
    for row in rows:
        key = video_id(site, row.get('url') or '')
        title = html.unescape(re.sub('<[^>]+>', '', row.get('title') or '')).strip()
        if not key or not title or key in items:
            continue
        cover = (row.get('thumbnail') or {}).get('src') or ''
        items[key] = dict(id=key, title=title, cover=cover if cover.startswith('https://') else '')
        views = parse_views(row.get('views'))
        if views is not None:
            items[key]['views'] = views
        if len(items) == 10:
            break
    return list(items.values())


def parse_views(value):
    match = re.match(r'^(?:观看次数[:：]?\s*)?([\d,.]+)\s*([万亿萬億KMB]?)', (value or '').strip(), re.I)
    if not match:
        return None
    scale = {'万': 10000, '萬': 10000, '亿': 10**8, '億': 10**8,
             'K': 1000, 'M': 10**6, 'B': 10**9}
    try:
        return round(float(match[1].replace(',', '')) * scale.get(match[2].upper(), 1))
    except (ValueError, OverflowError):
        return None


def bilibili_rows(page):
    for card in page.split('bili-video-card__wrap')[1:]:
        link = re.search(r'/video/(BV[a-zA-Z0-9]{10})(?=[/?"#])', card)
        image = re.search(r'<img\b[^>]*>', card)
        alt = re.search(r'\balt="([^"]+)"', image[0]) if image else None
        title = alt or re.search(r'<h3\b[^>]*\btitle="([^"]+)"', card)
        cover = re.search(r'//[\w.-]+\.hdslb\.com/[^"\s@?]+', card)
        stats = re.search(r'bili-video-card__stats--item.*?</svg>\s*<span[^>]*>([^<]+)', card, re.S)
        if link and title:
            yield dict(url='https://www.bilibili.com/video/' + link[1], title=title[1],
                       views=stats[1] if stats else None,
                       thumbnail={'src': 'https:' + cover[0] if cover else ''})


def youtube_rows(page):
    marker = re.search(r'var ytInitialData\s*=\s*', page)
    if not marker:
        raise ValueError('Missing video data')
    root, _ = json.JSONDecoder().raw_decode(page, marker.end())
    stack = [root.get('contents')]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(reversed(node))
        elif isinstance(node, dict):
            video = node.get('videoRenderer')
            if video:
                title = ''.join(run.get('text', '') for run in video['title']['runs'])
                yield dict(url='https://www.youtube.com/watch?v=' + video['videoId'], title=title,
                           views=(video.get('viewCountText') or {}).get('simpleText'),
                           thumbnail={'src': 'https://i.ytimg.com/vi/' + video['videoId'] + '/hqdefault.jpg'})
            else:
                stack.extend(node.values())


def public_search(site, query, *, diagnostics=False):
    if site == 'bilibili':
        url = 'https://search.bilibili.com/all?' + urlencode(dict(keyword=query))
    else:
        url = 'https://www.youtube.com/results?' + urlencode(dict(search_query=query))
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'})
    with urlopen(request, timeout=6) as response:
        page = response.read().decode()
        rows = bilibili_rows(page) if site == 'bilibili' else youtube_rows(page)
        result = dict(items=normalize(site, rows))
        if diagnostics:
            result['status'] = response.status
            if site == 'bilibili':
                result['signals'] = {
                    'host': urlsplit(response.url).hostname, 'chars': len(page),
                    'ids': len(set(re.findall(r'BV[a-zA-Z0-9]{10}', page))),
                    'cards': page.count('bili-video-card__wrap'),
                    'verification': any(t in page for t in ('安全验证', '访问异常', '风控', '验证中心')),
                    'error_page': '出错啦' in page,
                }
        return result


def search(site, query):
    try:
        return public_search(site, query)
    except HTTPError as error:
        return dict(error=f'搜索服务返回 HTTP {error.code}')
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return dict(error='搜索超时、网络异常或响应格式错误')


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, mime, status=200):
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/':
            return self.reply(Path(__file__).with_name('index.html').read_bytes(), 'text/html')
        static = {'/channels.html': ('channels.html', 'text/html'), '/curated.json': ('curated.json', 'application/json')}
        if url.path in static:
            filename, mime = static[url.path]
            return self.reply(Path(__file__).with_name(filename).read_bytes(), mime)
        if url.path != '/api/search':
            return self.send_error(404)
        query = parse_qs(url.query).get('q', [''])[0].strip()
        if not 1 <= len(query) <= 120 or self.headers.get('X-VidNav') != '1':
            return self.send_error(400)
        jobs = {site: POOL.submit(search, site, query) for site in ('youtube', 'bilibili')}
        result = {site: job.result() for site, job in jobs.items()}
        self.reply(json.dumps(result).encode(), 'application/json')


if __name__ == '__main__':
    print('http://127.0.0.1:8765', flush=True)
    ThreadingHTTPServer(('127.0.0.1', 8765), Handler).serve_forever()
