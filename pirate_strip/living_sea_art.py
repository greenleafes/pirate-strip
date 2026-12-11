"""Refined Cairo illustration routines for living-sea eye candy and the Kite."""

from __future__ import annotations

import math
from typing import Tuple

import cairo

from .ambience import SkyEffect
from .engine import PirateEngine, wave_height
from .models import Landmark, ship_class_name


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _life_fade(life: float, max_life: float, fade_in: float = 2.0, fade_out: float = 2.8) -> float:
    """Smooth fade-in/fade-out opacity envelope so ambience never pops abruptly."""
    age = max(0.0, max_life - life)
    fin = min(1.0, age / max(0.2, fade_in)) if max_life > fade_in + fade_out else 1.0
    fout = min(1.0, max(0.0, life) / max(0.2, fade_out))
    return max(0.0, min(1.0, fin * fout))


def _lerp_rgb(
    c1: Tuple[float, float, float],
    c2: Tuple[float, float, float],
    t: float,
) -> Tuple[float, float, float]:
    return (_lerp(c1[0], c2[0], t), _lerp(c1[1], c2[1], t), _lerp(c1[2], c2[2], t))


def _quad_to(cr: cairo.Context, cx: float, cy: float, x: float, y: float) -> None:
    x0, y0 = cr.get_current_point()
    cr.curve_to(
        x0 + (2.0 / 3.0) * (cx - x0),
        y0 + (2.0 / 3.0) * (cy - y0),
        x + (2.0 / 3.0) * (cx - x),
        y + (2.0 / 3.0) * (cy - y),
        x,
        y,
    )


def draw_sky_magic(
    cr: cairo.Context,
    w: float,
    water_y: float,
    s: float,
    engine: PirateEngine,
    night: float,
    storm: bool,
    moon_xy: Tuple[float | None, float | None],
) -> None:
    st = engine.state
    amb = engine.ambience.state
    t = st.ocean_time

    # Soft multi-pass Aurora Curtains in deep regions at night
    if night > 0.25 and st.region_index >= 3 and not storm:
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for band in range(2):
            col = (0.24, 0.94, 0.68) if band == 0 else (0.58, 0.44, 0.96)
            for pass_w, pass_a in ((18.0, 0.05), (8.0, 0.09)):
                cr.set_line_width(pass_w * s)
                cr.new_path()
                for xi in range(0, int(w) + 28, 28):
                    yy = water_y * (0.20 + band * 0.14) + math.sin(xi * 0.014 + t * 0.55 + band) * 10 * s
                    if xi == 0:
                        cr.move_to(xi, yy)
                    else:
                        cr.line_to(xi, yy)
                cr.set_source_rgba(col[0], col[1], col[2], night * pass_a)
                cr.stroke()

    # Soft Moon Halo
    mx, my = moon_xy
    if mx is not None and my is not None and not storm and night > 0.35:
        cr.set_source_rgba(0.84, 0.92, 1.0, night * 0.14)
        cr.set_line_width(1.8 * s)
        cr.arc(mx, my, 23 * s, 0, math.tau)
        cr.stroke()

    # Soft Atmospheric Post-Storm Rainbow
    if amb.rainbow_timer > 0.0:
        ra = min(1.0, amb.rainbow_timer / 6.0) * 0.18
        rcx = w * 0.68
        rcy = water_y + 12 * s
        colors = [
            (0.95, 0.36, 0.34),
            (0.96, 0.68, 0.28),
            (0.96, 0.92, 0.40),
            (0.36, 0.85, 0.50),
            (0.38, 0.68, 0.96),
        ]
        cr.set_line_width(3.4 * s)
        for idx, col in enumerate(colors):
            cr.set_source_rgba(col[0], col[1], col[2], ra)
            cr.arc(rcx, rcy, (82 - idx * 3.2) * s, math.pi * 1.04, math.tau - math.pi * 0.04)
            cr.stroke()

    # Sunset Green Flash
    if amb.green_flash_timer > 0.0:
        ga = (amb.green_flash_timer / 1.4) * 0.28
        ggrad = cairo.LinearGradient(0, water_y - 18 * s, 0, water_y + 2 * s)
        ggrad.add_color_stop_rgba(0, 0.25, 1.0, 0.65, 0.0)
        ggrad.add_color_stop_rgba(1, 0.25, 1.0, 0.65, ga)
        cr.set_source(ggrad)
        cr.rectangle(0, water_y - 18 * s, w, 20 * s)
        cr.fill()

    for se in amb.sky_effects:
        _draw_sky_effect(cr, se, w, water_y, s, t)


def _draw_sky_effect(
    cr: cairo.Context, se: SkyEffect, w: float, water_y: float, s: float, t: float
) -> None:
    alpha = max(0.0, min(1.0, se.life / max(0.1, se.max_life)))
    x = se.x_frac * w
    y = se.y_frac * water_y

    if se.kind == "shooting_star":
        sgrad = cairo.LinearGradient(x, y, x + 28 * s, y - 13 * s)
        sgrad.add_color_stop_rgba(0, 1.0, 0.98, 0.88, alpha * 0.95)
        sgrad.add_color_stop_rgba(1, 1.0, 0.96, 0.80, 0.0)
        cr.set_source(sgrad)
        cr.set_line_width(2.0 * s)
        cr.move_to(x, y)
        cr.line_to(x + 28 * s, y - 13 * s)
        cr.stroke()
    elif se.kind == "albatross":
        flap = math.sin(t * 1.55 + se.seed) * 2.2 * s
        cr.set_source_rgba(0.96, 0.97, 1.0, 0.78)
        cr.set_line_width(max(0.8, 1.5 * s))
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(x - 11 * s, y - flap)
        _quad_to(cr, x - 4.5 * s, y - 4.0 * s, x, y)
        _quad_to(cr, x + 4.5 * s, y - 4.0 * s, x + 11 * s, y - flap)
        cr.stroke()
    elif se.kind == "lightning_bolt":
        cr.set_source_rgba(0.88, 0.94, 1.0, alpha * 0.92)
        cr.set_line_width(1.8 * s)
        cr.move_to(x, 4)
        cr.line_to(x - 8 * s, water_y * 0.35)
        cr.line_to(x + 5 * s, water_y * 0.55)
        cr.line_to(x - 6 * s, water_y * 0.88)
        cr.stroke()
    elif se.kind == "waterspout":
        cr.set_source_rgba(0.68, 0.82, 0.94, min(0.45, alpha) * 0.58)
        sway = math.sin(t * 3.0 + se.seed) * 6 * s
        cr.move_to(x - 10 * s, water_y * 0.15)
        _quad_to(cr, x + sway, water_y * 0.55, x - 2 * s, water_y + 2 * s)
        cr.line_to(x + 4 * s, water_y + 2 * s)
        _quad_to(cr, x + sway + 4 * s, water_y * 0.55, x + 10 * s, water_y * 0.15)
        cr.close_path()
        cr.fill()
    elif se.kind == "sky_lantern":
        rad = cairo.RadialGradient(x, y, 1 * s, x, y, 10 * s)
        rad.add_color_stop_rgba(0, 1.0, 0.90, 0.50, alpha * 0.65)
        rad.add_color_stop_rgba(1, 1.0, 0.65, 0.20, 0.0)
        cr.set_source(rad)
        cr.arc(x, y, 10 * s, 0, math.tau)
        cr.fill()
        cr.set_source_rgba(1.0, 0.78, 0.30, alpha * 0.90)
        cr.move_to(x - 2.6 * s, y - 3.6 * s)
        cr.line_to(x + 2.6 * s, y - 3.6 * s)
        cr.line_to(x + 1.8 * s, y + 3.2 * s)
        cr.line_to(x - 1.8 * s, y + 3.2 * s)
        cr.close_path()
        cr.fill()


