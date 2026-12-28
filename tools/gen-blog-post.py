#!/usr/bin/env python3
"""Render a markdown post into blog/<slug>/index.html plus the index, feed and sitemap entries.

usage: gen-blog-post.py <markdown> <slug> <description> <published-date> [updated-date]
"""
import html, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://ansaribilal.art'

md_path, slug, desc, pub_date = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
upd_date = sys.argv[5] if len(sys.argv) > 5 else pub_date

def human(d):
    y, m, dd = d.split('-')
    months = ['January','February','March','April','May','June','July','August','September','October','November','December']
    return f'{int(dd)} {months[int(m)-1]} {y}'

def inline(t):
    t = html.escape(t, quote=False)
    slots = []
    def keep(html_bit):
        slots.append(html_bit)
        return f'\x00{len(slots)-1}\x00'
    t = re.sub(r'\[([^\]]+)\]\((/[^)]*)\)', lambda m: keep(f'<a href="{m.group(2)}">{m.group(1)}</a>'), t)
    t = re.sub(r'\[([^\]]+)\]\((https?://[^)]*)\)', lambda m: keep(f'<a href="{m.group(2)}">{m.group(1)}</a>'), t)
    t = re.sub(r'https?://[^\s<)\x00*]+', lambda m: keep(f'<a href="{m.group(0)}">{m.group(0)}</a>'), t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'(?<![\w*])\*([^*\n]+)\*(?![\w*])', r'<em>\1</em>', t)
    t = re.sub(r'(?<![\w*])\*([^*\n]+)\*(?![\w*])', r'<em>\1</em>', t)
    while '\x00' in t:
        t = re.sub(r'\x00(\d+)\x00', lambda m: slots[int(m.group(1))], t)
    return t

lines = open(md_path, encoding='utf-8').read().split('\n')
title = None
blocks = []          # (kind, payload)
i = 0
para = []
def flush():
    global para
    if para:
        blocks.append(('p', ' '.join(para).strip()))
        para = []
while i < len(lines):
    ln = lines[i]
    if ln.startswith('# ') and title is None:
        flush(); title = ln[2:].strip(); i += 1; continue
    if ln.startswith('### '):
        flush(); blocks.append(('h3', ln[4:].strip())); i += 1; continue
    if ln.startswith('## '):
        flush(); blocks.append(('h2', ln[3:].strip())); i += 1; continue
    if ln.startswith('```'):
        flush(); i += 1; buf = []
        while i < len(lines) and not lines[i].startswith('```'):
            buf.append(lines[i]); i += 1
        i += 1
        blocks.append(('code', '\n'.join(buf).strip('\n'))); continue
    m = re.match(r'!\[([^\]]*)\]\(([^)]+)\)', ln.strip())
    if m:
        flush(); blocks.append(('img', (m.group(1), m.group(2)))); i += 1; continue
    if ln.strip().startswith('- '):
        flush(); items = []
        while i < len(lines) and lines[i].strip().startswith('- '):
            items.append(lines[i].strip()[2:].strip()); i += 1
        blocks.append(('ul', items)); continue
    if ln.startswith('Updated ') and len(ln) < 60:
        flush(); blocks.append(('updated', ln.strip())); i += 1; continue
    if not ln.strip():
        flush(); i += 1; continue
    para.append(ln.strip()); i += 1
flush()

assert title, 'no h1 in markdown'
body = []
for kind, val in blocks:
    if kind == 'p':
        body.append(f'<p>{inline(val)}</p>')
    elif kind == 'h2':
        body.append(f'<h2>{html.escape(val, quote=False)}</h2>')
    elif kind == 'h3':
        body.append(f'<h3>{html.escape(val, quote=False)}</h3>')
    elif kind == 'img':
        alt, src = val
        body.append(f'<figure class="shot"><img src="{html.escape(src, quote=True)}" alt="{html.escape(alt, quote=True)}" loading="lazy" decoding="async"></figure>')
    elif kind == 'ul':
        lis = ''.join(f'<li>{inline(x)}</li>' for x in val)
        body.append(f'<ul class="plain">{lis}</ul>')
    elif kind == 'updated':
        if upd_date != pub_date:
            body.append(f'<p class="stamp updated"><time datetime="{upd_date}">{html.escape(val, quote=False)}</time></p>')
    elif kind == 'code':
        esc = html.escape(val, quote=False)
        body.append('<div class="pblock">'
                    '<button class="copybtn" type="button">Copy prompt</button>'
                    f'<pre class="prompttext">{esc}</pre></div>')

STYLE = """<style>
.pblock{position:relative;margin:10px 0 22px;border:1px solid color-mix(in srgb,var(--fg) 12%,transparent);border-radius:var(--radius);background:color-mix(in srgb,var(--fg) 3%,transparent)}
.pblock .prompttext{margin:0;padding:38px 14px 14px;white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px;line-height:1.55;color:color-mix(in srgb,var(--fg) 88%,transparent);font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.copybtn{position:absolute;top:8px;right:8px;appearance:none;border:1px solid color-mix(in srgb,var(--fg) 18%,transparent);background:var(--bg);color:var(--fg);border-radius:999px;padding:5px 12px;font:inherit;font-size:12px;cursor:pointer}
.copybtn:hover{background:color-mix(in srgb,var(--fg) 8%,transparent)}
.shot{margin:12px 0 6px}
.shot img{width:100%;height:auto;display:block;border-radius:var(--radius);background:var(--card)}
.piece h3{margin:28px 0 6px;font-size:17px}
.piece ul.plain{padding-left:18px}
.bar .back + .back{margin-left:14px;padding-left:14px;border-left:1px solid color-mix(in srgb,var(--fg) 18%,transparent)}
</style>
"""

