/* Prompt studio: the page around PromptCompose and PromptModel.
   The composer answers instantly from the archive's own vocabulary; the open
   model (Pollinations, keyless) answers a moment later when it is available.
   Whichever one produced what is on screen is named under the results. */
(() => {
  const C = window.PromptCompose;
  const M = window.PromptModel;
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

  const state = {
    q: '', style: 'auto', shape: 'auto', target: 'any', seed: 1,
    lib: null, lex: null, ex: null, flavour: null,
  };
  const modelCache = new Map();   // instruction -> {prompts, model} | {reason, at}
  let pendingFor = null;
  let lastModelNote = '';
  const params = new URLSearchParams(location.search);

  function chipRow(box, items, current, onPick) {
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
    const fallback = () => {
      const ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); done(); } catch { btn.textContent = 'Select and copy'; }
      ta.remove();
    };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done).catch(fallback);
    } else fallback();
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
    search.href = `/?q=${encodeURIComponent(C.searchTerms(state.q))}`;
    search.textContent = 'See it in the gallery';
    const meta = document.createElement('span');
    meta.className = 'card-meta';
    meta.textContent = `${aspect} · ${ratio}`;
    row.append(copy, search, meta);
    el.append(h, p, row);
    return el;
  }

  function paint(texts, note) {
    const grid = document.createElement('div');
    grid.className = 'out-grid';
    const f = state.lib.flavours[state.flavour] || {};
    const aspect = state.shape === 'auto' ? (f.aspect || 'portrait') : state.shape;
    const ratio = C.RATIOS[aspect] || '3:4';
    for (const [len, label] of LENGTHS) {
      let text = texts[len] || texts.standard;
      if (state.target === 'midjourney' && !/--ar/.test(text)) text += ` --ar ${ratio}`;
      grid.appendChild(card(label, text, aspect, ratio));
    }
    const noteEl = document.createElement('p');
    noteEl.className = 'out-note';
    noteEl.textContent = note;
    out.textContent = '';
    out.append(noteEl, grid);
  }

  function renderReal() {
    const list = (state.ex && state.ex[state.flavour]) || (state.ex && state.ex.photo) || [];
    if (!list.length) { realBox.hidden = true; return; }
    const toks = (state.q.toLowerCase().match(/[a-z']{3,}/g) || []).filter((t) => t.length > 3);
    const score = (it) => toks.reduce((n, t) => n + (it.p.toLowerCase().includes(t) ? 1 : 0), 0);
    const ranked = list.map((it) => [score(it), it]).sort((a, b) => b[0] - a[0]);
    const picks = [];
    if (ranked.length && ranked[0][0] > 0) {
      for (const [, it] of ranked.slice(0, 6)) picks.push(it);
    } else {
      const start = C.hash(state.q + state.flavour) % list.length;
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
    realTitle.textContent = 'Real prompts from the archive in this style';
    realBox.hidden = false;
  }

  function composerNote(extra) {
    const f = state.lib.flavours[state.flavour];
    const base = `Written by the studio's own composer from the archive's vocabulary`;
    const bits = [base];
    if (f && f.label) bits.push(`read as ${f.label}${state.style === 'auto' ? ' (auto)' : ''}`);
    if (extra) bits.push(extra);
    return bits.join(' · ');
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
    state.flavour = state.style === 'auto' ? route.best : state.style;

    const composer = {};
    for (const [len] of LENGTHS) {
      composer[len] = C.compose(instruction, state.lib, {
        lex: state.lex, flavour: state.flavour, length: len, seed: state.seed,
        aspect: state.shape, model: state.target,
      }).text;
    }

    const hit = modelCache.get(instruction);
    if (hit && hit.prompts) {
      paint(hit.prompts, `Answered by ${hit.model} through Pollinations · free, keyless, no account · the archive composer is underneath if the model is busy`);
    } else {
      paint(composer, composerNote(pendingFor === instruction ? 'asking the open model now' : lastModelNote));
      askModel(instruction);
    }
    renderReal();
  }

  /* One request per instruction, debounced, cached, never retried in a loop:
     the anonymous tier allows one reply every 45 seconds per IP. */
  let modelTimer;
  function askModel(instruction) {
    if (!M || instruction.length < 6) return;
    if (pendingFor === instruction) return;
    const hit = modelCache.get(instruction);
    if (hit && (hit.prompts || (hit.at && Date.now() - hit.at < 60000))) return;
    pendingFor = instruction;
    lastModelNote = 'asking the open model now';
    clearTimeout(modelTimer);
    modelTimer = setTimeout(async () => {
      const res = await M.ask(instruction, { referrer: location.hostname });
      pendingFor = null;
      if (res.ok) {
        modelCache.set(instruction, { prompts: res.prompts, model: res.model });
      } else {
        modelCache.set(instruction, { reason: res.reason, retryAfter: res.retryAfter, at: Date.now() });
        lastModelNote = res.reason === 'busy'
          ? `the free model is busy (one reply every 45 seconds per IP${res.retryAfter ? `, retry in ${res.retryAfter}s` : ''})`
          : res.reason === 'timeout' ? 'the free model took too long to answer'
          : 'the free model could not be reached';
      }
      if (state.q.trim() === instruction) render();
    }, 700);
  }

  let t;
  const schedule = () => { clearTimeout(t); t = setTimeout(render, 160); };

  function setInstruction(value) {
    state.q = value;
    writeUrl();
    schedule();
  }

  q.addEventListener('input', () => setInstruction(q.value));
  q.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); render(); }
  });
  goBtn.addEventListener('click', render);
  shuffleBtn.addEventListener('click', () => { state.seed++; writeUrl(); render(); });

  chipRow(exBox, EXAMPLES.map((e) => [e, e.length > 34 ? e.slice(0, 33) + '…' : e]), null, (v) => {
    q.value = v; setInstruction(v); q.focus();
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
