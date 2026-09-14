#!/usr/bin/env python3
"""Генератор логотипа V-labs.

Единый источник геометрии логотипа: из одной спецификации собираются
SVG-мастера (assets/*.svg) и растровые PNG (assets/*.png).

Концепция: «код-тег» <v> в скруглённой плашке + геометрическая
надпись «V-labs» (собственные леттерформы, круглые окончания штрихов).
Палитра: чернильный #0D0E16 + акцентный индиго #6F5CFF (из стилей сайта).

Запуск:  python3 tools/build_logo.py
(требуется Pillow; геометрическая сетка 128 единиц, всё масштабируется)
"""

import os
from PIL import Image, ImageDraw

# ---------------------------------------------------------------- палитра
INK = (13, 14, 22, 255)          # #0D0E16 — тёмный «чернильный»
PAPER = (255, 255, 255, 255)     # белый знак на плашке
ACCENT = (111, 92, 255, 255)     # #6F5CFF — индиго из палитры сайта
DARK_TEXT = (244, 245, 250, 255) # #F4F5FA — «чернила» версии для тёмного фона
DARK_BRD = (255, 255, 255, 56)   # тонкая обводка плашки на тёмном фоне

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
SS = 4  # суперсэмплинг для сглаживания

# ---------------------------------------------------------------- примитивы
# Каждое построение (icon, lockup, ...) — список примитивов в сетке 128:
#   ("rrect", x0, y0, x1, y1, rx, fill, outline, ow)
#   ("poly",  [(x, y), ...], width, color)          — линия с круглыми концами
#   ("ring",  cx, cy, r, width, color)              — окружность-штрих
#   ("cubic", p0, p1, p2, p3, width, color)         — кривая Безье-штрих

def _cubic_points(p0, p1, p2, p3, n=96):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts

def render_png(prims, grid_w, grid_h, out_w, path):
    """Рисует примитивы в PNG (out_w px по ширине, сглаживание SSx)."""
    k = out_w * SS / grid_w
    out_h = round(out_w * grid_h / grid_w)
    img = Image.new("RGBA", (round(grid_w * k), round(grid_h * k)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def dot(x, y, r, color):
        d.ellipse([x * k - r * k, y * k - r * k, x * k + r * k, y * k + r * k], fill=color)

    for prim in prims:
        kind = prim[0]
        if kind == "rrect":
            _, x0, y0, x1, y1, rx, fill, outline, ow = prim
            box = [x0 * k, y0 * k, x1 * k, y1 * k]
            d.rounded_rectangle(box, radius=rx * k, fill=fill)
            if outline:
                d.rounded_rectangle(box, radius=rx * k, outline=outline, width=max(1, round(ow * k)))
        elif kind == "poly":
            _, pts, w, color = prim
            pxy = [(x * k, y * k) for x, y in pts]
            d.line(pxy, fill=color, width=round(w * k), joint="curve")
            for x, y in pts:  # круглые окончания и стыки
                dot(x, y, w / 2, color)
        elif kind == "ring":
            _, cx, cy, r, w, color = prim
            d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k],
                      outline=color, width=round(w * k))
        elif kind == "cubic":
            _, p0, p1, p2, p3, w, color = prim
            pts = _cubic_points(p0, p1, p2, p3)
            pxy = [(x * k, y * k) for x, y in pts]
            d.line(pxy, fill=color, width=round(w * k))
            # «труба» из дисков по всем точкам — гладкие стыки без артефактов
            for x, y in pts[::2]:
                dot(x, y, w / 2, color)
    img = img.resize((out_w, out_h), Image.LANCZOS)
    img.save(path)

# ---------------------------------------------------------------- сборка svg
def _hex(c):
    return "#%02X%02X%02X" % c[:3] + ("" if c[3] == 255 else "")

def _svg_path_for_cubic(p0, p1, p2, p3):
    return ("M %.1f %.1f C %.1f %.1f %.1f %.1f %.1f %.1f"
            % (p0 + p1 + p2 + p3))

def render_svg(prims, grid_w, grid_h, path):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %g %g">'
             % (grid_w, grid_h)]
    for prim in prims:
        kind = prim[0]
        if kind == "rrect":
            _, x0, y0, x1, y1, rx, fill, outline, ow = prim
            extra = ""
            if outline:
                extra = (' stroke="%s" stroke-opacity="%.3f" stroke-width="%g"'
                         % (_hex(outline), outline[3] / 255, ow))
            parts.append('<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"%s/>'
                         % (x0, y0, x1 - x0, y1 - y0, rx, _hex(fill), extra))
        elif kind == "poly":
            _, pts, w, color = prim
            pstr = " ".join("%g,%g" % p for p in pts)
            parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%g"'
                         ' stroke-linecap="round" stroke-linejoin="round"/>' % (pstr, _hex(color), w))
        elif kind == "ring":
            _, cx, cy, r, w, color = prim
            parts.append('<circle cx="%g" cy="%g" r="%g" fill="none" stroke="%s" stroke-width="%g"/>'
                         % (cx, cy, r, _hex(color), w))
        elif kind == "cubic":
            _, p0, p1, p2, p3, w, color = prim
            parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="%g"'
                         ' stroke-linecap="round"/>' % (_svg_path_for_cubic(p0, p1, p2, p3), _hex(color), w))
    parts.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

