/* ansaribilal.art gallery — static, dependency-free.
   Loads /data/index.json, then /data/p<N>.json page by page, and lays the
   cards out in CSS flex columns with the shortest column first. */
(() => {
  const grid = document.getElementById('grid');
  const sentinel = document.getElementById('sentinel');
  const endNote = document.getElementById('end');
  const countEl = document.getElementById('count');

  const state = { pages: 0, next: 0, total: 0, cols: [], items: 0, loading: false, done: false };
  const colHeights = [];
  const MIN_COL = 180;

  function colCount() {
    const w = grid.clientWidth || window.innerWidth;
    // dense on phones: 2 columns from 320px, then add one per ~230px
    return Math.max(2, Math.min(6, Math.round(w / 230)));
  }

  function buildColumns() {
    const n = colCount();
    grid.textContent = '';
    state.cols = [];
    colHeights.length = 0;
    for (let i = 0; i < n; i++) {
      const c = document.createElement('div');
      c.className = 'col';
      grid.appendChild(c);
      state.cols.push(c);
      colHeights.push(0);
    }
  }

  function shortest() {
    let k = 0;
    for (let i = 1; i < colHeights.length; i++) if (colHeights[i] < colHeights[k]) k = i;
    return k;
  }

  function addCard(item) {
    const colW = state.cols[0].clientWidth || MIN_COL;
    const ratio = item.h && item.w ? item.h / item.w : 1;
    const k = shortest();
    const a = document.createElement('a');
    a.className = 'card';
    a.href = `/p/${item.i}/`;
    a.style.aspectRatio = `${item.w || 800} / ${item.h || 800}`;
    const img = document.createElement('img');
    // The first screenful must not wait: load it eagerly at high priority.
    if (state.items < 12) {
      img.loading = 'eager';
      img.fetchPriority = 'high';
    } else {
      img.loading = 'lazy';
    }
    img.decoding = 'async';
    img.alt = item.a || 'AI prompt image';
    img.width = 800;
    img.height = Math.round(800 * ratio);
    img.src = item.u;
    a.classList.add('skel');
    img.addEventListener('load', () => { img.classList.add('loaded'); a.classList.remove('skel'); }, { once: true });
    img.addEventListener('error', () => { a.remove(); }, { once: true });
    a.appendChild(img);
    a.addEventListener('click', () => {
      try { sessionStorage.setItem('grid-scroll', String(window.scrollY)); } catch {}
    });
    state.cols[k].appendChild(a);
    colHeights[k] += colW * ratio + 8;
    state.items++;
  }

  async function loadPage() {
    if (state.loading || state.done) return;
    state.loading = true;
    try {
      const res = await fetch(`/data/p${state.next}.json`, { cache: 'force-cache' });
      if (!res.ok) throw new Error(res.status);
      const items = await res.json();
      for (const it of items) addCard(it);
      state.next++;
      countEl.textContent = `${state.items.toLocaleString()} of ${state.total.toLocaleString()}`;
      if (state.next >= state.pages) {
        state.done = true;
        endNote.hidden = false;
      }
    } catch (e) {
      console.error('page load failed', e);
    } finally {
      state.loading = false;
    }
  }

  const io = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting)) loadPage();
  }, { rootMargin: '1200px 0px' });

  let rt;
  window.addEventListener('resize', () => {
    clearTimeout(rt);
    rt = setTimeout(() => {
      const n = colCount();
      if (n === state.cols.length) return;
      // re-layout: rebuild columns and re-add everything we have
      const have = state.next;
      buildColumns();
      state.items = 0;
      state.next = 0;
      state.done = false;
      (async () => {
        for (let p = 0; p < have; p++) {
          const res = await fetch(`/data/p${p}.json`, { cache: 'force-cache' });
          const items = await res.json();
          for (const it of items) addCard(it);
          state.next = p + 1;
        }
        countEl.textContent = `${state.items.toLocaleString()} of ${state.total.toLocaleString()}`;
      })();
    }, 200);
  });

  (async function start() {
    buildColumns();
    const meta = await fetch('/data/index.json').then((r) => r.json());
    state.pages = meta.pages;
    state.total = meta.total;
    countEl.textContent = `0 of ${meta.total.toLocaleString()}`;
    let restore = 0;
    try { restore = Number(sessionStorage.getItem('grid-scroll') || 0); } catch {}
    await loadPage();
    await loadPage();
    io.observe(sentinel);
    if (restore > 0) {
      // Coming back from a post page: put the grid back where it was.
      let guard = 0;
      const jump = () => {
        window.scrollTo(0, restore);
        if (guard++ < 40 && Math.abs(window.scrollY - restore) > 8 && state.next < state.pages) {
          loadPage().then(() => setTimeout(jump, 120));
        } else {
          try { sessionStorage.removeItem('grid-scroll'); } catch {}
        }
      };
      setTimeout(jump, 60);
    }
  })();
})();
