"""
Glowing purple lily bouquet  -  blooming + gentle wind sway
-----------------------------------------------------------
Install :  pip install pygame
Run     :  python glowing_lily.py

Keys    :  R or SPACE  -> replay the blooming animation
           ESC         -> quit
"""
import math
import random
import sys
import time

import pygame

W, H = 640, 820
FPS = 60
random.seed(7)


# ----------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def mix(c1, c2, t):
    return tuple(int(clamp(lerp(a, b, t), 0, 255)) for a, b in zip(c1, c2))


def shade(c, k):
    return tuple(int(clamp(v * k, 0, 255)) for v in c)


def wind(t, ph=0.0):
    """Soft, never-repeating-looking breeze, roughly in the range -1..1."""
    return (0.55 * math.sin(0.9 * t + ph)
            + 0.30 * math.sin(2.1 * t + 1.3 + ph * 1.7)
            + 0.25 * math.sin(0.35 * t + 2.0 * ph))


def bezier(p0, p1, p2, s):
    a = (1 - s) ** 2
    b = 2 * (1 - s) * s
    c = s * s
    return (a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1])


def ellipse_poly(cx, cy, a, b, ang, n=12):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(n):
        th = 2 * math.pi * i / n
        x, y = a * math.cos(th), b * math.sin(th)
        pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return pts


# petal colour: deep violet at the throat -> lavender -> glowing white tips
PETAL_STOPS = [
    (0.00, (62, 14, 190)),
    (0.30, (112, 58, 238)),
    (0.60, (192, 150, 255)),
    (0.85, (240, 222, 255)),
    (1.00, (255, 246, 255)),
]


def petal_col(u):
    for (u0, c0), (u1, c1) in zip(PETAL_STOPS, PETAL_STOPS[1:]):
        if u <= u1:
            return mix(c0, c1, (u - u0) / (u1 - u0))
    return PETAL_STOPS[-1][1]


def fill_poly(surf, col, pts):
    pygame.draw.polygon(surf, col, pts)
    pygame.draw.polygon(surf, col, pts, 1)  # hides hairline seams


