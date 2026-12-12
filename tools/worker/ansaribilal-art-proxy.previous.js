// ansaribilal.art edge proxy: serve the Netlify build, fall back to the VPS.
const NETLIFY = 'https://ansaribilal-art-live.netlify.app';
const ORIGIN_IP = '150.230.147.241';

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const cache = caches.default;
    const isGet = request.method === 'GET' || request.method === 'HEAD';
    const isAsset = url.pathname.startsWith('/_next/static/') ||
      /\.(?:css|js|mjs|json|xml|txt|map|png|jpe?g|webp|gif|svg|ico|woff2?|ttf|otf)$/i.test(url.pathname);
    const forceFallback = url.searchParams.has('__fallback');

    if (isGet && !forceFallback) {
      const hit = await cache.match(url.toString());
      if (hit) {
        const h = new Response(hit.body, hit);
        h.headers.set('x-served-by', 'edge-cache');
        return h;
      }
    }

    if (url.pathname.startsWith('/img/v1/w800/')) {
      const name = url.pathname.slice('/img/v1/w800/'.length);
      if (/^[a-f0-9]{64}\.jpg$/.test(name)) {
        const base = NETLIFY + '/img/v1/w800/';
        const first = await fetch(base + name, { method: request.method, redirect: 'follow' });
        if (first.status !== 404) return first;
        return fetch(base + name.slice(0, 2) + '/' + name, { method: request.method, redirect: 'follow' });
      }
    }

    if (!forceFallback) {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 8000);
      try {
        const target = NETLIFY + url.pathname + url.search;
        const headers = new Headers(request.headers);
        headers.delete('host');
        const resp = await fetch(target, {
          method: request.method,
          headers,
          body: isGet ? undefined : request.body,
          redirect: 'follow',
          signal: ctrl.signal,
        });
        clearTimeout(timer);
        if (resp.status < 500) {
          const out = new Response(resp.body, resp);
          out.headers.set('x-served-by', 'netlify-proxy');
          if (isGet && resp.status === 200) {
            out.headers.set('cache-control', 'public, max-age=0, s-maxage=' + (isAsset ? 86400 : 60));
            ctx.waitUntil(cache.put(url.toString(), out.clone()));
          }
          return out;
        }
      } catch (err) {
        clearTimeout(timer);
      }
    }

    return new Response('ansaribilal.art is temporarily unavailable. Please try again in a moment.', {
      status: 503,
      headers: { 'content-type': 'text/plain; charset=utf-8', 'retry-after': '60' },
    });
  },
};
