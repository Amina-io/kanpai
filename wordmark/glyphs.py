"""Three Kanpai lettering systems. Units: font-style, baseline 0, y up."""
from lettering import rect, poly, ellipse, shape, line, U, D, I, move

BIG = 4000


# ---------------------------------------------------------------- A
# Sculptural Grotesk — heavy lowercase, squarish bowls, notched joins,
# rising terminal cuts, petal tittle, a+n share one stem.
class A:
    S = 116          # stem
    X = 500          # x-height
    O = 12           # overshoot
    k_sq = 0.62      # superellipse squareness
    case = "lower"

    @classmethod
    def tcut(cls, x0, x1, y):
        """Rising cut: terminal top climbs 22u left→right."""
        return poly([(x0 - 20, y - 14), (x1 + 20, y + 14), (x1 + 20, y + 400), (x0 - 20, y + 400)])

    @classmethod
    def k(cls):
        S = cls.S
        stem = D(rect(0, 0, S, 760), cls.tcut(0, S, 738))
        arm = poly([(S - 6, 342), (272, cls.X), (426, cls.X), (S - 6, 196)])
        leg = poly([(132, 300), (232, 372), (440, 0), (278, 0)])
        g = U(stem, arm, leg)
        return g, 436

    @classmethod
    def bowl_a(cls, x=0):
        S, X, O, q = cls.S, cls.X, cls.O, cls.k_sq
        outer = ellipse(198, 250, 198, 250 + O, k=q)
        counter = ellipse(214, 252, 104, 152, k=q)
        stem = D(rect(332, 0, 332 + S, X + 30), cls.tcut(332, 332 + S, X + 4))
        return move(D(U(outer, stem), counter), x)

    @classmethod
    def an(cls):
        S, X, O, q = cls.S, cls.X, cls.O, cls.k_sq
        a = cls.bowl_a()
        x0 = 332 + S                    # shared stem right edge = 448
        cw = 204                        # counter width
        rl = x0 + cw                    # right leg left edge
        cx = (x0 - 46 + rl + S) / 2
        rx = (rl + S - (x0 - 46)) / 2
        arch = U(I(ellipse(cx, 300, rx, X + O - 300, k=q), rect(0, 300, BIG, BIG)),
                 rect(rl, 0, rl + S, 300))
        counter = U(ellipse(x0 + cw / 2, 290, cw / 2, 112, k=q), rect(x0, -10, rl, 290))
        return U(a, D(arch, counter)), rl + S

    @classmethod
    def n(cls):
        S, X, O, q = cls.S, cls.X, cls.O, cls.k_sq
        stem = D(rect(0, 0, S, X + 30), cls.tcut(0, S, X + 4))
        cw = 206
        rl = S + cw
        cx = (S - 50 + rl + S) / 2
        rx = (rl + S - (S - 50)) / 2
        arch = U(I(ellipse(cx, 300, rx, X + O - 300, k=q), rect(0, 300, BIG, BIG)), rect(rl, 0, rl + S, 300))
        counter = U(ellipse(S + cw / 2, 290, cw / 2, 112, k=q), rect(S, -10, rl, 290))
        return U(stem, D(arch, counter)), rl + S

    @classmethod
    def p(cls):
        S, X, O, q = cls.S, cls.X, cls.O, cls.k_sq
        stem = D(rect(0, -230, S, X + 30), cls.tcut(0, S, X + 4),
                 poly([(-20, -186), (S + 20, -214), (S + 20, -400), (-20, -400)]))
        outer = ellipse(250, 250, 198, 250 + O, k=q)
        counter = ellipse(234, 248, 104, 152, k=q)
        return D(U(stem, outer), counter), 448

    @classmethod
    def a(cls):
        return cls.bowl_a(), 448

    @classmethod
    def i(cls):
        S = cls.S
        stem = D(rect(0, 0, S, cls.X + 30), cls.tcut(0, S, cls.X + 4))
        dot = ellipse(S / 2 + 4, 664, 76, 61, rot=-38)
        return U(stem, dot), S

    @classmethod
    def word(cls):
        # (glyph-fn, left gap before it)
        seq = [(cls.k, 0), (cls.a, 22), (cls.n, 64), (cls.p, 70), (cls.a, 44), (cls.i, 66)]
        return seq


