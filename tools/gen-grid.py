import gzip, json, io, os, zipfile, html, math, shutil

SITE = '/tmp/site'
PER_PAGE = 100

man = {}
for l in open('/tmp/manifest.jsonl'):
    r = json.loads(l)
    if r.get('status') == 'persisted':
        man[r['promptId']] = r

pmap = {}
for l in open('/tmp/preview-map-v2.jsonl'):
    r = json.loads(l)
    pmap[r['promptId']] = r['url']

z = zipfile.ZipFile('/tmp/v2.zip')
meta = {}
for l in gzip.GzipFile(fileobj=io.BytesIO(z.read('all-prompts.jsonl.gz'))):
    r = json.loads(l)
    if r['prompt_id'] in pmap:
        t = (r.get('title_original') or '').strip()
        p = (r.get('prompt_original') or '').strip()
        meta[r['prompt_id']] = {
            't': t[:120],
            'p': p,
            'cat': (r.get('categories') or [''])[0] if r.get('categories') else '',
            'src': r.get('source_name') or '',
        }

items = []
for pid, url in pmap.items():
    m = man.get(pid)
    if not m:
        continue
    w, h = m.get('width') or 0, m.get('height') or 0
    if not w or not h:
        w, h = 800, 800
    mm = meta.get(pid, {})
    alt = mm.get('t') or (mm.get('p') or '')[:110]
    items.append({
        'i': pid,
        'u': url,
        'w': w,
        'h': h,
        'a': alt,
        'c': (mm.get('cat') or '')[:18],
    })

items.sort(key=lambda x: x['i'])
print('items', len(items))

if os.path.isdir(SITE + '/data'):
    shutil.rmtree(SITE + '/data')
os.makedirs(SITE + '/data', exist_ok=True)
pages = math.ceil(len(items) / PER_PAGE)
for p in range(pages):
    chunk = items[p * PER_PAGE:(p + 1) * PER_PAGE]
    with open(f'{SITE}/data/p{p}.json', 'w') as f:
        json.dump(chunk, f, separators=(',', ':'))
with open(f'{SITE}/data/index.json', 'w') as f:
    json.dump({'pages': pages, 'per_page': PER_PAGE, 'total': len(items)}, f, separators=(',', ':'))
print('pages', pages)