# ------------------------------------------------------------------ flower
class Flower:
    """A lily: 6 petals, 6 stamens, 1 pistil. `bloom` goes 0 (bud) -> 1 (open)."""

    def __init__(self, cx, cy, size, tilt, pitch, delay, base, phase,
                 bud=False, spin=0.0):
        self.cx0, self.cy0 = cx, cy
        self.cx, self.cy = cx, cy
        self.size = size
        self.tilt = tilt          # camera elevation (rad), ~1.0 = looking down at it
        self.pitch = pitch        # leans the whole flower toward / away from viewer
        self.delay = delay        # seconds before this flower starts to bloom
        self.base = base          # where its stem meets the bottom
        self.phase = phase
        self.bud = bud
        self.spin = spin
        self.ca, self.sa = math.cos(tilt), math.sin(tilt)
        self.cp, self.sp = math.cos(pitch), math.sin(pitch)

        self.petals = []
        for i in range(6):
            inner = i % 2
            self.petals.append({
                "phi": math.radians(60 * i),
                "inner": inner,
                "delay": 0.04 * i + 0.12 * inner,
                "len": 0.93 if inner else 1.0,
                "wid": 0.38 if inner else 0.33,
                "spots": [(random.uniform(0.07, 0.58), random.uniform(-0.8, 0.8))
                          for _ in range(22)],
            })

    # --- 3D (flower-local) -> 2D screen
    def _proj(self, p, lean):
        x, y, z = p
        y, z = y * self.cp - z * self.sp, y * self.sp + z * self.cp   # pitch
        cl, sl = math.cos(lean), math.sin(lean)
        x, z = x * cl + z * sl, -x * sl + z * cl                      # wind lean
        sx = self.cx + x
        sy = self.cy - (y * self.sa + z * self.ca)
        depth = y * self.ca - z * self.sa                             # bigger = farther
        return sx, sy, depth

    def _petal_pt(self, pet, u, v, el, L, e, spin):
        phi = pet["phi"] + spin
        Wd = pet["wid"] * L * (0.45 + 0.55 * e)
        hw = Wd * (0.12 * (1 - u) + math.sin(math.pi * u ** 0.75) ** 0.85)
        a = L * pet["len"] * u
        off = hw * v
        ce, se = math.cos(el), math.sin(el)
        cph, sph = math.cos(phi), math.sin(phi)
        lift = 0.25 * off * off / (Wd + 1e-6)          # slight cup shape
        droop = 0.30 * L * e * u ** 2.2                # tips curl back & down
        x = a * ce * cph - off * sph
        y = a * ce * sph + off * cph
        z = a * se + lift - droop
        return x, y, z

    # --- main draw
    def draw(self, surf, t, bloom_t):
        w = wind(t, self.phase)
        self.cx = self.cx0 + w * 9
        self.cy = self.cy0 + math.sin(t * 1.1 + self.phase) * 3
        lean = w * 0.07 + 0.02 * math.sin(t * 2.3 + self.phase)

        # global bloom 0..1 for this flower
        if self.bud:
            b = 0.0
        else:
            b = smooth((bloom_t - self.delay) / 5.5)
        L = self.size * (0.55 + 0.45 * b)
        sc = L / 120.0
        spin = self.spin + 0.05 * math.sin(t * 0.6 + self.phase)

        items = []
        e_sum = 0.0

        # ---------------- petals
        for k, pet in enumerate(self.petals):
            e = smooth((b - pet["delay"]) / 0.68)
            e_sum += e
            el = lerp(math.radians(84), math.radians(24), e)
            el += 0.05 * math.sin(t * 1.7 + pet["phi"] * 2 + self.phase) * (0.3 + e)

            NS = 10
            us = [j / NS for j in range(NS + 1)]
            Pl, Pm, Pr = [], [], []
            for u in us:
                Pl.append(self._proj(self._petal_pt(pet, u, -1, el, L, e, spin), lean))
                Pm.append(self._proj(self._petal_pt(pet, u, 0, el, L, e, spin), lean))
                Pr.append(self._proj(self._petal_pt(pet, u, 1, el, L, e, spin), lean))
            depth = Pm[6][2]

            def draw_petal(pet=pet, Pl=Pl, Pm=Pm, Pr=Pr, e=e, el=el):
                for j in range(NS):
                    um = (us[j] + us[j + 1]) / 2
                    col = petal_col(um)
                    # closed bud petals are a touch lighter, outer petals brighter
                    col = shade(col, 0.95 + 0.05 * math.sin(el))
                    ql = [Pl[j][:2], Pm[j][:2], Pm[j + 1][:2], Pl[j + 1][:2]]
                    qr = [Pm[j][:2], Pr[j][:2], Pr[j + 1][:2], Pm[j + 1][:2]]
                    fill_poly(surf, shade(col, 0.94), ql)
                    fill_poly(surf, col, qr)
                # glowing rim
                rim = [p[:2] for p in Pl] + [p[:2] for p in reversed(Pr)]
                pygame.draw.lines(surf, (255, 244, 255), False, rim, 1)
                # freckles
                if e > 0.35:
                    for (u, v) in pet["spots"]:
                        px, py, _ = self._proj(
                            self._petal_pt(pet, u, v, el, L, e, spin), lean)
                        pygame.draw.circle(surf, (48, 10, 125), (int(px), int(py)),
                                           max(1, int(1.5 * sc)))
            items.append((depth, draw_petal))

        e_avg = e_sum / 6.0

        # ---------------- stamens
        for k in range(6):
            ang = spin + math.radians(60 * k + 30) + 0.25 * math.sin(k * 2.3)
            el_s = lerp(math.radians(82), math.radians(52), e_avg)
            el_s += 0.06 * math.sin(t * 1.5 + k)
            Ls = L * (0.80 + 0.08 * math.sin(k * 1.7)) * (0.5 + 0.5 * e_avg)
            pts3 = []
            for s in (0.0, 0.25, 0.5, 0.75, 1.0):
                r = Ls * s
                x = r * math.cos(el_s) * math.cos(ang)
                y = r * math.cos(el_s) * math.sin(ang)
                z = r * math.sin(el_s) - 0.22 * Ls * e_avg * s * s
                pts3.append((x, y, z))
            pr = [self._proj(p, lean) for p in pts3]
            depth = pr[3][2]

            def draw_stamen(pr=pr):
                xy = [p[:2] for p in pr]
                pygame.draw.lines(surf, (196, 164, 255), False, xy, max(1, int(2 * sc)))
                (x0, y0), (x1, y1) = xy[-2], xy[-1]
                a = math.atan2(y1 - y0, x1 - x0) + 0.5
                pygame.draw.polygon(surf, (112, 62, 232),
                                    ellipse_poly(x1, y1, 11 * sc, 4.2 * sc, a))
                pygame.draw.polygon(surf, (160, 110, 255),
                                    ellipse_poly(x1 - 1, y1 - 1, 6 * sc, 2 * sc, a))
            items.append((depth, draw_stamen))

        # ---------------- pistil (longest centre stalk)
        el_p = lerp(math.radians(80), math.radians(58), e_avg)
        pts3 = []
        for s in (0.0, 0.33, 0.66, 1.0):
            r = L * 0.95 * s * (0.5 + 0.5 * e_avg)
            pts3.append((r * math.cos(el_p) * math.cos(spin + 0.4),
                         r * math.cos(el_p) * math.sin(spin + 0.4),
                         r * math.sin(el_p) - 0.15 * L * e_avg * s * s))
        pp = [self._proj(p, lean) for p in pts3]

        def draw_pistil(pp=pp):
            xy = [p[:2] for p in pp]
            pygame.draw.lines(surf, (210, 184, 255), False, xy, max(1, int(2 * sc)))
            pygame.draw.circle(surf, (150, 96, 250), (int(xy[-1][0]), int(xy[-1][1])),
                               max(2, int(3.5 * sc)))
        items.append((pp[2][2], draw_pistil))

        items.sort(key=lambda it: -it[0])     # far -> near
        for _, fn in items:
            fn()


