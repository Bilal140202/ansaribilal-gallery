#!/usr/bin/env bash
# test-gen-blog.sh — proves tools/gen-blog.py cannot delete published work.
#
# It builds a scratch site tree that already contains three posts (two of them
# added by hand, not by the generator), runs gen-blog.py against it, and checks:
#   1. an existing post page is not overwritten without --force
#   2. the blog index keeps every entry it already had, and adds the new one
#   3. the sitemap lists the index plus every post that exists on disk
#
# Usage: bash tools/test-gen-blog.sh
set -u
fail=0

SITE=/tmp/site
POST=/tmp/post.md
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

rm -rf "$SITE"
mkdir -p "$SITE/data" "$SITE/blog/the-code-is-the-easy-part" "$SITE/blog/the-scheduler-is-the-part-that-breaks" "$SITE/blog/why-i-built-this"

python3 - "$SITE" <<'PY'
import json, sys
site = sys.argv[1]
for i in range(193):
    json.dump([{"i": f"mg_test{i}"}], open(f"{site}/data/p{i}.json", "w"))
PY

cat > "$SITE/blog/index.html" <<'HTML'
<html><body><article class="piece"><h1>Writing</h1>
    <ul class="posts">
      <li><a href="/blog/the-scheduler-is-the-part-that-breaks/">The scheduler is the part that breaks</a><span class="stamp">13 December 2026</span></li>
      <li><a href="/blog/the-code-is-the-easy-part/">The code is the easy part now</a><span class="stamp">13 December 2026</span></li>
    </ul>
</article></body></html>
HTML

for d in the-code-is-the-easy-part the-scheduler-is-the-part-that-breaks why-i-built-this; do
  echo "LIVE-PAGE-$d" > "$SITE/blog/$d/index.html"
done

printf 'A test post title\nFirst paragraph.\nSecond paragraph.\n' > "$POST"

python3 "$REPO_ROOT/tools/gen-blog.py" || { echo "FAIL: generator crashed"; exit 1; }

grep -q 'LIVE-PAGE-why-i-built-this' "$SITE/blog/why-i-built-this/index.html" \
  && echo "PASS: published post page untouched" \
  || { echo "FAIL: a published post page was overwritten"; fail=1; }

n=$(grep -c '<li>' "$SITE/blog/index.html")
[ "$n" -eq 3 ] \
  && echo "PASS: blog index kept both existing entries and added the new one" \
  || { echo "FAIL: blog index has $n entries, expected 3"; fail=1; }

n=$(grep -o '<loc>[^<]*blog[^<]*</loc>' "$SITE/sitemap.xml" | wc -l | tr -d ' ')
[ "$n" -eq 4 ] \
  && echo "PASS: sitemap lists the index plus all three posts" \
  || { echo "FAIL: sitemap has $n blog URLs, expected 4"; fail=1; }

rm -rf "$SITE" "$POST"
[ "$fail" -eq 0 ] && echo "ALL PASS" || echo "FAILURES ABOVE"
exit "$fail"
