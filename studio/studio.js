/* Prompt studio: the page around PromptCompose. Loads the learned data once,
   writes three prompts for whatever the visitor types, and shows real prompts
   from the archive in the same style. */
(() => {
  const C = window.PromptCompose;
  const q = document.getElementById('q');
  const out = document.getElementById('out');
  const realBox = document.getElementById('real');
  const realGrid = document.getElementById('real-grid');
  const realTitle = document.getElementById('real-title');
  const stylesBox = document.getElementById('styles');
  const shapesBox = document.getElementById('shapes');
  const targetsBox = document.getElementById('targets');
  const exBox = document.getElementById('examples');
  const goBtn = document.getElementById('go');
  const shuffleBtn = document.getElementById('shuffle');

  const ORDER = ['photo', 'cinematic', 'portrait', 'anime', 'render3d', 'product', 'poster', 'concept', 'painting', 'landscape', 'logo'];
  const SHAPES = [['auto', 'Auto'], ['portrait', 'Portrait'], ['square', 'Square'], ['landscape', 'Landscape']];
  const TARGETS = [['any', 'Any model'], ['midjourney', 'Midjourney']];
  const EXAMPLES = [
    'a cat as a knight in a rainy city at night',
    'perfume bottle on wet marble, luxury ad',
    'anime girl with blue hair in a school uniform',
    'logo for a coffee brand called Momo',
    'a 3d character of a friendly robot chef',
    'wide shot of a desert highway at sunset',
  ];
  const LENGTHS = [['short', 'Short'], ['standard', 'Standard'], ['detailed', 'Detailed']];

  const state = { q: '', style: 'auto', shape: 'auto', target: 'any', seed: 1, lib: null, lex: null, ex: null };
  const params = new URLSearchParams(location.search);

  const say = (el, text) => { el.textContent = text; };

  function chipRow(box, items, current, onPick, labelOf) {
    box.textContent = '';
    for (const [value, label] of items) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'chip';
      b.textContent = label;
      b.dataset.value = value;
      b.setAttribute('aria-pressed', String(value === current));
      b.addEventListener('click', () => {
        for (const el of box.querySelectorAll('.chip')) el.setAttribute('aria-pressed', String(el === b));
        onPick(value);
      });
      box.appendChild(b);
    }
    return box;
  }

  function writeUrl() {
    const p = new URLSearchParams();
    if (state.q) p.set('q', state.q);
    if (state.style !== 'auto') p.set('style', state.style);
    if (state.shape !== 'auto') p.set('shape', state.shape);
    if (state.target !== 'any') p.set('target', state.target);
    if (state.seed > 1) p.set('n', String(state.seed));
    const qs = p.toString();
    history.replaceState(null, '', qs ? `/studio/?${qs}` : '/studio/');
  }

  function copyText(text, btn) {
    const done = () => { btn.textContent = 'Copied'; setTimeout(() => (btn.textContent = 'Copy'), 1500); };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done).catch(fallback);
    } else fallback();
    function fallback() {
      const ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); done(); } catch { btn.textContent = 'Select and copy'; }
      ta.remove();
    }
  }

  function card(label, text, aspect, ratio) {
    const el = document.createElement('article');
    el.className = 'prompt-card';
    const h = document.createElement('h3');
    h.textContent = label;
    const p = document.createElement('p');
    p.className = 'prompt-text';
    p.textContent = text;
    const row = document.createElement('div');
    row.className = 'card-actions';
    const copy = document.createElement('button');
    copy.type = 'button'; copy.className = 'btn small'; copy.textContent = 'Copy';
    copy.addEventListener('click', () => copyText(text, copy));
    const search = document.createElement('a');
    search.className = 'btn small';
    search.href = `/?q=${encodeURIComponent(C.searchTerms(state.q) || text.split(',').slice(-1)[0])}`;
    search.textContent = 'See it in the gallery';
    const meta = document.createElement('span');
    meta.className = 'card-meta';
    meta.textContent = `${aspect} · ${ratio}`;
    row.append(copy, search, meta);
    el.append(h, p, row);
    return el;
  }

  function renderReal(flavour) {
    if (!state.ex) return;
    const list = state.ex[flavour] || state.ex.photo || [];
    if (!list.length) { realBox.hidden = true; return; }
    // prefer the real prompts that share words with what was typed
    const toks = (state.q.toLowerCase().match(/[a-z']{3,}/g) || []).filter((t) => t.length > 3);
    const score = (it) => toks.reduce((n, t) => n + (it.p.toLowerCase().includes(t) ? 1 : 0), 0);
    const ranked = list.map((it) => [score(it), it]).sort((a, b) => b[0] - a[0]);
    const picks = [];
    if (ranked.length && ranked[0][0] > 0) {
      for (const [, it] of ranked.slice(0, 6)) picks.push(it);
    } else {
      const start = C.hash(state.q + flavour) % list.length;
      for (let i = 0; i < Math.min(6, list.length); i++) picks.push(list[(start + i) % list.length]);
    }
    realGrid.textContent = '';
    for (const it of picks) {
      const a = document.createElement('a');
      a.className = 'card real-card';
      a.href = `/p/${it.i}/`;
      a.style.aspectRatio = `${it.w || 800} / ${it.h || 800}`;
      const img = document.createElement('img');
      img.loading = 'lazy'; img.decoding = 'async'; img.src = it.u; img.alt = '';
      a.title = it.p.slice(0, 160);
      a.appendChild(img);
      realGrid.appendChild(a);
    }
    realTitle.textContent = `Real prompts from the archive in this style`;
    realBox.hidden = false;
  }

  function render() {
    if (!state.lib) return;
    const instruction = state.q.trim();
    if (!instruction) {
      out.innerHTML = '<p class="hint">Type anything above, or tap an example.</p>';
      realBox.hidden = true;
      return;
    }
    const route = C.route(instruction, state.lib, state.lex);
    const flavour = state.style === 'auto' ? route.best : state.style;
    out.textContent = '';
    const grid = document.createElement('div');
    grid.className = 'out-grid';
    let first = null;
    for (const [len, label] of LENGTHS) {
      const res = C.compose(instruction, state.lib, {
        lex: state.lex, flavour, length: len, seed: state.seed,
        aspect: state.shape, model: state.target,
      });
      if (!first) first = res;
      grid.appendChild(card(label, res.text, res.aspect, res.ratio));
    }
    const note = document.createElement('p');
    note.className = 'out-note';
    const f = state.lib.flavours[flavour];
    note.textContent = `Read as ${f ? f.label : flavour}${state.style === 'auto' ? ' (auto)' : ''}` +
      (f && f.model ? ` · the archive usually makes these with ${f.model}` : '') +
      (state.target === 'midjourney' ? ' · --ar added for Midjourney' : '');
    out.append(note, grid);
    renderReal(flavour);
  }

  let t;
  const schedule = () => { clearTimeout(t); t = setTimeout(render, 160); };

  function setInstruction(value, push) {
    state.q = value;
    if (push) writeUrl();
    schedule();
  }

  q.addEventListener('input', () => setInstruction(q.value, true));
  q.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); render(); }
  });
  goBtn.addEventListener('click', render);
  shuffleBtn.addEventListener('click', () => { state.seed++; writeUrl(); render(); });

  chipRow(exBox, EXAMPLES.map((e) => [e, e.length > 34 ? e.slice(0, 33) + '…' : e]), null, (v) => {
    q.value = v; setInstruction(v, true); q.focus();
  });

  (async function start() {
    state.q = (params.get('q') || '').trim();
    state.style = params.get('style') || 'auto';
    state.shape = params.get('shape') || 'auto';
    state.target = params.get('target') || 'any';
    state.seed = Number(params.get('n') || 1) || 1;
    q.value = state.q;

    try {
      const [lib, lex, ex] = await Promise.all([
        fetch('/data/assist/library.json').then((r) => r.json()),
        fetch('/data/assist/lexicon.json').then((r) => r.json()),
        fetch('/data/assist/examples.json').then((r) => r.json()).catch(() => ({})),
      ]);
      state.lib = lib; state.lex = lex; state.ex = ex;
    } catch (err) {
      out.innerHTML = '<p class="hint">Could not load the prompt data. Reload the page.</p>';
      return;
    }

    const styleItems = [['auto', 'Auto']].concat(
      ORDER.filter((c) => state.lib.flavours[c]).map((c) => [c, state.lib.flavours[c].label]));
    chipRow(stylesBox, styleItems, state.style, (v) => { state.style = v; writeUrl(); render(); });
    chipRow(shapesBox, SHAPES, state.shape, (v) => { state.shape = v; writeUrl(); render(); });
    chipRow(targetsBox, TARGETS, state.target, (v) => { state.target = v; writeUrl(); render(); });

    render();
  })();
})();
