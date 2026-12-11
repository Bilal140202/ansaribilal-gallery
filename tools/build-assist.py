#!/usr/bin/env python3
"""Build the prompt-assistant model from the archive's own prompts.

Everything the studio knows is learned here, at build time, from the prompts in
data/txt/*.json and the facets in data/facets.json. Nothing is downloaded and
nothing is called at runtime.

  data/assist/library.json   phrase pools per style flavour, openers, stats
  data/assist/lexicon.json   word -> which flavours use it (routing)
  data/assist/pairs.json     noun -> adjectives the archive actually puts on it
  data/assist/examples.json  representative real prompts (and their pictures)

The archive's own "style" facet is too coarse to mine against (it calls a
Perfume advert a "portrait"), so flavours are re-derived from what each prompt
actually says: "cinematic", "photograph", "anime", "3d render", and so on.
"""
import json, glob, re, math, collections, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')

def load():
    prompts = {}
    for f in sorted(glob.glob(os.path.join(DATA, 'txt', '*.json'))):
        prompts.update(json.load(open(f, encoding='utf-8')))
    facets = json.load(open(os.path.join(DATA, 'facets.json'), encoding='utf-8'))
    meta = {f[0]: {'u': f[1], 'model': f[2], 'aspect': f[3], 'style': f[4], 'w': f[5], 'h': f[6]}
            for f in facets}
    return prompts, meta

CJK = re.compile(r'[\u0400-\u04ff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]')

def english(s):
    return bool(s) and len(CJK.findall(s)) < len(s) * 0.02 and len(s) > 40

# ---------------------------------------------------------------- flavours
# name -> (label, regexes that put a prompt in this flavour)
FLAVOURS = collections.OrderedDict([
    ('photo', ('photograph', [r'\bphotoreal', r'\bphotograph', r'\bphoto shoot', r'\bdslr\b',
                              r'\b35mm\b', r'\b50mm\b', r'\b85mm\b', r'\bshot on\b', r'\bkodak\b',
                              r'\bfujifilm\b', r'\bcanon\b', r'\bnikon\b', r'\bsony a7'])),
    ('cinematic', ('cinematic', [r'\bcinematic\b', r'\bfilm still\b', r'\banamorphic\b',
                                 r'\bmovie still\b', r'\bblockbuster\b', r'\b35mm anamorphic'])),
    ('portrait', ('portrait', [r'\bportrait\b', r'\bclose-up of a (?:wo)?man\b', r'\bheadshot\b',
                               r'\bfashion editorial\b', r'\bbeauty shot\b'])),
    ('anime', ('anime & illustration', [r'\banime\b', r'\bmanga\b', r'\bcel[- ]shad', r'\blineart\b',
                                        r'\bline art\b', r'\billustration\b', r'\bghibli\b',
                                        r'\bstylized illustration\b', r'\bcomic\b'])),
    ('render3d', ('3D render', [r'\b3d render\b', r'\b3d\b', r'\boctane\b', r'\bblender\b',
                                r'\bunreal engine\b', r'\bcgi\b', r'\brender(?:ed|ing)?\b',
                                r'\bpixar\b', r'\bclaymation\b'])),
    ('product', ('product shot', [r'\bproduct (?:photo|shot|photography|image)\b', r'\bpackshot\b',
                                  r'\bcommercial photography\b', r'\badvertis(?:ing|ement)\b',
                                  r'\bcommercial\b', r'\bcampaign\b', r'\bbrand\b'])),
    ('poster', ('poster & type', [r'\bposter\b', r'\btypograph', r'\bheadline\b', r'\blayout\b',
                                  r'\beditorial design\b', r'\bmagazine cover\b', r'\blettering\b',
                                  r'\bgraphic design\b'])),
    ('concept', ('concept art', [r'\bconcept art\b', r'\bfantasy\b', r'\bsci[- ]?fi\b',
                                 r'\bcreature\b', r'\barmou?r\b', r'\bdragon\b', r'\bwarrior\b',
                                 r'\bgame art\b', r'\bcharacter sheet\b'])),
    ('painting', ('painting', [r'\bwatercolou?r\b', r'\boil painting\b', r'\bacrylic\b',
                               r'\bimpressionis', r'\bbrushstroke', r'\bpainterly\b',
                               r'\bgouache\b', r'\bpastel drawing\b', r'\bfine art\b'])),
    ('landscape', ('landscape', [r'\blandscape\b', r'\bseascape\b', r'\baerial (?:view|shot|drone)\b',
                                 r'\bnature photograph', r'\bhorizon line\b', r'\bmountain range\b',
                                 r'\bdesert dunes\b', r'\bvista\b'])),
    ('logo', ('logo & identity', [r'\blogo\b', r'\blogotype\b', r'\bwordmark\b', r'\bmonogram\b',
                                  r'\bbrand identity\b', r'\bemblem\b', r'\bicon set\b',
                                  r'\bpackaging design\b', r'\bbrand mark\b'])),
])

