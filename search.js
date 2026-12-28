/* Search + filters over the whole archive.
   facets.json is one compact row per picture: [id, url, model, aspect, style].
   Prompt words live in 8 token chunks, fetched in parallel the first time the
   user types, so the grid stays instant for people who just want to browse. */
(() => {
  // Same cache-buster as app.js: /data/* is immutable for a year, and an old
  // cached facets.json renders search results with no pictures.
  const DATA_V = '20261212-1';
  const q = document.getElementById('q');
  const fModel = document.getElementById('f-model');
  const fStyle = document.getElementById('f-style');
  const clearBtn = document.getElementById('f-clear');
  const grid = document.getElementById('grid');
  const results = document.getElementById('results');
  const status = document.getElementById('status');
  const sentinel = document.getElementById('sentinel');
  const endNote = document.getElementById('end');

  const CHUNKS = 8;
  const params = new URLSearchParams(location.search);

  function readUrl() {
    state.q = (params.get('q') || '').trim();
    state.model = params.get('model') || '';
    state.style = params.get('style') || '';
    state.aspect = params.get('aspect') || '';
  }

  function writeUrl() {
    const p = new URLSearchParams();
    if (state.q) p.set('q', state.q);
    if (state.model) p.set('model', state.model);
    if (state.style) p.set('style', state.style);
    if (state.aspect) p.set('aspect', state.aspect);
    const qs = p.toString();
    history.replaceState(null, '', qs ? `/?${qs}` : '/');
  }
  let facets = null;
  let tokens = null;
  let titleIndex = null;      // rows with no prompt text: [index, normalised title]
  let titleIds = new Set();   // ids in the current results that matched on their title          // array of token strings, aligned to facets
  let loading = null;
  const state = { aspect: '', q: '', model: '', style: '', shown: 0, matches: [] };
  const PAGE = 120;

  const say = (m) => {
    status.textContent = m;
    status.hidden = !m;
  };

  async function ensureFacets() {
    if (facets) return facets;
    const r = await fetch(`/data/facets.json?v=${DATA_V}`, { cache: 'force-cache' });
    facets = await r.json();
    const models = new Map();
    const styles = new Map();
    for (const f of facets) {
      if (f[2]) models.set(f[2], (models.get(f[2]) || 0) + 1);
      if (f[4]) styles.set(f[4], (styles.get(f[4]) || 0) + 1);
    }
    const fill = (sel, map, anyLabel) => {
      const rows = [...map.entries()].sort((a, b) => b[1] - a[1]).slice(0, 40);
      for (const [k, n] of rows) {
        const o = document.createElement('option');
        o.value = k;
        o.textContent = `${k.replace(/-/g, ' ')} (${n.toLocaleString()})`;
        sel.appendChild(o);
      }
      sel.options[0].textContent = anyLabel;
    };
    fill(fModel, models, 'Any model');
    const unrecorded = facets.filter((f) => !f[2]).length;
    if (unrecorded) {
      const o = document.createElement('option');
      o.value = '__none';
      o.textContent = `Not recorded (${unrecorded.toLocaleString()})`;
      fModel.appendChild(o);
    }
    fill(fStyle, styles, 'Any style');
    return facets;
  }

  function ensureTokens() {
    if (tokens) return Promise.resolve(tokens);
    if (loading) return loading;
    // Chunks arrive in parallel; each one fills its slice and refreshes the
    // results, so the first hits show up long before the whole index is in.
    let loaded = 0;
    loading = Promise.all(
      Array.from({ length: CHUNKS }, (_, k) =>
        fetch(`/data/tokens/${k}.json`, { cache: 'force-cache' })
          .then((r) => r.json())
          .then((d) => {
            const stride = Math.ceil(((facets ? facets.length : 0) || d.length * CHUNKS) / CHUNKS);
            if (!tokens) tokens = new Array(facets ? facets.length : stride * CHUNKS);
            for (let i = 0; i < d.length; i++) tokens[k * stride + i] = d[i];
            loaded++; chunksIn = loaded;
            say(loaded < CHUNKS ? `Searching… ${loaded}/${CHUNKS}` : '');
            schedule();
            return d;
          })
      )
    );
    return loading;
  }

  function ensureTitles() {
    if (titleIndex) return Promise.resolve(titleIndex);
    return fetch('/data/tokens/titles.json', { cache: 'force-cache' })
      .then((r) => (r.ok ? r.json() : []))
      .then((d) => { titleIndex = new Map(d); schedule(); return titleIndex; })
      .catch(() => { titleIndex = new Map(); return titleIndex; });
  }

  function active() { return !!(state.q || state.aspect || state.model || state.style); }

  async function renderCollections() {
    const box = document.getElementById('collections');
    if (!box) return;
    try {
      // legacy style canonical: /?style=x points its canonical at the real hub page
    try {
      const sp = new URLSearchParams(location.search);
      const st = sp.get('style');
      if (st) {
        const link = document.querySelector('link[rel=canonical]');
        if (link) link.href = `https://ansaribilal.art/style/${encodeURIComponent(st)}/`;
      }
    } catch (e) {}
    const list = await fetch(`/data/collections.json?v=${DATA_V}`, { cache: 'force-cache' }).then((r) => r.json());
      if (!list.length) return;
      for (const c of list) {
        const a = document.createElement('a');
        a.className = 'coll';
        a.href = `/style/${encodeURIComponent(c.slug)}/`;
        a.dataset.style = c.slug;
        const img = document.createElement('img');
        img.src = c.cover; img.loading = 'lazy'; img.decoding = 'async'; img.alt = '';
        const span = document.createElement('span');
        span.textContent = c.label;
        const em = document.createElement('em');
        em.textContent = c.count.toLocaleString();
        a.append(img, span, em);
        a.addEventListener('click', (e) => {
          e.preventDefault();
          state.style = c.slug;
          fStyle.value = c.slug;
          ensureFacets().then(() => { writeUrl(); render(); });
          window.scrollTo({ top: 0, behavior: 'smooth' });
        });
        box.appendChild(a);
      }
      box.hidden = active();
    } catch {}
  }

  function compute() {
    const words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
    const out = [];
    const hits = new Set();
    state.titleHits = hits;
    for (let i = 0; i < facets.length; i++) {
      const f = facets[i];
      if (state.model === '__none') { if (f[2]) continue; } else if (state.model && f[2] !== state.model) continue;
      if (state.style && f[4] !== state.style) continue;
      if (state.aspect && f[3] !== state.aspect) continue;
      if (words.length) {
        let viaTitle = false;
        if (!tokens) { /* index still arriving: show facet matches, refine later */ } else {
        const t = tokens[i] === undefined ? '' : tokens[i];
        let ok = true;
        for (const w of words) { if (t.indexOf(w) === -1) { ok = false; break; } }
        if (!ok && titleIndex && titleIndex.has(i)) {
          const tt = titleIndex.get(i);
          let all = true;
          for (const w of words) { if (tt.indexOf(w) === -1) { all = false; break; } }
          if (all) { ok = true; viaTitle = true; }
        }
        if (!ok) continue;
        if (viaTitle) hits.add(i);
        }
      }
      out.push(f);
    }
    return out;
  }

  function cardFor(f) {
    const a = document.createElement('a');
    a.className = 'card';
    if (titleIds.has(f[0])) {
      a.style.position = 'relative';
      const tag = document.createElement('span');
      tag.textContent = 'title match';
      tag.style.cssText = 'position:absolute;left:8px;bottom:8px;z-index:2;background:rgba(11,11,12,.82);color:#fff;font:500 11px/1 system-ui,sans-serif;letter-spacing:.02em;padding:5px 7px;border-radius:5px;pointer-events:none';
      a.appendChild(tag);
    }
    a.href = `/p/${f[0]}/`;
    const w = f[5] || 800, h = f[6] || 800;
    a.style.aspectRatio = `${w} / ${h}`;
    const img = document.createElement('img');
    img.loading = 'lazy'; img.decoding = 'async'; img.src = f[1]; img.alt = '';
    img.width = 800; img.height = Math.round(800 * h / w);
    img.addEventListener('load', () => img.classList.add('loaded'), { once: true });
    if (img.complete && img.naturalWidth > 0) img.classList.add('loaded');
    a.appendChild(img);
    return a;
  }

  function layout(cols) {
    results.textContent = '';
    const n = Math.max(2, Math.min(6, Math.round((results.clientWidth || window.innerWidth) / 230)));
    const colEls = [];
    const heights = [];
    for (let i = 0; i < n; i++) {
      const c = document.createElement('div');
      c.className = 'col';
      results.appendChild(c);
      colEls.push(c); heights.push(0);
    }
    const slice = state.matches.slice(0, cols);
    const colW = colEls[0].clientWidth || 200;
    for (const f of slice) {
      let k = 0;
      for (let i = 1; i < heights.length; i++) if (heights[i] < heights[k]) k = i;
      const a = cardFor(f);
      colEls[k].appendChild(a);
      const w = f[5] || 800, h = f[6] || 800;
      heights[k] += colW * (h / w) + 8;
    }
    state.shown = slice.length;
    const more = document.createElement('button');
    more.className = 'chip more';
    more.type = 'button';
    more.textContent = state.matches.length > state.shown
      ? `Show more (${(state.matches.length - state.shown).toLocaleString()} left)`
      : 'That is everything';
    more.disabled = state.matches.length <= state.shown;
    more.addEventListener('click', () => layout(state.shown + PAGE));
    results.appendChild(more);
  }

  function render() {
    if (!active()) {
      results.hidden = true;
      grid.hidden = false;
      sentinel.hidden = false;
      endNote.hidden = false;
      clearBtn.hidden = true;
      const colls = document.getElementById('collections');
      if (colls) colls.hidden = false;
      const cEl = document.getElementById('count');
      cEl.hidden = true;
      cEl.textContent = '';
      return;
    }
    clearBtn.hidden = false;
    const colls = document.getElementById('collections');
    if (colls) colls.hidden = true;
    state.matches = compute();
    if (state.q && !tokens) {
      // prompt words are still arriving; show facet matches now, refine after
      say('Loading the prompt index…');
    } else {
      say('');
    }
    grid.hidden = true;
    sentinel.hidden = true;
    endNote.hidden = true;
    results.hidden = false;
    const cEl = document.getElementById('count');
    cEl.hidden = false;
    cEl.textContent = `${state.matches.length.toLocaleString()} match${state.matches.length === 1 ? '' : 'es'}`;
    titleIds = new Set(state.matches.filter((f) => state.titleHits && [...state.titleHits].some((i) => facets[i][0] === f[0])).map((f) => f[0]));
    if (state.q && tokens && chunksIn >= CHUNKS) {
      let withText = 0;
      for (const t of tokens) if (t) withText++;
      if (titleIds.size) cEl.textContent += ` · ${titleIds.size.toLocaleString()} matched on the title, not the prompt`;
      cEl.textContent += ` · prompt text for ${withText.toLocaleString()} of ${facets.length.toLocaleString()}`;
    }
    layout(PAGE);
  }

  let chunksIn = 0;
  let t;
  const schedule = () => { clearTimeout(t); t = setTimeout(render, 140); };

  q.addEventListener('input', () => {
    state.q = q.value.trim();
    writeUrl();
    if (state.q.length >= 2) ensureFacets().then(() => Promise.all([ensureTokens(), ensureTitles()])).then(schedule);
    schedule();
  });
  fModel.addEventListener('change', () => { state.model = fModel.value; writeUrl(); ensureFacets().then(schedule); });
  fStyle.addEventListener('change', () => { state.style = fStyle.value; writeUrl(); ensureFacets().then(schedule); });
  document.querySelectorAll('.chip[data-aspect]').forEach((b) => {
    b.addEventListener('click', () => {
      const v = b.dataset.aspect;
      state.aspect = state.aspect === v ? '' : v;
      writeUrl();
      document.querySelectorAll('.chip[data-aspect]').forEach((x) =>
        x.setAttribute('aria-pressed', String(x.dataset.aspect === state.aspect)));
      ensureFacets().then(schedule);
    });
  });
  clearBtn.addEventListener('click', () => {
    state.q = ''; state.model = ''; state.style = ''; state.aspect = '';
    writeUrl();
    q.value = ''; fModel.value = ''; fStyle.value = '';
    document.querySelectorAll('.chip[data-aspect]').forEach((x) => x.setAttribute('aria-pressed', 'false'));
    render();
  });

  let rt;
  window.addEventListener('resize', () => {
    if (!active()) return;
    clearTimeout(rt);
    rt = setTimeout(() => layout(Math.max(PAGE, state.shown)), 220);
  });

  // Warm the facets in the background so the first keystroke is instant.
  const idle = window.requestIdleCallback || ((f) => setTimeout(f, 1500));
  idle(() => ensureFacets().then(() => {
    renderCollections();
    if (active()) {
      // Arrived on a shared link: fill the controls and show those results.
      q.value = state.q;
      ensureFacets().then(() => {
        fModel.value = state.model || '';
        fStyle.value = state.style || '';
        document.querySelectorAll('.chip[data-aspect]').forEach((x) =>
          x.setAttribute('aria-pressed', String(x.dataset.aspect === state.aspect)));
        if (state.q.length >= 2) ensureFacets().then(() => Promise.all([ensureTokens(), ensureTitles()])).then(schedule);
        schedule();
      });
    }
  }).catch(() => {}));

  readUrl();
})();