def _draw_coastal_palm(
    cr: cairo.Context,
    x0: float,
    y0: float,
    tx: float,
    ty: float,
    lw: float,
    ls: float,
    night: float,
) -> None:
    """Draw a wind-swept olive-sage coastal palm with drooping fronds & ink shadow."""
    trunk_c = _lerp_rgb((0.28, 0.20, 0.14), (0.13, 0.10, 0.08), night)
    cr.set_source_rgb(*trunk_c)
    cr.set_line_width(max(1.2, lw * ls))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.move_to(x0, y0)
    _quad_to(cr, (x0 + tx) * 0.45, (y0 + ty) * 0.56, tx, ty)
    cr.stroke()

    olive_dark = _lerp_rgb((0.12, 0.24, 0.16), (0.06, 0.12, 0.10), night)
    olive_lit = _lerp_rgb((0.24, 0.38, 0.20), (0.10, 0.20, 0.14), night)
    for idx, (ang, flen, droopy) in enumerate((
        (-2.55, 13.5, 4.8),
        (-1.85, 14.5, 4.0),
        (-0.95, 12.5, 3.2),
        (-0.10, 14.0, 4.4),
        (0.55, 12.0, 5.0),
    )):
        fg = cairo.LinearGradient(0, 0, flen * ls, droopy * ls)
        fg.add_color_stop_rgb(0, *olive_dark)
        fg.add_color_stop_rgb(1, *olive_lit)
        cr.save()
        cr.translate(tx, ty)
        cr.rotate(ang)
        cr.set_source(fg)
        cr.move_to(0, 0)
        _quad_to(cr, flen * 0.48 * ls, -3.2 * ls, flen * ls, droopy * ls)
        _quad_to(cr, flen * 0.48 * ls, 1.2 * ls, 0, 0)
        cr.fill()
        cr.restore()


