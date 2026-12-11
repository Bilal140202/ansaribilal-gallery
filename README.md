# ansaribilal.art — gallery

A dense, image-first gallery of AI image prompts, built to feel like Pinterest: a
masonry grid, no chrome competing with the pictures, lazy loading, infinite scroll,
and a first paint that is mostly images on a phone.

This is the v1 homepage. Search, filters and individual image pages come next.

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
