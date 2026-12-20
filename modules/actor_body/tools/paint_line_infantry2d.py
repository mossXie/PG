"""Paint high-resolution 2D hand-drawn-style sprites from 2D pose markers.

Input: visual_check/render3d/markers.json (2D projected joints + clothing anchors,
       exported only as pose reference from the 3D rig).
Output: modules/actor_body/assets/line_infantry2d_*.png
        (8 directions x frames; final frame 192x288, internally supersampled 3x).
All visible pixels are painted here with 2D shapes (no 3D render is used in game).

Direction rows: 0=right,1=down_right,2=down,3=down_left,4=left,5=up_left,6=up,7=up_right.
"""
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import json, os, math, random

SRC = r"C:\Users\Administrator\Desktop\神罚瘟疫\visual_check\render3d\markers.json"
OUT = r"F:\神罚瘟疫\modules\actor_body\assets"
PREVIEW = r"C:\Users\Administrator\Desktop\神罚瘟疫\visual_check"
W, H = 192, 288
SS = 3
ANIMS = {"idle": 6, "walk": 12, "run": 12, "crouch": 8}

# ---------- palette (muted, slightly dirty 1812 campaign colours) ----------
OUTLINE = (24, 18, 14)
COAT = (43, 58, 80)
COAT_DK = (28, 38, 53)
COAT_LT = (63, 82, 108)
WHITE = (186, 176, 153)
WHITE_DK = (136, 126, 106)
WHITE_LT = (211, 202, 179)
RED = (132, 51, 41)
RED_DK = (85, 30, 25)
RED_LT = (163, 68, 53)
BREE = (166, 156, 133)
BREE_DK = (114, 105, 87)
BREE_LT = (191, 181, 156)
BLACK = (26, 23, 20)
BLACK_LT = (55, 48, 39)
SKIN = (175, 142, 111)
SKIN_DK = (123, 95, 71)
SKIN_LT = (199, 168, 137)
HAIR = (42, 32, 25)
PACK = (84, 62, 42)
PACK_DK = (54, 38, 25)
PACK_LT = (108, 84, 59)
ROLL = (139, 121, 87)
ROLL_DK = (93, 78, 53)
ROLL_LT = (166, 147, 110)
WOOD = (75, 50, 31)
WOOD_DK = (45, 29, 18)
METAL = (137, 140, 133)
METAL_LT = (178, 181, 172)
BRASS = (165, 125, 56)
BRASS_LT = (202, 163, 83)

INK = OUTLINE


def pt(p):
    return (p[0] * SS, p[1] * SS)


def mark(markers, name):
    return pt(markers[name])


def mdep(markers, name):
    return markers[name][2]


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def norm(v):
    d = math.hypot(v[0], v[1])
    if d < 1e-6:
        return (1.0, 0.0)
    return (v[0] / d, v[1] / d)


def perp(v):
    return (-v[1], v[0])


def add(a, b, s=1.0):
    return (a[0] + b[0] * s, a[1] + b[1] * s)


def unit(a, b):
    return norm((b[0] - a[0], b[1] - a[1]))