def draw_landmark_extra(
    cr: cairo.Context,
    lm: Landmark,
    x: float,
    water_y: float,
    s: float,
    night: float,
    t: float,
) -> bool:
    """Draw extended landmarks."""
    ls = s * lm.scale
    if lm.kind == "island":
        if night > 0.18:
            for fi in range(5):
                fx = x + math.sin(t * 1.4 + fi * 1.7 + lm.seed) * 16 * ls
                fy = water_y - (12 + fi * 5 + math.cos(t * 2.1 + fi) * 3.5) * ls
                pulse = 0.4 + 0.6 * math.sin(t * 4.5 + fi * 2.0)
                cr.set_source_rgba(0.92, 1.0, 0.45, night * pulse * 0.78)
                cr.arc(fx, fy, 1.4 * s, 0, math.tau)
                cr.fill()
        return False

    if lm.kind == "lighthouse":
        return False

    cr.save()
    cr.translate(x, water_y + 2 * s)

    if lm.kind == "volcano":
        vgrad = cairo.LinearGradient(-16 * ls, -48 * ls, 24 * ls, 0)
        vgrad.add_color_stop_rgb(0, *_lerp_rgb((0.24, 0.20, 0.22), (0.11, 0.10, 0.14), night))
        vgrad.add_color_stop_rgb(1, *_lerp_rgb((0.14, 0.16, 0.15), (0.07, 0.08, 0.10), night))
        cr.set_source(vgrad)
        cr.move_to(-48 * ls, 0)
        cr.line_to(-26 * ls, -18 * ls)
        cr.line_to(-12 * ls, -46 * ls)
        cr.line_to(-3 * ls, -42 * ls)
        cr.line_to(9 * ls, -47 * ls)
        cr.line_to(26 * ls, -16 * ls)
        cr.line_to(48 * ls, 0)
        cr.close_path()
        cr.fill()
        # Crater magma glow + flowing crevice vein
        lava_g = cairo.RadialGradient(-1 * ls, -46 * ls, 1.0 * ls, -1 * ls, -46 * ls, 18 * ls)
        lava_g.add_color_stop_rgba(0, 1.0, 0.56, 0.16, 0.85)
        lava_g.add_color_stop_rgba(1, 0.65, 0.16, 0.06, 0.0)
        cr.set_source(lava_g)
        cr.arc(-1 * ls, -46 * ls, 18 * ls, 0, math.tau)
        cr.fill()
        cr.set_source_rgba(1.0, 0.42, 0.12, 0.78)
        cr.set_line_width(max(1.0, 1.6 * ls))
        cr.move_to(-1 * ls, -42 * ls)
        _quad_to(cr, -7 * ls, -24 * ls, 4 * ls, -4 * ls)
        cr.stroke()
        for ai in range(3):
            ay = (-53 - ((t * 8 + ai * 13) % 28)) * ls
            ax = math.sin(t * 1.1 + ai) * 4 * ls
            ag = cairo.RadialGradient(ax, ay, 1.0, ax, ay, (8.0 + ai * 3.0) * ls)
            ag.add_color_stop_rgba(0, 0.34, 0.30, 0.34, 0.34 - ai * 0.09)
            ag.add_color_stop_rgba(1, 0.18, 0.18, 0.22, 0.0)
            cr.set_source(ag)
            cr.arc(ax, ay, (8.0 + ai * 3.0) * ls, 0, math.tau)
            cr.fill()

    elif lm.kind == "shipwreck":
        sand = _lerp_rgb((0.46, 0.42, 0.34), (0.20, 0.18, 0.18), night)
        cr.set_source_rgb(*sand)
        cr.move_to(-42 * ls, 0)
        cr.line_to(-22 * ls, -10 * ls)
        cr.line_to(8 * ls, -13 * ls)
        cr.line_to(42 * ls, 0)
        cr.close_path()
        cr.fill()
        cr.set_source_rgb(*_lerp_rgb((0.26, 0.17, 0.12), (0.12, 0.09, 0.08), night))
        cr.set_line_width(max(1.6, 2.6 * ls))
        cr.move_to(-16 * ls, -4 * ls)
        cr.line_to(-7 * ls, -34 * ls)
        cr.move_to(5 * ls, -5 * ls)
        cr.line_to(17 * ls, -24 * ls)
        cr.stroke()
        cr.set_line_width(max(1.0, 1.6 * ls))
        for rx in (-15, -7, 1, 9):
            cr.move_to(rx * ls, -3 * ls)
            _quad_to(cr, (rx - 4) * ls, -10 * ls, (rx - 2) * ls, -16 * ls)
        cr.stroke()

    elif lm.kind == "fortress":
        fg = cairo.LinearGradient(0, -38 * ls, 0, 0)
        fg.add_color_stop_rgb(0, *_lerp_rgb((0.44, 0.42, 0.40), (0.18, 0.20, 0.26), night))
        fg.add_color_stop_rgb(1, *_lerp_rgb((0.26, 0.27, 0.29), (0.11, 0.13, 0.18), night))
        cr.set_source(fg)
        cr.move_to(-34 * ls, 0)
        cr.line_to(-30 * ls, -26 * ls)
        cr.line_to(30 * ls, -26 * ls)
        cr.line_to(34 * ls, 0)
        cr.close_path()
        cr.fill_preserve()
        cr.rectangle(-28 * ls, -37 * ls, 15 * ls, 12 * ls)
        cr.rectangle(13 * ls, -37 * ls, 15 * ls, 12 * ls)
        cr.fill()
        cr.set_source_rgba(0.08, 0.09, 0.11, 0.85)
        cr.set_line_width(max(0.8, 1.0 * ls))
        cr.stroke()
        if night > 0.15:
            for bx in (-20.5, 20.5):
                bg = cairo.RadialGradient(bx * ls, -40 * ls, 1 * ls, bx * ls, -40 * ls, 10 * ls)
                bg.add_color_stop_rgba(0, 1.0, 0.78, 0.28, 0.65)
                bg.add_color_stop_rgba(1, 1.0, 0.46, 0.12, 0.0)
                cr.set_source(bg)
                cr.arc(bx * ls, -40 * ls, 10 * ls, 0, math.tau)
                cr.fill()

    elif lm.kind == "mermaid_rock":
        rg = cairo.LinearGradient(-8 * ls, -32 * ls, 18 * ls, 0)
        rg.add_color_stop_rgb(0, *_lerp_rgb((0.36, 0.39, 0.44), (0.16, 0.18, 0.24), night))
        rg.add_color_stop_rgb(1, *_lerp_rgb((0.20, 0.24, 0.28), (0.09, 0.11, 0.16), night))
        cr.set_source(rg)
        cr.move_to(-24 * ls, 0)
        cr.line_to(-6 * ls, -32 * ls)
        cr.line_to(4 * ls, -22 * ls)
        cr.line_to(14 * ls, -19 * ls)
        cr.line_to(26 * ls, 0)
        cr.close_path()
        cr.fill()
        if x > 90 * s:
            cr.set_source_rgba(0.24, 0.76, 0.68, 0.90)
            cr.arc(2 * ls, -25 * ls, 2.2 * ls, 0, math.tau)
            cr.fill()
            cr.set_line_width(max(1.2, 1.8 * ls))
            cr.move_to(2 * ls, -23 * ls)
            _quad_to(cr, 8 * ls, -19 * ls, 13 * ls, -21 * ls)
            cr.stroke()

    elif lm.kind == "waterfall":
        cg = cairo.LinearGradient(-15 * ls, -44 * ls, 20 * ls, 0)
        cg.add_color_stop_rgb(0, *_lerp_rgb((0.22, 0.28, 0.24), (0.09, 0.14, 0.14), night))
        cg.add_color_stop_rgb(1, *_lerp_rgb((0.14, 0.20, 0.18), (0.06, 0.10, 0.11), night))
        cr.set_source(cg)
        cr.move_to(-38 * ls, 0)
        cr.line_to(-25 * ls, -40 * ls)
        cr.line_to(19 * ls, -43 * ls)
        cr.line_to(38 * ls, 0)
        cr.close_path()
        cr.fill()
        wgrad = cairo.LinearGradient(0, -41 * ls, 0, 0)
        wgrad.add_color_stop_rgba(0, 0.74, 0.88, 0.94, 0.82)
        wgrad.add_color_stop_rgba(1, 0.92, 0.97, 0.98, 0.88)
        cr.set_source(wgrad)
        cr.rectangle(-5 * ls, -41 * ls, 8.5 * ls, 41 * ls)
        cr.fill()
        mg = cairo.RadialGradient(-0.5 * ls, -1 * ls, 2 * ls, -0.5 * ls, -1 * ls, 14 * ls)
        mg.add_color_stop_rgba(0, 0.94, 0.98, 1.0, 0.56)
        mg.add_color_stop_rgba(1, 0.86, 0.94, 0.98, 0.0)
        cr.set_source(mg)
        cr.arc(-0.5 * ls, -1 * ls, (12 + math.sin(t * 4) * 2.0) * ls, 0, math.tau)
        cr.fill()

    elif lm.kind == "arch":
        ag = cairo.LinearGradient(-20 * ls, -40 * ls, 20 * ls, 0)
        ag.add_color_stop_rgb(0, *_lerp_rgb((0.38, 0.34, 0.30), (0.16, 0.16, 0.20), night))
        ag.add_color_stop_rgb(1, *_lerp_rgb((0.22, 0.21, 0.22), (0.10, 0.11, 0.15), night))
        cr.set_source(ag)
        cr.move_to(-36 * ls, 0)
        cr.line_to(-25 * ls, -34 * ls)
        cr.line_to(-10 * ls, -40 * ls)
        cr.line_to(14 * ls, -37 * ls)
        cr.line_to(35 * ls, 0)
        cr.line_to(15 * ls, 0)
        cr.arc_negative(0, 0, 15.5 * ls, 0, math.pi)
        cr.close_path()
        cr.fill()

    elif lm.kind == "monoliths":
        stone = _lerp_rgb((0.20, 0.28, 0.30), (0.09, 0.14, 0.18), night)
        cr.set_source_rgb(*stone)
        for mx, mh in ((-18, 29), (0, 40), (18, 25)):
            cr.move_to((mx - 4.5) * ls, 0)
            cr.line_to((mx - 3) * ls, -mh * ls)
            cr.line_to((mx + 3) * ls, (-mh + 2) * ls)
            cr.line_to((mx + 4.5) * ls, 0)
            cr.close_path()
        cr.fill()
        cr.set_source_rgba(0.32, 0.92, 0.78, 0.55 + 0.25 * math.sin(t * 2.6))
        cr.arc(0, -24 * ls, 1.8 * ls, 0, math.tau)
        cr.fill()

    elif lm.kind == "palm_cove":
        cg = cairo.LinearGradient(0, -30 * ls, 0, 0)
        cg.add_color_stop_rgb(0, *_lerp_rgb((0.36, 0.32, 0.27), (0.15, 0.14, 0.17), night))
        cg.add_color_stop_rgb(1, *_lerp_rgb((0.22, 0.20, 0.18), (0.10, 0.10, 0.13), night))
        cr.set_source(cg)
        cr.move_to(-46 * ls, 0)
        cr.line_to(-32 * ls, -29 * ls)
        cr.line_to(-12 * ls, -24 * ls)
        cr.line_to(-2 * ls, -6 * ls)
        cr.line_to(16 * ls, -6 * ls)
        cr.line_to(26 * ls, -22 * ls)
        cr.line_to(46 * ls, 0)
        cr.close_path()
        cr.fill()
        _draw_coastal_palm(cr, -22 * ls, -24 * ls, -14 * ls, -43 * ls, 2.6, ls, night)

    elif lm.kind == "atoll":
        sg = cairo.LinearGradient(0, -14 * ls, 0, 0)
        sg.add_color_stop_rgb(0, *_lerp_rgb((0.68, 0.60, 0.44), (0.28, 0.26, 0.24), night))
        sg.add_color_stop_rgb(1, *_lerp_rgb((0.46, 0.40, 0.30), (0.18, 0.18, 0.18), night))
        cr.set_source(sg)
        cr.move_to(-52 * ls, 0)
        _quad_to(cr, -34 * ls, -13 * ls, -14 * ls, -2 * ls)
        cr.line_to(14 * ls, -2 * ls)
        _quad_to(cr, 32 * ls, -14 * ls, 52 * ls, 0)
        cr.close_path()
        cr.fill()
        _draw_coastal_palm(cr, 28 * ls, -8 * ls, 34 * ls, -30 * ls, 2.3, ls, night)

    cr.restore()
    return True


