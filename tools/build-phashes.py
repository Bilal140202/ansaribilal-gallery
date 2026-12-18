#!/usr/bin/env python3
"""Build-time perceptual hashes for ansaribilal.art pictures.

Streams each picture's w800 derivative from the site's own image host (no disk
copy), computes a 64-bit dHash, and saves incrementally so it can be resumed.
Usage: python3 hash_build.py [batch]
"""
import json, glob, io, os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'phashes.json')
FAIL = os.path.join(ROOT, 'data', 'phash_fails.json')
BASE = 'https://ansaribilal.art'
UA = {'User-Agent': 'Mozilla/5.0 (build-time hash pass)'}


def shard_no(path):
    return int(''.join(c for c in os.path.basename(path) if c.isdigit()))


def load_items():
    items = []
    for f in sorted(glob.glob(ROOT + '/data/p*.json'), key=shard_no):
        for x in json.load(open(f)):
            items.append({'i': x['i'], 'u': x['u'], 'c': x.get('c', ''), 's': shard_no(f)})
    return items


def dhash(url):
    req = urllib.request.Request(BASE + url, headers=UA)
    data = urllib.request.urlopen(req, timeout=45).read()
    im = Image.open(io.BytesIO(data)).convert('L').resize((9, 8), Image.LANCZOS)
    a = np.asarray(im, dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    h = 0
    for b in bits:
        h = (h << 1) | int(b)
    return h


def main():
    batch = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 24
    items = load_items()
    hashes = json.load(open(OUT)) if os.path.exists(OUT) else {}
    fails = json.load(open(FAIL)) if os.path.exists(FAIL) else {}
    todo = [it for it in items if it['i'] not in hashes]
    print('items', len(items), 'done', len(hashes), 'todo', len(todo), flush=True)
    todo = todo[:batch]
    t0 = time.time()
    done = 0

    def work(it):
        try:
            return it['i'], dhash(it['u']), None
        except Exception as e:
            return it['i'], None, str(e)[:120]

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for pid, h, err in ex.map(work, todo):
            if h is None:
                fails[pid] = err
            else:
                hashes[pid] = h
                fails.pop(pid, None)
            done += 1
            if done % 500 == 0:
                json.dump(hashes, open(OUT, 'w'))
                json.dump(fails, open(FAIL, 'w'))
                print('progress', done, 'of', len(todo), flush=True)
    json.dump(hashes, open(OUT, 'w'))
    json.dump(fails, open(FAIL, 'w'))
    dt = time.time() - t0
    print(json.dumps({'hashed_total': len(hashes), 'fails': len(fails),
                      'batch_done': done, 'seconds': round(dt, 1),
                      'remaining': len(items) - len(hashes)}))


if __name__ == '__main__':
    main()
