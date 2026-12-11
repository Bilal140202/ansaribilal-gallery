import gzip, json, io, os, zipfile, html, shutil, math, re
from collections import defaultdict

SITE = '/tmp/site'
BASE = 'https://ansaribilal.art'                      # canonical address
ASSET = 'https://ansaribilal-gallery.netlify.app'     # where the files are served today

man = {}
for l in open('/tmp/manifest.jsonl'):
    r = json.loads(l)
    if r.get('status') == 'persisted':
        man[r['promptId']] = r
pmap = {}
for l in open('/tmp/preview-map-v2.jsonl'):
    r = json.loads(l)
    pmap[r['promptId']] = r['url']

orig_map = {}
try:
    orig_map = json.load(open('/tmp/orig-map.json'))
except Exception:
    pass

z = zipfile.ZipFile('/tmp/v2.zip')
ex = {}
for l in gzip.GzipFile(fileobj=io.BytesIO(z.read('all-prompts.jsonl.gz'))):
    r = json.loads(l)
    if r['prompt_id'] in pmap:
        ex[r['prompt_id']] = r

ids = sorted(pmap.keys())

def orig_url(r):
    sid = r.get('source_id')
    srid = str(r.get('source_record_id') or '')
    pr = r.get('parameters')
    try:
        pr = json.loads(pr) if isinstance(pr, str) else (pr or {})
    except Exception:
        pr = {}
    if sid == 'meigen' and srid and not srid.startswith('community_'):
        return f'https://images.meigen.ai/tweets/{srid}/0.jpg'
    if sid == 'mikumiku':
        u = pr.get('site_file_path')
        return u if isinstance(u, str) and u.startswith('https://') else None
    if sid == 'shuixian':
        v = pr.get('site_image_path')
        return ('https://r2.qqsrc.com/' + v.lstrip('/')) if isinstance(v, str) and v else None
    return orig_map.get(r['prompt_id'])

# group for "related": same source + same first category, else same source, else same category
groups = defaultdict(list)
for i in ids:
    r = ex[i]
    cats = r.get('categories') or []
    cat = cats[0] if cats else ''
    groups[(r.get('source_id'), cat)].append(i)
by_source = defaultdict(list)
by_cat = defaultdict(list)
for i in ids:
    r = ex[i]
    by_source[r.get('source_id')].append(i)
    for c in (r.get('categories') or []):
        by_cat[c].append(i)