def draw_harbor_extras(
    cr: cairo.Context,
    x: float,
    water_y: float,
    s: float,
    night: float,
    region_index: int = 0,
) -> None:
    cr.save()
    cr.translate(x + 56 * s, water_y + 2 * s)
    sil_top = (0.14, 0.20, 0.24, 0.78) if region_index >= 3 else (0.16, 0.20, 0.28, 0.74)
    sil_bot = (0.08, 0.12, 0.16, 0.56)
    sg = cairo.LinearGradient(0, -38 * s, 0, 0)
    sg.add_color_stop_rgba(0, *sil_top)
    sg.add_color_stop_rgba(1, *sil_bot)
    cr.set_source(sg)
    # Harbor town gables, stepped warehouse roofs & bell turret instead of plain rectangles
    for bx, bw, bh, roof_t in (
        (0, 18, 22, "gable"),
        (20, 14, 31, "hip"),
        (36, 22, 18, "gable"),
        (60, 16, 25, "stepped"),
    ):
        cr.rectangle(bx * s, -bh * s, bw * s, bh * s)
        if roof_t == "gable":
            cr.move_to((bx - 2) * s, -bh * s)
            cr.line_to((bx + bw * 0.5) * s, -(bh + 8.5) * s)
            cr.line_to((bx + bw + 2) * s, -bh * s)
            cr.close_path()
        elif roof_t == "hip":
            cr.move_to(bx * s, -bh * s)
            cr.line_to((bx + 3) * s, -(bh + 6.5) * s)
            cr.line_to((bx + bw - 3) * s, -(bh + 6.5) * s)
            cr.line_to((bx + bw) * s, -bh * s)
            cr.close_path()
        else:
            cr.rectangle((bx + 2) * s, -(bh + 4.5) * s, (bw - 4) * s, 4.5 * s)
    cr.fill()
    # Harbor timber crane arm
    cr.set_line_width(2.0 * s)
    cr.set_source_rgb(0.32, 0.24, 0.16)
    cr.move_to(-10 * s, -12 * s)
    cr.line_to(-10 * s, -48 * s)
    cr.line_to(12 * s, -42 * s)
    cr.stroke()
    cr.set_line_width(1.0 * s)
    cr.move_to(10 * s, -42 * s)
    cr.line_to(10 * s, -22 * s)
    cr.stroke()
    # Port seawall battlements, anchored harbor masts & weathered olive palm
    if region_index == 0:
        # Distant tall ship masts anchored in outer harbor mist
        cr.set_source_rgba(0.14, 0.18, 0.24, 0.55)
        cr.set_line_width(max(1.0, 1.3 * s))
        for mx_h, mh_h in ((12, 46), (26, 38)):
            cr.move_to(mx_h * s, -16 * s)
            cr.line_to(mx_h * s, (-16 - mh_h) * s)
            cr.move_to((mx_h - 6) * s, (-16 - mh_h * 0.62) * s)
            cr.line_to((mx_h + 6) * s, (-16 - mh_h * 0.62) * s)
        cr.stroke()
        _draw_coastal_palm(cr, 48.0 * s, -19.0 * s, 56.0 * s, -47.0 * s, 2.4, s, night)

    if night > 0.15 or region_index >= 3:
        w_col = (
            (0.40, 0.96, 0.78)
            if region_index == 3
            else ((1.0, 0.50, 0.18) if region_index >= 4 else (1.0, 0.82, 0.34))
        )
        for lx, ly in ((7, -14), (25, -21), (45, -11), (66, -18)):
            wg = cairo.RadialGradient((lx + 1.5) * s, (ly + 2) * s, 0.5 * s, (lx + 1.5) * s, (ly + 2) * s, 7.5 * s)
            wg.add_color_stop_rgba(0, w_col[0], w_col[1], w_col[2], 0.45)
            wg.add_color_stop_rgba(1, w_col[0], w_col[1], w_col[2], 0.0)
            cr.set_source(wg)
            cr.arc((lx + 1.5) * s, (ly + 2) * s, 7.5 * s, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(*w_col)
            cr.rectangle(lx * s, ly * s, 2.8 * s, 3.8 * s)
            cr.fill()
    cr.restore()


def draw_underwater_creatures(
    cr: cairo.Context, engine: PirateEngine, water_y: float, s: float, night: float
) -> None:
    t = engine.state.ocean_time
    for c in engine.ambience.state.creatures:
        if c.depth <= 0.0 and c.kind != "breaching_whale":
            continue
        fade = _life_fade(c.life, c.max_life, fade_in=2.2, fade_out=3.0)
        if fade <= 0.02:
            continue
        cx, cy = engine.world_to_screen(c.dx, c.depth)
        cs = s * c.scale

        if c.kind == "whale_shadow":
            cr.set_source_rgba(0.03, 0.09, 0.18, 0.36 * fade)
            cr.save()
            cr.translate(cx, cy)
            cr.move_to(-28 * cs, 0)
            _quad_to(cr, -10 * cs, -10 * cs, 24 * cs, -3 * cs)
            _quad_to(cr, 32 * cs, 0, 24 * cs, 5 * cs)
            _quad_to(cr, -10 * cs, 8 * cs, -28 * cs, 0)
            # Swept pectoral fin + fluke tail
            cr.line_to(-36 * cs, -7 * cs)
            cr.line_to(-33 * cs, 0)
            cr.line_to(-36 * cs, 7 * cs)
            cr.close_path()
            cr.fill()
            cr.move_to(4 * cs, 2 * cs)
            _quad_to(cr, -4 * cs, 12 * cs, -11 * cs, 10 * cs)
            _quad_to(cr, -3 * cs, 6 * cs, 8 * cs, 2 * cs)
            cr.close_path()
            cr.fill()
            cr.restore()
            if math.sin(c.phase * 0.45) > 0.65:
                cr.set_source_rgba(0.90, 0.97, 1.0, 0.42 * fade)
                cr.arc(cx + 18 * cs, water_y - 10 * cs, 3.2 * cs, 0, math.tau)
                cr.arc(cx + 21 * cs, water_y - 16 * cs, 4.6 * cs, 0, math.tau)
                cr.fill()

        elif c.kind == "breaching_whale":
            arc = math.sin(c.phase * 0.65)
            jump = max(0.0, arc) * 30 * cs
            if jump > 2:
                cr.save()
                cr.translate(cx, water_y - jump)
                cr.rotate(-0.48)
                cr.set_source_rgba(0.18, 0.28, 0.40, 0.92 * fade)
                cr.move_to(-19 * cs, 1 * cs)
                _quad_to(cr, 0, -10 * cs, 19 * cs, -2 * cs)
                _quad_to(cr, 2 * cs, 7 * cs, -19 * cs, 2 * cs)
                # Tail fluke
                cr.line_to(-25 * cs, -5 * cs)
                cr.line_to(-22 * cs, 1.5 * cs)
                cr.line_to(-25 * cs, 7 * cs)
                cr.close_path()
                cr.fill()
                cr.set_source_rgba(0.84, 0.90, 0.96, 0.65 * fade)
                cr.move_to(-10 * cs, 2 * cs)
                _quad_to(cr, 3 * cs, 6 * cs, 14 * cs, 1 * cs)
                cr.stroke()
                cr.restore()

        elif c.kind == "jellyfish":
            pulse = math.sin(t * 2.4 + c.uid) * 1.8 * cs
            rad = cairo.RadialGradient(cx, cy + pulse - 2 * cs, 1 * cs, cx, cy + pulse, 8 * cs)
            rad.add_color_stop_rgba(0, 0.65, 0.96, 1.0, 0.62 * fade)
            rad.add_color_stop_rgba(1, 0.38, 0.72, 1.0, 0.0)
            cr.set_source(rad)
            cr.arc(cx, cy + pulse, 8 * cs, 0, math.tau)
            cr.fill()
            cr.set_source_rgba(0.55, 0.94, 1.0, 0.56 * fade)
            cr.arc(cx, cy + pulse, 4.8 * cs, math.pi, 0)
            cr.fill()
            cr.set_line_width(0.9 * cs)
            for tx in (-2.6, 0, 2.6):
                cr.move_to(cx + tx * cs, cy + pulse)
                _quad_to(cr, cx + (tx + math.sin(t * 2.8 + tx) * 2) * cs, cy + pulse + 4 * cs, cx + tx * cs, cy + pulse + 8 * cs)
            cr.stroke()

        elif c.kind == "manta":
            flap = math.sin(c.phase * 1.1) * 3.4 * cs
            cr.set_source_rgba(0.05, 0.14, 0.24, 0.44 * fade)
            cr.move_to(cx - 12 * cs, cy + flap)
            cr.line_to(cx - 1 * cs, cy - 8 * cs - flap * 0.6)
            _quad_to(cr, cx + 6 * cs, cy - 3 * cs, cx + 11 * cs, cy)
            _quad_to(cr, cx + 6 * cs, cy + 3 * cs, cx - 1 * cs, cy + 8 * cs + flap * 0.6)
            cr.close_path()
            cr.fill()
            # Cephalic horn fins & whip tail
            cr.set_line_width(1.1 * cs)
            cr.move_to(cx - 11 * cs, cy + flap * 0.4)
            cr.line_to(cx - 22 * cs, cy + flap * 0.7)
            cr.move_to(cx + 10 * cs, cy - 2 * cs)
            cr.line_to(cx + 14 * cs, cy - 3.5 * cs)
            cr.move_to(cx + 10 * cs, cy + 2 * cs)
            cr.line_to(cx + 14 * cs, cy + 3.5 * cs)
            cr.stroke()

        elif c.kind == "bait_ball":
            cr.set_source_rgba(0.84, 0.95, 1.0, 0.40 * fade)
            for bi in range(8):
                bx = cx + math.cos(c.phase + bi) * 11 * cs
                by = cy + math.sin(c.phase * 1.3 + bi) * 4.5 * cs
                cr.arc(bx, by, 1.4 * cs, 0, math.tau)
            cr.fill()

        elif c.kind == "hammerhead":
            cr.set_source_rgba(0.06, 0.12, 0.20, 0.48 * fade)
            cr.move_to(cx - 17 * cs, cy)
            _quad_to(cr, cx, cy - 5 * cs, cx + 13 * cs, cy)
            _quad_to(cr, cx, cy + 5 * cs, cx - 17 * cs, cy)
            cr.close_path()
            cr.fill()
            # Hammer head + dorsal fin + forked tail fluke
            cr.rectangle(cx + 11 * cs, cy - 5.5 * cs, 2.8 * cs, 11 * cs)
            cr.fill()
            cr.move_to(cx - 16 * cs, cy)
            cr.line_to(cx - 23 * cs, cy - 6 * cs)
            cr.line_to(cx - 20 * cs, cy)
            cr.line_to(cx - 23 * cs, cy + 5 * cs)
            cr.close_path()
            cr.fill()

        elif c.kind == "abyssal_eye":
            gaze = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(c.phase * 0.6))
            rad = cairo.RadialGradient(cx, cy, 1.5 * cs, cx, cy, 11 * cs)
            rad.add_color_stop_rgba(0, 1.0, 0.36, 0.18, 0.55 * gaze * fade)
            rad.add_color_stop_rgba(1, 0.80, 0.15, 0.12, 0.0)
            cr.set_source(rad)
            cr.arc(cx, cy, 11 * cs, 0, math.tau)
            cr.fill()
            cr.set_source_rgba(0.05, 0.02, 0.04, 0.82 * gaze * fade)
            cr.rectangle(cx - 1.2 * cs, cy - 6 * cs, 2.4 * cs, 12 * cs)
            cr.fill()

        elif c.kind == "pearl_glint":
            glow = (0.45 + 0.45 * math.sin(t * 3.2 + c.uid)) * fade
            rad = cairo.RadialGradient(cx, cy, 1 * cs, cx, cy, 12 * cs)
            rad.add_color_stop_rgba(0, 1.0, 0.96, 0.75, glow * 0.75)
            rad.add_color_stop_rgba(1, 1.0, 0.88, 0.35, 0.0)
            cr.set_source(rad)
            cr.arc(cx, cy, 12 * cs, 0, math.tau)
            cr.fill()
            cr.set_source_rgba(1.0, 0.99, 0.90, glow)
            cr.arc(cx, cy, 3.2 * cs, 0, math.tau)
            cr.fill()

        elif c.kind == "reef_patch":
            # Branching coral antlers, sea anemone & tiny swimming reef fish
            coral_cols = ((-11, (0.94, 0.42, 0.46), 7.5), (0, (0.96, 0.66, 0.28), 9.5), (11, (0.62, 0.44, 0.90), 8.0))
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for ox, col, ch in coral_cols:
                cr.set_source_rgba(col[0], col[1], col[2], 0.44 * fade)
                cr.set_line_width(max(1.2, 1.5 * cs))
                bx = cx + ox * cs
                cr.move_to(bx, cy + 4 * cs)
                cr.line_to(bx, cy - ch * cs)
                cr.move_to(bx, cy - ch * 0.45 * cs)
                cr.line_to(bx - 3.5 * cs, cy - ch * 0.85 * cs)
                cr.move_to(bx, cy - ch * 0.60 * cs)
                cr.line_to(bx + 3.2 * cs, cy - ch * 0.92 * cs)
                cr.stroke()
            # Two tiny darting clownfish/chromis
            cr.set_source_rgba(1.0, 0.78, 0.28, 0.65 * fade)
            for fi in range(2):
                fx = cx + math.sin(c.phase * 1.4 + fi * 2.5) * 9 * cs
                fy = cy - (3.5 + fi * 2.5) * cs
                cr.arc(fx, fy, 1.3 * cs, 0, math.tau)
            cr.fill()


