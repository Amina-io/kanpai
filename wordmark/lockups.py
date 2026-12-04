"""Generate per-direction SVG deliverables: wordmark, vertical + horizontal
lockups in primary / reverse / mono treatments."""
import json, os

HERE = os.path.dirname(__file__)
OUT = os.path.join(HERE, 'out')
M = json.load(open(os.path.join(OUT, 'wordmarks.json')))

INK, POR = '#232323', '#FAF9F6'
OVALS = [(26.6, 27.5), (26.6, 72.5), (73.4, 27.5), (73.4, 72.5)]

NAMES = {'A': 'Sculptural Grotesk', 'B': 'Experimental Display', 'C': 'Soft Modernist'}


def defs(uid, on_ink=False):
    so = '.9' if on_ink else '.45'
    return (f'<defs><linearGradient id="iri{uid}" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#E4DEF6"/><stop offset=".22" stop-color="#C3B8E6"/>'
            '<stop offset=".45" stop-color="#A9D6CB"/><stop offset=".65" stop-color="#F0C4CF"/>'
            '<stop offset=".85" stop-color="#D9E88A"/><stop offset="1" stop-color="#CFC6EE"/></linearGradient>'
            f'<radialGradient id="sh{uid}" cx=".32" cy=".28" r=".55"><stop offset="0" stop-color="#fff" stop-opacity="{so}"/>'
            '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>')


def flower(x, y, size, fill, uid=None):
    s = size / 100
    els = ''.join(f'<ellipse cx="{cx}" cy="{cy}" rx="24.1" ry="19.5" transform="rotate(-38 {cx} {cy})"/>' for cx, cy in OVALS)
    g = f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})" fill="{fill}">{els}</g>'
    if uid:  # iridescent: base + sheen
        g = (f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})"><g fill="url(#iri{uid})">{els}</g>'
             f'<g fill="url(#sh{uid})">{els}</g></g>')
    return g


def wordpath(key, x, y, scale, fill):
    return f'<path transform="translate({x:.1f} {y:.1f}) scale({scale:.4f})" fill="{fill}" d="{M[key]["d"]}"/>'


def svg(w, h, body, label='Kanpai'):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" role="img" '
            f'aria-label="{label}">{body}</svg>')


def build(key):
    m = M[key]
    W, H, base = m['w'], m['h'], m['baseline']
    files = {}
    for mode in ('primary', 'reverse', 'mono'):
        text = POR if mode == 'reverse' else INK
        uid = None if mode == 'mono' else f'{key}{mode[0]}'
        fl = INK if mode == 'mono' else None
        d = defs(uid, mode == 'reverse') if uid else ''

        # wordmark alone
        if mode != 'mono':
            files[f'kanpai-wordmark{"" if mode == "primary" else "-reverse"}.svg'] = svg(W, H, wordpath(key, 0, 0, 1, text))

        # vertical: flower centred above, ~27% of word width
        fs = round(W * 0.27)
        gap = round(fs * 0.22)
        VW, VH = W, fs + gap + H
        body = d + flower((W - fs) / 2, 0, fs, fl or '', uid) + wordpath(key, 0, fs + gap, 1, text)
        files[f'kanpai-lockup-vertical-{mode}.svg'] = svg(VW, VH, body)

        # horizontal: flower height = ascender (top of word → baseline)
        hs = round(base * 0.96)
        hg = round(hs * 0.34)
        HW, HH = hs + hg + W, H
        body = d + flower(0, base - hs, hs, fl or '', uid) + wordpath(key, hs + hg, 0, 1, text)
        files[f'kanpai-lockup-horizontal-{mode}.svg'] = svg(HW, HH, body)

    d = os.path.join(OUT, key)
    os.makedirs(d, exist_ok=True)
    for name, s in files.items():
        open(os.path.join(d, name), 'w').write(s)
    return sorted(files)


if __name__ == '__main__':
    for k in 'ABC':
        print(k, build(k))