def convex_hull(points):
    pts = sorted(set((round(x, 2), round(y, 2)) for x, y in points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def catmull_closed(points, samples=8):
    n = len(points)
    if n < 3:
        return list(points)
    out = []
    for i in range(n):
        p0 = points[(i - 1) % n]
        p1 = points[i]
        p2 = points[(i + 1) % n]
        p3 = points[(i + 2) % n]
        for s in range(samples):
            t = s / samples
            t2 = t * t
            t3 = t2 * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    return out


def capsule_shape(p0, p1, r0, r1, samples=16):
    v = unit(p0, p1)
    n = perp(v)
    pts = []
    # semicircle around p0 (from -n to +n going through -v)
    a0 = math.atan2(-n[1], -n[0])
    for i in range(samples + 1):
        a = a0 + math.pi * i / samples
        pts.append((p0[0] + math.cos(a) * r0, p0[1] + math.sin(a) * r0))
    a1 = math.atan2(n[1], n[0])
    for i in range(samples + 1):
        a = a1 + math.pi * i / samples
        pts.append((p1[0] + math.cos(a) * r1, p1[1] + math.sin(a) * r1))
    return pts


def capsule(draw, p0, p1, r0, r1, fill, outline=INK, ow=4.5):
    if outline:
        draw.polygon(capsule_shape(p0, p1, r0 + ow, r1 + ow), fill=outline)
    draw.polygon(capsule_shape(p0, p1, r0, r1), fill=fill)


def shade_capsule(draw, p0, p1, r0, r1, fill, dark, light):
    v = unit(p0, p1)
    n = perp(v)
    # ensure n points downward on screen for a consistent lower-right shadow
    if n[1] < 0:
        n = (-n[0], -n[1])
    # dark strip on the lower side
    pts = [
        add(p0, n, r0 * 0.55), add(p0, n, r0 * 0.96),
        add(p1, n, r1 * 0.96), add(p1, n, r1 * 0.55),
    ]
    draw.polygon(pts, fill=dark)
    # light strip on the upper side
    m = (-n[0], -n[1])
    pts2 = [
        add(p0, m, r0 * 0.30), add(p0, m, r0 * 0.70),
        add(p1, m, r1 * 0.70), add(p1, m, r1 * 0.30),
    ]
    draw.polygon(pts2, fill=light)


def limb(draw, p0, p1, r0, r1, fill, dark, light, ow=4.5, folds=2):
    capsule(draw, p0, p1, r0, r1, fill, INK, ow)
    shade_capsule(draw, p0, p1, r0, r1, fill, dark, light)
    v = unit(p0, p1)
    n = perp(v)
    for i in range(folds):
        t = 0.35 + 0.28 * i
        c = lerp(p0, p1, t)
        r = r0 + (r1 - r0) * t
        a = add(c, n, -r * 0.62)
        b = add(c, n, r * 0.38)
        draw.line([a, b], fill=dark, width=max(1, int(ow * 0.55)))


def capsule_line(draw, p0, p1, width, fill, outline=None, ow=2.0):
    if outline:
        draw.line([p0, p1], fill=outline, width=int(width + ow * 2))
        draw.ellipse([p0[0] - (width + ow * 2) / 2, p0[1] - (width + ow * 2) / 2,
                      p0[0] + (width + ow * 2) / 2, p0[1] + (width + ow * 2) / 2], fill=outline)
        draw.ellipse([p1[0] - (width + ow * 2) / 2, p1[1] - (width + ow * 2) / 2,
                      p1[0] + (width + ow * 2) / 2, p1[1] + (width + ow * 2) / 2], fill=outline)
    draw.line([p0, p1], fill=fill, width=int(width))
    r = width / 2.0
    draw.ellipse([p0[0] - r, p0[1] - r, p0[0] + r, p0[1] + r], fill=fill)
    draw.ellipse([p1[0] - r, p1[1] - r, p1[0] + r, p1[1] + r], fill=fill)


def smooth_closed(draw, pts, fill, outline=INK, ow=4.5):
    sm = catmull_closed(pts, 8)
    if fill:
        draw.polygon(sm, fill=fill)
    if outline:
        draw.line(sm + [sm[0]], fill=outline, width=int(ow), joint="curve")


def quad_shade(draw, pts, color, alpha=0):
    # opaque color drawing helper (color already pre-mixed)
    draw.polygon(pts, fill=color)


def mixed(c1, c2, t):
    return (int(c1[0] + (c2[0] - c1[0]) * t), int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t))


class Painter:
    def __init__(self, markers, anim, direction, frame):
        self.mk = markers
        self.anim = anim
        self.dir = direction
        self.frame = frame
        self.yaw = markers.get("_yaw", None)
        self.img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.img)
        # screen pixels per world metre in internal resolution
        p = mark(self.mk, "pelvis")
        n = mark(self.mk, "neck")
        self.s = max(30.0, dist(p, n) / 0.62)
        self.front = math.cos(self.yaw)
        self.side = math.sin(self.yaw)

    # ---------- markers ----------
    def pt(self, name):
        return mark(self.mk, name)

    def dep(self, name):
        return mdep(self.mk, name)

    def interp(self, a, b, t):
        return lerp(self.pt(a), self.pt(b), t)

    # ---------- limbs ----------
    def draw_leg(self, suffix):
        hip = self.pt("hip_" + suffix)
        knee = self.pt("knee_" + suffix)
        ankle = self.pt("ankle_" + suffix)
        toe = self.pt("toe_" + suffix)
        heel = self.pt("heel_" + suffix)
        r_thigh_hip = 0.083 * self.s
        r_thigh_knee = 0.068 * self.s
        r_shin_knee = 0.061 * self.s
        r_shin_ankle = 0.046 * self.s
        limb(self.draw, hip, knee, r_thigh_hip, r_thigh_knee, BREE, BREE_DK, BREE_LT, ow=5, folds=2)
        limb(self.draw, knee, ankle, r_shin_knee, r_shin_ankle, BLACK, (17, 15, 13), BLACK_LT, ow=5, folds=2)
        # gaiter buttons
        for t in (0.22, 0.40, 0.58, 0.76, 0.92):
            c = lerp(knee, ankle, t)
            v = unit(knee, ankle)
            nrm = perp(v)
            bp = add(c, nrm, (0.040 + 0.01 * (1 - t)) * self.s)
            r = 0.010 * self.s
            self.draw.ellipse([bp[0] - r, bp[1] - r, bp[0] + r, bp[1] + r], fill=BRASS)
        # boot
        limb(self.draw, heel, toe, 0.050 * self.s, 0.042 * self.s, BLACK, (16, 14, 12), BLACK_LT, ow=5, folds=0)
        r = 0.060 * self.s
        self.draw.ellipse([ankle[0] - r, ankle[1] - r, ankle[0] + r, ankle[1] + r], fill=BLACK)
        # knee cap hints
        rk = 0.050 * self.s
        self.draw.ellipse([knee[0] - rk, knee[1] - rk, knee[0] + rk, knee[1] + rk], fill=BREE_DK)
        self.draw.ellipse([knee[0] - rk * 0.72, knee[1] - rk * 0.72, knee[0] + rk * 0.72, knee[1] + rk * 0.72], fill=BREE)

    def draw_arm(self, suffix, shoulder, elbow, hand):
        r_upper = 0.058 * self.s
        r_elbow = 0.050 * self.s
        r_wrist = 0.042 * self.s
        limb(self.draw, shoulder, elbow, r_upper, r_elbow, COAT, COAT_DK, COAT_LT, ow=4.5, folds=2)
        limb(self.draw, elbow, hand, r_elbow, r_wrist, COAT, COAT_DK, COAT_LT, ow=4.5, folds=1)
        # red cuff
        v = unit(elbow, hand)
        cuff_a = lerp(elbow, hand, 0.62)
        cuff_b = lerp(elbow, hand, 0.88)
        capsule(self.draw, cuff_a, cuff_b, 0.049 * self.s, 0.046 * self.s, RED, INK, 3.5)
        # hand
        hr = 0.043 * self.s
        self.draw.ellipse([hand[0] - hr - 3, hand[1] - hr - 3, hand[0] + hr + 3, hand[1] + hr + 3], fill=INK)
        self.draw.ellipse([hand[0] - hr, hand[1] - hr, hand[0] + hr, hand[1] + hr], fill=SKIN)
        self.draw.ellipse([hand[0] - hr * 0.7, hand[1] - hr * 0.7, hand[0] + hr * 0.16, hand[1] + hr * 0.16], fill=SKIN_LT)
        # thumb hint
        self.draw.ellipse([hand[0] + hr * 0.25, hand[1] - hr * 0.35, hand[0] + hr * 0.9, hand[1] + hr * 0.25], fill=SKIN_DK)

    def _arm_ik(self, shoulder, hand, l1, l2):
        d = dist(shoulder, hand)
        maxd = l1 + l2 - 0.5
        if d > maxd:
            v = unit(shoulder, hand)
            hand = add(shoulder, v, maxd)
            d = maxd
        if d < 1e-3:
            return lerp(shoulder, hand, 0.5)
        a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        h2 = max(0.0, l1 * l1 - a * a)
        h = math.sqrt(h2)
        mid = add(shoulder, unit(shoulder, hand), a)
        n = perp(unit(shoulder, hand))
        e1 = add(mid, n, h)
        e2 = add(mid, n, -h)
        # elbows bend downward/outward for port arms
        return e1 if e1[1] > e2[1] else e2

    def draw_port_arms(self):
        sl = self.pt("shoulder_l")
        sr = self.pt("shoulder_r")
        hl = self.pt("port_hand_l")
        hr = self.pt("port_hand_r")
        l1 = 0.28 * self.s
        l2 = 0.26 * self.s
        el_l = self._arm_ik(sl, hl, l1, l2)
        el_r = self._arm_ik(sr, hr, l1, l2)
        self.draw_arm("l", sl, el_l, hl)
        self.draw_arm("r", sr, el_r, hr)

    def draw_pack(self):
        top = self.pt("pack_top")
        bot = self.pt("pack_bottom")
        c = self.pt("pack_center")
        rl = self.pt("roll_l")
        rr = self.pt("roll_r")
        h = dist(top, bot)
        axis = unit(bot, top)
        n = perp(axis)
        half_w = max(0.11 * self.s, dist(rl, rr) * 0.40)
        # knapsack body
        corners = [
            add(add(c, axis, h * 0.48), n, half_w),
            add(add(c, axis, h * 0.48), n, -half_w),
            add(add(c, axis, -h * 0.48), n, -half_w * 0.95),
            add(add(c, axis, -h * 0.48), n, half_w * 0.95),
        ]
        sm = catmull_closed(corners, 3)
        self.draw.polygon(sm, fill=PACK)
        # dark lower flap
        lower = [
            add(add(c, axis, -h * 0.02), n, half_w * 0.98),
            add(add(c, axis, -h * 0.48), n, half_w * 0.93),
            add(add(c, axis, -h * 0.48), n, -half_w * 0.93),
            add(add(c, axis, -h * 0.02), n, -half_w * 0.98),
        ]
        self.draw.polygon(lower, fill=PACK_DK)
        # vertical strap shading
        self.draw.line([add(add(c, axis, h * 0.46), n, half_w * 0.15), add(add(c, axis, -h * 0.46), n, half_w * 0.12)], fill=PACK_DK, width=int(0.025 * self.s + 2))
        self.draw.line(sm + [sm[0]], fill=INK, width=5, joint="curve")
        # rolled greatcoat
        capsule(self.draw, rl, rr, 0.062 * self.s, 0.062 * self.s, ROLL, INK, 4.5)
        shade_capsule(self.draw, rl, rr, 0.062 * self.s, 0.062 * self.s, ROLL, ROLL_DK, ROLL_LT)
        for t in (0.25, 0.75):
            c2 = lerp(rl, rr, t)
            v = unit(rl, rr)
            n2 = perp(v)
            self.draw.line([add(c2, n2, 0.055 * self.s), add(c2, n2, -0.055 * self.s)], fill=ROLL_DK, width=max(2, int(0.012 * self.s)))
        # white straps over shoulders toward the pack
        for name in ("yoke_l", "yoke_r"):
            p = self.pt(name)
            q = add(c, axis, h * 0.42)
            direction = unit(p, q)
            self.draw.line([add(p, direction, 0.02 * self.s), add(q, direction, -0.02 * self.s)], fill=WHITE, width=max(2, int(0.030 * self.s)))
            self.draw.line([add(p, direction, 0.02 * self.s), add(q, direction, -0.02 * self.s)], fill=WHITE_DK, width=max(1, int(0.010 * self.s)))

    def draw_torso(self):
        keys = ["yoke_l", "yoke_r", "chest_l", "chest_r", "waist_l", "waist_r", "coat_l", "coat_r"]
        pts = [self.pt(k) for k in keys]
        hull = convex_hull(pts)
        sm = catmull_closed(hull, 6)
        self.draw.polygon(sm, fill=COAT)
        # painted coat shading: darker right/lower side, light left
        c = (sum(p[0] for p in sm) / len(sm), sum(p[1] for p in sm) / len(sm))
        # use clipped shadow/highlight masks
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon(sm, fill=255)
        shade = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade, "RGBA")
        # big soft shadow on right
        sd.ellipse([c[0] + 0.06 * self.s, c[1] - 0.30 * self.s, c[0] + 0.36 * self.s, c[1] + 0.36 * self.s], fill=(18, 26, 38, 120))
        # highlight upper left
        sd.ellipse([c[0] - 0.28 * self.s, c[1] - 0.30 * self.s, c[0] - 0.02 * self.s, c[1] + 0.12 * self.s], fill=(91, 113, 143, 95))
        shade = shade.filter(ImageFilter.GaussianBlur(0.04 * self.s))
        shade.putalpha(ImageChops.multiply(shade.getchannel("A"), mask))
        self.img.alpha_composite(shade)
        # outline
        self.draw.line(sm + [sm[0]], fill=INK, width=5, joint="curve")
        # fold strokes
        for pts_f in (
            [self.interp("chest_l", "waist_r", 0.32), self.interp("chest_front", "waist_r", 0.40)],
            [self.interp("chest_r", "waist_l", 0.35), self.interp("chest_front", "waist_l", 0.48)],
        ):
            self.draw.line(pts_f, fill=COAT_DK, width=max(2, int(0.018 * self.s)))
        # lower coat fold
        self.draw.line([self.pt("waist_l"), self.pt("coat_l")], fill=COAT_DK, width=max(2, int(0.020 * self.s)))

    def draw_front_details(self):
        # lapels
        for topn, botn in (("lapel_lt", "lapel_lb"), ("lapel_rt", "lapel_rb")):
            p0 = self.pt(topn)
            p1 = self.pt(botn)
            capsule_line(self.draw, p0, p1, 0.042 * self.s, WHITE, INK, ow=2.5)
            # red piping
            v = unit(p0, p1)
            nrm = perp(v)
            pp0 = add(p0, nrm, 0.028 * self.s)
            pp1 = add(p1, nrm, 0.028 * self.s)
            self.draw.line([pp0, pp1], fill=RED, width=max(2, int(0.013 * self.s)))
            # buttons
            for t in (0.18, 0.34, 0.50, 0.66, 0.82):
                c = lerp(p0, p1, t)
                bp = add(c, nrm, -0.010 * self.s)
                r = 0.012 * self.s
                self.draw.ellipse([bp[0] - r, bp[1] - r, bp[0] + r, bp[1] + r], fill=BRASS)
                self.draw.ellipse([bp[0] - r * 0.5, bp[1] - r * 0.5, bp[0] + r * 0.1, bp[1] + r * 0.1], fill=BRASS_LT)
        # crossbelts
        for a, b in (("yoke_l", "waist_r"), ("yoke_r", "waist_l")):
            p0 = self.pt(a)
            p1 = self.pt(b)
            mid = self.pt("chest_front")
            p0 = lerp(p0, mid, 0.35)
            p1 = lerp(p1, mid, 0.45)
            capsule_line(self.draw, p0, p1, 0.028 * self.s, WHITE, INK, ow=2.0)
            # dirty shadow under belt
            v = unit(p0, p1)
            nrm = perp(v)
            self.draw.line([add(p0, nrm, 0.018 * self.s), add(p1, nrm, 0.018 * self.s)], fill=WHITE_DK, width=max(1, int(0.013 * self.s)))
        # waist belt
        bl = self.pt("belt_l")
        br = self.pt("belt_r")
        capsule_line(self.draw, bl, br, 0.045 * self.s, WHITE, INK, ow=2.5)
        bk = self.pt("buckle")
        r = 0.034 * self.s
        self.draw.rectangle([bk[0] - r, bk[1] - r * 0.7, bk[0] + r, bk[1] + r * 0.7], fill=INK)
        self.draw.rectangle([bk[0] - r * 0.72, bk[1] - r * 0.5, bk[0] + r * 0.72, bk[1] + r * 0.5], fill=BRASS)
        self.draw.rectangle([bk[0] - r * 0.45, bk[1] - r * 0.28, bk[0] + r * 0.45, bk[1] + r * 0.05], fill=BRASS_LT)
        # collar
        neck = self.pt("neck")
        collar_r = 0.080 * self.s
        self.draw.ellipse([neck[0] - collar_r, neck[1] - collar_r * 0.55, neck[0] + collar_r, neck[1] + collar_r * 0.55], fill=INK)
        self.draw.ellipse([neck[0] - collar_r * 0.82, neck[1] - collar_r * 0.43, neck[0] + collar_r * 0.82, neck[1] + collar_r * 0.43], fill=RED)
        # epaulettes
        for a, b in (("shoulder_l", "yoke_l"), ("shoulder_r", "yoke_r")):
            sh = lerp(self.pt(a), self.pt(b), 0.35)
            outward = 1 if "r" in a else -1
            q = add(sh, (outward, 0.0), 0.078 * self.s)
            capsule_line(self.draw, sh, q, 0.038 * self.s, COAT, INK, ow=2.0)
            self.draw.line([add(sh, (0, 0.020 * self.s)), add(q, (0, 0.020 * self.s))], fill=RED, width=max(2, int(0.014 * self.s)))

    def draw_turnbacks(self):
        # white turnbacks on the lower back of the coat
        for lname, rname, center_name in (("coat_l", "waist_l", "torso"), ("coat_r", "waist_r", "torso")):
            c = self.pt(lname)
            w = self.pt(rname)
            t = self.pt(center_name)
            p = [lerp(c, w, 0.15), lerp(c, w, 0.75), lerp(c, t, 0.55), lerp(c, t, 0.25)]
            self.draw.polygon(p, fill=WHITE)
            self.draw.line(p + [p[0]], fill=INK, width=3)
            self.draw.line([p[1], p[2]], fill=RED, width=max(2, int(0.014 * self.s)))

    def draw_head(self):
        head = self.pt("head")
        neck = self.pt("neck")
        r = 0.105 * self.s
        # neck
        capsule(self.draw, neck, add(head, (0.0, 0.03 * self.s)), 0.040 * self.s, 0.043 * self.s, SKIN_DK, INK, 3.5)
        # hair mass behind head
        hr = r * 1.06
        self.draw.ellipse([head[0] - hr - 3, head[1] - hr - 3, head[0] + hr + 3, head[1] + hr + 3], fill=INK)
        hair_color = HAIR
        self.draw.ellipse([head[0] - hr, head[1] - hr, head[0] + hr, head[1] + hr], fill=hair_color)
        # head skin
        self.draw.ellipse([head[0] - r - 3, head[1] - r - 3, head[0] + r + 3, head[1] + r + 3], fill=INK)
        self.draw.ellipse([head[0] - r, head[1] - r, head[0] + r, head[1] + r], fill=SKIN)
        # cheek light/shadow
        self.draw.ellipse([head[0] - r * 0.75, head[1] - r * 0.78, head[0] + r * 0.10, head[1] + r * 0.18], fill=SKIN_LT)
        self.draw.ellipse([head[0] + r * 0.05, head[1] - r * 0.15, head[0] + r * 0.90, head[1] + r * 0.85], fill=SKIN_DK)
        # ears
        er = 0.024 * self.s
        for sx in (-1, 1):
            ex = head[0] + sx * r * 0.95
            self.draw.ellipse([ex - er, head[1] - er, ex + er, head[1] + er], fill=SKIN_DK)
        # sideburns
        for sx in (-1, 1):
            x0 = head[0] + sx * r * 0.80
            self.draw.polygon([(x0, head[1] - r * 0.55), (x0 - sx * r * 0.32, head[1] - r * 0.30), (x0 - sx * r * 0.22, head[1] + r * 0.35), (x0, head[1] + r * 0.10)], fill=HAIR)
        # face features
        f = self.front
        s_side = self.side
        if f > -0.25:
            eye_y = head[1] - r * 0.12
            eye_dx = r * 0.34
            shift = s_side * r * 0.34
            if f > 0.35:
                for ex in (head[0] - eye_dx + shift, head[0] + eye_dx + shift * 0.6):
                    self.draw.ellipse([ex - r * 0.08, eye_y - r * 0.06, ex + r * 0.08, eye_y + r * 0.06], fill=(24, 18, 14))
                    self.draw.ellipse([ex - r * 0.04, eye_y - r * 0.05, ex + r * 0.02, eye_y - r * 0.01], fill=(228, 220, 198))
                # brows
                for ex in (head[0] - eye_dx + shift, head[0] + eye_dx + shift * 0.6):
                    self.draw.line([(ex - r * 0.14, eye_y - r * 0.18), (ex + r * 0.14, eye_y - r * 0.16)], fill=HAIR, width=max(2, int(r * 0.07)))
                # nose
                nx = head[0] + shift * 0.85
                self.draw.ellipse([nx - r * 0.08, head[1] - r * 0.02, nx + r * 0.08, head[1] + r * 0.28], fill=SKIN_DK)
                # mouth & moustache
                mx = head[0] + shift * 0.85
                my = head[1] + r * 0.42
                self.draw.line([(mx - r * 0.20, my), (mx + r * 0.20, my)], fill=SKIN_DK, width=max(2, int(r * 0.06)))
                for sgn in (-1, 1):
                    self.draw.polygon([(mx + sgn * r * 0.05, my - r * 0.10), (mx + sgn * r * 0.30, my - r * 0.03), (mx + sgn * r * 0.28, my + r * 0.05), (mx + sgn * r * 0.06, my + r * 0.0)], fill=HAIR)
            else:
                # profile: one eye, nose bump, mouth
                prof = 1 if s_side >= 0 else -1
                ex = head[0] + prof * r * 0.62 + s_side * r * 0.10
                self.draw.ellipse([ex - r * 0.08, eye_y - r * 0.06, ex + r * 0.08, eye_y + r * 0.06], fill=(24, 18, 14))
                self.draw.ellipse([ex - r * 0.04, eye_y - r * 0.05, ex + r * 0.02, eye_y - r * 0.01], fill=(228, 220, 198))
                nx = head[0] + prof * r * 0.97
                self.draw.ellipse([nx - r * 0.10, head[1] - r * 0.02, nx + r * 0.14, head[1] + r * 0.25], fill=SKIN_DK)
                my = head[1] + r * 0.43
                self.draw.line([(head[0] + prof * r * 0.55, my), (head[0] + prof * r * 0.92, my)], fill=SKIN_DK, width=max(2, int(r * 0.06)))
                self.draw.line([(head[0] + prof * r * 0.45, my - r * 0.11), (head[0] + prof * r * 0.85, my - r * 0.05)], fill=HAIR, width=max(2, int(r * 0.08)))
        # hair fringe / nape
        if f < -0.15:
            # back of head: hair covers the skull
            self.draw.ellipse([head[0] - r * 1.00, head[1] - r * 0.75, head[0] + r * 1.00, head[1] + r * 0.95], fill=HAIR)
            self.draw.arc([head[0] - r * 0.9, head[1] - r * 0.8, head[0] + r * 0.9, head[1] + r * 0.8], 200, 340, fill=(62, 47, 35), width=max(2, int(r * 0.10)))
        else:
            # fringe under the shako
            self.draw.pieslice([head[0] - r * 0.95, head[1] - r * 1.05, head[0] + r * 0.95, head[1] + r * 0.55], 195, 345, fill=HAIR)

    def draw_shako(self):
        top = self.pt("shako_top")
        s = self.s
        # pompom top marker; shift down to get hat top
        hat_top_y = top[1] + 0.085 * s
        hat_bottom_y = hat_top_y + 0.205 * s
        cx = top[0]
        half_top = 0.095 * s
        half_bottom = 0.105 * s
        # pompom
        pr = 0.043 * s
        pc = (cx, top[1] + 0.043 * s)
        self.draw.ellipse([pc[0] - pr - 3, pc[1] - pr - 3, pc[0] + pr + 3, pc[1] + pr + 3], fill=INK)
        self.draw.ellipse([pc[0] - pr, pc[1] - pr, pc[0] + pr, pc[1] + pr], fill=RED)
        self.draw.ellipse([pc[0] - pr * 0.6, pc[1] - pr * 0.6, pc[0] + pr * 0.0, pc[1] + pr * 0.0], fill=RED_LT)
        # shako body
        body = [
            (cx - half_top, hat_top_y), (cx + half_top, hat_top_y),
            (cx + half_bottom, hat_bottom_y), (cx - half_bottom, hat_bottom_y),
        ]
        sm = catmull_closed(body, 6)
        self.draw.polygon(sm, fill=BLACK)
        mask = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(mask).polygon(sm, fill=255)
        sh = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh, "RGBA")
        sd.ellipse([cx - half_bottom * 0.90, hat_top_y - 0.02 * s, cx - half_bottom * 0.10, hat_bottom_y + 0.02 * s], fill=(86, 71, 54, 100))
        sd.ellipse([cx + half_bottom * 0.35, hat_top_y - 0.02 * s, cx + half_bottom * 1.15, hat_bottom_y + 0.02 * s], fill=(0, 0, 0, 120))
        sh = sh.filter(ImageFilter.GaussianBlur(0.04 * s))
        sh.putalpha(ImageChops.multiply(sh.getchannel("A"), mask))
        self.img.alpha_composite(sh)
        self.draw.line(sm + [sm[0]], fill=INK, width=5, joint="curve")
        # top band
        self.draw.line([(cx - half_top * 0.85, hat_top_y + 0.020 * s), (cx + half_top * 0.85, hat_top_y + 0.020 * s)], fill=BLACK_LT, width=max(2, int(0.016 * s)))
        self.draw.line([(cx - half_top * 0.75, hat_top_y + 0.010 * s), (cx + half_top * 0.75, hat_top_y + 0.010 * s)], fill=WHITE, width=max(1, int(0.006 * s)))
        # plate on the front
        if self.front > -0.35:
            pfront = self.pt("shako_front")
            px = pfront[0]
            py = min(max(pfront[1], hat_top_y + 0.045 * s), hat_bottom_y - 0.055 * s)
            plate_w = 0.077 * s
            plate_h = 0.092 * s
            self.draw.rectangle([px - plate_w / 2 - 2, py - plate_h / 2 - 2, px + plate_w / 2 + 2, py + plate_h / 2 + 2], fill=INK)
            self.draw.rectangle([px - plate_w / 2, py - plate_h / 2, px + plate_w / 2, py + plate_h / 2], fill=BRASS)
            self.draw.rectangle([px - plate_w * 0.28, py - plate_h * 0.30, px + plate_w * 0.28, py - plate_h * 0.10], fill=BRASS_LT)
            self.draw.line([(px, py - plate_h * 0.12), (px, py + plate_h * 0.35)], fill=(88, 64, 27), width=max(2, int(0.012 * s)))
        # visor/brim toward the face
        bv = self.side
        if self.front > -0.2:
            bx = cx + bv * 0.07 * s
            by = hat_bottom_y + 0.006 * s
            self.draw.ellipse([bx - 0.125 * s, by - 0.024 * s, bx + 0.125 * s, by + 0.032 * s], fill=INK)
            self.draw.ellipse([bx - 0.105 * s, by - 0.015 * s, bx + 0.105 * s, by + 0.018 * s], fill=BLACK_LT)

    # ---------- weapons ----------
    def draw_musket(self, butt, muzzle, scale_hint=None, support=False):
        s = self.s
        if scale_hint:
            s = scale_hint
        v = unit(butt, muzzle)
        length = dist(butt, muzzle)
        n = perp(v)
        # extend slightly beyond hands for bayonet
        # outline
        self.draw.line([butt, muzzle], fill=INK, width=int(0.045 * s + 6))
        # wood stock up to 60%
        wood_end = lerp(butt, muzzle, 0.62)
        self.draw.line([butt, wood_end], fill=WOOD, width=max(4, int(0.036 * s)))
        self.draw.line([add(butt, n, 0.012 * s), add(wood_end, n, 0.012 * s)], fill=WOOD_DK, width=max(1, int(0.010 * s)))
        # barrel
        barrel_start = lerp(butt, muzzle, 0.55)
        self.draw.line([barrel_start, muzzle], fill=METAL, width=max(3, int(0.022 * s)))
        self.draw.line([barrel_start, muzzle], fill=METAL_LT, width=max(1, int(0.008 * s)))
        # bayonet tip
        tip = add(muzzle, v, 0.28 * s)
        self.draw.line([muzzle, tip], fill=INK, width=max(3, int(0.023 * s)))
        self.draw.line([muzzle, tip], fill=METAL_LT, width=max(1, int(0.012 * s)))
        # bands
        for t in (0.30, 0.55, 0.76):
            c = lerp(butt, muzzle, t)
            self.draw.line([add(c, n, 0.027 * s), add(c, n, -0.027 * s)], fill=BRASS, width=max(2, int(0.012 * s)))
        # butt plate
        self.draw.line([butt, lerp(butt, muzzle, 0.10)], fill=WOOD_DK, width=max(3, int(0.046 * s)))
        # trigger guard
        c = lerp(butt, muzzle, 0.36)
        self.draw.line([add(c, n, 0.035 * s), add(c, n, 0.060 * s)], fill=METAL, width=2)

    def draw_support_musket(self):
        butt = self.pt("hand_l")
        sh = self.pt("shoulder_l")
        top = self.pt("shako_top")
        # muzzle above the left shoulder
        mx = sh[0] + (top[0] - sh[0]) * 0.35
        my = top[1] - 0.22 * self.s
        my = max(4.0 * SS, my)
        muzzle = (mx, my)
        self.draw_musket(butt, muzzle, support=True)
        # sling
        self.draw.line([lerp(butt, muzzle, 0.35), self.pt("shoulder_r")], fill=(93, 68, 42), width=max(2, int(0.012 * self.s)))

    def draw_port_musket(self):
        self.draw_musket(self.pt("port_butt"), self.pt("port_muzzle"))

    # ---------- compose ----------
    def render(self, hide_musket=False):
        mk = self.mk
        port = self.anim in ("run", "crouch")
        # legs sorted back-to-front
        legs = ["l", "r"]
        legs.sort(key=lambda q: (self.dep("hip_" + q) + self.dep("knee_" + q) + self.dep("ankle_" + q)) / 3.0)
        for q in legs:
            self.draw_leg(q)

        # pack position: behind torso for front/side, over torso for back
        pack_back = self.front < -0.15
        if not pack_back:
            self.draw_pack()
        if not hide_musket and port and self.front < 0.0:
            self.draw_port_musket()
        self.draw_torso()
        if self.front > -0.35:
            self.draw_front_details()
        elif self.front < 0.1:
            self.draw_turnbacks()
        if pack_back:
            self.draw_pack()
        if not hide_musket and port and self.front >= 0.0:
            self.draw_port_musket()
        elif not hide_musket and not port:
            self.draw_support_musket()

        # arms
        if port:
            self.draw_port_arms()
        else:
            # support arms from the pose rig
            self.draw_arm("l", self.pt("shoulder_l"), self.pt("elbow_l"), self.pt("hand_l"))
            self.draw_arm("r", self.pt("shoulder_r"), self.pt("elbow_r"), self.pt("hand_r"))
        # head/hat last
        self.draw_head()
        self.draw_shako()
        if port and self.front < 0.0:
            # musket grips may peek; keep it mostly hidden
            pass
        return self.img