SLOTS = {
    'light': ['lighting', 'light', 'glow', 'shadow', 'sunlight', 'backlit', 'rim light', 'flash',
              'neon', 'volumetric', 'god ray', 'chiaroscuro', 'lamp', 'candle', 'moonlight',
              'daylight', 'illuminat', 'softbox', 'key light', 'fill light', 'sunbeam', 'backlight',
              'glare', 'highlight', 'low-key', 'high-key', 'silhouette'],
    'camera': ['shot', 'close-up', 'closeup', 'wide', 'lens', 'bokeh', 'depth of field', 'focus',
               'perspective', 'framing', 'macro', 'telephoto', 'angle', 'aerial', 'drone',
               'field of view', 'crop', 'centered', 'rule of thirds', 'tilt', 'panning',
               'motion blur', 'anamorphic', 'fisheye', 'full body', 'half body', 'three-quarter',
               'eye level', 'pov', 'candid', 'selfie', 'composition'],
    'color': ['color', 'palette', 'tone', 'hue', 'monochrome', 'pastel', 'saturat', 'muted', 'teal',
              'sepia', 'vibrant', 'desaturated', 'duotone', 'colorful', 'gradient', 'amber',
              'cool-toned', 'warm-toned', 'tones'],
    'mood': ['mood', 'atmosphere', 'vibe', 'emotion', 'dramatic', 'serene', 'moody', 'energy',
             'tense', 'romantic', 'melanchol', 'nostalg', 'dreamy', 'ethereal', 'cozy', 'ominous',
             'playful', 'luxur', 'premium', 'elegant', 'minimal', 'intense'],
    'medium': ['photograph', 'photography', 'illustration', 'render', 'painting', 'watercolor',
               'oil paint', 'ink', 'sketch', 'cgi', 'anime', 'digital art', 'concept art',
               'poster', 'film still', 'editorial', 'collage', 'vector', 'pixel art', 'engraving',
               'matte painting', 'still life', 'typography', 'logo', 'mockup', 'infographic',
               'storyboard', 'comic', 'studio shot'],
    'texture': ['texture', 'detail', 'grain', 'sharp', 'crisp', 'skin', 'fabric', 'glossy', 'matte',
                'reflect', 'subsurface', 'pores', 'resolution', 'hyperreal', 'intricate',
                'realistic', 'clarity', 'masterpiece', 'photoreal', 'fine'],
}
SLOT_ORDER = ['light', 'camera', 'color', 'mood', 'medium', 'texture']
# word-boundary aware cue matching so "ink" does not match "pink"
SLOT_RE = {s: re.compile(r'(?<![a-z])(?:' + '|'.join(re.escape(c) for c in cues) + r')') for s, cues in SLOTS.items()}

STOP = set('''a an the of in on at to for with and or but by from as is are was were be been being this that these those
it its his her their our your my you i he she they we them him very more most some any all no not into over under
about after before between during through while up down out off then than so such can could will would should may might
each other own same both few many much also just only even still yet'''.split())

META = set('''subject subjects action theme style brand name system role prompt setting settings module section
scene core main layout description parameter parameters option options note notes example structure format output
input caption title copy text content goal objective result results instructions idea concept overview'''.split())
BAD_START = ('and ', 'or ', 'with ', 'no ', 'not ', 'without ', 'but ', 'if ', 'when ', 'while ', 'so ', 'as ', 'create ', 'design ',
             'only ', 'include ', 'avoid ', 'use ', 'ensure ', 'add ', 'the ', 'this ', 'that ', 'these ',
             'those ', 'each ', 'every ', 'both ', 'all ', 'one ', 'two ', 'three ', 'it ', 'its ',
             'he ', 'she ', 'they ', 'we ', 'you ', 'i ', 'my ', 'our ', 'their ', 'his ', 'her ')
BLOCK = ('low quality', 'low resolution', 'plastic skin', 'bad anatomy', 'ugly', 'blurry',
         'worst quality', 'jpeg', 'watermark', 'no logos', 'not ', 'instead of', ' should ',
         ' must ', ' make sure', 'behance', 'dribbble', 'artstation', 'pinterest', 'instagram',
         'unsplash', 'pixabay', 'midjourney', 'dall-e', 'chatgpt', 'shutterstock', 'getty',
         ' and ', ' or ', 'below ', 'around ', 'beneath ', 'dominating ', 'instead ', 'either ',
         'more premium', 'a highly detailed', 'facial ', 'also ', 'plus ', 'design a ', 'create a ',
         'write ', 'keep ', 'make ', 'grunges', 'grunge print')

