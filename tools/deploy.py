import hashlib, json, os, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

TOKEN = open('/home/sandbox/.vault/netlify-access-token-44dce6/password').read().strip()
INFO = json.load(open('/tmp/netlify_gallery.json'))
SID = INFO['site_id']
ROOT = '/tmp/site'
STATE = '/tmp/deploy_state.json'
MANIFEST = '/tmp/site_manifest.json'
MAXS = int(sys.argv[1]) if len(sys.argv) > 1 else 100

def api(path, data=None, ctype='application/json', method=None, timeout=60):
    req = urllib.request.Request('https://api.netlify.com/api/v1' + path, data=data,
                                 method=method or ('POST' if data is not None else 'GET'),
                                 headers={'Authorization': 'Bearer ' + TOKEN, 'Content-Type': ctype})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())

def walk():
    out = []
    for dirpath, _, files in os.walk(ROOT):
        if '/.git' in dirpath:
            continue
        for f in files:
            full = os.path.join(dirpath, f)
            rel = '/' + os.path.relpath(full, ROOT)
            out.append((rel, full))
    return out

if not os.path.exists(MANIFEST):
    files = walk()
    man = {}
    for rel, full in files:
        with open(full, 'rb') as fh:
            man[rel] = hashlib.sha1(fh.read()).hexdigest()
    json.dump(man, open(MANIFEST, 'w'))
    print('manifest built', len(man), flush=True)
man = json.load(open(MANIFEST))

if not os.path.exists(STATE):
    import subprocess
    for cand in (os.path.join(ROOT, 'tools', 'sync.py'), '/tmp/site/tools/sync.py'):
        if os.path.exists(cand):
            print('reconciling with the live tree before publishing', flush=True)
            rc = subprocess.call([sys.executable, cand])
            if rc != 0:
                sys.exit('sync stopped the publish: resolve the lines above, then run again')
            break
    dep = api(f'/sites/{SID}/deploys', json.dumps({'files': man}).encode())
    json.dump({'deploy_id': dep['id'], 'required': dep.get('required', []), 'uploaded': []}, open(STATE, 'w'))
    print('deploy', dep['id'], 'state', dep['state'], 'required', len(dep.get('required', [])), flush=True)

st = json.load(open(STATE))
did = st['deploy_id']
todo = [p for p in st['required'] if p not in set(st['uploaded'])]
print('remaining', len(todo), 'of', len(st['required']), flush=True)
byrel = {rel: full for rel, full in walk()}
bysha = {}
for rel, sha in man.items():
    full = byrel.get(rel)
    if full:
        bysha.setdefault(sha, full)

t0 = time.time()
lock = []

def put(path):
    full = bysha.get(path)
    if not full:
        return path, 'missing-local'
    with open(full, 'rb') as fh:
        body = fh.read()
    req = urllib.request.Request(f'https://api.netlify.com/api/v1/deploys/{did}/files/{path}', data=body,
                                 method='PUT', headers={'Authorization': 'Bearer ' + TOKEN,
                                                        'Content-Type': 'application/octet-stream'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                r.read()
            return path, 'ok'
        except Exception as e:
            err = str(e)
            time.sleep(0.5)
    return path, 'err:' + err[:80]

done = []
with ThreadPoolExecutor(max_workers=6) as ex:
    for path, status in ex.map(put, todo):
        if status == 'ok':
            done.append(path)
        elif status != 'missing-local':
            print('fail', path, status, flush=True)
        if time.time() - t0 > MAXS:
            break
st['uploaded'] = st['uploaded'] + done
json.dump(st, open(STATE, 'w'))
print('uploaded this run', len(done), 'total', len(st['uploaded']), 'elapsed', int(time.time() - t0), flush=True)
