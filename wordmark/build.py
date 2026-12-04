import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from lettering import U, move, svg_d, Path
import glyphs

OUT = os.path.join(os.path.dirname(__file__), 'out')
os.makedirs(OUT, exist_ok=True)


def assemble(cls):
    x = 0
    parts = []
    for fn, gap in cls.word():
        g, adv = fn()
        x += gap
        parts.append(move(g, x))
        x += adv
    word = U(*parts)
    xmin, ymin, xmax, ymax = word.bounds
    word = move(word, -xmin, 0)
    return word, (0, ymin, xmax - xmin, ymax)


def svg(word, b, fill='#232323', pad=0):
    xmin, ymin, xmax, ymax = b
    h = ymax - ymin
    d = svg_d(word, ymax)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad} {-pad} {xmax + 2*pad:.0f} {h + 2*pad:.0f}" '
            f'role="img" aria-label="Kanpai"><path fill="{fill}" d="{d}"/></svg>'), d, (xmax, h, ymax)


meta = {}
for key, cls in (('A', glyphs.A), ('B', glyphs.B), ('C', glyphs.C_)):
    w, b = assemble(cls)
    s, d, (wid, hgt, top) = svg(w, b)
    open(os.path.join(OUT, f'wordmark-{key}.svg'), 'w').write(s)
    # baseline offset from top (for optical alignment in lockups)
    meta[key] = {'w': round(wid), 'h': round(hgt), 'baseline': round(top), 'd': d}
json.dump(meta, open(os.path.join(OUT, 'wordmarks.json'), 'w'))
print({k: (v['w'], v['h'], v['baseline'], len(v['d'])) for k, v in meta.items()})