def draw_surface_creatures_and_props(
    cr: cairo.Context, engine: PirateEngine, water_y: float, s: float, night: float
) -> None:
    st = engine.state
    t = st.ocean_time
    storm = st.weather == "storm"

    if st.weather == "tailwind":
        for i in range(5):
            sx = ((t * 140 + i * 240) % (engine.viewport_w + 80)) - 40
            sg = cairo.LinearGradient(sx - 9 * s, water_y, sx + 9 * s, water_y)
            sg.add_color_stop_rgba(0, 0.90, 0.97, 1.0, 0.0)
            sg.add_color_stop_rgba(0.55, 0.94, 0.99, 1.0, 0.26)
            sg.add_color_stop_rgba(1, 0.90, 0.97, 1.0, 0.0)
            cr.set_source(sg)
            cr.set_line_width(max(1.0, 1.5 * s))
            cr.move_to(sx - 8 * s, water_y - 1.0 * s)
            _quad_to(cr, sx + 1.0 * s, water_y - 4.2 * s, sx + 8 * s, water_y - 1.5 * s)
            cr.stroke()
    if st.region_index == 3:
        # Soft elliptical layered sea-fog banks (smooth transform scale so gradient never clips!)
        for fi in range(4):
            fx = ((fi * 360 - t * 11) % (engine.viewport_w + 300)) - 150
            fy = water_y - (4 + (fi % 2) * 5) * s
            fog_r = (56 + (fi % 3) * 16) * s
            cr.save()
            cr.translate(fx, fy)
            cr.scale(1.65, 0.36)
            fgrad = cairo.RadialGradient(0.0, 0.0, 2.0 * s, 0.0, 0.0, fog_r)
            fgrad.add_color_stop_rgba(0, 0.72, 0.88, 0.86, 0.16)
            fgrad.add_color_stop_rgba(0.55, 0.68, 0.84, 0.82, 0.07)
            fgrad.add_color_stop_rgba(1, 0.68, 0.84, 0.82, 0.0)
            cr.set_source(fgrad)
            cr.arc(0.0, 0.0, fog_r, 0.0, math.tau)
            cr.fill()
            cr.restore()

    for c in engine.ambience.state.creatures:
        if c.depth > 0.0 or c.kind == "breaching_whale":
            continue
        fade = _life_fade(c.life, c.max_life, fade_in=2.0, fade_out=2.6)
        if fade <= 0.02:
            continue
        wy = wave_height(st.distance + c.dx, t, storm)
        cx, cy = engine.world_to_screen(c.dx, wy)
        cs = s * c.scale

        if c.kind == "dolphin":
            arc_y = math.sin(c.phase) * 10 * cs
            if arc_y > -2 * cs:
                cr.save()
                cr.translate(cx, cy - arc_y)
                cr.rotate(-math.cos(c.phase) * 0.38)
                cr.set_source_rgba(0.42, 0.66, 0.84, 0.94 * fade)
                cr.move_to(-9 * cs, 1 * cs)
                _quad_to(cr, 0, -7 * cs, 10 * cs, 0)
                _quad_to(cr, 1 * cs, -1 * cs, -9 * cs, 1 * cs)
                cr.close_path()
                cr.fill()
                cr.move_to(-1 * cs, -3 * cs)
                cr.line_to(-3 * cs, -8 * cs)
                cr.line_to(2 * cs, -3 * cs)
                cr.close_path()
                cr.fill()
                cr.restore()

        elif c.kind == "shark":
            cr.set_source_rgba(0.28, 0.34, 0.42, fade)
            cr.move_to(cx - 5 * cs, cy + 2 * cs)
            _quad_to(cr, cx - 1 * cs, cy - 8 * cs, cx + 2 * cs, cy - 9 * cs)
            _quad_to(cr, cx + 2 * cs, cy - 3 * cs, cx + 5 * cs, cy + 2 * cs)
            cr.close_path()
            cr.fill()

        elif c.kind == "flying_fish":
            for fi in range(3):
                fx = cx + fi * 13 * cs
                fy = cy - (5 + abs(math.sin(c.phase + fi)) * 8) * cs
                cr.set_source_rgba(0.74, 0.90, 0.98, fade)
                cr.move_to(fx - 4 * cs, fy)
                _quad_to(cr, fx, fy - 2.2 * cs, fx + 4 * cs, fy)
                _quad_to(cr, fx, fy + 2.2 * cs, fx - 4 * cs, fy)
                cr.close_path()
                cr.fill()
                cr.set_source_rgba(0.88, 0.96, 1.0, 0.72 * fade)
                cr.move_to(fx, fy)
                cr.line_to(fx - 3 * cs, fy - 5 * cs)
                cr.line_to(fx + 2 * cs, fy - 2 * cs)
                cr.close_path()
                cr.fill()

        elif c.kind == "turtle":
            stroke = math.sin(c.phase * 1.4) * 2.2 * cs
            # Dark carapace with emerald hexagon scute highlights + animated flippers
            cr.set_source_rgba(0.16, 0.42, 0.25, fade)
            cr.arc(cx, cy, 5.0 * cs, math.pi, 0)
            cr.fill()
            cr.set_source_rgba(0.28, 0.62, 0.36, 0.85 * fade)
            cr.arc(cx, cy - 1.2 * cs, 3.0 * cs, math.pi, 0)
            cr.fill()
            cr.set_source_rgba(0.38, 0.72, 0.44, fade)
            cr.arc(cx + 5.2 * cs, cy - 1.2 * cs, 1.9 * cs, 0, math.tau)
            cr.fill()
            cr.set_line_width(max(1.0, 1.4 * cs))
            cr.move_to(cx + 2.2 * cs, cy)
            cr.line_to(cx - 1.5 * cs, cy + 3.4 * cs + stroke * 0.45)
            cr.move_to(cx - 2.6 * cs, cy)
            cr.line_to(cx - 5.2 * cs, cy + 2.6 * cs - stroke * 0.35)
            cr.stroke()

        elif c.kind == "octopus":
            peek = max(0.0, math.sin(c.phase)) * 8.5 * cs
            if peek > 0.6:
                cr.set_source_rgba(0.76, 0.34, 0.46, fade)
                cr.arc(cx, cy - peek * 0.35, 3.4 * cs, math.pi, 0)
                cr.fill()
                cr.set_line_width(max(1.1, 2.0 * cs))
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                for ox in (-3.2, 0.0, 3.2):
                    wiggle = math.sin(t * 2.6 + ox) * 2.6 * cs
                    cr.move_to(cx + ox * 0.5 * cs, cy + 2 * cs)
                    _quad_to(cr, cx + ox * cs + wiggle, cy - peek * 0.5, cx + ox * cs - wiggle * 0.4, cy - peek * 0.95)
                cr.stroke()
                cr.set_source_rgba(0.98, 0.88, 0.38, fade)
                cr.arc(cx - 1.2 * cs, cy - peek * 0.45, 0.8 * cs, 0, math.tau)
                cr.arc(cx + 1.2 * cs, cy - peek * 0.45, 0.8 * cs, 0, math.tau)
                cr.fill()

        elif c.kind == "narwhal":
            cr.set_source_rgba(0.46, 0.56, 0.68, fade)
            cr.arc(cx, cy + 1 * cs, 7 * cs, math.pi, 0)
            cr.fill()
            cr.set_source_rgba(0.96, 0.94, 0.82, fade)
            cr.set_line_width(1.6 * cs)
            cr.move_to(cx - 4 * cs, cy - 3 * cs)
            cr.line_to(cx - 18 * cs, cy - 9 * cs)
            cr.stroke()

        elif c.kind == "pelican":
            dive = math.sin(c.phase * 0.55) * 6.5 * cs
            py = water_y - 20 * cs + dive
            flap = math.sin(c.phase * 1.35) * 2.4 * cs
            cr.set_source_rgba(0.95, 0.95, 0.97, fade)
            cr.set_line_width(max(1.1, 1.5 * cs))
            cr.move_to(cx - 7 * cs, py - flap)
            _quad_to(cr, cx - 2 * cs, py - 3.5 * cs, cx, py)
            _quad_to(cr, cx + 2 * cs, py - 3.5 * cs, cx + 7 * cs, py - flap)
            cr.stroke()
            # Characteristic curved amber pelican bill
            cr.set_source_rgba(0.95, 0.72, 0.24, fade)
            cr.move_to(cx + 2 * cs, py - 0.5 * cs)
            cr.line_to(cx + 7.5 * cs, py + 1.2 * cs)
            _quad_to(cr, cx + 4.5 * cs, py + 3.0 * cs, cx + 2 * cs, py + 1.0 * cs)
            cr.close_path()
            cr.fill()

        elif c.kind == "crab_plank":
            cr.set_source_rgba(0.52, 0.34, 0.18, fade)
            cr.rectangle(cx - 8 * cs, cy - 2 * cs, 16 * cs, 3.2 * cs)
            cr.fill()
            cr.set_source_rgba(0.94, 0.38, 0.18, fade)
            cr.arc(cx, cy - 4.2 * cs, 3.0 * cs, 0, math.tau)
            cr.fill()
            cr.set_line_width(1.2 * cs)
            cr.move_to(cx - 2.5 * cs, cy - 5 * cs)
            cr.line_to(cx - 4.5 * cs, cy - 8 * cs)
            cr.move_to(cx + 2.5 * cs, cy - 5 * cs)
            cr.line_to(cx + 4.5 * cs, cy - 8 * cs)
            cr.stroke()

    for p in engine.ambience.state.props:
        wy = wave_height(st.distance + p.dx, t, storm)
        px, py = engine.world_to_screen(p.dx, p.dy)
        if p.kind not in ("crew_cheer", "shanty_note"):
            py = water_y + wy * s
        alpha = max(0.0, min(1.0, p.life / max(0.1, p.max_life)))
        fade = _life_fade(p.life, p.max_life, fade_in=1.8, fade_out=2.6)

        if p.kind == "kelp":
            cr.set_source_rgba(0.14, 0.46, 0.28, 0.65 * fade)
            cr.set_line_width(2.0 * s)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for ki in (-5, 0, 5):
                sway = math.sin(t * 1.6 + ki + p.seed) * 3 * s
                cr.move_to(px + ki * s, py + 4 * s)
                _quad_to(cr, px + ki * s + sway, py, px + ki * s - sway * 0.5, py - 3 * s)
            cr.stroke()
        elif p.kind == "buoy":
            cr.set_source_rgba(0.84, 0.24, 0.20, fade)
            cr.move_to(px - 4 * s, py + 2 * s)
            cr.line_to(px, py - 10 * s)
            cr.line_to(px + 4 * s, py + 2 * s)
            cr.close_path()
            cr.fill()
            pulse = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 2.2 + p.seed))
            cr.set_source_rgba(1.0, 0.88, 0.35, pulse * fade)
            cr.arc(px, py - 11 * s, 2.0 * s, 0, math.tau)
            cr.fill()
        elif p.kind == "fishing_skiff":
            cr.set_source_rgba(0.30, 0.20, 0.14, 0.80 * fade)
            cr.move_to(px - 10 * s, py - 3 * s)
            cr.line_to(px + 10 * s, py - 3 * s)
            cr.line_to(px + 7 * s, py + 2 * s)
            cr.line_to(px - 7 * s, py + 2 * s)
            cr.close_path()
            cr.fill()
            cr.set_source_rgba(0.88, 0.85, 0.78, 0.72 * fade)
            cr.move_to(px - 2 * s, py - 3 * s)
            cr.line_to(px - 2 * s, py - 13 * s)
            cr.line_to(px + 6 * s, py - 4 * s)
            cr.close_path()
            cr.fill()
            if night > 0.2:
                cr.set_source_rgba(1.0, 0.82, 0.32, fade)
                cr.arc(px + 7 * s, py - 5 * s, 1.8 * s, 0, math.tau)
                cr.fill()
        elif p.kind == "wreck_debris":
            cr.save()
            cr.translate(px, py)
            cr.rotate(0.18 * math.sin(t + p.seed))
            cr.set_source_rgba(0.42, 0.26, 0.14, alpha * 0.85)
            cr.rectangle(-7 * s, -1.5 * s, 14 * s, 3 * s)
            cr.fill()
            cr.restore()
        elif p.kind == "candle_raft":
            cr.set_source_rgba(0.48, 0.32, 0.18, fade)
            cr.rectangle(px - 5 * s, py - 1.5 * s, 10 * s, 2.5 * s)
            cr.fill()
            cr.set_source_rgba(1.0, 0.84, 0.32, 0.30 * fade)
            cr.arc(px, py - 4.5 * s, 6 * s, 0, math.tau)
            cr.fill()
            cr.set_source_rgba(1.0, 0.88, 0.42, 0.90 * fade)
            cr.arc(px, py - 4.5 * s, 2.0 * s, 0, math.tau)
            cr.fill()
        elif p.kind == "shanty_note":
            cr.set_source_rgba(1.0, 0.94, 0.65, alpha)
            cr.arc(px, py, 2.2 * s, 0, math.tau)
            cr.fill()
            cr.set_line_width(1.2 * s)
            cr.move_to(px + 1.8 * s, py)
            cr.line_to(px + 1.8 * s, py - 7 * s)
            cr.line_to(px + 5.5 * s, py - 5 * s)
            cr.stroke()
        elif p.kind == "crew_cheer":
            continue

    for h in engine.ambience.state.harpoons:
        sx, sy = engine.world_to_screen(st.player_dx + 6.0, st.player_dy - 4.0)
        tx, ty = engine.world_to_screen(h.target_dx, h.target_dy)
        cr.set_source_rgba(0.92, 0.85, 0.68, min(1.0, h.timer * 2.0))
        cr.set_line_width(1.5 * s)
        cr.move_to(sx, sy)
        cr.line_to(tx, ty)
        cr.stroke()


