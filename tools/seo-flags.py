import glob, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = {'zh': r'[\u3400-\u9fff]', 'ru': r'[\u0400-\u04ff]', 'ar': r'[\u0600-\u06ff]',
           'th': r'[\u0e00-\u0e7f]', 'hi': r'[\u0900-\u097f]', 'ko': r'[\uac00-\ud7af]'}
LATIN = re.compile(r'[A-Za-z]')
prompts = {}
for f in glob.glob(f'{ROOT}/data/txt/*.json'):
    try:
        for k, v in json.load(open(f, encoding='utf-8')).items():
            prompts[k] = v if isinstance(v, str) else ''
    except Exception:
        pass

pages = sorted(p for p in glob.glob(f'{ROOT}/p/*/index.html'))
empty, langs = [], {}
for p in pages:
    pid = p.split('/')[-2]
    t = prompts.get(pid) or ''
    if not t.strip():
        empty.append(pid)
        continue
    lat = len(LATIN.findall(t))
    c = {s: len(re.findall(rx, t)) for s, rx in SCRIPTS.items()}
    total = lat + sum(c.values())
    if total == 0:
        continue
    best = max(c, key=lambda s: c[s])
    if c[best] > 0 and c[best] >= 0.5 * total:
        langs[pid] = best

noindexed = langset = 0
for p in pages:
    pid = p.split('/')[-2]
    s = open(p, encoding='utf-8').read()
    new = s
    if pid in empty and 'name="robots"' not in new:
        new = new.replace('<meta name="viewport"', '<meta name="robots" content="noindex,follow">\n<meta name="viewport"', 1)
    if pid in langs:
        new = new.replace('<p id="prompt">', f'<p id="prompt" lang="{langs[pid]}">', 1)
    if new != s:
        open(p, 'w', encoding='utf-8').write(new)
        if pid in empty: noindexed += 1
        if pid in langs: langset += 1

# sitemap: drop the noindexed pages
sm = f'{ROOT}/sitemap.xml'
locs = re.findall(r'<loc>([^<]+)</loc>', open(sm, encoding='utf-8').read())
drop = {f'https://ansaribilal.art/p/{pid}/' for pid in empty}
kept = [u for u in locs if u not in drop]
out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
out += [f'  <url><loc>{u}</loc><lastmod>2026-12-28</lastmod></url>' for u in kept]
out.append('</urlset>')
open(sm, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print(json.dumps({'noindex_pages': len(empty), 'noindex_written': noindexed,
                  'lang_pages': len(langs), 'lang_written': langset,
                  'lang_breakdown': {s: sum(1 for v in langs.values() if v == s) for s in SCRIPTS},
                  'sitemap_before': len(locs), 'sitemap_after': len(kept)}))
