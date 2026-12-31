"""Build the static VidNav catalog and Pages entry point."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlsplit

from vidnav import POOL, search


def collect(keywords, previous, lookup=search):
    now = datetime.now(timezone.utc).isoformat()
    topics = {}
    fresh = 0
    for word in keywords:
        topics[word] = {}
        jobs = {site: POOL.submit(lookup, site, word) for site in ('youtube', 'bilibili')}
        for site, job in jobs.items():
            result = job.result()
            items = result.get('items', [])
            if items:
                fresh += 1
                entry = dict(items=items, updated=now)
            else:
                old = previous.get(word, {}).get(site, {})
                entry = dict(items=old.get('items', []), updated=old.get('updated'), stale=True)
            topics[word][site] = entry
            print(word, site, len(items), result.get('error', ''), flush=True)
    if not fresh:
        raise RuntimeError('No fresh results, keeping the previous deployment')
    return dict(updated=now, topics=topics)


def read_curated(root=Path(__file__).resolve().parent):
    """Validate the manually maintained catalog before publishing it."""
    rows = json.loads((root / 'curated.json').read_text(encoding='utf-8'))
    kinds = {'film': {'电影', '电视剧'}, 'learn': {'纪录片', '英语频道'}}
    access_rank = {label: rank for rank, label in enumerate(
        ('免费', '公开入口', '限区免费', '待核实', '部分会员', '会员', '地区限制'))}
    def provider_rank(host):
        host = host.lower()
        for rank, domains in enumerate((('youtube.com', 'youtu.be'), ('bilibili.com', 'b23.tv'), ('cctv.com', 'cntv.cn'))):
            if any(host == d or host.endswith('.' + d) for d in domains):
                return rank
        return 3
    episode = re.compile(r'第\s*[\d一二三四五六七八九十百]+\s*集|(?:^|\s)EP\s*\d+\b|单集', re.I)
    if not isinstance(rows, list) or not rows:
        raise ValueError('Expected a nonempty curated list')
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id'] or row['id'] in ids:
            raise ValueError('Invalid or duplicate curated ID')
        ids.add(row['id'])
        if row.get('kind') not in kinds.get(row.get('channel'), set()):
            raise ValueError('Invalid curated channel or type')
        if any(not isinstance(row.get(field), str) or not row[field].strip()
               for field in ('title', 'subtitle', 'description')):
            raise ValueError('Missing curated information')
        if 'year' in row and (type(row['year']) is not int or not 1880 <= row['year'] <= 2100):
            raise ValueError('Invalid year')
        if 'cover' in row or 'cover_source' in row:
            for field in ('cover', 'cover_source'):
                value = row.get(field)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError('Missing curated cover provenance')
                image_url = urlsplit(value)
                if (image_url.scheme != 'https' or not image_url.hostname
                        or image_url.username or image_url.password):
                    raise ValueError('Invalid curated cover URL')
        if not isinstance(row.get('sources'), list) or not 1 <= len(row['sources']) <= 2:
            raise ValueError('Expected one or two curated sources')
        urls = set()
        provider_scopes = set()
        last_rank = (-1, -1)
        has_public = any(isinstance(s, dict) and s.get('access') in {'免费', '公开入口'}
                         for s in row['sources'])
        for source in row['sources']:
            if (not isinstance(source, dict) or
                any(not isinstance(source.get(field), str) or not source[field].strip()
                    for field in ('provider', 'scope', 'access', 'url'))):
                raise ValueError('Invalid curated source')
            url = urlsplit(source['url'])
            if (url.scheme != 'https' or not url.hostname or url.username or url.password
                    or source['access'] not in access_rank or source['url'] in urls):
                raise ValueError('Invalid or duplicate curated URL or access label')
            if episode.search(source['scope']):
                raise ValueError('Use a title-level or season-level collection, not an individual episode')
            key = (source['provider'], source['scope'])
            if key in provider_scopes:
                raise ValueError('Duplicate viewing scope on the same provider')
            if has_public and source['access'] in {'部分会员', '会员'}:
                raise ValueError('Paid sources are fallback only when no free/public collection is available')
            rank = (access_rank[source['access']], provider_rank(url.hostname))
            if rank < last_rank:
                raise ValueError('Curated sources must prioritize free and public access')
            last_rank = rank
            provider_scopes.add(key)
            urls.add(source['url'])
    return rows


def publish(catalog, out=Path('dist'), root=Path(__file__).resolve().parent):
    curated = read_curated(root)
    out.mkdir(exist_ok=True, parents=True)
    (out / 'videos.json').write_text(json.dumps(catalog, ensure_ascii=False), encoding='utf-8')
    page = (root / 'index.html').read_text(encoding='utf-8')
    (out / 'index.html').write_text(page.replace('const libraryMode=false', 'const libraryMode=true'), encoding='utf-8')
    (out / 'channels.html').write_text((root / 'channels.html').read_text(encoding='utf-8'), encoding='utf-8')
    (out / 'curated.json').write_text(json.dumps(curated, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    lines = Path('keywords.txt').read_text(encoding='utf-8').splitlines()
    words = list(dict.fromkeys(line.strip() for line in lines if line.strip()))
    if not words or any(len(word) > 120 for word in words):
        raise ValueError('Expected at least one keyword, max 120 characters each')
    previous = {}
    try:
        with urlopen('https://frankwang98.github.io/VidNav/videos.json', timeout=10) as response:
            previous = json.load(response)['topics']
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('Previous catalog unavailable:', error)
    catalog = collect(words, previous)
    publish(catalog)
