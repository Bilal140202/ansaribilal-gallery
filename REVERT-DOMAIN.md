# How to put ansaribilal.art back on the old build

The domain does not point at the gallery through DNS. It points at the gallery
through two Cloudflare Worker routes on the zone ansaribilal.art. Deleting them
puts the domain back exactly as it was before, with no DNS change and no
waiting.

## Revert (about 30 seconds)

Cloudflare dashboard, account Ansaribilal1402@gmail.com, zone ansaribilal.art,
Workers Routes. Delete these two routes:

    ansaribilal.art/*        -> ansaribilal-art-proxy
    www.ansaribilal.art/*    -> ansaribilal-art-proxy

Or with the API, from the vault's Cloudflare Workers API token:

    ZONE=99376f1a777fed14669431d4c3a92f49
    curl -s -H "Authorization: Bearer $TOKEN" \
      "https://api.cloudflare.com/client/v4/zones/$ZONE/workers/routes"
    # for each id returned:
    curl -s -X DELETE -H "Authorization: Bearer $TOKEN" \
      "https://api.cloudflare.com/client/v4/zones/$ZONE/workers/routes/<route id>"

What comes back: the A records for ansaribilal.art and deploy.ansaribilal.art
still point at the VPS 150.230.147.241, so the apex returns to the old Atelier
app on that server and www follows it again. Nothing else is needed.

## What the routes do while they exist

`tools/worker/ansaribilal-art-proxy.js` is the live worker script. It proxies
the apex to https://ansaribilal-gallery.netlify.app with the Host header
rewritten, and 301s www to the apex. If the routes are deleted the worker stays
in the account, unrouted and harmless.

`tools/worker/ansaribilal-art-proxy.previous.js` is the script that was there
before: it proxied the old Atelier build from ansaribilal-art-live.netlify.app
with a VPS fallback. Paste it back into the worker only if the old proxy is
wanted again.

## One thing to know

The gallery build's canonical tags now say https://ansaribilal.art. If the
routes are removed, the netlify host still serves the same pages, and they will
canonicalise to a domain that serves the old app. That is cosmetic for a
rollback; fix it by rebuilding with the netlify host in the canonicals (that is
one string in the generators, and `tools/deploy.py` publishes it).