# body parts, garments and props: these only make sense for one kind of subject,
# so they are kept out of the shared pools and left to the visitor's own words
DOMAINY = set('''typography branding campaign magazine packaging logo logotype headline brand
advertisement advert product poster billboard brochure leaflet catalogue label'''.split())

SUBJECTY = set('''skin pore pores lips lip hair hairs eyes eye face faces eyebrow eyebrows lashes teeth
tongue hands hand fingers finger arms arm legs leg feet foot nails makeup blush freckles cheek cheeks nose
fabric fabrics armor armours armoured dress dresses shirt shirts jacket trousers jeans hat hats shoes sneaker
sneakers sword swords blade scabbard hilt gun weapon jewelry jewellery necklace earrings ring rings tattoo
muscle muscles beard moustache hoodie coat sweater knit nylon leather denim silk cotton wood stone marble
glass bottle bottles can cans packaging label product products bottle'''.split())

# phrases have to end on a word that describes an image, not just any word
HEADS = set('''light lighting lights shadow shadows highlight highlights glow illumination rays glare
reflection reflections palette colors colour colours grading tones tone temperature contrast saturation
composition framing focus depth bokeh blur grain texture textures detail details resolution clarity
realism aesthetic atmosphere mood style look quality finish materials surfaces background environment fog
mist particles flare flares vignette gradient typography layout poster design art painting illustration
photography render exposure silhouette silhouettes perspective angle shot view lens film sheen edge edges
linework outlines strokes shading halftone elegance harmony realism accuracy geometry symmetry negative
space lighting exposure sharpness softness warmth coolness energy drama minimalism depth flatness
detailed realistic cinematic sharp soft crisp vibrant muted glossy matte elegant minimal dramatic moody
warm cool bright dark clean bold premium luxurious futuristic retro vintage organic textured painterly
dreamy ethereal gritty industrial polished refined airy expressive delicate intricate subtle hazy luminous
atmospheric stylized stylised flat oversized playful whimsical modern timeless editorial photorealistic
hyperrealistic natural neutral rich deep light saturated desaturated monochromatic pastel neon cozy serene
intimate cinematic cinematic look aesthetic quality'''.split())
BAD = re.compile(r'[\d:/\\_@#$%^&*=+\[\]{}<>|~`]|http|www\.|\.(com|ai|jpg|png)')

def norm(seg):
    seg = seg.strip().strip('"\'`*•-–—[](){}<>')
    seg = re.sub(r'\s+', ' ', seg)
    seg = re.sub(r'^[\-*.)\s]+', '', seg)
    return seg.strip(' .,;:!?"\'')

def usable(low, raw):
    if not low or len(low) < 8 or len(low) > 58:
        return False
    w = low.split()
    if len(w) < 2 or len(w) > 5:
        return False
    if low.startswith(BAD_START) or w[-1] in ('and', 'or', 'with', 'of', 'in', 'the', 'a', 'to', 'for', 'such'):
        return False
    if BAD.search(low) or not re.fullmatch(r"[a-z ,'\-]+", low):
        return False
    if any(b in low for b in BLOCK):
        return False
    if sum(1 for x in w if x in STOP) > len(w) * 0.5:
        return False
    content = [x for x in w if x not in STOP]
    if not content or content[0] in META or all(x in META for x in content):
        return False
    rw = raw.split()
    if any(x[:1].isupper() for x in rw[1:] if len(x) > 1):
        return False
    if any(x in META for x in w):
        return False
    if any(x.rstrip(',') in SUBJECTY for x in w):
        return False
    if w[-1] not in HEADS:
        return False
    return True

def slot_of(p):
    best, bestn = None, 0
    for s in SLOT_ORDER:
        n = len(SLOT_RE[s].findall(p))
        if n > bestn:
            best, bestn = s, n
    return best

def segments(text):
    return [norm(x) for x in re.split(r'[,.;|:•]|\s{2,}', re.sub(r'\n+', ', ', text))]

def flavours_of(text):
    low = text.lower()
    out = []
    for name, (label, pats) in FLAVOURS.items():
        if any(re.search(p, low) for p in pats):
            out.append(name)
    return out

