// ansaribilal.art edge proxy: serve the gallery build from Netlify.
// The domain's DNS still points at the old VPS, so this Worker is what makes
// the domain serve the new build. Reverting is deleting the route.
const TARGET = 'ansaribilal-gallery.netlify.app';
const TARGET_ORIGIN = 'https://' + TARGET;
const APEX = 'ansaribilal.art';

export default {
  async fetch(request) {
    const url = new URL(request.url);

    // One domain, one address: www goes to the apex with a permanent redirect.
    if (url.hostname === 'www.' + APEX) {
      return new Response(null, {
        status: 301,
        headers: {
          Location: 'https://' + APEX + url.pathname + url.search,
          'cache-control': 'public, max-age=3600',
        },
      });
    }

    // Never proxy anything that is not a normal page or asset request.
    if (request.method !== 'GET' && request.method !== 'HEAD' && request.method !== 'POST') {
      return new Response('Method not allowed', { status: 405 });
    }

    const target = new URL(url.pathname + url.search, TARGET_ORIGIN);

    const headers = new Headers(request.headers);
    headers.set('Host', TARGET);
    headers.delete('cf-connecting-ip');
    headers.delete('cf-ipcountry');
    headers.delete('cf-ray');
    headers.delete('cf-visitor');
    headers.delete('x-forwarded-proto');

    let upstream;
    try {
      upstream = await fetch(target.toString(), {
        method: request.method,
        headers,
        body: request.method === 'GET' || request.method === 'HEAD' ? undefined : request.body,
        redirect: 'manual',
      });
    } catch (err) {
      return new Response('ansaribilal.art could not reach the gallery. Try again in a moment.', {
        status: 502,
        headers: { 'content-type': 'text/plain; charset=utf-8', 'retry-after': '30' },
      });
    }

    const out = new Headers(upstream.headers);

    // Keep the visitor on the domain: any redirect Netlify sends back to its
    // own hostname is rewritten to the host the request came in on.
    const location = out.get('Location');
    if (location) {
      try {
        const abs = new URL(location, TARGET_ORIGIN);
        if (abs.host === TARGET) {
          out.set('Location', url.origin + abs.pathname + abs.search + abs.hash);
        }
      } catch (err) {
        /* leave the header alone if it will not parse */
      }
    }

    // Netlify's own edge headers mean nothing to the visitor.
    out.delete('x-nf-request-id');
    out.delete('x-nf-render-mode');
    out.delete('server');

    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: out,
    });
  },
};