# ------------------------------------------------------------ stems, leaves
def draw_stem(surf, f, t):
    bx, by = f.base
    w = wind(t, f.phase)
    p0 = (bx, by)
    p1 = (lerp(bx, f.cx, 0.30) + w * 6, lerp(by, f.cy, 0.55))
    p2 = (f.cx, f.cy + 6)
    pts = [bezier(p0, p1, p2, i / 24) for i in range(25)]
    pygame.draw.lines(surf, (58, 22, 168), False, pts, 11)
    pygame.draw.lines(surf, (104, 64, 232), False, [(x - 2, y) for x, y in pts], 4)


def draw_leaf(surf, lf, t):
    bx, by = lf["base"]
    w = wind(t, lf["phase"])
    a = lf["ang"] + 0.05 * w
    L = lf["len"]
    tip = (bx + L * math.cos(a), by + L * math.sin(a) + w * 4)
    ctrl = (bx + 0.5 * L * math.cos(a), by + 0.5 * L * math.sin(a) - 0.20 * L)
    n = 16
    mids = [bezier((bx, by), ctrl, tip, i / n) for i in range(n + 1)]
    left, right = [], []
    for i, (x, y) in enumerate(mids):
        x0, y0 = mids[max(i - 1, 0)]
        x1, y1 = mids[min(i + 1, n)]
        tx, ty = x1 - x0, y1 - y0
        ln = math.hypot(tx, ty) or 1
        nx, ny = -ty / ln, tx / ln
        wd = lf["wid"] * math.sin(math.pi * (i / n)) ** 0.8
        left.append((x + nx * wd, y + ny * wd))
        right.append((x - nx * wd, y - ny * wd))
    fill_poly(surf, (70, 32, 190), left + right[::-1])
    pygame.draw.lines(surf, (130, 88, 250), False, mids, 1)


