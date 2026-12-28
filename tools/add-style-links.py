import json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LABEL = {'portraits':'Portrait','characters':'Character','fashion-beauty':'Fashion and beauty',
         'anime-illustration':'Anime and illustration','cinematic':'Cinematic',
         'fantasy-scifi':'Fantasy and sci-fi','advertising':'Advertising','branding':'Branding',
         'storyboard':'Storyboard','product-photograph':'Product photography',
         'landscape-nature':'Landscape and nature'}
cat = {r[0]: r[4] for r in json.load(open(f'{ROOT}/data/facets.json'))}
n = 0
for pid, slug in cat.items():
    if slug not in LABEL:
        continue
    p = f'{ROOT}/p/{pid}/index.html'
    if not os.path.exists(p):
        continue
    s = open(p, encoding='utf-8').read()
    if 'class="stylelink"' in s:
        continue
    row = (f'<dt>Style</dt><dd class="stylelink"><a href="/style/{slug}/">'
           f'{LABEL[slug]}</a></dd>')
    new = s.replace('</dl>', row + '</dl>', 1)
    if new != s:
        open(p, 'w', encoding='utf-8').write(new)
        n += 1
print('post pages given a style link:', n)