def draw_crisp_crew_cheers(
    cr: cairo.Context, engine: PirateEngine, s: float
) -> None:
    """Draw crew speech cheers cleanly on the high-res overlay layer."""
    st = engine.state
    cr.select_font_face("Sans", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_BOLD)
    cr.set_font_size(max(10.0, 10.5 * s))
    for p in engine.ambience.state.props:
        if p.kind != "crew_cheer":
            continue
        px, py = engine.world_to_screen(st.player_dx + p.dx, st.player_dy + p.dy)
        alpha = max(0.0, min(1.0, p.life / max(0.1, p.max_life)))
        cr.set_source_rgba(0.0, 0.0, 0.0, alpha * 0.55)
        cr.move_to(px + 1, py + 1)
        cr.show_text(p.text)
        cr.set_source_rgba(0.98, 0.98, 1.0, alpha * 0.92)
        cr.move_to(px, py)
        cr.show_text(p.text)


def draw_ship_living_details(
    cr: cairo.Context,
    ship_x: float,
    ship_y: float,
    s: float,
    angle: float,
    engine: PirateEngine,
    night: float,
) -> None:
    """Draw deck life and the toggleable Pirate Kite."""
    st = engine.state
    up = st.upgrades
    t = st.ocean_time
    sclass = ship_class_name(st.level)
    ps = s * 0.50 * {"Sloop": 1.0, "Brigantine": 1.08, "Galleon": 1.16, "Dreadnought": 1.24}[sclass]
    hp_ratio = st.hp / max(1.0, engine.effective_max_hp())

    # Towed Rowboat behind stern (at sea)
    if st.phase != "port":
        rx = ship_x - 56 * ps
        ry = ship_y + 4 * ps + math.sin(t * 2.2) * 2.0 * ps
        cr.set_source_rgba(0.28, 0.22, 0.16, 0.72)
        cr.set_line_width(1.0 * ps)
        cr.move_to(ship_x - 32 * ps, ship_y - 2 * ps)
        _quad_to(cr, ship_x - 44 * ps, ship_y + 6 * ps, rx + 8 * ps, ry)
        cr.stroke()
        cr.set_source_rgb(0.46, 0.28, 0.14)
        cr.move_to(rx - 9 * ps, ry - 2 * ps)
        cr.line_to(rx + 9 * ps, ry - 2 * ps)
        cr.line_to(rx + 6 * ps, ry + 3 * ps)
        cr.line_to(rx - 6 * ps, ry + 3 * ps)
        cr.close_path()
        cr.fill()

    # Smoothly Animated Toggleable Pirate Kite (flies out / reels back cleanly)
    if st.kite_deploy > 0.01:
        d = max(0.0, min(1.0, st.kite_deploy))
        ease = d * d * (3.0 - 2.0 * d)
        wind_pull = 1.32 if (st.weather == "tailwind" or st.boost_timer > 0) else 1.0
        anchor_x = ship_x - 6 * ps
        anchor_y = ship_y - 24 * ps
        kx_full = ship_x - (56 * wind_pull + math.sin(t * 1.3) * 6) * ps
        ky_full = ship_y - (74 + math.cos(t * 1.8) * 7) * ps
        kx = _lerp(anchor_x, kx_full, ease)
        ky = _lerp(anchor_y - 12 * ps, ky_full, ease)
        k_scale = ps * (0.45 + 0.55 * ease)

        cr.set_source_rgba(0.95, 0.92, 0.84, 0.45 + 0.20 * ease)
        cr.set_line_width(1.0 * ps)
        cr.move_to(ship_x - 16 * ps, ship_y - 14 * ps)
        _quad_to(cr, (ship_x + kx) * 0.5, _lerp(anchor_y, ky + 28 * ps, ease), kx, ky)
        cr.stroke()

        cr.save()
        cr.translate(kx, ky)
        cr.rotate((-0.34 + math.sin(t * 2.2) * 0.10) * ease)
        # Weathered crimson & antique parchment Corsair Signal Kite
        cr.set_source_rgb(0.46, 0.12, 0.12)
        cr.move_to(0, -10.5 * k_scale)
        cr.line_to(0, 0)
        cr.line_to(-7.2 * k_scale, 0)
        cr.close_path()
        cr.fill()
        cr.set_source_rgb(0.84, 0.75, 0.56)
        cr.move_to(0, -10.5 * k_scale)
        cr.line_to(7.2 * k_scale, 0)
        cr.line_to(0, 0)
        cr.close_path()
        cr.fill()
        cr.set_source_rgb(0.14, 0.14, 0.16)
        cr.move_to(-7.2 * k_scale, 0)
        cr.line_to(0, 0)
        cr.line_to(0, 12.0 * k_scale)
        cr.close_path()
        cr.fill()
        cr.set_source_rgb(0.46, 0.12, 0.12)
        cr.move_to(7.2 * k_scale, 0)
        cr.line_to(0, 12.0 * k_scale)
        cr.line_to(0, 0)
        cr.close_path()
        cr.fill()
        # Charcoal ink outline & cross spars
        cr.set_source_rgba(0.10, 0.08, 0.07, 0.86)
        cr.set_line_width(max(0.8, 1.0 * ps))
        cr.move_to(0, -10.5 * k_scale)
        cr.line_to(7.2 * k_scale, 0)
        cr.line_to(0, 12.0 * k_scale)
        cr.line_to(-7.2 * k_scale, 0)
        cr.close_path()
        cr.stroke()
        cr.move_to(0, -10.5 * k_scale)
        cr.line_to(0, 12.0 * k_scale)
        cr.move_to(-7.2 * k_scale, 0)
        cr.line_to(7.2 * k_scale, 0)
        cr.stroke()
        # Flowing gold-tassel pennant streamer
        tail_s = k_scale * (0.35 + 0.65 * ease)
        cr.set_source_rgba(0.82, 0.64, 0.24, 0.85)
        cr.set_line_width(max(1.0, 1.3 * ps))
        tx = -17 * tail_s
        ty = 24 * tail_s
        cr.move_to(0, 12.0 * k_scale)
        _quad_to(cr, -8 * tail_s, 18 * tail_s + math.sin(t * 5.0) * 3.8 * tail_s, tx, ty)
        cr.stroke()
        cr.restore()

    # Trailing Fishing Line & Bobber
    if st.phase != "port":
        lift = 14 * ps if engine.ambience.state.fish_catch_anim > 0.0 else 0.0
        cr.set_source_rgba(0.85, 0.88, 0.92, 0.55)
        cr.set_line_width(0.9 * ps)
        cr.move_to(ship_x - 28 * ps, ship_y - 9 * ps)
        cr.line_to(ship_x - 39 * ps, ship_y + 4 * ps - lift)
        cr.stroke()
        cr.set_source_rgb(0.95, 0.30, 0.26)
        cr.arc(ship_x - 39 * ps, ship_y + 4 * ps - lift, 1.8 * ps, 0, math.tau)
        cr.fill()
        if lift > 0:
            cr.set_source_rgb(0.76, 0.92, 0.98)
            cr.arc(ship_x - 39 * ps, ship_y + 8 * ps - lift, 2.5 * ps, 0, math.tau)
            cr.fill()

    cr.save()
    cr.translate(ship_x, ship_y)
    cr.rotate(angle)

    # Ship's Cat on stern rail
    cat_y = -15.5 * ps
    cr.set_source_rgb(0.10, 0.10, 0.12)
    cr.arc(-28 * ps, cat_y, 2.0 * ps, 0, math.tau)
    cr.fill()
    if st.weather == "storm":
        cr.set_line_width(1.2 * ps)
        cr.move_to(-30 * ps, cat_y)
        cr.line_to(-32 * ps, cat_y - 4 * ps)
        cr.stroke()

    # Ship's Parrot on mainmast yardarm
    flap = math.sin(t * 18.0) * 2.5 * ps if st.muzzle_flash > 0 else 0.0
    cr.set_source_rgb(0.95, 0.24, 0.20)
    cr.arc(4 * ps, -46 * ps - flap, 2.0 * ps, 0, math.tau)
    cr.fill()
    cr.set_source_rgb(1.0, 0.84, 0.22)
    cr.arc(5.5 * ps, -46.5 * ps - flap, 0.9 * ps, 0, math.tau)
    cr.fill()

    # Crow's Nest Climber / Night Watch
    lookout_y = -52 * ps if math.sin(t * 0.4) > 0 else -32 * ps
    cr.set_source_rgb(0.16, 0.18, 0.24)
    cr.rectangle(-1.5 * ps, lookout_y, 3 * ps, 4 * ps)
    cr.fill()
    if night > 0.25:
        cr.set_source_rgba(1.0, 0.86, 0.38, night * 0.85)
        cr.arc(26 * ps, -12 * ps, 3.0 * ps, 0, math.tau)
        cr.fill()

    # Swaying Bowsprit Lantern
    if night > 0.15:
        cr.set_source_rgba(1.0, 0.84, 0.35, night * 0.40)
        cr.arc(43 * ps, -15 * ps, 5.5 * ps, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(1.0, 0.90, 0.45)
        cr.arc(43 * ps, -15 * ps, 1.8 * ps, 0, math.tau)
        cr.fill()

    # Bilge Water Pump (< 50% HP) & Smoke (< 35% HP)
    if hp_ratio < 0.50 and st.phase != "sunk":
        arc_x = (math.sin(t * 6.0) * 0.5 + 0.5) * 12 * ps
        cr.set_source_rgba(0.68, 0.90, 1.0, 0.72)
        cr.arc(arc_x, -6 * ps + arc_x * 0.5, 2.2 * ps, 0, math.tau)
        cr.fill()
    if hp_ratio < 0.35 and st.phase != "sunk":
        for si in range(3):
            sy = (-20 - ((t * 16 + si * 10) % 24)) * ps
            cr.set_source_rgba(0.24, 0.24, 0.28, 0.45)
            cr.arc((-4 + si * 5) * ps, sy, (3.2 + si) * ps, 0, math.tau)
            cr.fill()

    # St. Elmo's Fire during storms
    if st.weather == "storm":
        spark_a = 0.45 + 0.45 * math.sin(t * 20.0)
        cr.set_source_rgba(0.55, 0.88, 1.0, spark_a)
        cr.arc(-1 * ps, -64 * ps, 3.2 * ps, 0, math.tau)
        cr.fill()

    cr.restore()