def related(i, n=12):
    r = ex[i]
    cats = r.get('categories') or []
    cat = cats[0] if cats else ''
    pool = [x for x in groups[(r.get('source_id'), cat)] if x != i]
    if len(pool) < n:
        pool += [x for x in by_source[r.get('source_id')] if x != i and x not in pool]
    if len(pool) < n and cat:
        pool += [x for x in by_cat[cat] if x != i and x not in pool]
    if len(pool) < n:
        pool += [x for x in ids if x != i and x not in pool]
    # deterministic, spread through the pool rather than the first N
    step = max(1, len(pool) // n)
    out = []
    for k in range(0, min(len(pool), n * step), step):
        out.append(pool[k])
        if len(out) == n:
            break
    return out[:n]

def clean(s, n):
    s = re.sub(r'\s+', ' ', (s or '')).strip()
    return s[:n]

def esc(s):
    return html.escape(s, quote=True)

def aspect(w, h):
    if not w or not h:
        return ''
    from math import gcd
    g = gcd(w, h)
    a, b = w // g, h // g
    if a > 40 or b > 40:
        return f'{w/h:.2f}:1'
    return f'{a}:{b}'

shutil.rmtree(SITE + '/p', ignore_errors=True)
os.makedirs(SITE + '/p', exist_ok=True)


HEAD = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{ogimg}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{ogimg}">
<meta property="og:url" content="{canon}">
<meta property="og:site_name" content="ansaribilal.art">
<meta property="og:image:alt" content="{alt}">
<meta name="theme-color" content="#0b0b0c">
<link rel="icon" href="/logo-240.png" sizes="240x240" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/style.css?v=2">
</head>
<body class="post">
<header class="bar">
  <a class="back" id="back" href="/">&#8592; Gallery</a>
  <span class="count">{id}</span>
</header>
<main class="wrap">
  <figure class="hero">
    <img id="pic" src="{url}" width="{w}" height="{h}" alt="{alt}" fetchpriority="high" decoding="async">
  </figure>
  <section class="info">
    <div class="actions">
      <button id="copy" class="btn primary" type="button">Copy prompt</button>
      <button id="dl" class="btn" type="button">Download</button>
      {orig}
    </div>
    <dl class="meta">
      {meta}
    </dl>
    <details class="promptbox" open>
      <summary>Prompt</summary>
      <p id="prompt" class="loading">Loading the prompt&hellip;</p>
    </details>
    <p class="note" id="note"></p>
  </section>
  <section class="related">
    <h2>More like this</h2>
    <div class="rgrid" id="rel"></div>
  </section>
</main>
<script>window.__P={{"id":"{id}","shard":{shard},"pos":{pos}}};</script>
<script src="/post.js?v=2" defer></script>
</body>
</html>
'''

per_shard = 100
txt_shard = {}
count = 0
for idx, i in enumerate(ids):
    m = man.get(i) or {}
    r = ex[i]
    url = pmap[i]
    w, h = m.get('width') or 0, m.get('height') or 0
    prompt = (r.get('prompt_original') or '').strip()
    label = clean(r.get('title_original') or prompt, 70) or i
    title = esc(f'{label} — ansaribilal.art')
    desc = esc(clean(prompt, 155))
    canon = f'{BASE}/p/{i}/'
    ogimg = ASSET + url
    alt = esc(clean(r.get('title_original') or prompt, 120) or 'AI prompt image')
    meta_rows = []
    model = (r.get('model_name') or '').strip()
    if model and model != 'other':
        meta_rows.append(('Model', esc(model)))
    if w and h:
        meta_rows.append(('Size', f'{w} &times; {h} px'))
        ar = aspect(w, h)
        if ar:
            meta_rows.append(('Aspect', esc(ar)))
    srcname = (r.get('source_name') or '').strip()
    srcurl = (r.get('source_url') or '').strip()
    if srcname and srcurl:
        meta_rows.append(('Source', f'<a href="{esc(srcurl)}" rel="noopener nofollow" target="_blank">{esc(srcname)}</a>'))
    elif srcname:
        meta_rows.append(('Source', esc(srcname)))
    author = (r.get('author_name') or '').strip()
    if author and author not in ('$undefined', 'anonymous', '匿名'):
        meta_rows.append(('Author', esc(author)))
    cats = r.get('categories') or []
    if cats:
        meta_rows.append(('Style', esc(', '.join(c.replace('-', ' ') for c in cats[:3]))))
    meta_html = '\n      '.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in meta_rows)
    ou = orig_url(r)
    orig = (f'<a class="btn" href="{esc(ou)}" target="_blank" rel="noopener nofollow">Original</a>'
            if ou else '')
    page = HEAD.format(
        title=title, desc=desc, canon=canon, ogimg=esc(ogimg), url=esc(url), w=w or 800, h=h or 800,
        alt=alt, id=esc(i), meta=meta_html, prompt=esc(prompt) or '&mdash;', orig=orig,
        shard=idx // per_shard, pos=idx % per_shard, js_prompt=json.dumps(prompt),
    )
    d = f'{SITE}/p/{i}'
    os.makedirs(d, exist_ok=True)
    with open(f'{d}/index.html', 'w') as f:
        f.write(page)
    txt_shard.setdefault(idx // per_shard, {})[i] = prompt
    count += 1

os.makedirs(f'{SITE}/data/txt', exist_ok=True)
for sh, data in txt_shard.items():
    with open(f'{SITE}/data/txt/{sh}.json', 'w') as f:
        json.dump(data, f, separators=(',', ':'), ensure_ascii=False)

print('pages', count, 'txt shards', len(txt_shard))
