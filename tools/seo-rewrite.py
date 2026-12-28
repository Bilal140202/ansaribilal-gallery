import json, glob, re, html, hashlib, sys, os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 0

CAT = {'portraits':'Portrait','characters':'Character','anime-illustration':'Anime',
       'cinematic':'Cinematic','fantasy-scifi':'Fantasy','landscape-nature':'Landscape',
       'animals':'Animal','fashion-beauty':'Fashion','other':'Image','advertising':'Ad',
       'branding':'Branding','storyboard':'Storyboard','product-photograph':'Product',
       'image-editing':'Edit','architecture':'Architecture','posters-editorial':'Poster',
       'camera-lighting':'Lighting','art-styles':'Art style','food':'Food','video':'Video'}

items = {}
for f in glob.glob(f'{ROOT}/data/p*.json'):
    try:
        for x in json.load(open(f)):
            items[x['i']] = x
    except Exception:
        pass

by_cat = defaultdict(list)
for i, x in items.items():
    by_cat[x.get('c') or 'other'].append(i)
for k in by_cat:
    by_cat[k].sort()

CJK = re.compile(r'[\u0400-\u04ff\u0590-\u05ff\u0600-\u06ff\u0900-\u097f\u0e00-\u0e7f\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]')

def clean(s):
    return re.sub(r'\s+', ' ', (s or '')).strip()

def cut_words(s, n):
    if len(s) <= n:
        return s
    out = s[:n]
    if ' ' in out:
        out = out[:out.rfind(' ')]
    return out.rstrip(' ,;:-')

def label(a, n=58):
    a = clean(a)
    # first sentence if it fits, else word-boundary cut
    truncated = False
    m = re.match(r'(.+?[.!?])(\s|$)', a)
    if m and len(m.group(1)) <= n:
        s = m.group(1).rstrip('.')
    else:
        s = cut_words(a, n)
        truncated = len(s) < len(a)
    s = s.rstrip(' .,;:')
    STOP = {'a','an','the','of','with','in','on','at','and','for','to','by','from','as','is','that','which'}
    words = s.split()
    while words and words[-1].lower().strip('.,;:') in STOP:
        words.pop()
    s = ' '.join(words)
    if s and s[0].islower():
        s = s[0].upper() + s[1:]
    if truncated and s:
        s += '\u2026'
    return s

def too_thin(lab):
    bare = lab.rstrip('\u2026').strip()
    if not bare or len(bare) < 25:
        return True
    w = bare.split()
    return len(w) == 1 and bare[:1].isupper()

def panel_label(a, cat):
    lab = label(a)
    return cat if too_thin(lab) else lab

def desc_from(a, n=150):
    a = clean(a)
    out = ''
    for sent in re.split(r'(?<=[.!?])\s+', a):
        cand = (out + ' ' + sent).strip()
        if len(cand) > n:
            break
        out = cand
    if not out:
        out = cut_words(a, n)
    STOP = {'a','an','the','of','with','in','on','at','and','for','to','by','from','as','is','that','which','an.','or','but'}
    words = out.split()
    while words and words[-1].lower().strip('.,;:') in STOP:
        words.pop()
    out = ' '.join(words).rstrip(' .,;:') + '.'
    tail = ' AI-generated; the prompt and settings are on this page.'
    return out + tail if len(out) + len(tail) <= 165 else out

def related_static(i, k=6):
    x = items[i]
    cat = x.get('c') or 'other'
    pool = [y for y in by_cat[cat] if y != i]
    if len(pool) < k:
        pool += [y for y in sorted(items) if y != i and y not in pool]
    def prose(t):
        t = (t or '').strip()
        return bool(t) and not CJK.search(t) and t[0] not in '{[' and '":' not in t and t.count('{') == 0
    pool = [y for y in pool if prose(items[y].get('a'))]
    pool.sort(key=lambda y: hashlib.md5((i + y).encode()).hexdigest())
    out = []
    for y in pool[:k]:
        lab = panel_label(items[y].get('a') or '', CAT.get(items[y].get('c') or 'other', 'Image'))
        if not lab:
            continue
        out.append(f'<li><a href="/p/{y}/">{html.escape(lab)}</a></li>')
    return '<ul class="rlist">' + ''.join(out) + '</ul>'

