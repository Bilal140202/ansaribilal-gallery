# ansaribilal.art — gallery

A dense, image-first gallery of AI image prompts, built to feel like Pinterest: a
masonry grid, no chrome competing with the pictures, lazy loading, infinite scroll,
and a first paint that is mostly images on a phone.

## What this is

Every picture in this archive opens as its own page with the prompt that produced it, a copy button, a download and a link to the original where one still exists. The pictures are copied onto storage I control, because a lot of the source links had died and some files had been re-encoded.

22,214 distinct prompts. 19,723 of them ever had a picture. 479 lost their source picture for good and are not shown. 19,244 are on the site now, from 18,420 image files. 2,491 never had one.

Live: https://ansaribilal.art

## What is live

- The site is fully static. `index.html`, `style.css`, `app.js`, and a `data/`
  directory of pre-sharded JSON pages. No framework, no build step, no runtime.
- 19,244 pictures, one card each, laid out in CSS flex columns with the shortest
  column first. Column count follows the viewport: 2 on a phone, up to 6 on a
  desktop, so the grid stays dense at every width.
- Cards carry their aspect ratio up front, so the layout never shifts as images
  arrive. Images are `loading="lazy"`, `decoding="async"`, and the cards use
  `content-visibility: auto` so off-screen work stays cheap.
- Infinite scroll is an `IntersectionObserver` on a sentinel with a 1200px
  lookahead, so the next page is usually in flight before it is needed.

## Prompt studio (`/studio/`)

A page that turns a plain instruction ("a cat as a knight in a rainy city at
night") into a usable image prompt, built from what the archive's own prompts
actually say. It runs entirely in the browser: no API, no server, no account,
no model download, nothing to pay.

How it works, in order:

1. `tools/build-assist.py` reads every prompt in `data/txt/`, keeps the English
   ones, and mines the descriptor phrases people actually write — split on
   commas and full stops, filtered to 2-5 word clauses, and filed into six
   slots (light, camera, colour, mood, medium, texture) by keyword.
2. Each prompt is also tagged with the styles it belongs to (photograph,
   cinematic, portrait, anime, 3D render, product, poster, concept art,
   painting, landscape, logo) from what it says, not from the site's own style
   facet, which is too coarse to mine against.
3. The build writes four small files to `data/assist/`: the phrase pools per
   style, a word-to-style lexicon used to route an instruction, noun-to-
   adjective pairs, and a set of representative real prompts with their
   pictures. Together about 530 KB, and cached for a year.
4. `studio/compose.js` routes the instruction to a style, keeps the visitor's
   own words as the subject, and assembles three lengths of prompt by sampling
   phrases weighted towards the ones this style uses more than the archive as a
   whole. `studio/studio.js` is the page around it.

`node tools/test-compose.js "your instruction"` prints what it would write, and
`python3 tools/preview-server.py` serves the site on localhost with the images
proxied, so the studio can be checked before it ships.

## Data

`data/index.json` describes the catalogue (`pages`, `per_page`, `total`).
`data/p0.json` … `data/p192.json` hold 100 items each:

```json
{"i": "mg_4f971fad03", "u": "/img/v1/w800/<sha256>.jpg", "w": 1536, "h": 1024, "a": "alt text"}
```

- `u` is a short path. `netlify.toml` rewrites `/img/v1/*` to the public Hugging
  Face dataset `Nick021402/ansaribilal-art-images`, which stores each picture as
  an 800px-wide JPEG. The first 10,747 files sit at `v1/w800/<hash>.jpg`; the
  rest are sharded at `v1/w800/<two hex>/<hash>.jpg` because the dataset caps a
  directory at 10,000 files. The rewrite covers both shapes.
- `w`/`h` come from the archive's image manifest and are what the layout uses to
  reserve space before an image loads.

## Regenerating the data

The catalogue is derived from the archive's prompt export and its image manifest.
`gen.py` (kept in this repo) reads:

- `manifest.jsonl` — one row per prompt: `promptId`, `status`, `hash`, `width`, `height`
- `preview-map-v2.jsonl` — one row per prompt that has an uploaded picture: `promptId`, `url`
- the prompt export (`all-prompts.jsonl.gz`) for titles and prompt text, used for alt text

and writes `data/`. Only prompts whose image was actually uploaded appear; a prompt
without a picture has no row and no card.

## Deploying

Static, so any host works. On Netlify the repo needs no build command: publish
directory `.`, and `netlify.toml` supplies the image rewrite and cache headers.

## Provenance, rights and takedown

The pictures belong to the people who made them. Nothing here is offered for reuse,
redistribution or model training. Prompts and images were collected from public
prompt galleries (chiefly meigen.ai) by the site's own archive, which records the
source URL and author handle for every prompt.

If you are the author of an image and want it removed, say so and it goes: the
picture is deleted from the dataset and the card is dropped from the catalogue.
See the dataset README for the same commitment on the storage side.

## Deploying (read this before you touch the live site)

**The site is not linked to this repo.** Netlify does not watch `main`, and
pushing changes nothing that a visitor can see. Every deploy goes in through the
Netlify API as a file upload. If you push and walk away, your work is in the repo
and not on the site.

The deploy tool is `tools/deploy.py`. It is safe to run more than once: it hashes
the tree, asks Netlify which files it does not already have, and uploads only
those, so a one-line CSS change is a two-file deploy.

```bash
# 1. Pull first. The live site is whatever was deployed last, and someone else
#    may have deployed since your clone. Deploying a stale tree deletes their work.
git pull --rebase

# 2. Build the deployable tree (data pages, post pages, blog, sitemap).
python3 tools/gen-grid.py
python3 tools/gen-post-pages.py
python3 tools/gen-search-index.py
python3 tools/gen-blog.py

# 3. Deploy. The token is in the vault at
#    /home/sandbox/.vault/netlify-access-token-44dce6/password
#
#    That path only exists in the sandbox where it was first used. Instinct's
#    vault also holds the site's token as "Netlify access token", which has no
#    expiry; the older "Netlify deploy token (ansaribilal-gallery, expires
#    2026-12-19)" entry is superseded and should not be used. Never commit a
#    token to this repo.
python3 tools/deploy.py 100        # seconds to spend uploading in this pass
python3 tools/deploy.py 100        # run again until it reports 0 remaining
```

`tools/deploy.py` writes `/tmp/deploy_state.json` and resumes from it, so
re-running continues where it stopped instead of starting over. A run that
reports `remaining 0` means every file the deploy needed is uploaded; the deploy
then flips to `ready` within a few seconds.

Afterwards, check the thing you changed with a plain `curl` against
`https://ansaribilal.art` before saying it is live. Twice now a
change has been in the repo and not on the site, and both times it looked fine
locally.

### Known sharp edges

- The Netlify UI's zip upload wedges on this site at ~38,000 files. Use
  `tools/deploy.py`, which uploads file by file.
- More than ~24 parallel uploads earns HTTP 429s from Netlify. The script
  defaults to 6 workers; leave it there and let it take a couple of minutes.
- `data/` and `p/` are generated. Do not hand-edit them; change the generator.

---

Built and maintained with help from [Muse](https://muse.ai/join), my personal AI agent — try it via my invite (referral code `1RPZ2J`; redeem in Settings within 48 hours of joining and we both get 1 billion Muse tokens).