# --------------------------------------------------------------- particles
class Sparkles:
    def __init__(self, n=45):
        self.p = [[random.uniform(0, W), random.uniform(0, H),
                   random.uniform(6, 20), random.uniform(1, 2.6),
                   random.uniform(0, 6.28)] for _ in range(n)]

    def draw(self, surf, t, dt):
        for p in self.p:
            p[1] -= p[2] * dt
            p[0] += math.sin(t * 0.7 + p[4]) * 6 * dt
            if p[1] < -5:
                p[1], p[0] = H + 5, random.uniform(0, W)
            tw = 0.55 + 0.45 * math.sin(t * 2.5 + p[4] * 3)
            c = (int(235 * tw), int(215 * tw), int(255 * tw))
            pygame.draw.circle(surf, c, (int(p[0]), int(p[1])), max(1, int(p[3])))


# ------------------------------------------------------------------- glow
def make_background():
    bg = pygame.Surface((W, H)).convert()
    bg.fill((5, 0, 20))
    for r in range(420, 0, -6):
        k = (1 - r / 420) ** 2
        pygame.draw.circle(bg, mix((5, 0, 20), (48, 12, 110), k), (320, 330), r)
    return bg


def glow_pass(scene, screen):
    small = pygame.transform.smoothscale(scene, (W // 4, H // 4))
    tiny = pygame.transform.smoothscale(scene, (W // 10, H // 10))
    g1 = pygame.transform.smoothscale(small, (W, H))
    g2 = pygame.transform.smoothscale(tiny, (W, H))
    g1.fill((120, 105, 135), special_flags=pygame.BLEND_RGB_MULT)
    g2.fill((175, 150, 195), special_flags=pygame.BLEND_RGB_MULT)
    screen.blit(scene, (0, 0))
    screen.blit(g1, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(g2, (0, 0), special_flags=pygame.BLEND_RGB_ADD)


# -------------------------------------------------------------------- main
def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Glowing Lily")
    clock = pygame.time.Clock()
    scene = pygame.Surface((W, H)).convert()
    bg = make_background()

    base = (312, 800)
    flowers = [
        # buds (stay closed, sway only)
        Flower(332, 78, 78, 1.0, -0.10, 0, (318, 800), 0.6, bud=True),
        Flower(432, 170, 62, 1.0, 0.55, 0, (322, 800), 1.4, bud=True, spin=0.3),
        # open lilies: x, y, size, tilt, pitch, delay, base, phase
        Flower(242, 205, 122, 1.00, -0.05, 0.0, (306, 800), 0.0, spin=0.15),
        Flower(462, 350, 108, 1.02, 0.10, 1.4, (318, 800), 2.1, spin=0.55),
        Flower(242, 500, 102, 0.95, -0.12, 2.8, (312, 800), 4.0, spin=0.35),
    ]
    leaves = [
        dict(base=(318, 650), ang=math.radians(-168), len=115, wid=9, phase=0.3),
        dict(base=(330, 655), ang=math.radians(-12), len=150, wid=10, phase=1.1),
        dict(base=(320, 725), ang=math.radians(-160), len=105, wid=11, phase=2.0),
        dict(base=(330, 740), ang=math.radians(-35), len=95, wid=10, phase=2.8),
        dict(base=(312, 795), ang=math.radians(172), len=140, wid=12, phase=3.5),
        dict(base=(325, 790), ang=math.radians(-60), len=105, wid=11, phase=4.2),
        dict(base=(318, 790), ang=math.radians(-100), len=70, wid=9, phase=5.0),
    ]
    sparkles = Sparkles()

    t0 = time.time()
    last = 0.0
    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                if ev.key in (pygame.K_r, pygame.K_SPACE):
                    t0 = time.time()      # replay the bloom

        t = time.time() - t0
        dt = max(0.0, t - last) if t > last else 1 / FPS
        last = t

        scene.blit(bg, (0, 0))
        for lf in leaves:
            draw_leaf(scene, lf, t)
        for f in flowers:
            draw_stem(scene, f, t)
        for f in flowers:
            f.draw(scene, t, t)
        sparkles.draw(scene, t, dt)

        glow_pass(scene, screen)
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()