TITLE_RE = re.compile(r'<title>(.*?)</title>', re.S)
DESC_RE = re.compile(r'<meta name="description" content="(.*?)">', re.S)
OGT_RE = re.compile(r'<meta property="og:title" content="(.*?)">', re.S)
OGD_RE = re.compile(r'<meta property="og:description" content="(.*?)">', re.S)
TWT_RE = re.compile(r'<meta name="twitter:title" content="(.*?)">', re.S)
TWD_RE = re.compile(r'<meta name="twitter:description" content="(.*?)">', re.S)
REL_RE = re.compile(r'<div class="rgrid" id="rel"></div>')

changed = skipped_cjk = rel_added = 0
samples = []
ids = sorted(items)
if LIMIT:
    ids = ids[:LIMIT]

for i in ids:
    p = f'{ROOT}/p/{i}/index.html'
    if not os.path.exists(p):
        continue
    s = open(p, encoding='utf-8').read()
    a = items[i].get('a') or ''
    if CJK.search(a):
        # no Latin text anywhere: English title from category + dimensions only
        x = items[i]
        if not (x.get('u') or '').strip():
            skipped_cjk += 1
            continue
        cat = CAT.get(x.get('c') or 'other', 'Image')
        w, h = x.get('w') or 0, x.get('h') or 0
        dims = f'{w} x {h}' if w and h else 'AI image'
        title = html.escape(f'{cat} prompt, {dims} — ansaribilal.art', quote=True)
        new = TITLE_RE.sub(f'<title>{title}</title>', s, count=1)
        new = OGT_RE.sub(f'<meta property="og:title" content="{title}">', new, count=1)
        new = TWT_RE.sub(f'<meta name="twitter:title" content="{title}">', new, count=1)
        if 'class="rlist"' not in new:
            block = related_static(i)
            new2 = REL_RE.sub(lambda m: block + m.group(0), new, count=1)
            if new2 != new:
                rel_added += 1
            new = new2
        if new != s:
            open(p, 'w', encoding='utf-8').write(new)
            changed += 1
        else:
            skipped_cjk += 1
        continue
    if not a.strip():
        continue
    cat = CAT.get(items[i].get('c') or 'other', 'Image')
    lab = label(a).rstrip('\u2026')
    if not lab:
        continue
    title = html.escape(f'{cat} prompt: {lab} — ansaribilal.art', quote=True)
    desc = html.escape(desc_from(a), quote=True)
    new = TITLE_RE.sub(f'<title>{title}</title>', s, count=1)
    new = DESC_RE.sub(f'<meta name="description" content="{desc}">', new, count=1)
    new = OGT_RE.sub(f'<meta property="og:title" content="{title}">', new, count=1)
    new = OGD_RE.sub(f'<meta property="og:description" content="{desc}">', new, count=1)
    new = TWT_RE.sub(f'<meta name="twitter:title" content="{title}">', new, count=1)
    new = TWD_RE.sub(f'<meta name="twitter:description" content="{desc}">', new, count=1)
    if 'class="rlist"' not in new:
        block = related_static(i)
        new2 = REL_RE.sub(lambda m: block + m.group(0), new, count=1)
        if new2 != new:
            rel_added += 1
        new = new2
    if new != s:
        open(p, 'w', encoding='utf-8').write(new)
        changed += 1
        if len(samples) < 5:
            samples.append((i, cat, lab))

print(json.dumps({'items': len(items), 'pages_written': changed, 'skipped_cjk': skipped_cjk,
                  'related_blocks_added': rel_added, 'samples': samples}, ensure_ascii=False, indent=1))


# --- sitemap lastmod + IndexNow key (idempotent) ---
TODAY = '2026-12-28'
sm = f'{ROOT}/sitemap.xml'
if os.path.exists(sm):
    t = open(sm, encoding='utf-8').read()
    if '<lastmod>' not in t:
        t = re.sub(r'</loc>', f'</loc><lastmod>{TODAY}</lastmod>', t)
        open(sm, 'w', encoding='utf-8').write(t)
    print('sitemap urls', t.count('<loc>'), 'lastmod', t.count('<lastmod>'))
KEY = '8f3c1d7a94b25e60a1c4f7d20b83e965'
kp = f'{ROOT}/{KEY}.txt'
if not os.path.exists(kp):
    open(kp, 'w').write(KEY)
print('indexnow key file', os.path.basename(kp), 'present', os.path.exists(kp))
