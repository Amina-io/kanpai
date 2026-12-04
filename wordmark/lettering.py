"""Tiny lettering kit: build glyph outlines from primitives with true
boolean ops (skia-pathops), keep curves as cubic/quadratic beziers, and
emit editable SVG path data. Coordinates are font-style (y up)."""
import math
import pathops
from pathops import Path, LineCap, LineJoin

K = 0.5523  # circle kappa


def _new():
    return Path()


def rect(x0, y0, x1, y1):
    p = _new()
    p.moveTo(x0, y0); p.lineTo(x1, y0); p.lineTo(x1, y1); p.lineTo(x0, y1); p.close()
    return p


def poly(pts):
    p = _new()
    p.moveTo(*pts[0])
    for pt in pts[1:]:
        p.lineTo(*pt)
    p.close()
    return p


def ellipse(cx, cy, rx, ry, rot=0.0, k=K):
    """Ellipse; k > .5523 squares it off (grotesk 'superellipse' feel)."""
    pts = [
        (rx, 0), (rx, k * ry), (k * rx, ry), (0, ry),
        (-k * rx, ry), (-rx, k * ry), (-rx, 0),
        (-rx, -k * ry), (-k * rx, -ry), (0, -ry),
        (k * rx, -ry), (rx, -k * ry), (rx, 0),
    ]
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    T = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]
    p = _new()
    p.moveTo(*T[0])
    for i in range(1, 13, 3):
        p.cubicTo(*T[i], *T[i + 1], *T[i + 2])
    p.close()
    return p


def shape(cmds):
    """cmds: [('M',x,y),('L',x,y),('C',x1,y1,x2,y2,x,y),('Q',x1,y1,x,y)] closed."""
    p = _new()
    for c in cmds:
        op, *a = c
        if op == 'M': p.moveTo(*a)
        elif op == 'L': p.lineTo(*a)
        elif op == 'C': p.cubicTo(*a)
        elif op == 'Q': p.quadTo(*a)
    p.close()
    return p


def line(cmds, width, cap='round', join='round'):
    """Open centreline -> outlined stroke."""
    p = _new()
    for c in cmds:
        op, *a = c
        if op == 'M': p.moveTo(*a)
        elif op == 'L': p.lineTo(*a)
        elif op == 'C': p.cubicTo(*a)
        elif op == 'Q': p.quadTo(*a)
    caps = {'round': LineCap.ROUND_CAP, 'butt': LineCap.BUTT_CAP, 'square': LineCap.SQUARE_CAP}
    joins = {'round': LineJoin.ROUND_JOIN, 'miter': LineJoin.MITER_JOIN, 'bevel': LineJoin.BEVEL_JOIN}
    p.stroke(width, caps[cap], joins[join], 4)
    p.convertConicsToQuads()
    return clean(p)


def clean(p):
    p.convertConicsToQuads()
    return pathops.simplify(p, clockwise=True)


def U(*ps):
    ps = [x for x in ps if x is not None]
    for x in ps: x.convertConicsToQuads()
    return pathops.op(ps[0], ps[0], pathops.PathOp.UNION) if len(ps) == 1 else _fold(ps, pathops.PathOp.UNION)


def _fold(ps, opk):
    acc = ps[0]
    for x in ps[1:]:
        acc = pathops.op(acc, x, opk, clockwise=True)
    return acc


def D(a, *bs):
    acc = a
    for b in bs:
        acc = pathops.op(acc, b, pathops.PathOp.DIFFERENCE, clockwise=True)
    return acc


def I(a, b):
    return pathops.op(a, b, pathops.PathOp.INTERSECTION, clockwise=True)


def move(p, dx, dy=0):
    return p.transform(1, 0, 0, 1, dx, dy)


def svg_d(p, flip_y, prec=1):
    """Path -> SVG d. flip_y: y_svg = flip_y - y."""
    p = Path(p); p.convertConicsToQuads()
    f = lambda v: (f"{v:.{prec}f}").rstrip('0').rstrip('.') if '.' in f"{v:.{prec}f}" else f"{v:.{prec}f}"
    pt = lambda xy: f"{f(xy[0])} {f(flip_y - xy[1])}"
    out = []
    for verb, pts in p.segments:
        if verb == 'moveTo': out.append('M' + pt(pts[0]))
        elif verb == 'lineTo': out.append('L' + pt(pts[0]))
        elif verb == 'curveTo': out.append('C' + ' '.join(pt(x) for x in pts))
        elif verb == 'qCurveTo':
            # may be implied-on-curve chain; split
            ctrl = pts[:-1]; end = pts[-1]
            if len(ctrl) == 1:
                out.append('Q' + pt(ctrl[0]) + ' ' + pt(end))
            else:
                for i, c in enumerate(ctrl):
                    nxt = end if i == len(ctrl) - 1 else ((c[0] + ctrl[i + 1][0]) / 2, (c[1] + ctrl[i + 1][1]) / 2)
                    out.append('Q' + pt(c) + ' ' + pt(nxt))
        elif verb in ('closePath', 'endPath'): out.append('Z')
    return ''.join(out)


def bounds(p):
    return p.bounds  # (xmin, ymin, xmax, ymax)
