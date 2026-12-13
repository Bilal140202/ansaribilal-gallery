import json, os, html, re, sys

SITE = '/tmp/site'
BASE = 'https://ansaribilal.art'

raw = open('/tmp/post.md').read().strip().split('\n')
title = raw[0].strip()
paras = [p.strip() for p in '\n'.join(raw[1:]).split('\n\n') if p.strip()]

SLUG = 'why-i-built-this'
DATE = '2026-12-12'
DATE_HUMAN = '12 December 2026'

def esc(s):
    return html.escape(s, quote=True)

body = '\n'.join(f'<p>{esc(p)}</p>' for p in paras)
desc = esc(paras[0][:155])

HEAD = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title} — ansaribilal.art</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="article">
<meta property="og:url" content="{canon}">
<meta property="og:site_name" content="ansaribilal.art">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="https://ansaribilal-gallery.netlify.app/og/post.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="https://ansaribilal-gallery.netlify.app/og/post.jpg">
<meta name="theme-color" content="#0b0b0c">
<link rel="icon" href="/logo-240.png" sizes="240x240" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/style.css?v=2">
</head>
<body class="post article">
<header class="bar">
  <a class="back" href="/">&#8592; Gallery</a>
  <a class="back" href="/projects/" style="margin-left:auto;font-weight:400">Projects</a>
</header>
<main class="wrap">
  <article class="piece">
    <h1>{title}</h1>
    <p class="stamp"><time datetime="{date}">{human}</time></p>
{body}
    <p class="stamp end-note">The gallery is at <a href="/">ansaribilal.art</a>.</p>
  </article>
</main>
</body>
</html>
'''

os.makedirs(f'{SITE}/blog/{SLUG}', exist_ok=True)
# Never overwrite a post page that is already live unless --force is passed:
# this script builds one post from /tmp/post.md, and a stale /tmp/post.md
# would silently replace a published page with the wrong article.
_target = f'{SITE}/blog/{SLUG}/index.html'
_write_post = not (os.path.exists(_target) and '--force' not in sys.argv)
if not _write_post:
    print(f'skipping {_target}: already exists (pass --force to overwrite)')
if _write_post:
  with open(f'{SITE}/blog/{SLUG}/index.html', 'w') as f:
    f.write(HEAD.format(title=esc(title), desc=desc, canon=f'{BASE}/blog/{SLUG}/',
                        date=DATE, human=DATE_HUMAN, body=body))

# blog index
index = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Writing — ansaribilal.art</title>
<meta name="description" content="Notes on building things, mostly about pictures and the words that make them.">
<link rel="canonical" href="{BASE}/blog/">
<meta name="theme-color" content="#0b0b0c">
<link rel="icon" href="/logo-240.png" sizes="240x240" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/style.css?v=2">
</head>
<body class="post article">
<header class="bar">
  <a class="back" href="/">&#8592; Gallery</a>
  <a class="back" href="/projects/" style="margin-left:auto;font-weight:400">Projects</a>
</header>
<main class="wrap">
  <article class="piece">
    <h1>Writing</h1>
    <ul class="posts">
      <li>
        <a href="/blog/{SLUG}/">{esc(title)}</a>
        <span class="stamp">{DATE_HUMAN}</span>
      </li>
    </ul>
  </article>
</main>
</body>
</html>
'''
os.makedirs(f'{SITE}/blog', exist_ok=True)
# This script was written for the first post. Later posts were added by hand,
# so writing the index blindly would drop them. Keep every entry already in the
# index, add this one if it is missing, newest first.
existing = ''
if os.path.exists(f'{SITE}/blog/index.html'):
    existing = open(f'{SITE}/blog/index.html').read()
items = re.findall(r'<li>.*?</li>', existing, re.S)
new_item = f'''      <li>
        <a href="/blog/{SLUG}/">{esc(title)}</a>
        <span class="stamp">{DATE_HUMAN}</span>
      </li>'''
if f'/blog/{SLUG}/' not in existing:
    items.insert(0, new_item)
if items:
    index = re.sub(r'<ul class="posts">.*?</ul>', '<ul class="posts">\n' + '\n'.join(items) + '\n    </ul>', index, flags=re.S)
open(f'{SITE}/blog/index.html', 'w').write(index)

# projects page
projects = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Projects — ansaribilal.art</title>
<meta name="description" content="Things I have built, with the links to where they live.">
<link rel="canonical" href="{BASE}/projects/">
<meta name="theme-color" content="#0b0b0c">
<link rel="icon" href="/logo-240.png" sizes="240x240" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/style.css?v=2">
</head>
<body class="post article">
<header class="bar">
  <a class="back" href="/">&#8592; Gallery</a>
  <a class="back" href="/blog/" style="margin-left:auto;font-weight:400">Writing</a>
</header>
<main class="wrap">
  <article class="piece">
    <h1>Projects</h1>
    <div class="project">
      <h2><a href="/">ansaribilal.art</a></h2>
      <p class="stamp">Prompt archive · 2026</p>
      <p>Nineteen thousand pictures and the prompts that made them, in one grid you can search. Every picture opens as its own page with the prompt, a copy button, a download, a link to the original where it still exists, and a dozen neighbours. Search runs on the prompt text, and the filters cover model, shape and style.</p>
      <p><a class="btn" href="/">Open the gallery</a> <a class="btn" href="/blog/why-i-built-this/">Why I built it</a></p>
    </div>
  </article>
</main>
</body>
</html>
'''
os.makedirs(f'{SITE}/projects', exist_ok=True)
open(f'{SITE}/projects/index.html', 'w').write(projects)

# 404
notfound = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Not here — ansaribilal.art</title>
<meta name="robots" content="noindex">
<link rel="icon" href="/logo-240.png" sizes="240x240" type="image/png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/style.css?v=2">
</head>
<body class="post article">
<header class="bar"><a class="back" href="/">&#8592; Gallery</a></header>
<main class="wrap">
  <article class="piece">
    <h1>That page isn't here</h1>
    <p>The link may be old, or the picture may have been removed. The gallery is still where you left it.</p>
    <p><a class="btn primary" href="/">Back to the gallery</a></p>
  </article>
</main>
</body>
</html>
'''
open(f'{SITE}/404.html', 'w').write(notfound)

# sitemap + robots
urls = [f'{BASE}/', f'{BASE}/blog/', f'{BASE}/projects/']
# Every blog post that actually exists on disk, not just this script's own.
if os.path.isdir(f'{SITE}/blog'):
    for entry in sorted(os.listdir(f'{SITE}/blog')):
        if os.path.exists(f'{SITE}/blog/{entry}/index.html'):
            urls.insert(2, f'{BASE}/blog/{entry}/')
for p in range(193):
    pass
ids = []
for p in range(193):
    with open(f'{SITE}/data/p{p}.json') as f:
        ids.extend(x['i'] for x in json.load(f))
urls += [f'{BASE}/p/{i}/' for i in ids]
with open(f'{SITE}/sitemap.xml', 'w') as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    for u in urls:
        f.write(f'  <url><loc>{u}</loc></url>\n')
    f.write('</urlset>\n')
open(f'{SITE}/robots.txt', 'w').write(
    'User-agent: *\nAllow: /\nDisallow: /data/\n\nSitemap: %s/sitemap.xml\n' % BASE)

print('blog+projects+404+sitemap written, urls', len(urls))