def add_hand_painted_finish(img, rng):
    """Downsample + paper grain + slight desaturation, keeps soft hand-painted edges."""
    out = img.resize((W, H), Image.Resampling.LANCZOS).convert("RGBA")
    px = out.load()
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            gray = r * 0.299 + g * 0.587 + b * 0.114
            r = int(r * 0.88 + gray * 0.12)
            g = int(g * 0.88 + gray * 0.12)
            b = int(b * 0.88 + gray * 0.12)
            roll = rng.random()
            f = 1.0
            if roll < 0.06:
                f = rng.uniform(0.90, 0.98)
            elif roll < 0.10:
                f = rng.uniform(1.02, 1.05)
            px[x, y] = (
                int(max(0, min(255, r * f))),
                int(max(0, min(255, g * f))),
                int(max(0, min(255, b * f))),
                a,
            )
    return out


def build():
    data = json.load(open(SRC, "r", encoding="utf-8"))
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(PREVIEW, exist_ok=True)
    for anim, n in ANIMS.items():
        sheet = Image.new("RGBA", (W * n, H * 8), (0, 0, 0, 0))
        for d in range(8):
            for i in range(n):
                key = f"{anim}|{d}|{i}"
                entry = data[key]
                mk = dict(entry["points"])
                mk["_yaw"] = entry["yaw"]
                painter = Painter(mk, anim, d, i)
                raw = painter.render()
                raw = add_hand_painted_finish(raw, random.Random(1812 + d * 1009 + i * 97 + list(ANIMS).index(anim) * 31))
                sheet.alpha_composite(raw, (i * W, d * H))
        sheet.save(os.path.join(OUT, f"line_infantry2d_{anim}.png"))
        print("saved", anim, sheet.size)

    # calibration frame without musket (body height / foot anchor)
    key = "idle|2|0"
    entry = data[key]
    mk = dict(entry["points"])
    mk["_yaw"] = entry["yaw"]
    cal_painter = Painter(mk, "idle", 2, 0)
    cal_raw = cal_painter.render(hide_musket=True)
    cal = add_hand_painted_finish(cal_raw, random.Random(7))
    bbox = cal.getchannel("A").getbbox()
    print("calibration bbox", bbox)
    if bbox:
        top, bottom = bbox[1], bbox[3]
        body_h = bottom - top
        print("body_height_px", body_h, "feet_pixel_y", bottom, "scale", 82.0 / body_h)
    cal.save(os.path.join(PREVIEW, "line_infantry2d_calibration.png"))
    print("done")


if __name__ == "__main__":
    build()
