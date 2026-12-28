/* post page: copy, download, back-to-grid scroll restore, related strip */
(() => {
  // Same cache-buster as app.js: the related strip reads the same cached shard.
  const DATA_V = '20261212-1';
  const P = window.__P || {};
  const note = document.getElementById('note');
  const say = (m) => { note.textContent = m; clearTimeout(say.t); say.t = setTimeout(() => (note.textContent = ''), 2500); };

  // The static markup carries the raw ratio; show a friendlier one when it is close.
  const RATIOS = [[1,1],[4,5],[3,4],[2,3],[9,16],[5,4],[4,3],[3,2],[16,9],[2,1]];
  document.querySelectorAll('.meta div').forEach((row) => {
    const dt = row.querySelector('dt');
    const dd = row.querySelector('dd');
    if (!dt || !dd || dt.textContent.trim() !== 'Aspect') return;
    const m = /^([\d.]+):1$/.exec(dd.textContent.trim());
    if (!m) return;
    const v = parseFloat(m[1]);
    let best = null, bestErr = 1e9;
    for (const [a, b] of RATIOS) {
      const e = Math.abs(a / b - v);
      if (e < bestErr) { bestErr = e; best = [a, b]; }
    }
    if (best && bestErr / v < 0.02) dd.textContent = `${best[0]}:${best[1]}`;
    else dd.textContent = `${v.toFixed(2)} : 1`;
  });

  const promptEl = document.getElementById('prompt');
  let promptText = '';

  const copyBtn = document.getElementById('copy');
  copyBtn?.addEventListener('click', async () => {
    const text = promptText || promptEl.textContent;
    try {
      await navigator.clipboard.writeText(text);
      copyBtn.textContent = 'Copied';
      setTimeout(() => (copyBtn.textContent = 'Copy prompt'), 1600);
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); copyBtn.textContent = 'Copied'; setTimeout(() => (copyBtn.textContent = 'Copy prompt'), 1600); }
      catch { say('Copy failed — select the prompt and copy manually.'); }
      ta.remove();
    }
  });

  const dlBtn = document.getElementById('dl');
  dlBtn?.addEventListener('click', async () => {
    const img = document.getElementById('pic');
    dlBtn.disabled = true;
    const label = dlBtn.textContent;
    dlBtn.textContent = 'Preparing…';
    try {
      const res = await fetch(img.currentSrc || img.src, { mode: 'cors' });
      if (!res.ok) throw new Error(res.status);
      const blob = await res.blob();
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `${P.id || 'image'}.jpg`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
      dlBtn.textContent = 'Saved';
    } catch {
      say('Download blocked — open the image and save it from there.');
      dlBtn.textContent = label;
    } finally {
      dlBtn.disabled = false;
      setTimeout(() => (dlBtn.textContent = label), 1800);
    }
  });

  // Back: prefer real history so the browser restores the grid's scroll itself.
  const back = document.getElementById('back');
  back?.addEventListener('click', (e) => {
    if (window.history.length > 1) { e.preventDefault(); window.history.back(); }
  });

  // Prompt text + related strip, both from the same 100-item shard as the grid.
  // If the page already carries a static related list in its HTML, that is the
  // only related list: do not build the card strip on top of it.
  const rel = document.querySelector('.related .rlist') ? null : document.getElementById('rel');
  const shardUrl = (kind) => `/data/${kind}${kind === 'txt' ? '/' : ''}${P.shard}.json`;

  fetch(`/data/txt/${P.shard}.json`, { cache: 'force-cache' })
    .then((r) => (r.ok ? r.json() : {}))
    .then((all) => {
      promptText = all[P.id] || '';
      if (promptText) {
        promptEl.textContent = promptText;
        promptEl.classList.remove('loading');
      } else {
        promptEl.textContent = 'No prompt text recorded for this image.';
      }
    })
    .catch(() => { if (promptEl.classList.contains('loading')) promptEl.textContent = 'Could not load the prompt.'; });

  if (rel && Number.isInteger(P.shard)) {
    fetch(`/data/p${P.shard}.json?v=${DATA_V}`, { cache: 'force-cache' })
      .then((r) => (r.ok ? r.json() : []))
      .then((items) => {
        const self = items.find((x) => x.i === P.id);
        const cat = self ? self.c : '';
        const others = items.filter((x) => x.i !== P.id);
        const same = cat ? others.filter((x) => x.c === cat) : [];
        const pick = [...same, ...others.filter((x) => !same.includes(x))].slice(0, 12);
        if (!pick.length) { rel.closest('.related').hidden = true; return; }
        const frag = document.createDocumentFragment();
        for (const it of pick) {
          const a = document.createElement('a');
          a.className = 'card';
          a.href = `/p/${it.i}/`;
          a.style.aspectRatio = `${it.w || 800} / ${it.h || 800}`;
          const img = document.createElement('img');
          img.loading = 'lazy'; img.decoding = 'async'; img.src = it.u; img.alt = it.a || '';
          a.appendChild(img); frag.appendChild(a);
        }
        rel.appendChild(frag);
      })
      .catch(() => { rel.closest('.related').hidden = true; });
  }
})();