# ---------------------------------------------------------------- элементы
SW_TILE = 15  # толщина штрихов в плашке
SW_TEXT = 17  # толщина штрихов надписи
BASE_Y = 104  # базовая линия надписи

def tile(dark=False, full_bleed=False):
    """Плашка-значок <v> в сетке 128x128 (ox — сдвиг по горизонтали)."""
    def build(ox):
        prims = []
        if full_bleed:
            prims.append(("rrect", 0 + ox, 0, 128 + ox, 128, 0, INK, None, 0))
        else:
            border = DARK_BRD if dark else None
            prims.append(("rrect", 4 + ox, 4, 124 + ox, 124, 30, INK, border, 2))
        prims.append(("poly", [(42 + ox, 44), (22 + ox, 64), (42 + ox, 84)], SW_TILE, ACCENT))  # <
        prims.append(("poly", [(50 + ox, 44), (64 + ox, 84), (78 + ox, 44)], SW_TILE, PAPER))   # v
        prims.append(("poly", [(86 + ox, 44), (106 + ox, 64), (86 + ox, 84)], SW_TILE, ACCENT)) # >
        return prims
    return build

def wordmark(ink):
    """Надпись «V-labs» в полосе 128 высотой (ox — сдвиг по горизонтали)."""
    def build(ox):
        sbez = [
            ((387, 62), (389, 52), (382, 48), (373, 48)),
            ((373, 48), (359, 48), (354, 56), (356, 62)),
            ((356, 62), (358, 68), (365, 70), (372, 72)),
            ((372, 72), (381, 74), (386, 78), (386, 85)),
            ((386, 85), (386, 95), (379, 101), (370, 101)),
            ((370, 101), (361, 101), (354, 96), (354, 87)),
        ]
        prims = [
            ("poly", [(16 + ox, 36), (44 + ox, 106), (72 + ox, 36)], SW_TEXT, ink),       # V
            ("poly", [(88 + ox, 76), (112 + ox, 76)], SW_TEXT, ACCENT),                  # -
            ("poly", [(140 + ox, 36), (140 + ox, BASE_Y)], SW_TEXT, ink),                # l
            ("ring", 205 + ox, 76, 28, SW_TEXT, ink),                                    # a (окружность)
            ("poly", [(233 + ox, 48), (233 + ox, BASE_Y)], SW_TEXT, ink),                # a (штамб)
            ("poly", [(270 + ox, 36), (270 + ox, BASE_Y)], SW_TEXT, ink),                # b (штамб)
            ("ring", 298 + ox, 76, 28, SW_TEXT, ink),                                    # b (чаша)
        ]
        for p0, p1, p2, p3 in sbez:                                                    # s
            prims.append(("cubic",
                          (p0[0] + ox, p0[1]), (p1[0] + ox, p1[1]),
                          (p2[0] + ox, p2[1]), (p3[0] + ox, p3[1]), SW_TEXT, ink))
        return prims
    return build

def shift_y(prims, dy):
    """Оптическое выравнивание: сдвиг списка примитивов по вертикали."""
    out = []
    for prim in prims:
        if prim[0] == "poly":
            _, pts, w, c = prim
            out.append(("poly", [(x, y + dy) for x, y in pts], w, c))
        elif prim[0] == "ring":
            _, cx, cy, r, w, c = prim
            out.append(("ring", cx, cy + dy, r, w, c))
        elif prim[0] == "cubic":
            _, p0, p1, p2, p3, w, c = prim
            out.append(("cubic",
                        (p0[0], p0[1] + dy), (p1[0], p1[1] + dy),
                        (p2[0], p2[1] + dy), (p3[0], p3[1] + dy), w, c))
        else:
            out.append(prim)
    return out

# ---------------------------------------------------------------- варианты
LOCK_GAP = 28          # зазор между плашкой и надписью
WM_X = 128 + LOCK_GAP  # начало надписи в локапе
WM_DY = -6             # подъём надписи к оптическому центру плашки
GRID_W = WM_X + 416    # ширина сетки горизонтального логотипа

def lockup(dark=False):
    ink = DARK_TEXT if dark else INK
    return tile(dark=dark)(0) + shift_y(wordmark(ink)(WM_X), WM_DY)

def icon(dark=False):
    return tile(dark=dark)(0)

def touch_icon():
    return tile(dark=False, full_bleed=True)(0)

def main():
    os.makedirs(ASSETS, exist_ok=True)
    jobs = [
        # (имя, примитивы, сетка, ширина PNG)
        ("logo",            lockup(False), GRID_W, 128, 1716),
        ("logo-dark",       lockup(True),  GRID_W, 128, 1716),
        ("logo-icon",       icon(False),   128, 128, 512),
        ("logo-icon-dark",  icon(True),    128, 128, 512),
        ("favicon-32",      icon(False),   128, 128, 32),
        ("apple-touch-icon", touch_icon(), 128, 128, 180),
    ]
    for name, prims, gw, gh, px in jobs:
        png = os.path.join(ASSETS, name + ".png")
        render_png(prims, gw, gh, px, png)
        print("png  ", name + ".png", px, "px")
    for name, prims, gw, gh, _ in jobs[:4]:  # svg-мастера только для основных вариантов
        render_svg(prims, gw, gh, os.path.join(ASSETS, name + ".svg"))
        print("svg  ", name + ".svg")

if __name__ == "__main__":
    main()
