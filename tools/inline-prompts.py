import glob, html, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
prompts = {}
for f in glob.glob(f'{ROOT}/data/txt/*.json'):
    try:
        for k, v in json.load(open(f, encoding='utf-8')).items():
            if isinstance(v, str) and v.strip():
                prompts[k] = v
    except Exception:
        pass
PAT = re.compile(r'<p id="prompt" class="loading">Loading the prompt&hellip;</p>')
written = 0; missing = 0; sizes = []
for p in sorted(glob.glob(f'{ROOT}/p/*/index.html')):
    pid = p.split('/')[-2]
    s = open(p, encoding='utf-8').read()
    if '<p id="prompt" class="loading">' not in s:
        continue
    t = prompts.get(pid)
    if not t:
        missing += 1
        continue
    esc = html.escape(t, quote=False)
    new = PAT.sub('<p id="prompt">' + esc.replace('\\', '\\\\') + '</p>', s, count=1)
    if new != s:
        open(p, 'w', encoding='utf-8').write(new)
        written += 1
        sizes.append((len(new), pid))
sizes.sort()
print(json.dumps({'prompts_loaded': len(prompts), 'pages_inlined': written, 'no_prompt': missing,
                  'smallest_page': sizes[0][0] if sizes else 0, 'largest_page': sizes[-1][0] if sizes else 0,
                  'largest_id': sizes[-1][1] if sizes else None,
                  'median_page': sizes[len(sizes)//2][0] if sizes else 0}))