# ---------------------------------------------------------------- B
# Experimental Display — wide caps, hard thick/thin contrast,
# round-arched A, hairline-stem P fused to the N.
class B:
    T = 150          # thick
    h = 42           # hairline
    C = 700
    case = "upper"

    @classmethod
    def K(cls):
        T, h, C = cls.T, cls.h, cls.C
        stem = rect(0, 0, T, C)
        arm = I(line([('M', T + 40, 300), ('C', 300, 420, 400, 560, 470, C + 40)], h, cap='butt'),
                rect(-10, -10, 600, C))
        leg = poly([(T - 2, 418), (T - 2, 262), (330, 0), (512, 0)])
        return U(stem, arm, leg), 512

    @classmethod
    def A(cls):
        T, h, C = cls.T, cls.h, cls.C
        W = 548
        spring = 400
        outer = U(rect(0, 0, W, spring), ellipse(W / 2, spring, W / 2, C + 10 - spring))
        cl, cr = h, W - T
        counter = U(rect(cl, -10, cr, spring),
                    ellipse((cl + cr) / 2, spring, (cr - cl) / 2, C + 10 - spring - 74))
        bar = rect(cl - 1, 214, cr + 1, 214 + h + 6)
        return U(D(outer, counter), bar), W

    @classmethod
    def NP(cls):
        T, h, C = cls.T, cls.h, cls.C
        W = 472
        left = rect(0, 0, h, C)
        diag = poly([(0, C), (172, C), (W, 0), (W - 172, 0)])
        shared = rect(W - h, 0, W, C)
        n = U(left, diag, shared)
        # P bowl hung off the shared hairline
        x0 = W - h
        top, bot = C, 296
        mid = (top + bot) / 2
        r = (top - bot) / 2
        reach = 352
        cxo = x0 + reach - r
        outer = U(rect(x0, bot, cxo, top), I(ellipse(cxo, mid, r, r), rect(cxo, -10, BIG, BIG)))
        ci = r - T                      # counter half-width at the right
        cri = r - h                     # counter half-height (hairline top/bottom)
        counter = U(rect(W, bot + h, cxo + ci - 60, top - h),
                    I(ellipse(cxo + ci - 60, mid, 60 + ci - ci, cri), rect(cxo + ci - 60, -10, BIG, BIG)))
        # simpler, explicit counter: straight then tight curve, leaving T on the right
        right_edge = cxo + r - T
        counter = U(rect(W, bot + h, right_edge - 110, top - h),
                    I(ellipse(right_edge - 110, mid, 110, cri), rect(right_edge - 110, -10, BIG, BIG)))
        return U(n, D(outer, counter)), cxo + r

    @classmethod
    def I_(cls):
        return rect(0, 0, cls.T, cls.C), cls.T

    @classmethod
    def word(cls):
        return [(cls.K, 0), (cls.A, 34), (cls.NP, 74), (cls.A, 64), (cls.I_, 84)]


# ---------------------------------------------------------------- C
# Soft Modernist — monoline, architectural stems whose top-left corner is
# softened; asymmetric n (square shoulder left, wide round shoulder right),
# slightly tilted oval bowls, soft-vertex K.
def rrect(x0, y0, x1, y1, tl=0, tr=0, br=0, bl=0):
    k = 0.5523
    c = []
    c.append(('M', x0 + bl, y0))
    c.append(('L', x1 - br, y0))
    if br: c.append(('C', x1 - br + k * br, y0, x1, y0 + br - k * br, x1, y0 + br))
    c.append(('L', x1, y1 - tr))
    if tr: c.append(('C', x1, y1 - tr + k * tr, x1 - tr + k * tr, y1, x1 - tr, y1))
    c.append(('L', x0 + tl, y1))
    if tl: c.append(('C', x0 + tl - k * tl, y1, x0, y1 - tl + k * tl, x0, y1 - tl))
    c.append(('L', x0, y0 + bl))
    if bl: c.append(('C', x0, y0 + bl - k * bl, x0 + bl - k * bl, y0, x0 + bl, y0))
    return shape(c)


class C_:
    W = 84
    X = 480
    Cap = 700
    case = "mixed"

    @classmethod
    def stem(cls, x0, y0, y1):
        return rrect(x0, y0, x0 + cls.W, y1, tl=cls.W)

    @classmethod
    def clip(cls, g, lo=0, hi=None):
        hi = cls.Cap if hi is None else hi
        return I(g, rect(-200, lo, BIG, hi))

    @classmethod
    def K(cls):
        W, C = cls.W, cls.Cap
        chev = line([('M', 356, C + 60), ('C', 270, 560, 180, 410, W + 30, 322),
                     ('C', 180, 236, 284, 96, 392, -60)], W, cap='butt', join='round')
        return U(cls.stem(0, 0, C), cls.clip(chev)), 388

    @classmethod
    def bowl(cls, cx, tilt):
        W, X = cls.W, cls.X
        rx, ry = 224, X / 2 + 8
        return D(ellipse(cx, X / 2, rx, ry, rot=tilt),
                 ellipse(cx + (2 if tilt < 0 else -2), X / 2 + 1, rx - W - 4, ry - W + 6, rot=tilt))

    @classmethod
    def a(cls):
        W, X = cls.W, cls.X
        cx = 224
        sx = cx + 224 - W + 6
        return U(cls.bowl(cx, -5), cls.stem(sx, 0, X)), sx + W

    @classmethod
    def n(cls):
        W, X = cls.W, cls.X
        R = 432
        outer = rrect(0, 0, R, X, tl=W, tr=190)
        counter = rrect(W, -10, R - W, X - W + 6, tr=190 - W + 6)
        return D(outer, counter), R

    @classmethod
    def p(cls):
        W, X = cls.W, cls.X
        cx = 224 + W - 30
        return U(cls.stem(0, -210, X), cls.bowl(cx, 5)), cx + 224

    @classmethod
    def i(cls):
        W = cls.W
        return U(cls.stem(0, 0, cls.X), ellipse(W / 2, 624, 52, 52)), W

    @classmethod
    def word(cls):
        return [(cls.K, 0), (cls.a, 36), (cls.n, 76), (cls.p, 76), (cls.a, 52), (cls.i, 76)]
