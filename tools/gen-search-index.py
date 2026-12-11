import gzip, json, io, os, re, zipfile, math

SITE = '/tmp/site'
CHUNKS = 8

# grid pages carry id, url, w, h, category
items = []
for p in range(193):
    with open(f'{SITE}/data/p{p}.json') as f:
        items.extend(json.load(f))
print('items', len(items))

z = zipfile.ZipFile('/tmp/v2.zip')
model = {}
for l in gzip.GzipFile(fileobj=io.BytesIO(z.read('all-prompts.jsonl.gz'))):
    r = json.loads(l)
    model[r['prompt_id']] = (r.get('model_name') or '').strip()

WORD = re.compile(r"[0-9a-z\u00c0-\u04ff]+", re.I)

def bucket(w, h):
    if not w or not h:
        return 'square'
    if h > w * 1.05:
        return 'portrait'
    if w > h * 1.05:
        return 'landscape'
    return 'square'

facets = []
texts = []
for it in items:
    m = model.get(it['i'], '')
    if m in ('other', 'None'):
        m = ''
    facets.append([it['i'], it['u'], m, bucket(it['w'], it['h']), it.get('c') or '', it['w'] or 800, it['h'] or 800])
    words = WORD.findall((it.get('a') or '').lower())
    texts.append(' '.join(dict.fromkeys(words)))

os.makedirs(f'{SITE}/data/tokens', exist_ok=True)
with open(f'{SITE}/data/facets.json', 'w') as f:
    json.dump(facets, f, separators=(',', ':'), ensure_ascii=False)

# prompt tokens come from the txt shards, which hold the full prompt per id
txt = {}
for p in range(193):
    with open(f'{SITE}/data/txt/{p}.json') as f:
        txt.update(json.load(f))

full = []
for it in items:
    words = [w for w in WORD.findall((txt.get(it['i']) or '').lower()) if len(w) > 1]
    full.append(' '.join(dict.fromkeys(words))[:600])

per = math.ceil(len(full) / CHUNKS)
for k in range(CHUNKS):
    with open(f'{SITE}/data/tokens/{k}.json', 'w') as f:
        json.dump(full[k * per:(k + 1) * per], f, separators=(',', ':'), ensure_ascii=False)

# Collections: the styles worth surfacing on the homepage, with a cover image.
from collections import defaultdict
by_style = defaultdict(list)
for f in facets:
    if f[4]:
        by_style[f[4]].append(f)
collections = []
for slug, rows in sorted(by_style.items(), key=lambda kv: -len(kv[1])):
    if len(rows) < 60 or slug == 'other':
        continue
    pick = rows[len(rows) // 2]          # deterministic, varied per style
    collections.append({
        'slug': slug,
        'label': slug.replace('-', ' '),
        'count': len(rows),
        'cover': pick[1],
        'w': pick[5],
        'h': pick[6],
    })
collections = collections[:12]
with open(f'{SITE}/data/collections.json', 'w') as f:
    json.dump(collections, f, separators=(',', ':'), ensure_ascii=False)

print('facets', len(facets), 'tokens chunks', CHUNKS, 'per', per, 'collections', len(collections))
