import json, os, html, shutil, math, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://ansaribilal.art'
PER = 48
COLL = {c['slug']: c for c in json.load(open(f'{ROOT}/data/collections.json'))}
facets = json.load(open(f'{ROOT}/data/facets.json'))
by_cat = {}
for rec in facets:
    pid, img, model, aspect, cat, w, h = rec
    by_cat.setdefault(cat, []).append((pid, img, model, aspect, w, h))

LABEL = {'portraits':'Portrait','characters':'Character','fashion-beauty':'Fashion and beauty',
         'anime-illustration':'Anime and illustration','cinematic':'Cinematic',
         'fantasy-scifi':'Fantasy and sci-fi','advertising':'Advertising','branding':'Branding',
         'storyboard':'Storyboard','product-photograph':'Product photography',
         'landscape-nature':'Landscape and nature'}
BUILD = list(LABEL)

def esc(s): return html.escape(s or '', quote=True)

def page_url(slug, n):
    return f'/style/{slug}/' if n == 1 else f'/style/{slug}/{n}/'

def card(rec):
    pid, img, model, aspect, w, h = rec
    return (f'<a class="card" href="/p/{pid}/">'
            f'<img src="{esc(img)}" width="{w}" height="{h}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">'
            f'<span class="cap">{esc(model)}</span></a>')

SCRIPT = """<script>
document.addEventListener('error', function (e) {
  var img = e.target;
  if (!img || img.tagName !== 'IMG' || !img.closest('.sgrid')) return;
  if (!img.dataset.retry) {
    img.dataset.retry = '1';
    setTimeout(function () {
      var s = img.getAttribute('src') || '';
      img.setAttribute('src', s + (s.indexOf('?') > -1 ? '&' : '?') + 'retry=1');
    }, 1500);
    return;
  }
  var card = img.closest('.card');
  var cap = card && card.querySelector('.cap');
  var name = (cap && cap.textContent || '').trim() || 'Image unavailable';
  img.style.display = 'none';
  if (card) {
    card.classList.add('missed');
    var ph = document.createElement('div');
    ph.className = 'ph';
    ph.textContent = name;
    card.insertBefore(ph, card.firstChild);
  }
}, true);
</script>
"""

HEAD = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canon}">
{prev}{next}<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{ogimg}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/logo-240.png" sizes="240x240" type="image/png">
<link rel="stylesheet" href="/style.css?v=3">
<style>
.stylewrap{{max-width:1100px;margin:0 auto;padding:18px 14px 60px}}
.stylewrap h1{{font-size:clamp(22px,4vw,34px);margin:18px 0 6px}}
.stylewrap p.lead{{opacity:.75;margin:0 0 18px;max-width:60ch}}
.sgrid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}}
.sgrid .card{{display:block;position:relative;border-radius:10px;overflow:hidden;background:#141416}}
.sgrid img{{width:100%;height:auto;display:block}}
.sgrid .card{{display:block;position:relative;border-radius:10px;overflow:hidden;background:#141416;min-height:120px}}
.sgrid .ph{{display:grid;place-items:center;min-height:180px;padding:10px;text-align:center;font-size:12px;line-height:1.3;color:#c9c9cf;background:#1b1b1f}}
.sgrid .card.missed{{outline:1px solid #2a2a30}}
.sgrid .cap{{position:absolute;left:0;right:0;bottom:0;font-size:11px;padding:4px 6px;background:linear-gradient(transparent,rgba(0,0,0,.72));color:#fff}}
.pager{{display:flex;gap:10px;align-items:center;justify-content:center;margin:26px 0 8px;flex-wrap:wrap}}
.pager a,.pager span{{padding:8px 12px;border-radius:8px;background:#1b1b1f;color:#eee;text-decoration:none;font-size:14px}}
.pager span.cur{{background:#333}}
.catlist{{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 0}}
.catlist a{{padding:6px 10px;border-radius:999px;background:#1b1b1f;color:#ddd;text-decoration:none;font-size:13px}}
.catlist a.cur{{background:#eee;color:#111}}
</style>
</head>
<body>
<header class="bar"><a class="back" href="/">&#8592; Gallery</a><span class="count">{slug}</span></header>
<main class="stylewrap">
<h1>{h1}</h1>
<p class="lead">{lead}</p>
<div class="sgrid">
{cards}
</div>
<div class="pager">{pager}</div>
<div class="catlist">{cats}</div>
</main>
{retry}</body>
</html>
'''

shutil.rmtree(f'{ROOT}/style', ignore_errors=True)
written = 0
urls = []
for slug in BUILD:
    recs = by_cat.get(slug, [])
    if not recs:
        continue
    # "strongest": portrait-oriented first, then the rest; stable within groups
    recs = sorted(recs, key=lambda r: (0 if (r[5] or 0) >= (r[4] or 1) else 1, r[0]))
    total = len(recs)
    pages = math.ceil(total / PER)
    label = LABEL[slug]
    for n in range(1, pages + 1):
        chunk = recs[(n-1)*PER: n*PER]
        title = f'{label} AI prompts — {total:,} examples with images — ansaribilal.art' if n == 1 else f'{label} AI prompts, page {n} of {pages} — ansaribilal.art'
        desc = (f'{total:,} {label.lower()} image prompts from the archive, each shown with the picture it produced.'
                + ('' if n == 1 else f' Page {n} of {pages}.'))
        canon = BASE + page_url(slug, n)
        prev = f'<link rel="prev" href="{BASE}{page_url(slug, n-1)}">\n' if n > 1 else ''
        nxt = f'<link rel="next" href="{BASE}{page_url(slug, n+1)}">\n' if n < pages else ''
        pager = []
        if n > 1: pager.append(f'<a href="{page_url(slug, n-1)}" rel="prev">Previous</a>')
        pager.append(f'<span class="cur">Page {n:,} of {pages:,}</span>')
        if n < pages: pager.append(f'<a href="{page_url(slug, n+1)}" rel="next">Next</a>')
        cats = ''.join(
            f'<a class="cur" href="{page_url(slug,1)}">{LABEL[slug]}</a>' if s == slug
            else f'<a href="{page_url(s,1)}">{LABEL[s]}</a>'
            for s in BUILD if s in by_cat)
        out = HEAD.format(
            title=esc(title), desc=esc(desc), canon=canon, prev=prev, next=nxt,
            ogimg=BASE + (COLL.get(slug, {}).get('cover') or ''),
            slug=esc(slug), h1=esc(f'{label} AI prompts'),
            lead=esc(desc), cards='\n'.join(card(r) for r in chunk),
            pager=''.join(pager), cats=cats, retry=SCRIPT)
        d = f'{ROOT}{page_url(slug, n)}'
        os.makedirs(d, exist_ok=True)
        open(f'{d}index.html', 'w', encoding='utf-8').write(out)
        written += 1
        urls.append(canon)
print(json.dumps({'pages_written': written, 'categories': {s: len(by_cat.get(s, [])) for s in BUILD},
                  'urls': len(urls)}, indent=1))
json.dump(urls, open('/tmp/style-urls.json', 'w'))
