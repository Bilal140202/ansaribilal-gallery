# Rebuilding the site, and the related-strip table

Written 18 December 2026, when the related strip moved from shard order to
perceptual-hash neighbours. It records what each build script needs, because
some of those inputs were produced outside this repo and would otherwise be
lost with the sandbox that made them.

## The repo already contains the built site

`data/p*.json`, `data/facets.json`, `data/index.json`, `p/**/index.html`,
`blog/`, `sitemap.xml` and `data/r/` are all committed build output. Deploying
the committed tree needs no build step at all. Only rebuild if the catalogue
itself changed.

## Build scripts and their inputs

| Script | Reads | Writes |
| --- | --- | --- |
| `gen-grid.py` | `/tmp/manifest.jsonl`, `/tmp/preview-map-v2.jsonl`, `/tmp/v2.zip` | `/tmp/site` (grid, shards, index.json, facets) |
| `gen-post-pages.py` | the three above, plus optional `/tmp/orig-map.json` | `/tmp/site/p/**` pages |
| `gen-search-index.py` | `/tmp/v2.zip` | `/tmp/site` search index |
| `gen-blog.py` | `/tmp/post.md` | `/tmp/site/blog/` |
| `deploy.py` | `/tmp/netlify_gallery.json`, `/tmp/site`, `/tmp/site_manifest.json`, `/tmp/deploy_state.json` | live site |
| `sync.py` | `/tmp/netlify_gallery.json`, `/tmp/publish_snapshot.json`, `/tmp/site` | deploy manifest |

Every one of those scripts hardcodes `SITE = '/tmp/site'`, so the build output
lands in `/tmp/site`, not in the checkout.

### What each `/tmp` input is

- **`/tmp/manifest.jsonl`** - one JSON object per line, the upload manifest for
  the pictures. Only rows with `"status": "persisted"` are used, keyed by
  `promptId`. This is the record that a picture was stored on the image host.
- **`/tmp/preview-map-v2.jsonl`** - one object per line with `promptId` and
  `url`, mapping a prompt to the preview derivative that the pages show. The set
  of `promptId`s here is what the build treats as the catalogue: a prompt with no
  preview entry is not published.
- **`/tmp/v2.zip`** - a zip holding `all-prompts.jsonl.gz`. Each record carries
  `prompt_id`, `title_original`, `prompt_original`, `categories`, `source_name`,
  `source_id`, `source_record_id` and `parameters`. These are the words and the
  provenance on every page: title, prompt text, first category, source label,
  and the original link built from `source_id` / `source_record_id` /
  `parameters`.
- **`/tmp/orig-map.json`** - optional; a prompt id to original URL map.
  `gen-post-pages.py` runs without it.
- **`/tmp/post.md`** - the markdown body of the blog post being published.
- **`/tmp/netlify_gallery.json`** - `site_id` and the other Netlify site
  details.

### How the missing inputs were produced, honestly

`manifest.jsonl`, `preview-map-v2.jsonl` and `v2.zip` came from the archive
build that put the pictures on the image host (the Hugging Face dataset behind
`/img/v1/*`) and wrote the preview derivatives. That upload pass is not in this
repo, and these three files cannot be reconstructed from the repo alone. If the
catalogue ever has to be rebuilt from scratch, that upload pass has to be
written again, or the three files recovered from whatever machine still holds
them. Nothing else in the build depends on them.

## Rebuilding the related table (fully reproducible from this repo)

This part needs nothing but a checkout, `PIL`, `numpy`, and network access to
`ansaribilal.art`:

```bash
python3 tools/build-phashes.py          # streams each picture's w800 derivative,
                                        # 64-bit dHash, resumable, writes
                                        # data/phashes.json and data/phash_fails.json
python3 tools/build-related.py          # writes data/r/<id>.json
```

`build-phashes.py` takes a batch argument and saves as it goes, so an
interrupted run can be resumed. `build-related.py` takes `--max-distance`
(default 24) and `--limit`; it keeps up to twelve neighbours from the same
collection, ordered by Hamming distance, and drops any neighbour further than
`--max-distance` rather than padding the strip. That is why some pictures have a
short strip and a few have none: a page with no close relatives hides the strip
instead of showing an empty row.

Regenerate the table whenever pictures are added, then rebuild and deploy.

## Deploying

The site is **not** linked to this repo. Netlify does not watch `main`, so
pushing changes nothing a visitor can see. Every deploy goes in through the
Netlify API as a file upload:

```bash
python3 tools/deploy.py 100     # seconds to spend uploading; repeat until it
                                # reports 0 remaining, then it flips to ready
```

`deploy.py` hashes the tree, asks Netlify which files it does not already have,
and uploads only those, resuming from `/tmp/deploy_state.json`. It reads the
token from `/home/sandbox/.vault/netlify-access-token-44dce6/password`; that
path only exists in the sandbox where the deploy has actually been run, so a
different machine needs the token placed there or the script adjusted to read it
from elsewhere. Never commit a token.