def main():
    prompts, meta = load()
    en = {k: v for k, v in prompts.items() if english(v)}
    print('english prompts:', len(en))

    global_slots = collections.defaultdict(collections.Counter)
    fl_slots = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    fl_openers = collections.defaultdict(collections.Counter)
    pair = collections.defaultdict(collections.Counter)
    word_fl = collections.defaultdict(collections.Counter)
    fl_count = collections.Counter()
    fl_aspect = collections.defaultdict(collections.Counter)
    fl_model = collections.defaultdict(collections.Counter)
    fl_examples = collections.defaultdict(list)

    for pid, text in en.items():
        m = meta.get(pid)
        if not m:
            continue
        fls = flavours_of(text)
        for c in fls:
            fl_count[c] += 1
            fl_aspect[c][m['aspect']] += 1
            if m['model']:
                fl_model[c][m['model']] += 1
        segs = segments(text)
        hits = 0
        seen = set()
        for raw in segs[:60]:
            low = raw.lower()
            if not usable(low, raw):
                continue
            sl = slot_of(low)
            if not sl:
                continue
            hits += 1
            global_slots[sl][low] += 1
            for c in fls:
                if low not in seen:
                    fl_slots[c][sl][low] += 1
            seen.add(low)
            w = low.split()
            for i in range(len(w) - 1):
                a, n = w[i], w[i + 1]
                if a in STOP or n in STOP or len(a) < 4 or len(n) < 5 or a.endswith('ly'):
                    continue
                pair[n][a] += 1
        for w in re.findall(r"[a-z']{3,}", text.lower()):
            if w not in STOP:
                for c in fls:
                    word_fl[w][c] += 1
        if fls:
            head = norm(text.split('\n')[0])[:80].lower()
            hm = re.match(r'^(?:create|make|generate|design)?\s*(.{6,46}?)\s+of\b', head)
            if hm:
                op = hm.group(1).strip()
                if usable(op, op.capitalize()):
                    for c in fls:
                        fl_openers[c][op] += 1
            if 220 < len(text) < 1400 and fls:
                fl_examples[fls[0]].append((hits, pid))

    def pool(counter, n, minc):
        return [[k, v] for k, v in counter.most_common(n) if v >= minc]

    DOMAIN_OK = {'poster', 'product', 'logo', 'concept'}

    def slots_for(store, flavour=None):
        out = {}
        for s in SLOT_ORDER:
            items = pool(store[s], 90, 3)
            if flavour and flavour not in DOMAIN_OK:
                items = [[k, v] for k, v in items if not any(x in DOMAINY for x in k.split())]
            scored = sorted(((v / math.sqrt(max(1, global_slots[s][k])), k, v) for k, v in items), reverse=True)
            out[s] = [[k, v] for _, k, v in scored[:34]]
        return out

    lib = {'built_from': len(en), 'total': len(prompts),
           'global': {'slots': slots_for(global_slots)},
           'flavours': {}}
    for c, (label, pats) in FLAVOURS.items():
        if fl_count[c] < 40:
            continue
        lib['flavours'][c] = {
            'label': label, 'count': fl_count[c], 'patterns': pats,
            'aspect': fl_aspect[c].most_common(1)[0][0] if fl_aspect[c] else 'portrait',
            'model': fl_model[c].most_common(1)[0][0] if fl_model[c] else '',
            'slots': slots_for(fl_slots[c], c),
            'openers': [[k, v] for k, v in fl_openers[c].most_common(8) if v >= 4],
        }
        print(c, fl_count[c], {s: len(v) for s, v in lib['flavours'][c]['slots'].items()})

    lex = {}
    for w, cc in word_fl.items():
        total = sum(cc.values())
        if total < 8:
            continue
        rows = [[c, round(n / total, 3)] for c, n in cc.most_common(3) if n / total >= 0.15]
        if rows:
            lex[w] = rows
    lex = dict(sorted(lex.items(), key=lambda kv: -sum(x[1] for x in kv[1]))[:6000])
    print('lexicon', len(lex))

    pairs = {}
    for n, ac in pair.items():
        if sum(ac.values()) < 12:
            continue
        pairs[n] = [[a, v] for a, v in ac.most_common(4)]
    pairs = dict(sorted(pairs.items(), key=lambda kv: -sum(x[1] for x in kv[1]))[:3000])
    print('pairs', len(pairs))

    examples = {}
    for c, rows in fl_examples.items():
        rows.sort(reverse=True)
        seen = set()
        out = []
        for hits, pid in rows:
            if hits < 3 or pid in seen:
                continue
            seen.add(pid)
            m = meta[pid]
            out.append({'i': pid, 'u': m['u'], 'w': m['w'], 'h': m['h'],
                        'p': re.sub(r'\s+', ' ', en[pid])[:360]})
            if len(out) >= 20:
                break
        examples[c] = out

    os.makedirs(os.path.join(DATA, 'assist'), exist_ok=True)
    def dump(name, obj):
        p = os.path.join(DATA, 'assist', name)
        json.dump(obj, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print(name, os.path.getsize(p) // 1024, 'KB')
    dump('library.json', lib)
    dump('lexicon.json', lex)
    dump('pairs.json', pairs)
    dump('examples.json', examples)

if __name__ == '__main__':
    main()