COPY_JS = """<script>
document.querySelectorAll('.pblock').forEach(function(box){
  var btn = box.querySelector('.copybtn'), pre = box.querySelector('.prompttext');
  if (!btn || !pre) return;
  btn.addEventListener('click', function(){
    var text = pre.textContent;
    function done(){ btn.textContent = 'Copied'; setTimeout(function(){ btn.textContent = 'Copy prompt'; }, 1600); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function(){ fallback(text); });
    } else { fallback(text); }
    function fallback(t){
      var ta = document.createElement('textarea'); ta.value = t; ta.style.position='fixed'; ta.style.opacity='0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); done(); } catch(e) { btn.textContent = 'Copy failed'; }
      document.body.removeChild(ta);
    }
  });
});
</script>
"""

url = f'{BASE}/blog/{slug}/'
h = html.escape
page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{h(title, quote=False)} — ansaribilal.art</title>
<meta name="description" content="{h(desc, quote=True)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="ansaribilal.art">
<meta property="og:title" content="{h(title, quote=True)}">
<meta property="og:description" content="{h(desc, quote=True)}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{h(title, quote=True)}">
<meta name="twitter:description" content="{h(desc, quote=True)}">
<meta name="theme-color" content="#0b0b0c">
<link rel="icon" href="/logo-240.png" sizes="240x240" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="alternate" type="application/atom+xml" title="Writing — ansaribilal.art" href="/blog/feed.xml">
<link rel="stylesheet" href="/style.css?v=3">
{STYLE}<script type="application/ld+json">{{"@context": "https://schema.org", "@type": "BlogPosting", "headline": {json.dumps(title)}, "description": {json.dumps(desc)}, "datePublished": "{pub_date}", "dateModified": "{upd_date}", "url": "{url}", "mainEntityOfPage": {{"@type": "WebPage", "@id": "{url}"}}, "author": {{"@type": "Person", "name": "Ansari Bilal", "url": "https://ansaribilal.com", "sameAs": ["https://github.com/Bilal140202", "https://dev.to/ansaribilal"]}}, "publisher": {{"@type": "Person", "name": "Ansari Bilal", "url": "https://ansaribilal.com"}}, "isPartOf": {{"@type": "Blog", "name": "Writing — ansaribilal.art", "url": "https://ansaribilal.art/blog/"}}, "inLanguage": "en"}}</script>
</head>
<body class="post article">
<header class="bar">
  <a class="back" href="/">&#8592; Gallery</a>
  <a class="back" href="/blog/" style="font-weight:400">Writing</a>
  <a class="back" href="/projects/" style="margin-left:auto;font-weight:400">Projects</a>
</header>
<main class="wrap">
  <article class="piece">
    <h1>{h(title, quote=False)}</h1>
    <p class="stamp"><time datetime="{pub_date}">{human(pub_date)}</time> · By <a href="https://ansaribilal.com">Ansari Bilal</a></p>
{chr(10).join(body)}
    <p class="stamp end-note">The archive is at <a href="/">ansaribilal.art</a>.</p>
  </article>
</main>
{COPY_JS}</body>
</html>
'''
os.makedirs(f'{ROOT}/blog/{slug}', exist_ok=True)
open(f'{ROOT}/blog/{slug}/index.html', 'w', encoding='utf-8').write(page)

# blog index entry
bi_path = f'{ROOT}/blog/index.html'
bi = open(bi_path, encoding='utf-8').read()
if f'/blog/{slug}/' not in bi:
    anchor = '    <ul class="posts">\n'
    entry = f'      <li>\n        <a href="/blog/{slug}/">{h(title, quote=False)}</a>\n        <span class="stamp">{human(pub_date)}</span>\n      </li>\n'
    bi = bi.replace(anchor, anchor + entry, 1)
    open(bi_path, 'w', encoding='utf-8').write(bi)

# feed entry
feed_path = f'{ROOT}/blog/feed.xml'
feed = open(feed_path, encoding='utf-8').read()
if url not in feed:
    ts = f'{pub_date}T09:00:00+05:30'
    fentry = (f'  <entry>\n    <title>{h(title, quote=False)}</title>\n    <link href="{url}"/>\n    <id>{url}</id>\n'
              f'    <updated>{ts}</updated>\n    <published>{ts}</published>\n    <summary>{h(desc, quote=False)}</summary>\n  </entry>\n')
    feed = feed.replace('  <entry>', fentry + '  <entry>', 1)
    feed = re.sub(r'<updated>[^<]*</updated>', f'<updated>{ts}</updated>', feed, count=1)
    open(feed_path, 'w', encoding='utf-8').write(feed)

# sitemap
sm_path = f'{ROOT}/sitemap.xml'
sm = open(sm_path, encoding='utf-8').read()
if url not in sm:
    sm = sm.replace('</urlset>', f'  <url><loc>{url}</loc><lastmod>{upd_date}</lastmod></url>\n</urlset>', 1)
    open(sm_path, 'w', encoding='utf-8').write(sm)

print(json.dumps({'slug': slug, 'title': title, 'blocks': len(blocks),
                  'prompt_blocks': sum(1 for k, _ in blocks if k == 'code'),
                  'images': sum(1 for k, _ in blocks if k == 'img'),
                  'bytes': len(page)}))
