import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUG = {'GPT Image': 'gpt-image', 'Nanobanana': 'nanobanana', 'Midjourney': 'midjourney'}
facets = json.load(open(f'{ROOT}/data/facets.json'))
n = 0
for rec in facets:
    pid, model = rec[0], rec[2]
    slug = SLUG.get(model)
    if not slug:
        continue
    p = f'{ROOT}/p/{pid}/index.html'
    if not os.path.exists(p):
        continue
    s = open(p, encoding='utf-8').read()
    if 'class="modellink"' in s:
        continue
    row = f'<dt>Model hub</dt><dd class="modellink"><a href="/model/{slug}/">{model}</a></dd>'
    new = s.replace('</dl>', row + '</dl>', 1)
    if new != s:
        open(p, 'w', encoding='utf-8').write(new)
        n += 1
print('post pages given a model link:', n)
