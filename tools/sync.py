#!/usr/bin/env python3
"""Reconcile the local build tree with what is live before publishing.

Only one agent publishes ansaribilal-gallery, but the site is not git-linked:
anyone with API access can publish a deploy that drops files the publisher's
tree does not have. This is the standing step that stops that happening again.

Rules, applied against the snapshot of the last deploy this publisher made:

  * live file that the snapshot does not have          -> someone else added it, take it
  * live file whose hash moved, local copy untouched   -> someone else changed it, take it
  * live file whose hash moved and local copy changed  -> conflict, report, leave alone
  * snapshot file missing from live                    -> someone deleted it, report, leave alone

Run it before every publish, read the summary, then deploy. Exit code 1 means
a conflict or deletion needs a human decision first.
"""
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = '/tmp/site'
SNAPSHOT = '/tmp/publish_snapshot.json'
TOKEN = open('/home/sandbox/.vault/netlify-access-token-44dce6/password').read().strip()
SITE = json.load(open('/tmp/netlify_gallery.json'))['site_id']
LIVE = 'https://ansaribilal-gallery.netlify.app'


def api(path):
    req = urllib.request.Request('https://api.netlify.com/api/v1' + path,
                                 headers={'Authorization': 'Bearer ' + TOKEN})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())


def local_index():
    """Netlify lowercases some paths, so match the tree case-insensitively."""
    idx = {}
    for dirpath, _, files in os.walk(ROOT):
        if '/.git' in dirpath:
            continue
        for f in files:
            full = os.path.join(dirpath, f)
            rel = '/' + os.path.relpath(full, ROOT)
            idx[rel] = full
            idx.setdefault(rel.lower(), full)
    return idx


LOCAL = None


def local_path(rel):
    global LOCAL
    if LOCAL is None:
        LOCAL = local_index()
    return LOCAL.get(rel) or LOCAL.get(rel.lower())


def sha_of(path):
    if not os.path.exists(path):
        return None
    with open(path, 'rb') as fh:
        return hashlib.sha1(fh.read()).hexdigest()


def live_files():
    site = api('/sites/' + SITE)
    deploy = site.get('published_deploy') or {}
    files = api('/deploys/%s/files' % deploy['id'])
    return deploy['id'], {f['path']: f['sha'] for f in files}


def fetch(rel):
    req = urllib.request.Request(LIVE + rel, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    deploy_id, live = live_files()
    saved = json.load(open(SNAPSHOT)) if os.path.exists(SNAPSHOT) else {}
    snap = saved.get('files', saved) if isinstance(saved, dict) else {}
    last = saved.get('deploy_id') if isinstance(saved, dict) else None

    if last and last == deploy_id:
        print('live deploy %s is the one this publisher made: nobody else has '
              'published since, so every local change is ours' % deploy_id)
        json.dump({'deploy_id': deploy_id, 'files': live}, open(SNAPSHOT, 'w'))
        return 0
    print('live deploy %s differs from our last publish %s: reconciling'
          % (deploy_id, last))
    print('live deploy %s: %d files, snapshot: %d files' % (deploy_id, len(live), len(snap)))

    taken, conflicts, deleted, unchanged = [], [], [], 0
    for rel, live_sha in live.items():
        mine = sha_of(local_path(rel))
        if mine == live_sha:
            unchanged += 1
            continue
        base = snap.get(rel)
        if base is None or mine == base:
            data = fetch(rel)
            got = hashlib.sha1(data).hexdigest()
            if got != live_sha:
                print('  served bytes do not match deploy hash: %s' % rel)
                continue
            dest = local_path(rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, 'wb') as fh:
                fh.write(data)
            taken.append(rel)
        else:
            conflicts.append(rel)

    for rel in snap:
        if rel not in live:
            deleted.append(rel)

    print('unchanged %d, taken from live %d, conflicts %d, deleted live %d'
          % (unchanged, len(taken), len(conflicts), len(deleted)))
    for rel in taken:
        print('  took %s' % rel)
    for rel in conflicts:
        print('  CONFLICT %s (changed both here and live)' % rel)
    for rel in deleted:
        print('  GONE FROM LIVE %s (in the snapshot, not in the live deploy)' % rel)

    if not conflicts and not deleted:
        json.dump({'deploy_id': deploy_id, 'files': live}, open(SNAPSHOT, 'w'))
        print('clean: local tree now matches live everywhere the snapshot agrees')
        return 0
    print('stopping before publish: resolve the lines above by hand')
    return 1


if __name__ == '__main__':
    sys.exit(main())
