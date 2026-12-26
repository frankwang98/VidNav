"""Build the static VidNav catalog and Pages entry point."""
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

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
    out = Path('dist')
    out.mkdir(exist_ok=True)
    (out / 'videos.json').write_text(json.dumps(catalog, ensure_ascii=False), encoding='utf-8')
    page = Path('index.html').read_text(encoding='utf-8')
    (out / 'index.html').write_text(page.replace('const libraryMode=false', 'const libraryMode=true'), encoding='utf-8')
