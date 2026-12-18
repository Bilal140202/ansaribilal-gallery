#!/usr/bin/env python3
"""Build the "more like this" table: nearest neighbours by perceptual hash.

Reads data/phashes.json (written by tools/build-phashes.py) and the p-shards,
then writes data/r/<id>.json for every picture: up to twelve neighbours from
the same collection, ordered by Hamming distance on a 64-bit dHash.

A neighbour further than --max-distance bits is dropped rather than shown, so a
picture with few close relatives gets a short strip (or none) instead of
padding. Nothing here runs in the browser at page time.

Usage: python3 tools/build-related.py [--max-distance 24] [--limit N]
"""
import argparse
import glob
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'r')
KEEP = 12
ALT_CHARS = 48


def shard_no(path):
    return int(os.path.basename(path)[1:-5])


def shard_files():
    out = []
    for f in glob.glob(os.path.join(DATA, 'p*.json')):
        name = os.path.basename(f)
        if name[1:-5].isdigit():          # p12.json, never phashes.json
            out.append(f)
    return sorted(out, key=shard_no)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-distance', type=int, default=24)
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args()

    import numpy as np

    hashes = json.load(open(os.path.join(DATA, 'phashes.json')))
    items = []
    for f in shard_files():
        for x in json.load(open(f)):
            items.append(x)

    ids = [x['i'] for x in items]
    missing = [i for i in ids if i not in hashes]
    if missing:
        sys.exit('%d pictures have no hash (run tools/build-phashes.py): %s'
                 % (len(missing), ', '.join(missing[:5])))

    hv = np.array([hashes[i] for i in ids], dtype=np.uint64)
    cats = [x.get('c') or '' for x in items]
    by_cat = defaultdict(list)
    for k, c in enumerate(cats):
        by_cat[c].append(k)

    os.makedirs(OUT, exist_ok=True)
    written = 0
    total_edges = 0
    short = 0
    empty = 0
    limit = args.limit or len(items)
    for k, x in enumerate(items):
        if k >= limit:
            break
        pool = np.array([j for j in by_cat[cats[k]] if j != k], dtype=np.int64)
        picks = []
        if pool.size:
            d = np.bitwise_count(hv[pool] ^ hv[k]).astype(np.int16)
            order = np.argsort(d, kind='stable')[:KEEP * 3]
            for pos in order:
                dist = int(d[pos])
                if dist > args.max_distance:
                    break
                if len(picks) >= KEEP:
                    break
                j = int(pool[pos])
                it = items[j]
                picks.append([it['i'], it['u'], it.get('w') or 800, it.get('h') or 800,
                              (it.get('a') or '')[:ALT_CHARS]])
        if not picks:
            empty += 1
        elif len(picks) < KEEP:
            short += 1
        total_edges += len(picks)
        with open(os.path.join(OUT, x['i'] + '.json'), 'w', encoding='utf-8') as fh:
            json.dump(picks, fh, ensure_ascii=False, separators=(',', ':'))
        written += 1

    print(json.dumps({'pictures': written, 'with_full_strip': written - short - empty,
                      'short_strip': short, 'no_strip': empty,
                      'edges': total_edges, 'max_distance': args.max_distance}))


if __name__ == '__main__':
    main()
