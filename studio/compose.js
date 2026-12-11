/* Prompt composer.

   Turns a plain instruction into an image prompt using phrase statistics
   learned from the archive's own prompts (data/assist/*.json, built by
   tools/build-assist.py). Pure functions, no network, no model download.

   Everything here runs on the visitor's device in a few milliseconds. */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.PromptCompose = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  const STOP = new Set(('a an the of in on at to for with and or but by from as is are was were be been being ' +
    'this that these those it its his her their our your my you i he she they we them him very more most some ' +
    'any all no not into over under about after before between during through while up down out off then than ' +
    'so such can could will would should may might each other own same both few many much also just only even ' +
    'still yet make create generate give show draw render design build paint produce want need like please ' +
    'picture image photo shot thing something someone').split(' '));

  /* How each flavour opens. Kept article-free so any subject reads correctly. */
  const OPENERS = {
    photo: ['Hyper-realistic photograph of', 'Editorial photograph of', 'Candid photograph of', 'Natural-light photograph of'],
    cinematic: ['Cinematic film still of', 'Cinematic wide shot of', 'Anamorphic film still of'],
    portrait: ['Studio portrait of', 'Editorial portrait of', 'Close-up portrait of'],
    anime: ['Anime illustration of', 'Cel-shaded anime illustration of', 'Anime key visual of'],
    render3d: ['3D render of', 'Stylised 3D render of', 'Soft-shaded 3D render of'],
    product: ['Premium product photograph of', 'Studio product shot of', 'Commercial product photograph of'],
    poster: ['Bold typographic poster for', 'Graphic poster design for', 'Editorial poster for'],
    concept: ['Detailed concept art of', 'Cinematic concept art of', 'Production concept art of'],
    logo: ['Minimal vector logo for', 'Flat vector logo for', 'Clean geometric logo for'],
    painting: ['Painterly illustration of', 'Watercolour painting of', 'Expressive oil painting of'],
    landscape: ['Wide landscape photograph of', 'Aerial landscape photograph of', 'Golden-hour landscape of'],
  };

  /* The archive holds few true logo prompts (its branding set is mostly
     adverts), so a logo is assembled from a short hand-checked list of the
     vocabulary that does appear there, rather than mined statistics. */
  const LOGO_SLOTS = {
    light: [['even shadowless lighting', 8]],
    camera: [['centred on a plain background', 9], ['generous negative space', 7]],
    color: [['two-colour palette', 7], ['monochrome', 6], ['flat colour blocking', 5]],
    texture: [['clean vector edges', 9], ['simple geometric shapes', 8], ['scalable at any size', 6],
              ['crisp, minimal linework', 6], ['no gradients', 4]],
    mood: [['modern and understated', 6], ['confident and simple', 5]],
    medium: [['flat vector mark', 8]],
  };

  /* Which slots each length draws from, in the order they read best. */
  const LENGTHS = {
    short: [['camera', 1], ['light', 1], ['texture', 1]],
    standard: [['camera', 1], ['light', 1], ['color', 1], ['texture', 2]],
    detailed: [['camera', 2], ['light', 1], ['color', 1], ['texture', 2], ['mood', 1]],
  };

  const RATIOS = { portrait: '3:4', square: '1:1', landscape: '16:9' };

  /* Words that settle the style on their own. "logo" in the instruction is not
     a hint that the picture is a photograph. */
  const DECISIVE = [
    [/\b(logo|logotype|wordmark|monogram|emblem|brand mark|icon set)\b/i, 'logo'],
    [/\b(poster|flyer|banner|key art)\b/i, 'poster'],
    [/\b(anime|manga|cel[- ]?shaded|ghibli)\b/i, 'anime'],
    [/\b(3d render|3d character|3d model|isometric|claymation)\b/i, 'render3d'],
    [/\b(watercolou?r|oil painting|gouache|impressionist|sketchbook)\b/i, 'painting'],
    [/\b(concept art|creature design|character sheet)\b/i, 'concept'],
    [/\b(product shot|product photo|packshot|packaging)\b/i, 'product'],
    [/\b(film still|cinematic)\b/i, 'cinematic'],
  ];

  const PLURAL = new Set(['people', 'men', 'women', 'children', 'feet', 'teeth', 'mice', 'geese', 'police', 'staff']);
  const AN = /^[aeiou]/i;
  const AN_EXCEPT = /^(uni|use|user|one|euro|eu|ubiq)/i;

  function withArticle(s) {
    if (!s) return s;
    if (/^(?:a|an|the|this|that|these|those|my|our|your|his|her|their|some|any|no|every|each|all|two|three|both)\b/i.test(s)) return s;
    const first = s.split(/\s+/)[0];
    // "at night", "in the rain": a prepositional phrase needs something to sit on
    if (/^(?:at|in|on|under|behind|near|over|inside|outside|through|with)\b/i.test(s)) return 'the scene ' + s;
    const article = AN.test(first) && !AN_EXCEPT.test(first) ? 'an' : 'a';
    // one bare adjective ("expensive") is not a subject; give it something to sit on
    if (s.trim().split(/\s+/).length === 1 && s.length < 14) return article + ' ' + s + ' scene';
    if (PLURAL.has(first.toLowerCase()) || /s$/i.test(first)) return s;
    return article + ' ' + s;
  }

  function hash(s) {
    let h = 2166136261 >>> 0;
    for (let i = 0; i < s.length; i++) {
      h ^= s.charCodeAt(i);
      h = Math.imul(h, 16777619) >>> 0;
    }
    return h >>> 0;
  }

  function rng(seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  const words = (s) => s.toLowerCase().match(/[a-z']{3,}/g) || [];

  function subjectOf(instruction) {
    let s = String(instruction || '').trim().replace(/\s+/g, ' ');
    s = s.replace(/^(?:please|hey|hi|ok|okay)[, ]+/i, '');
    const verb = /^(?:can you\s+|could you\s+|i want\s+|i need\s+|i'd like\s+|make\s+(?:it\s+|me\s+)?|create\s+(?:me\s+)?|generate\s+(?:me\s+)?|give me\s+|show me\s+|draw\s+(?:me\s+)?|render\s+(?:me\s+)?|design\s+(?:me\s+)?|build\s+(?:me\s+)?|paint\s+(?:me\s+)?|produce\s+(?:me\s+)?|look\s+|feel\s+|seem\s+|to\s+look\s+|to\s+feel\s+)/i;
    // a follow-up like "same but at night" is not a subject on its own
    const followUp = /^(?:it|this|that|these|those|they|same|and|but|then|also)\s+/i;
    // "a watercolor painting of", "a wide shot of", "a poster for": the medium is
    // the opener's job, so it comes out of the subject
    const lead = /^(?:an?\s+|the\s+)?(?:[a-z0-9-]+\s+){0,3}(?:image|picture|photo|photograph|photography|illustration|render|drawing|painting|artwork|poster|logo|portrait|headshot|close-?up|shot|view|scene|character)\s+(?:of|for)\s+/i;
    let prev;
    do {
      prev = s;
      s = s.replace(verb, '').replace(followUp, '').replace(lead, '');
    } while (s !== prev);
    s = s.replace(/^[,;:\-–—\s]+/, '').replace(/[.?!]+$/, '').trim();
    return s;
  }

  /* Which flavour an instruction is asking for. Word statistics route it;
     an explicit style word settles it. */
  function route(instruction, lib, lex) {
    for (const [re, name] of DECISIVE) {
      if (lib.flavours[name] && re.test(instruction)) return { best: name, ranked: [name], scores: { [name]: 99 } };
    }
    const toks = words(instruction);
    const scores = {};
    for (const name of Object.keys(lib.flavours)) {
      let s = 0;
      for (const t of toks) {
        if (STOP.has(t)) continue;
        const rows = lex[t];
        if (!rows) continue;
        for (const row of rows) if (row[0] === name) s += row[1];
      }
      const f = lib.flavours[name];
      if (f.patterns && f.patterns.some((p) => { try { return new RegExp(p, 'i').test(instruction); } catch (e) { return false; } })) {
        s += 2.5;
      }
      scores[name] = s;
    }
    const ranked = Object.keys(scores).sort((a, b) => scores[b] - scores[a]);
    return { best: ranked[0] || 'photo', ranked: ranked.slice(0, 4), scores };
  }

  const weight = (p) => p[1] / Math.pow(Math.max(1, p[2] || p[1]), 0.45);

  const stem = (w) => w.replace(/[^a-z]/g, '').slice(0, 5);

  function overlap(a, b) {
    const A = new Set(a.split(' ').map(stem)), B = b.split(' ').map(stem);
    let hit = 0;
    for (const w of B) if (A.has(w)) hit++;
    return hit / Math.max(A.size, B.length);
  }

  function sample(pool, k, rnd, used) {
    const out = [];
    const avail = pool.filter((p) => p && p[0]);
    for (let n = 0; n < k && avail.length; n++) {
      let total = 0;
      for (const p of avail) {
        if (used.has(p[0])) continue;
        if (out.some((q) => overlap(q[0], p[0]) >= 0.5)) continue;
        total += weight(p);
      }
      if (!total) break;
      let r = rnd() * total, chosen = null;
      for (const p of avail) {
        if (used.has(p[0])) continue;
        if (out.some((q) => overlap(q[0], p[0]) >= 0.5)) continue;
        r -= weight(p);
        if (r <= 0) { chosen = p; break; }
      }
      if (!chosen) break;
      used.add(chosen[0]);
      out.push(chosen);
    }
    return out;
  }

  function guessAspect(instruction, F) {
    if (/\b(wide|panoram|landscape|horizontal|banner|16:9|cinemascope)\b/i.test(instruction)) return 'landscape';
    if (/\b(square|1:1|instagram post|grid of)\b/i.test(instruction)) return 'square';
    if (/\b(vertical|portrait|9:16|story|reel|poster)\b/i.test(instruction)) return 'portrait';
    return (F && F.aspect) || 'portrait';
  }

  function compose(instruction, lib, opts) {
    opts = opts || {};
    const subject = withArticle(subjectOf(instruction)) || 'a quiet empty room';
    const pick = opts.flavour && lib.flavours[opts.flavour] ? opts.flavour : route(instruction, lib, opts.lex || {}).best;
    const F = lib.flavours[pick] || null;
    const slots = pick === 'logo' ? LOGO_SLOTS : ((F && F.slots) || lib.global.slots);
    const seed = opts.seed || 0;
    const length = opts.length || 'standard';
    const rnd = rng(hash(instruction + '|' + pick + '|' + length + '|' + seed));
    const openers = OPENERS[pick] || OPENERS.photo;
    const used = new Set();
    const parts = [];

    for (const [slot, k] of LENGTHS[length] || LENGTHS.standard) {
      const pool = slots[slot] || (lib.global.slots[slot] || []);
      for (const p of sample(pool, k, rnd, used)) parts.push(p[0]);
    }

    const opener = openers[Math.floor(rnd() * openers.length)];
    const headWord = (opener.match(/([a-z-]+)\s+(?:of|for)$/i) || [])[1];
    let subj = subject;
    if (headWord) {
      const re = new RegExp('\\b' + headWord + '\\b', 'i');
      if (re.test(subj)) subj = subj.replace(re, '').replace(/\s{2,}/g, ' ').replace(/\s+(with|in|on|at)\b/gi, ' $1').trim();
      if (!subj || subj.split(/\s+/).length < 2) subj = subject;
    }
    let text = opener + ' ' + subj;
    if (parts.length) text += ', ' + parts.join(', ');
    text = text.replace(/\s+/g, ' ').replace(/,\s*,/g, ',').trim();
    text = text.charAt(0).toUpperCase() + text.slice(1);

    const aspect = opts.aspect && opts.aspect !== 'auto' ? opts.aspect : guessAspect(instruction, F);
    if (opts.model === 'midjourney') text += ' --ar ' + (RATIOS[aspect] || '3:4');

    return {
      text,
      flavour: pick,
      label: (F && F.label) || pick,
      aspect,
      ratio: RATIOS[aspect] || '3:4',
      model: (F && F.model) || '',
      phrases: parts,
    };
  }

  /* Words worth typing into the gallery search to see what the archive has. */
  function searchTerms(instruction) {
    const toks = words(instruction).filter((t) => !STOP.has(t));
    const seen = new Set();
    const out = [];
    for (const t of toks) {
      if (seen.has(t)) continue;
      seen.add(t);
      out.push(t);
      if (out.length >= 3) break;
    }
    return out.join(' ');
  }

  return { compose, route, subjectOf, searchTerms, hash, LENGTHS, OPENERS, RATIOS };
});
