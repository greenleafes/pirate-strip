"""Detailed Puzzle-Pirates-inspired ship and exotic vessel illustrations."""

from __future__ import annotations

import math
from typing import Optional, Tuple

import cairo

from .models import (
    EnemyShip,
    LIVERY_PALETTE,
    STARTER_SHIPS,
    ShipLivery,
    ship_class_name,
)


def palette_rgb(idx: int) -> Tuple[float, float, float]:
    """Resolve a LIVERY_PALETTE index safely to an (r, g, b) tuple."""
    return LIVERY_PALETTE[idx % len(LIVERY_PALETTE)][1]


def draw_emblem_glyph(
    cr: cairo.Context,
    cx: float,
    cy: float,
    r: float,
    emblem: str,
    col: Tuple[float, float, float],
) -> None:
    """Draw a crisp heraldic emblem icon centered at (cx, cy) with radius r."""
    if emblem == "none" or r <= 0.4:
        return
    cr.save()
    cr.set_source_rgb(*col)
    if emblem == "skull":
        # Crossed bones behind skull
        cr.set_line_width(max(1.0, r * 0.28))
        cr.move_to(cx - r * 0.92, cy + r * 0.68)
        cr.line_to(cx + r * 0.92, cy - r * 0.56)
        cr.move_to(cx - r * 0.92, cy - r * 0.56)
        cr.line_to(cx + r * 0.92, cy + r * 0.68)
        cr.stroke()
        cr.arc(cx, cy - r * 0.12, r * 0.62, 0, math.tau)
        cr.fill()
        cr.rectangle(cx - r * 0.34, cy + r * 0.28, r * 0.68, r * 0.42)
        cr.fill()
        cr.set_source_rgb(0.08, 0.08, 0.10)
        cr.arc(cx - r * 0.22, cy - r * 0.12, r * 0.15, 0, math.tau)
        cr.arc(cx + r * 0.22, cy - r * 0.12, r * 0.15, 0, math.tau)
        cr.fill()
    elif emblem == "dragon":
        cr.move_to(cx - r * 0.9, cy + r * 0.3)
        cr.line_to(cx - r * 0.25, cy - r * 0.85)
        cr.line_to(cx + r * 0.20, cy - r * 0.25)
        cr.line_to(cx + r * 0.92, cy - r * 0.55)
        cr.line_to(cx + r * 0.48, cy + r * 0.15)
        cr.line_to(cx + r * 0.78, cy + r * 0.75)
        cr.line_to(cx - r * 0.25, cy + r * 0.42)
        cr.close_path()
        cr.fill()
    elif emblem == "turtle":
        cr.arc(cx, cy + r * 0.10, r * 0.68, math.pi, 0)
        cr.close_path()
        cr.fill()
        cr.arc(cx + r * 0.76, cy + r * 0.02, r * 0.26, 0, math.tau)
        cr.fill()
        cr.set_line_width(max(1.0, r * 0.24))
        for sx in (-0.42, 0.0, 0.42):
            cr.move_to(cx + r * sx, cy - r * 0.52)
            cr.line_to(cx + r * sx, cy - r * 0.92)
        cr.stroke()
    elif emblem == "anchor":
        cr.set_line_width(max(1.1, r * 0.24))
        cr.arc(cx, cy - r * 0.58, r * 0.22, 0, math.tau)
        cr.stroke()
        cr.move_to(cx, cy - r * 0.36)
        cr.line_to(cx, cy + r * 0.78)
        cr.move_to(cx - r * 0.52, cy - r * 0.10)
        cr.line_to(cx + r * 0.52, cy - r * 0.10)
        cr.stroke()
        cr.arc(cx, cy + r * 0.22, r * 0.62, 0.15 * math.pi, 0.85 * math.pi)
        cr.stroke()
    elif emblem == "trident":
        cr.set_line_width(max(1.1, r * 0.22))
        cr.move_to(cx, cy + r * 0.82)
        cr.line_to(cx, cy - r * 0.82)
        cr.move_to(cx - r * 0.52, cy - r * 0.62)
        cr.line_to(cx - r * 0.52, cy - r * 0.05)
        cr.line_to(cx + r * 0.52, cy - r * 0.05)
        cr.line_to(cx + r * 0.52, cy - r * 0.62)
        cr.stroke()
    elif emblem == "kraken":
        cr.arc(cx, cy - r * 0.30, r * 0.48, 0, math.tau)
        cr.fill()
        cr.set_line_width(max(1.0, r * 0.20))
        for tx in (-0.65, -0.22, 0.22, 0.65):
            cr.move_to(cx + r * tx * 0.55, cy + r * 0.05)
            _quad_to(cr, cx + r * tx * 1.15, cy + r * 0.45, cx + r * tx * 0.85, cy + r * 0.85)
        cr.stroke()
    elif emblem == "crown":
        cr.move_to(cx - r * 0.80, cy + r * 0.55)
        cr.line_to(cx - r * 0.85, cy - r * 0.35)
        cr.line_to(cx - r * 0.35, cy + r * 0.10)
        cr.line_to(cx, cy - r * 0.62)
        cr.line_to(cx + r * 0.35, cy + r * 0.10)
        cr.line_to(cx + r * 0.85, cy - r * 0.35)
        cr.line_to(cx + r * 0.80, cy + r * 0.55)
        cr.close_path()
        cr.fill()
    cr.restore()


def draw_livery_flag(
    cr: cairo.Context,
    anchor_x: float,
    anchor_y: float,
    flag_w: float,
    flag_h: float,
    livery: ShipLivery,
    t: float = 0.0,
    flutter: float = 1.0,
    reverse_x: bool = True,
    night: float = 0.0,
) -> None:
    """Draw a customized rippling flag (Heraldry layers + optional 12x8 pixel grid)."""
    bg = _lerp_rgb(palette_rgb(livery.flag_bg), (0.07, 0.10, 0.16), night * 0.45)
    fg = _lerp_rgb(palette_rgb(livery.flag_fg), (0.14, 0.18, 0.26), night * 0.40)
    emb = _lerp_rgb(palette_rgb(livery.flag_emblem_col), (0.55, 0.62, 0.74), night * 0.35)

    def fx(u: float) -> float:
        return anchor_x + (-u if reverse_x else u) * flag_w

    def fy(u: float, v: float) -> float:
        wave = math.sin(t * 7.0 - u * 4.2) * (1.8 * flutter * u)
        return anchor_y + v * flag_h + wave

    shape = livery.flag_shape
    cr.save()
    cr.new_path()
    cr.move_to(fx(0.0), fy(0.0, 0.0))
    for u in (0.25, 0.5, 0.75):
        cr.line_to(fx(u), fy(u, 0.0))
    if shape == "pennant":
        cr.line_to(fx(1.0), fy(1.0, 0.50))
    elif shape == "swallowtail":
        cr.line_to(fx(1.0), fy(1.0, 0.02))
        cr.line_to(fx(0.74), fy(0.74, 0.50))
        cr.line_to(fx(1.0), fy(1.0, 0.98))
    elif shape == "banner":
        cr.line_to(fx(0.82), fy(0.82, 0.02))
        cr.line_to(fx(1.0), fy(1.0, 0.50))
        cr.line_to(fx(0.82), fy(0.82, 0.98))
    else:
        cr.line_to(fx(1.0), fy(1.0, 0.0))
        cr.line_to(fx(1.0), fy(1.0, 1.0))
    for u in (0.75, 0.5, 0.25, 0.0):
        cr.line_to(fx(u), fy(u, 1.0))
    cr.close_path()

    # Clip to flag shape and paint pattern / field
    cr.save()
    cr.clip_preserve()
    cr.set_source_rgb(*bg)
    cr.fill()

    def fill_uv_quad(u0: float, v0: float, u1: float, v1: float, rgb: Tuple[float, float, float]) -> None:
        cr.set_source_rgb(*rgb)
        cr.new_path()
        cr.move_to(fx(u0), fy(u0, v0))
        cr.line_to(fx(u1), fy(u1, v0))
        cr.line_to(fx(u1), fy(u1, v1))
        cr.line_to(fx(u0), fy(u0, v1))
        cr.close_path()
        cr.fill()

    pat = livery.flag_pattern
    if pat == "hsplit":
        fill_uv_quad(0.0, 0.5, 1.0, 1.0, fg)
    elif pat == "vsplit":
        fill_uv_quad(0.5, 0.0, 1.0, 1.0, fg)
    elif pat == "quarters":
        fill_uv_quad(0.0, 0.0, 0.5, 0.5, fg)
        fill_uv_quad(0.5, 0.5, 1.0, 1.0, fg)
    elif pat == "cross":
        fill_uv_quad(0.0, 0.36, 1.0, 0.64, fg)
        fill_uv_quad(0.32, 0.0, 0.54, 1.0, fg)
    elif pat == "stripes":
        for si in range(0, 5, 2):
            fill_uv_quad(0.0, si / 5.0, 1.0, (si + 1) / 5.0, fg)

    if livery.flag_use_pixels and livery.flag_pixels:
        rows = len(livery.flag_pixels)
        cols = len(livery.flag_pixels[0]) if rows > 0 else 12
        for r_idx, row_vals in enumerate(livery.flag_pixels):
            v0 = r_idx / max(1, rows)
            v1 = (r_idx + 1) / max(1, rows)
            for c_idx, pid in enumerate(row_vals):
                if 0 <= pid < len(LIVERY_PALETTE):
                    u0 = c_idx / max(1, cols)
                    u1 = (c_idx + 1) / max(1, cols)
                    pcol = _lerp_rgb(palette_rgb(pid), (0.25, 0.30, 0.40), night * 0.35)
                    fill_uv_quad(u0, v0, u1, v1, pcol)
    else:
        eu = 0.34 if shape == "pennant" else 0.44
        er = min(flag_w, flag_h) * (0.25 if shape == "pennant" else 0.34)
        draw_emblem_glyph(cr, fx(eu), fy(eu, 0.50), er, livery.flag_emblem, emb)

    cr.restore()  # unclip

    # Outer dark ink outline & halyard hoops
    cr.set_source_rgba(0.08, 0.06, 0.08, 0.88)
    cr.set_line_width(max(0.9, min(flag_h * 0.09, 1.6)))
    cr.stroke()
    cr.restore()


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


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


def _draw_wake(cr: cairo.Context, ps: float, t: float, moving: bool = True) -> None:
    """Layered aqua-to-foam bow cutwater spray, droplets, and trailing bubbly wake."""
    if not moving:
        rip = math.sin(t * 2.2) * 0.8 * ps
        cr.set_source_rgba(0.86, 0.96, 1.0, 0.28)
        cr.set_line_width(max(0.8, 1.1 * ps))
        cr.move_to(-32 * ps, 6 * ps + rip * 0.4)
        _quad_to(cr, 0.0, 6.8 * ps - rip, 26 * ps, 6 * ps + rip * 0.4)
        cr.stroke()
        return

    bob = math.sin(t * 4.4) * 1.25 * ps
    sway = math.cos(t * 3.3) * 1.45 * ps
    # Soft outer aqua wash extending further behind stern
    cr.set_source_rgba(0.42, 0.86, 0.96, 0.34)
    cr.move_to(22 * ps, 5.2 * ps)
    _quad_to(cr, 35 * ps, -0.5 * ps + bob, 40 * ps, 8.2 * ps)
    cr.line_to(-40 * ps, 8.8 * ps)
    _quad_to(cr, -54 * ps, 7.6 * ps + sway * 0.35, -66 * ps, 5.4 * ps - sway * 0.45)
    cr.line_to(-26 * ps, 5.5 * ps)
    cr.close_path()
    cr.fill()

    # Crisp whitewash bow curl & wake ribbon
    cr.set_source_rgba(0.95, 0.99, 1.0, 0.74)
    cr.move_to(19 * ps, 5.5 * ps)
    _quad_to(cr, 31 * ps, 0.6 * ps + bob * 0.75, 35 * ps, 7.2 * ps)
    cr.line_to(-30 * ps, 7.2 * ps)
    _quad_to(cr, -43 * ps, 6.8 * ps, -52 * ps, 5.8 * ps + sway * 0.35)
    cr.line_to(-24 * ps, 5.8 * ps)
    cr.close_path()
    cr.fill()

    # Cutwater bow-spray droplets leaping off the stem
    cr.set_source_rgba(0.96, 1.0, 1.0, 0.76)
    for si in range(4):
        ph = (t * 2.8 + si * 0.25) % 1.0
        sx = (31.0 - ph * 11.0 + si * 1.1) * ps
        sy = (4.2 - math.sin(ph * math.pi) * (4.4 + si * 0.6)) * ps
        cr.arc(sx, sy, max(0.7, (1.35 - ph * 0.65) * ps), 0, math.tau)
        cr.fill()

    # Dissolving trailing seafoam bubbles astern
    cr.set_source_rgba(0.88, 0.98, 1.0, 0.55)
    for bi in range(5):
        ph = (t * 1.9 + bi * 0.21) % 1.0
        bx = (-32.0 - ph * 36.0) * ps
        by = (6.0 + math.sin(t * 3.0 + bi * 1.7) * 1.4) * ps
        cr.arc(bx, by, max(0.6, (1.5 - ph * 0.9) * ps), 0, math.tau)
        cr.fill()


def _draw_ratlines(
    cr: cairo.Context,
    mx: float,
    base_y: float,
    top_y: float,
    half_w: float,
    ps: float,
    ink_col: Tuple[float, float, float, float],
) -> None:
    """Diagonal shrouds with horizontal ratline ladder rungs."""
    cr.set_source_rgba(*ink_col)
    cr.set_line_width(max(0.8, 0.9 * ps))
    cr.move_to(mx, top_y)
    cr.line_to(mx - half_w, base_y)
    cr.move_to(mx, top_y)
    cr.line_to(mx + half_w * 0.8, base_y)
    cr.stroke()

    rungs = 5
    cr.set_line_width(max(0.7, 0.75 * ps))
    for i in range(1, rungs):
        frac = i / rungs
        ry = _lerp(base_y, top_y, frac)
        lw = half_w * (1.0 - frac * 0.82)
        rw = half_w * 0.8 * (1.0 - frac * 0.82)
        cr.move_to(mx - lw, ry)
        cr.line_to(mx + rw, ry)
    cr.stroke()


def _draw_square_sail(
    cr: cairo.Context,
    mx: float,
    sail_top: float,
    sail_bot: float,
    sail_w: float,
    billow: float,
    top_rgb: Tuple[float, float, float],
    bot_rgb: Tuple[float, float, float],
    stripe_rgb: Tuple[float, float, float] | None,
    ps: float,
    tattered: bool = False,
    ink_rgb: Tuple[float, float, float] = (0.10, 0.08, 0.10),
    pattern: str = "band",
    emblem: str = "none",
    flutter_phase: float = 0.0,
) -> None:
    """Puzzle-Pirates style square sail with elastic wind billow, seams, heraldry & yardarm."""
    sgrad = cairo.LinearGradient(mx - sail_w * 0.85, sail_top, mx + billow * 0.65, sail_bot)
    lit_hi = _lerp_rgb(top_rgb, (1.0, 0.96, 0.86), 0.24)
    mid_cloth = _lerp_rgb(top_rgb, bot_rgb, 0.42)
    shadow_edge = (bot_rgb[0] * 0.72, bot_rgb[1] * 0.70, bot_rgb[2] * 0.74)
    sgrad.add_color_stop_rgb(0.0, *shadow_edge)
    sgrad.add_color_stop_rgb(0.32, *top_rgb)
    sgrad.add_color_stop_rgb(0.68, *lit_hi)
    sgrad.add_color_stop_rgb(1.0, *mid_cloth)

    mid_y = (sail_top + sail_bot) * 0.5
    clew_rip = math.sin(flutter_phase) * 1.1 * ps
    cr.new_path()
    cr.move_to(mx, sail_top)
    _quad_to(cr, mx + billow * 1.48, mid_y, mx + 1 * ps + clew_rip * 0.35, sail_bot)
    if tattered:
        cr.line_to(mx - sail_w * 0.32, sail_bot - 3.5 * ps + clew_rip * 0.4)
        cr.line_to(mx - sail_w * 0.56, sail_bot + 1.2 * ps - clew_rip * 0.3)
        cr.line_to(mx - sail_w * 0.78, sail_bot - 2.6 * ps + clew_rip * 0.3)
    else:
        _quad_to(
            cr,
            mx - sail_w * 0.48,
            sail_bot - 0.8 * ps + clew_rip,
            mx - sail_w,
            sail_bot + 0.8 * ps - clew_rip * 0.25,
        )
    if tattered:
        cr.line_to(mx - sail_w, sail_bot + 0.8 * ps)
    _quad_to(cr, mx - sail_w + billow * 0.96, mid_y, mx - sail_w * 0.92, sail_top)
    cr.close_path()

    cr.set_source(sgrad)
    cr.fill_preserve()

    # Ink contour
    cr.set_source_rgba(ink_rgb[0], ink_rgb[1], ink_rgb[2], 0.82)
    cr.set_line_width(max(0.9, 1.05 * ps))
    cr.stroke()

    # Vertical canvas seams
    cr.set_source_rgba(ink_rgb[0], ink_rgb[1], ink_rgb[2], 0.22)
    cr.set_line_width(max(0.6, 0.7 * ps))
    for frac in (0.33, 0.66):
        sx = mx - sail_w * frac
        cr.move_to(sx, sail_top + 1 * ps)
        _quad_to(cr, sx + billow * 0.95, mid_y, sx, sail_bot - 0.5 * ps)
    cr.stroke()

    # Heraldic sail pattern / trim / emblem
    if stripe_rgb is not None and pattern != "seams":
        cr.set_source_rgb(*stripe_rgb)
        if pattern == "stripes":
            cr.set_line_width(max(1.3, 2.0 * ps))
            for frac in (0.28, 0.68):
                sx = mx - sail_w * frac
                cr.move_to(sx, sail_top + 1.2 * ps)
                _quad_to(cr, sx + billow * 0.92, mid_y, sx, sail_bot - 1.0 * ps)
            cr.stroke()
        elif pattern == "cross":
            cr.set_line_width(max(1.5, 2.3 * ps))
            cr.move_to(mx - sail_w * 0.88, mid_y)
            _quad_to(cr, mx - sail_w * 0.35 + billow * 0.75, mid_y, mx + billow * 0.62, mid_y)
            sx = mx - sail_w * 0.48
            cr.move_to(sx, sail_top + 1.2 * ps)
            _quad_to(cr, sx + billow * 0.92, mid_y, sx, sail_bot - 0.8 * ps)
            cr.stroke()
        elif pattern == "emblem":
            cr.set_line_width(max(1.1, 1.6 * ps))
            cr.move_to(mx - sail_w * 0.88, _lerp(sail_top, sail_bot, 0.80))
            cr.line_to(mx + billow * 0.35, _lerp(sail_top, sail_bot, 0.80))
            cr.stroke()
            ex = mx - sail_w * 0.44 + billow * 0.42
            ey = mid_y - 0.5 * ps
            er = min(sail_w * 0.30, max(2.2 * ps, abs(sail_bot - sail_top) * 0.26))
            draw_emblem_glyph(cr, ex, ey, er, emblem if emblem != "none" else "skull", stripe_rgb)
        else:  # "band"
            cr.set_line_width(max(1.4, 2.2 * ps))
            cr.move_to(mx - sail_w * 0.88, mid_y)
            _quad_to(cr, mx - sail_w * 0.35 + billow * 0.75, mid_y, mx + billow * 0.62, mid_y)
            cr.stroke()
    else:
        reef_y = _lerp(sail_top, sail_bot, 0.72)
        cr.set_source_rgba(ink_rgb[0], ink_rgb[1], ink_rgb[2], 0.30)
        cr.set_line_width(max(0.8, 0.85 * ps))
        cr.move_to(mx - sail_w * 0.92, reef_y)
        cr.line_to(mx + billow * 0.52, reef_y)
        cr.stroke()

    # Yardarm spar with dark brace tips
    cr.set_source_rgb(0.28, 0.16, 0.08)
    cr.set_line_width(max(1.4, 2.0 * ps))
    cr.move_to(mx - sail_w * 1.08, sail_top)
    cr.line_to(mx + 3.5 * ps, sail_top)
    cr.stroke()


def _draw_lateen_sail(
    cr: cairo.Context,
    mx: float,
    base_y: float,
    mast_h: float,
    billow: float,
    top_rgb: Tuple[float, float, float],
    bot_rgb: Tuple[float, float, float],
    stripe_rgb: Tuple[float, float, float] | None,
    ps: float,
) -> None:
    """Angled Mediterranean lateen spar & billowing triangular sail."""
    tip_x = mx - 13 * ps
    tip_y = base_y - 6 * ps
    peak_x = mx + 11 * ps
    peak_y = base_y - mast_h * 1.02

    sgrad = cairo.LinearGradient(mx, peak_y, mx, base_y)
    sgrad.add_color_stop_rgb(0, *top_rgb)
    sgrad.add_color_stop_rgb(1, *bot_rgb)

    cr.new_path()
    cr.move_to(tip_x, tip_y)
    cr.line_to(peak_x, peak_y)
    _quad_to(cr, mx + 12 * ps + billow, base_y - mast_h * 0.42, mx + 8 * ps, base_y - 4 * ps)
    _quad_to(cr, mx - 4 * ps, base_y - 2 * ps, tip_x, tip_y)
    cr.close_path()
    cr.set_source(sgrad)
    cr.fill_preserve()

    cr.set_source_rgba(0.10, 0.08, 0.10, 0.82)
    cr.set_line_width(max(0.9, 1.0 * ps))
    cr.stroke()

    if stripe_rgb is not None:
        cr.set_source_rgb(*stripe_rgb)
        cr.set_line_width(max(1.2, 1.8 * ps))
        cr.move_to(mx - 5 * ps, base_y - mast_h * 0.34)
        cr.line_to(mx + 9 * ps, base_y - mast_h * 0.46)
        cr.stroke()

    # Diagonal lateen yard spar
    cr.set_source_rgb(0.30, 0.18, 0.09)
    cr.set_line_width(max(1.3, 1.8 * ps))
    cr.move_to(tip_x - 2 * ps, tip_y + 1.5 * ps)
    cr.line_to(peak_x + 2 * ps, peak_y - 2 * ps)
    cr.stroke()


def _draw_junk_sail(
    cr: cairo.Context,
    mx: float,
    sail_top: float,
    sail_bot: float,
    sail_w: float,
    billow: float,
    top_rgb: Tuple[float, float, float],
    bot_rgb: Tuple[float, float, float],
    batten_rgb: Tuple[float, float, float],
    ps: float,
) -> None:
    """Ribbed Asian war-junk lug sail with horizontal bamboo battens."""
    sgrad = cairo.LinearGradient(mx - sail_w * 0.85, sail_top, mx + billow * 0.65, sail_bot)
    lit_hi = _lerp_rgb(top_rgb, (1.0, 0.96, 0.86), 0.24)
    mid_cloth = _lerp_rgb(top_rgb, bot_rgb, 0.42)
    shadow_edge = (bot_rgb[0] * 0.72, bot_rgb[1] * 0.70, bot_rgb[2] * 0.74)
    sgrad.add_color_stop_rgb(0.0, *shadow_edge)
    sgrad.add_color_stop_rgb(0.32, *top_rgb)
    sgrad.add_color_stop_rgb(0.68, *lit_hi)
    sgrad.add_color_stop_rgb(1.0, *mid_cloth)

    cr.new_path()
    cr.move_to(mx - sail_w * 0.72, sail_top - 3 * ps)
    cr.line_to(mx + 6 * ps, sail_top + 1 * ps)
    _quad_to(cr, mx + 10 * ps + billow * 0.9, (sail_top + sail_bot) * 0.5, mx + 4 * ps, sail_bot)
    cr.line_to(mx - sail_w, sail_bot + 1 * ps)
    cr.line_to(mx - sail_w * 0.72, sail_top - 3 * ps)
    cr.close_path()
    cr.set_source(sgrad)
    cr.fill_preserve()

    cr.set_source_rgba(0.10, 0.07, 0.07, 0.85)
    cr.set_line_width(max(0.9, 1.05 * ps))
    cr.stroke()

    # Horizontal bamboo battens
    cr.set_source_rgb(*batten_rgb)
    cr.set_line_width(max(0.9, 1.15 * ps))
    for frac in (0.24, 0.48, 0.72):
        by = _lerp(sail_top, sail_bot, frac)
        lx = _lerp(mx - sail_w * 0.72, mx - sail_w, frac)
        rx = mx + 5 * ps + math.sin(frac * math.pi) * (billow * 0.65)
        cr.move_to(lx, by)
        cr.line_to(rx, by)
    cr.stroke()


def _draw_tall_hull_base(
    cr: cairo.Context,
    ps: float,
    hull_top: Tuple[float, float, float],
    hull_bot: Tuple[float, float, float],
    trim_rgb: Tuple[float, float, float],
    ports: int,
    double_deck: bool = False,
    cabin_h: float = 7.0,
    armored_ribs: bool = False,
    gold_keel: bool = False,
    hit_flash: float = 0.0,
    telegraph_prog: float = 0.0,
    win_col: Tuple[float, float, float] = (1.0, 0.86, 0.38),
    night: float = 0.0,
    prow_kind: str = "scroll",
    damage_ratio: float = 0.0,
) -> None:
    """Shared outlined Puzzle-Pirates-style swept wooden hull, arched quarterdeck, gunports & figurehead."""
    # Swept Angled Quarterdeck / Stern Poop Castle + Stern Gallery Balcony
    cr.set_source_rgb(*hull_top)
    cr.new_path()
    cr.move_to(-37 * ps, (-9 - cabin_h) * ps)
    cr.line_to(-16 * ps, (-8.5 - cabin_h * 0.72) * ps)
    cr.line_to(-15 * ps, -9 * ps)
    cr.line_to(-34 * ps, -9 * ps)
    cr.close_path()
    cr.fill_preserve()
    cr.set_source_rgba(0.08, 0.06, 0.06, 0.86)
    cr.set_line_width(max(0.9, 1.0 * ps))
    cr.stroke()

    # Overhanging gilded stern balcony gallery & carved rail posts + spinning helm wheel
    cr.set_source_rgb(*trim_rgb)
    cr.set_line_width(max(1.0, 1.3 * ps))
    cr.move_to(-38.5 * ps, (-9 - cabin_h) * ps)
    cr.line_to(-15.5 * ps, (-8.5 - cabin_h * 0.72) * ps)
    cr.stroke()
    cr.set_line_width(max(0.8, 0.9 * ps))
    for rp in (-36, -30, -24, -18):
        cr.move_to(rp * ps, (-9 - cabin_h * 0.85) * ps)
        cr.line_to(rp * ps, (-11.2 - cabin_h * 0.85) * ps)
    cr.stroke()
    cr.arc(-19.5 * ps, (-11.0 - cabin_h * 0.72) * ps, 2.9 * ps, 0, math.tau)
    cr.stroke()

    # Arched Cathedral Stern Cabin Windows
    w_alpha = 0.80 + night * 0.20
    cr.set_source_rgba(win_col[0], win_col[1], win_col[2], w_alpha)
    for wx in (-32.5, -27.2, -22.0):
        wt = (-7.5 - cabin_h * 0.84) * ps
        cr.arc((wx + 1.5) * ps, wt, 1.45 * ps, math.pi, 0)
        cr.line_to((wx + 2.95) * ps, wt + 3.2 * ps)
        cr.line_to(wx * ps, wt + 3.2 * ps)
        cr.close_path()
    cr.fill()
    cr.set_source_rgba(0.10, 0.07, 0.05, 0.80)
    cr.set_line_width(max(0.6, 0.7 * ps))
    for wx in (-32.5, -27.2, -22.0):
        wt = (-7.5 - cabin_h * 0.84) * ps
        cr.arc((wx + 1.5) * ps, wt, 1.45 * ps, math.pi, 0)
        cr.line_to((wx + 2.95) * ps, wt + 3.2 * ps)
        cr.line_to(wx * ps, wt + 3.2 * ps)
        cr.close_path()
    cr.stroke()

    # Main Sweeping Hull Silhouette with 3-stop sculpted timber & tarred copper bilge
    plank_hi = _lerp_rgb(hull_top, (0.96, 0.84, 0.64), 0.16)
    plank_mid = _lerp_rgb(hull_top, hull_bot, 0.45)
    bilge_dark = (hull_bot[0] * 0.56, hull_bot[1] * 0.58, hull_bot[2] * 0.62)
    hgrad = cairo.LinearGradient(0, -14 * ps, 0, 8 * ps)
    hgrad.add_color_stop_rgb(0.0, *plank_hi)
    hgrad.add_color_stop_rgb(0.35, *plank_mid)
    hgrad.add_color_stop_rgb(0.76, *hull_bot)
    hgrad.add_color_stop_rgb(1.0, *bilge_dark)
    cr.new_path()
    cr.move_to(-35 * ps, -12.5 * ps)
    _quad_to(cr, -16 * ps, -7.8 * ps, 4 * ps, -8.5 * ps)
    _quad_to(cr, 23 * ps, -9.2 * ps, 37 * ps, -14.2 * ps)
    _quad_to(cr, 32 * ps, 5.5 * ps, 16 * ps, 8 * ps)
    cr.line_to(-24 * ps, 8 * ps)
    _quad_to(cr, -33 * ps, 5 * ps, -35 * ps, -12.5 * ps)
    cr.close_path()
    cr.set_source(hgrad)
    cr.fill_preserve()

    # Sun-kissed top gunwale highlight stroke inside ink line
    cr.save()
    cr.clip_preserve()
    cr.set_source_rgba(1.0, 0.90, 0.72, 0.20)
    cr.set_line_width(max(1.0, 1.8 * ps))
    cr.move_to(-34 * ps, -11.5 * ps)
    _quad_to(cr, 0.0, -7.5 * ps, 35 * ps, -12.8 * ps)
    cr.stroke()
    # Weathered verdigris/copper sheathing band near waterline
    cr.set_source_rgba(0.14, 0.22, 0.20, 0.48)
    cr.rectangle(-36 * ps, 4.4 * ps, 74 * ps, 4.5 * ps)
    cr.fill()
    cr.restore()

    if hit_flash > 0.02:
        cr.set_source_rgba(1.0, 0.90, 0.78, hit_flash * 0.60)
        cr.fill_preserve()

    cr.set_source_rgba(0.07, 0.05, 0.05, 0.94)
    cr.set_line_width(max(1.0, 1.3 * ps))
    cr.stroke()

    # Sweeping plank strakes following hull shear
    cr.set_source_rgba(0.08, 0.05, 0.03, 0.42)
    cr.set_line_width(max(0.7, 0.85 * ps))
    for py_off in (-4.5, -0.2, 3.8):
        cr.move_to(-31 * ps, (py_off - 0.8) * ps)
        _quad_to(cr, 0, (py_off + 1.2) * ps, 28 * ps, (py_off - 1.2) * ps)
    cr.stroke()

    # Upper Gilded Wale & Bulwark Rail
    cr.set_source_rgb(*trim_rgb)
    cr.set_line_width(max(1.2, 1.7 * ps))
    cr.move_to(-34 * ps, -9.2 * ps)
    _quad_to(cr, 0, -6.8 * ps, 33 * ps, -10.5 * ps)
    cr.stroke()

    # Armor ribs or gold keel band
    if armored_ribs:
        cr.set_source_rgba(0.48, 0.54, 0.60, 0.88)
        cr.set_line_width(max(1.2, 1.7 * ps))
        for rx in (-20, -8, 4, 16):
            cr.move_to(rx * ps, -8 * ps)
            cr.line_to((rx - 1) * ps, 7 * ps)
        cr.stroke()
    elif gold_keel:
        cr.set_source_rgba(trim_rgb[0], trim_rgb[1], trim_rgb[2], 0.65)
        cr.set_line_width(max(0.9, 1.1 * ps))
        cr.move_to(-26 * ps, 5.2 * ps)
        cr.line_to(20 * ps, 5.2 * ps)
        cr.stroke()

    # Square Gunport Shutters + Long Brass/Iron Cannon Barrels
    for i in range(ports):
        px_p = (-12 + i * 11) * ps
        for gy, r_sz in ((-3.5, 2.3),) + (((2.0, 2.0),) if double_deck else ()):
            # Hinged upper crimson shutter
            cr.set_source_rgb(0.55, 0.14, 0.12)
            cr.rectangle(px_p - 2.3 * ps, (gy - 3.6) * ps, 4.6 * ps, 1.4 * ps)
            cr.fill()
            # Dark port opening + jutting cannon barrel with brass muzzle ring
            cr.set_source_rgb(0.09, 0.09, 0.11)
            cr.rectangle(px_p - 2.1 * ps, (gy - 2.0) * ps, 4.2 * ps, 3.8 * ps)
            cr.fill()
            cr.set_source_rgb(0.24, 0.26, 0.30)
            cr.rectangle(px_p - 0.6 * ps, (gy - 0.9) * ps, 3.6 * ps, 1.8 * ps)
            cr.fill()
            cr.set_source_rgb(0.84, 0.66, 0.24)
            cr.arc(px_p + 2.8 * ps, gy * ps, (r_sz * 0.42) * ps, 0, math.tau)
            cr.fill()
            if telegraph_prog > 0.0:
                cr.set_source_rgba(1.0, 0.48, 0.14, 0.45 + 0.50 * telegraph_prog)
                cr.arc(px_p, gy * ps, (2.6 + 2.8 * telegraph_prog) * ps, 0, math.tau)
                cr.fill()

    # Carved Figurehead on stem
    if prow_kind == "iron_ram":
        cr.set_source_rgb(0.46, 0.50, 0.56)
        cr.move_to(28 * ps, -7 * ps)
        cr.line_to(45 * ps, -1 * ps)
        cr.line_to(25 * ps, 5 * ps)
        cr.close_path()
        cr.fill_preserve()
        cr.set_source_rgba(0.10, 0.10, 0.12, 0.85)
        cr.set_line_width(max(0.8, 0.95 * ps))
        cr.stroke()
    elif prow_kind == "blade":
        cr.set_source_rgb(0.76, 0.88, 0.96)
        cr.move_to(29 * ps, -11 * ps)
        _quad_to(cr, 40 * ps, -13 * ps, 43 * ps, -17 * ps)
        _quad_to(cr, 38 * ps, -9 * ps, 31 * ps, -4 * ps)
        cr.close_path()
        cr.fill_preserve()
        cr.set_source_rgba(0.10, 0.16, 0.24, 0.82)
        cr.set_line_width(max(0.7, 0.8 * ps))
        cr.stroke()
    elif prow_kind == "lion":
        cr.set_source_rgb(0.96, 0.76, 0.26)
        cr.move_to(31 * ps, -8 * ps)
        _quad_to(cr, 39 * ps, -15 * ps, 37.5 * ps, -17.5 * ps)
        _quad_to(cr, 40.5 * ps, -12 * ps, 35.5 * ps, -6 * ps)
        cr.close_path()
        cr.fill_preserve()
        cr.set_source_rgba(0.22, 0.12, 0.04, 0.82)
        cr.set_line_width(max(0.7, 0.8 * ps))
        cr.stroke()
    elif prow_kind == "crown":
        cr.set_source_rgb(0.98, 0.84, 0.34)
        cr.move_to(32 * ps, -8.5 * ps)
        cr.line_to(39 * ps, -15.5 * ps)
        cr.line_to(36 * ps, -11.5 * ps)
        cr.line_to(41 * ps, -11.8 * ps)
        cr.line_to(34 * ps, -5.5 * ps)
        cr.close_path()
        cr.fill_preserve()
        cr.set_source_rgba(0.18, 0.10, 0.04, 0.80)
        cr.set_line_width(max(0.7, 0.8 * ps))
        cr.stroke()
    elif prow_kind == "bone":
        cr.set_source_rgb(0.84, 0.86, 0.82)
        cr.arc(34 * ps, -10 * ps, 2.8 * ps, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(0.32, 0.96, 0.78)
        cr.arc(35 * ps, -10.5 * ps, 0.9 * ps, 0, math.tau)
        cr.fill()
    elif prow_kind == "scroll":
        cr.set_source_rgb(*trim_rgb)
        cr.arc(34.5 * ps, -10.5 * ps, 2.8 * ps, 0, math.tau)
        cr.fill_preserve()
        cr.set_source_rgba(0.12, 0.08, 0.05, 0.75)
        cr.set_line_width(max(0.7, 0.8 * ps))
        cr.stroke()

    # Battle Wear: blast scorch smudges & nailed emergency timber patches when battered
    if damage_ratio > 0.05:
        cr.set_source_rgba(0.08, 0.06, 0.05, min(0.55, 0.25 + damage_ratio * 0.30))
        cr.arc(-6 * ps, -1.5 * ps, 5.2 * ps, 0, math.tau)
        cr.arc(14 * ps, -3.5 * ps, 4.4 * ps, 0, math.tau)
        cr.fill()
        # Crossed timber patch planks nailed over hull
        cr.save()
        cr.translate(-5 * ps, -1.0 * ps)
        cr.rotate(0.24)
        cr.set_source_rgb(0.68, 0.46, 0.24)
        cr.rectangle(-5.5 * ps, -1.4 * ps, 11.0 * ps, 2.8 * ps)
        cr.fill_preserve()
        cr.set_source_rgba(0.10, 0.06, 0.03, 0.85)
        cr.set_line_width(max(0.6, 0.7 * ps))
        cr.stroke()
        cr.restore()
        if damage_ratio > 0.45:
            cr.save()
            cr.translate(12 * ps, -3.2 * ps)
            cr.rotate(-0.28)
            cr.set_source_rgb(0.64, 0.42, 0.22)
            cr.rectangle(-4.8 * ps, -1.2 * ps, 9.6 * ps, 2.4 * ps)
            cr.fill()
            cr.restore()


def _draw_dragon_turtle_vessel(
    cr: cairo.Context,
    ps: float,
    t: float,
    night: float,
    hit_flash: float,
    telegraph_prog: float,
    cannons_lv: int = 2,
    double_deck: bool = False,
    livery: ShipLivery | None = None,
) -> None:
    """Kobukson / Dragon Turtle armored warship with spiky carapace & roaring dragon prow."""
    # Twin ribbed war-junk sails rising from carapace slots (tinted by livery if player)
    if livery is not None:
        base_sail = palette_rgb(livery.sail_color)
        sail_hi = _lerp_rgb(base_sail, (0.50, 0.56, 0.68), night * 0.55)
        sail_lo = _lerp_rgb(
            (base_sail[0] * 0.68, base_sail[1] * 0.65, base_sail[2] * 0.62),
            (0.28, 0.34, 0.44),
            night * 0.55,
        )
        batten = palette_rgb(livery.sail_trim)
    else:
        sail_hi = _lerp_rgb((0.80, 0.18, 0.16), (0.44, 0.12, 0.14), night * 0.6)
        sail_lo = _lerp_rgb((0.52, 0.10, 0.10), (0.28, 0.07, 0.09), night * 0.6)
        batten = (0.94, 0.76, 0.22)
    for mx, mh in ((-12 * ps, 40 * ps), (11 * ps, 46 * ps)):
        cr.set_source_rgb(0.28, 0.16, 0.09)
        cr.set_line_width(max(1.5, 2.2 * ps))
        cr.move_to(mx, -12 * ps)
        cr.line_to(mx, -12 * ps - mh)
        cr.stroke()
        _draw_junk_sail(
            cr,
            mx,
            -12 * ps - mh * 0.85,
            -16 * ps,
            12 * ps,
            5.5 * ps,
            sail_hi,
            sail_lo,
            batten,
            ps,
        )

    # Large Masthead Livery Flag or Crimson-Gold Dragon Pennant
    fy = -12 * ps - 46 * ps
    if livery is not None:
        draw_livery_flag(
            cr,
            11 * ps,
            fy - 2 * ps,
            24 * ps,
            13 * ps,
            livery,
            t=t,
            flutter=ps,
            reverse_x=True,
            night=night,
        )
    else:
        wave = math.sin(t * 6.5) * 2.5 * ps
        cr.set_source_rgb(0.95, 0.76, 0.20)
        cr.move_to(11 * ps, fy)
        _quad_to(cr, 2 * ps, fy + wave, -7 * ps, fy + 2 * ps - wave)
        cr.line_to(11 * ps, fy + 4 * ps)
        cr.close_path()
        cr.fill()

    # Armored Lower Timber Hull
    hgrad = cairo.LinearGradient(0, -10 * ps, 0, 8 * ps)
    hgrad.add_color_stop_rgb(0, 0.34, 0.22, 0.14)
    hgrad.add_color_stop_rgb(1, 0.16, 0.10, 0.07)
    cr.new_path()
    cr.move_to(-32 * ps, -9 * ps)
    cr.line_to(30 * ps, -9 * ps)
    _quad_to(cr, 26 * ps, 7 * ps, 16 * ps, 8 * ps)
    cr.line_to(-24 * ps, 8 * ps)
    _quad_to(cr, -31 * ps, 5 * ps, -32 * ps, -9 * ps)
    cr.close_path()
    cr.set_source(hgrad)
    cr.fill_preserve()
    cr.set_source_rgba(0.08, 0.05, 0.04, 0.90)
    cr.set_line_width(max(1.0, 1.15 * ps))
    cr.stroke()

    # Arched Emerald & Bronze Spiked Turtle Carapace Dome over the deck!
    cgrad = cairo.LinearGradient(0, -21 * ps, 0, -6 * ps)
    cgrad.add_color_stop_rgb(0, 0.24, 0.48, 0.30)
    cgrad.add_color_stop_rgb(1, 0.12, 0.28, 0.18)
    cr.new_path()
    cr.move_to(-30 * ps, -8 * ps)
    cr.curve_to(-22 * ps, -22 * ps, 18 * ps, -22 * ps, 28 * ps, -8 * ps)
    cr.close_path()
    cr.set_source(cgrad)
    cr.fill_preserve()
    if hit_flash > 0.02:
        cr.set_source_rgba(1.0, 0.90, 0.78, hit_flash * 0.60)
        cr.fill_preserve()
    cr.set_source_rgba(0.08, 0.06, 0.05, 0.92)
    cr.set_line_width(max(1.0, 1.15 * ps))
    cr.stroke()

    # Hexagonal scute armor plates + bronze dorsal spikes + deck rim
    cr.set_source_rgb(0.92, 0.72, 0.22)
    cr.set_line_width(max(0.8, 1.0 * ps))
    for rx in (-18, -7, 4, 15):
        cr.move_to(rx * ps, -8.5 * ps)
        cr.line_to((rx + 1.5) * ps, -16.5 * ps)
        # Bronze dorsal spike
        cr.move_to((rx - 1) * ps, -17 * ps)
        cr.line_to((rx + 1.5) * ps, -22 * ps)
        cr.line_to((rx + 4) * ps, -17 * ps)
    # Cross-bracing carapace band
    cr.move_to(-24 * ps, -13.5 * ps)
    _quad_to(cr, -1 * ps, -16 * ps, 22 * ps, -13.5 * ps)
    cr.stroke()
    # Warm mid-hull furnace grate glow
    cr.set_source_rgba(1.0, 0.44, 0.14, 0.70)
    cr.rectangle(-4 * ps, -6 * ps, 7 * ps, 3 * ps)
    cr.fill()

    # Sculpted Roaring Horned Dragon Head Prow (with glowing eye, fangs & ember breath)
    cr.set_source_rgb(0.24, 0.46, 0.28)
    cr.move_to(26 * ps, -11 * ps)
    cr.line_to(41 * ps, -16 * ps)
    cr.line_to(46 * ps, -12 * ps)
    cr.line_to(37 * ps, -8 * ps)
    cr.line_to(43 * ps, -5 * ps)
    cr.line_to(27 * ps, -2 * ps)
    cr.close_path()
    cr.fill_preserve()
    cr.set_source_rgba(0.08, 0.06, 0.05, 0.90)
    cr.set_line_width(max(0.9, 1.0 * ps))
    cr.stroke()
    # Dragon horns, flowing gold whisker & glowing eye
    cr.set_source_rgb(0.95, 0.78, 0.24)
    cr.set_line_width(max(1.1, 1.4 * ps))
    cr.move_to(33 * ps, -14 * ps)
    cr.line_to(28 * ps, -21 * ps)
    cr.move_to(39 * ps, -10 * ps)
    _quad_to(cr, 35 * ps, -14 * ps, 30 * ps, -16 * ps)
    cr.stroke()
    cr.set_source_rgb(1.0, 0.46, 0.12)
    cr.arc(38 * ps, -12.5 * ps, 1.6 * ps, 0, math.tau)
    cr.fill()
    # Occasional mouth ember glow
    if math.sin(t * 4.5) > 0.35 or telegraph_prog > 0.0:
        cr.set_source_rgba(1.0, 0.56, 0.16, 0.78)
        cr.arc(46 * ps, -9 * ps, (3.2 + telegraph_prog * 2.5) * ps, 0, math.tau)
        cr.fill()

    # Brass broadside cannon ports along hull (with jutting bronze barrels)
    ports = min(4, 2 + cannons_lv // 2)
    for i in range(ports):
        px_p = (-14 + i * 10) * ps
        cr.set_source_rgb(0.14, 0.12, 0.12)
        cr.rectangle(px_p - 2 * ps, -5 * ps, 4 * ps, 3.6 * ps)
        cr.fill()
        cr.set_source_rgb(0.84, 0.66, 0.22)
        cr.rectangle(px_p - 0.5 * ps, -4.0 * ps, 3.4 * ps, 1.6 * ps)
        cr.fill()
        cr.set_source_rgb(0.90, 0.70, 0.24)
        cr.arc(px_p + 0.5 * ps, -3.2 * ps, 1.2 * ps, 0, math.tau)
        cr.fill()
        if double_deck:
            cr.set_source_rgb(0.14, 0.12, 0.12)
            cr.rectangle(px_p + 2 * ps, 0.5 * ps, 3.6 * ps, 3.2 * ps)
            cr.fill()
        if telegraph_prog > 0.0:
            cr.set_source_rgba(1.0, 0.50, 0.16, 0.5 + 0.45 * telegraph_prog)
            cr.arc(px_p, -3.2 * ps, (2.5 + telegraph_prog * 2.5) * ps, 0, math.tau)
            cr.fill()

    # Dragon tail rudder at stern
    cr.set_source_rgb(0.90, 0.72, 0.24)
    cr.move_to(-30 * ps, -6 * ps)
    cr.line_to(-40 * ps, -12 * ps)
    cr.line_to(-35 * ps, -3 * ps)
    cr.close_path()
    cr.fill()


def _draw_submersible_vessel(
    cr: cairo.Context,
    ps: float,
    t: float,
    hit_flash: float,
    telegraph_prog: float,
) -> None:
    """Brass Nautilus mechanical submersible riding semi-awash with glass dome & spinning prop."""
    # Conning tower + brass periscope
    cr.set_source_rgb(0.46, 0.42, 0.34)
    cr.rectangle(-8 * ps, -20 * ps, 16 * ps, 11 * ps)
    cr.fill_preserve()
    cr.set_source_rgba(0.10, 0.08, 0.06, 0.90)
    cr.set_line_width(max(0.9, 1.0 * ps))
    cr.stroke()

    # Brass periscope tube + lens
    cr.set_source_rgb(0.84, 0.66, 0.24)
    cr.set_line_width(max(1.4, 2.0 * ps))
    cr.move_to(2 * ps, -20 * ps)
    cr.line_to(2 * ps, -31 * ps)
    cr.line_to(8 * ps, -31 * ps)
    cr.stroke()
    cr.set_source_rgb(0.45, 0.94, 0.98)
    cr.arc(8 * ps, -31 * ps, 1.6 * ps, 0, math.tau)
    cr.fill()

    # Glass observation dome on forward deck
    cr.set_source_rgba(0.42, 0.92, 0.98, 0.78)
    cr.arc(14 * ps, -10 * ps, 6.2 * ps, math.pi, 0)
    cr.fill_preserve()
    cr.set_source_rgb(0.86, 0.66, 0.22)
    cr.set_line_width(max(1.0, 1.2 * ps))
    cr.stroke()

    # Riveted copper-and-iron cigar hull
    hgrad = cairo.LinearGradient(0, -11 * ps, 0, 8 * ps)
    hgrad.add_color_stop_rgb(0, 0.56, 0.46, 0.32)
    hgrad.add_color_stop_rgb(0.55, 0.34, 0.36, 0.40)
    hgrad.add_color_stop_rgb(1, 0.16, 0.18, 0.22)
    cr.new_path()
    cr.move_to(-32 * ps, 0)
    _quad_to(cr, -24 * ps, -11 * ps, 0, -11 * ps)
    _quad_to(cr, 28 * ps, -11 * ps, 36 * ps, -1 * ps)
    _quad_to(cr, 28 * ps, 9 * ps, 0, 9 * ps)
    _quad_to(cr, -24 * ps, 9 * ps, -32 * ps, 0)
    cr.close_path()
    cr.set_source(hgrad)
    cr.fill_preserve()
    if hit_flash > 0.02:
        cr.set_source_rgba(1.0, 0.92, 0.80, hit_flash * 0.62)
        cr.fill_preserve()
    cr.set_source_rgba(0.10, 0.08, 0.08, 0.92)
    cr.set_line_width(max(1.0, 1.2 * ps))
    cr.stroke()

    # Brass seam bands & glowing yellow portholes
    cr.set_source_rgb(0.86, 0.68, 0.24)
    cr.set_line_width(max(1.0, 1.2 * ps))
    for sx in (-16, -2, 12):
        cr.move_to(sx * ps, -9 * ps)
        cr.line_to(sx * ps, 8 * ps)
    cr.stroke()

    for px_p in (-11, -3, 5, 16):
        cr.set_source_rgb(0.24, 0.18, 0.10)
        cr.arc(px_p * ps, -2 * ps, 2.8 * ps, 0, math.tau)
        cr.fill()
        col = (1.0, 0.46, 0.16) if telegraph_prog > 0.0 else (1.0, 0.88, 0.38)
        cr.set_source_rgb(*col)
        cr.arc(px_p * ps, -2 * ps, (1.8 + telegraph_prog * 1.4) * ps, 0, math.tau)
        cr.fill()

    # Spinning tail propeller + foam bubbles
    spin = math.sin(t * 22.0) * 5.0 * ps
    cr.set_source_rgb(0.86, 0.66, 0.22)
    cr.set_line_width(max(1.4, 2.0 * ps))
    cr.move_to(-33 * ps, -spin)
    cr.line_to(-36 * ps, spin)
    cr.stroke()
    for bi in range(3):
        bx = (-38 - bi * 7 - ((t * 16) % 10)) * ps
        by = (math.sin(t * 5 + bi) * 3.0) * ps
        cr.set_source_rgba(0.75, 0.96, 1.0, 0.60 - bi * 0.15)
        cr.arc(bx, by, (2.2 - bi * 0.4) * ps, 0, math.tau)
        cr.fill()


def draw_player_ship_detailed(
    cr: cairo.Context,
    x: float,
    y: float,
    s: float,
    angle: float,
    engine,
    night: float,
) -> None:
    """Render the player ship with Puzzle-Pirates-level sprite detail and exotic variants."""
    st = engine.state
    up = st.upgrades
    ship = STARTER_SHIPS.get(st.ship_id, STARTER_SHIPS["sloop"])
    max_hp = engine.effective_max_hp()
    sclass = ship_class_name(st.level)
    class_scale = {
        "Sloop": 1.0,
        "Brigantine": 1.08,
        "Galleon": 1.16,
        "Dreadnought": 1.24,
    }[sclass]
    ps = s * 0.50 * class_scale
    t = st.ocean_time
    ports = min(4, 1 + up.cannons // 2)

    cr.save()
    cr.translate(x, y)
    heel = 0.0 if st.phase == "port" else float(getattr(st, "ship_heel", 0.0))
    cr.rotate(angle + heel)

    if getattr(st, "fever_timer", 0.0) > 0.0:
        pulse = 0.24 + 0.12 * math.sin(t * 7.5)
        gr = cairo.RadialGradient(0.0, -10.0 * ps, 4.0 * ps, 0.0, -10.0 * ps, 48.0 * ps)
        gr.add_color_stop_rgba(0.0, 1.0, 0.84, 0.22, pulse)
        gr.add_color_stop_rgba(1.0, 1.0, 0.72, 0.10, 0.0)
        cr.set_source(gr)
        cr.arc(0.0, -10.0 * ps, 48.0 * ps, 0, math.tau)
        cr.fill()

    _draw_wake(cr, ps, t, moving=st.phase != "port")

    livery = engine.hall_of_fame.livery

    # Dragon Turtle starter ship uses its bespoke Kobukson model + player upgrades + livery!
    if st.ship_id == "turtle":
        _draw_dragon_turtle_vessel(
            cr,
            ps,
            t,
            night,
            hit_flash=st.player_hit_flash,
            telegraph_prog=0.0,
            cannons_lv=up.cannons,
            double_deck=up.cannons >= 4,
            livery=livery,
        )
        if st.hp < max_hp:
            _draw_player_hp_bar(cr, ps, st.hp / max(1.0, max_hp))
        cr.restore()
        return

    # Tall-ship / Xebec mast layout
    if st.ship_id == "xebec":
        mast_xs = [-16 * ps, 0.0, 16 * ps] if up.sails >= 3 else [-11 * ps, 11 * ps]
    else:
        mast_xs = [-4 * ps]
        if up.sails >= 2 or sclass != "Sloop":
            mast_xs = [-13 * ps, 11 * ps]
        if up.sails >= 4 or sclass in ("Galleon", "Dreadnought"):
            mast_xs = [-19 * ps, -1 * ps, 17 * ps]

    tallest_x = mast_xs[len(mast_xs) // 2]
    tallest_h = 60.0 if (up.sails >= 3 or sclass in ("Galleon", "Dreadnought")) else 54.0

    # Shrouds + ratlines + gently curved wind-loaded forestays
    for mx in mast_xs:
        mh = (tallest_h if mx == tallest_x else 43.0) * ps
        _draw_ratlines(
            cr, mx, -9 * ps, -8 * ps - mh * 0.92, 9.5 * ps, ps, (0.14, 0.10, 0.08, 0.65)
        )
    stay_sag = (1.6 + math.sin(t * 2.5) * 0.7) * ps
    cr.set_source_rgba(0.16, 0.12, 0.08, 0.72)
    cr.set_line_width(max(0.8, 1.0 * ps))
    cr.move_to(mast_xs[-1], -8 * ps - 42 * ps)
    _quad_to(cr, (mast_xs[-1] + 44 * ps) * 0.5, -28 * ps + stay_sag, 44 * ps, -17.5 * ps)
    if len(mast_xs) >= 2:
        cr.move_to(mast_xs[0], -8 * ps - 38 * ps)
        _quad_to(cr, (mast_xs[0] + tallest_x) * 0.5, -44 * ps + stay_sag, tallest_x, -8 * ps - tallest_h * 0.85)
    cr.move_to(26 * ps, -7 * ps)
    cr.line_to(42 * ps, -16 * ps)  # Bobstay under bowsprit
    cr.stroke()

    custom_sail = palette_rgb(livery.sail_color)
    base_hi = _lerp_rgb(custom_sail, (0.28, 0.34, 0.38), 0.25 if st.ship_id == "phantom" else 0.0)
    base_lo = (
        base_hi[0] * 0.80,
        base_hi[1] * 0.78,
        base_hi[2] * 0.74,
    )
    sail_hi = _lerp_rgb(base_hi, (0.52, 0.60, 0.72), night * 0.65)
    sail_lo = _lerp_rgb(base_lo, (0.34, 0.42, 0.56), night * 0.65)

    # Jib Staysail
    if up.sails >= 2 or sclass != "Sloop":
        fore_x = mast_xs[-1]
        cr.set_source_rgb(*sail_hi)
        cr.move_to(fore_x + 1 * ps, -40 * ps)
        _quad_to(cr, fore_x + 16 * ps, -26 * ps, 43 * ps, -17 * ps)
        cr.line_to(fore_x + 4 * ps, -13 * ps)
        cr.close_path()
        cr.fill_preserve()
        cr.set_source_rgba(0.10, 0.08, 0.10, 0.78)
        cr.set_line_width(max(0.8, 0.95 * ps))
        cr.stroke()

    stripe = palette_rgb(livery.sail_trim) if livery.sail_pattern != "seams" else None

    sail_gust = math.sin(t * 1.9) * 1.15 * ps if st.phase != "port" else 0.0
    billow = (
        (2.5 if st.phase == "port" else 8.0)
        + (2.4 if st.boost_timer > 0 or st.weather == "tailwind" or st.phase == "fleeing" else 0.0)
    ) * ps + sail_gust
    tattered = st.hp < max_hp * 0.35 or st.ship_id == "phantom"

    for idx, mx in enumerate(mast_xs):
        is_main = idx == len(mast_xs) // 2
        mast_h = (tallest_h if is_main else 43.0) * ps
        cr.set_source_rgb(0.34, 0.20, 0.10)
        cr.set_line_width(max(1.6, 2.4 * ps))
        cr.move_to(mx, -8 * ps)
        cr.line_to(mx, -8 * ps - mast_h)
        cr.stroke()

        if st.ship_id == "xebec":
            _draw_lateen_sail(cr, mx, -10 * ps, mast_h * 0.92, billow * 0.8, sail_hi, sail_lo, stripe, ps)
        else:
            main_top = -12 * ps - mast_h * (0.56 if (up.sails >= 3 and is_main) else 0.80)
            flut = t * (4.6 if st.phase != "port" else 1.2) + idx * 1.4
            _draw_square_sail(
                cr,
                mx,
                main_top,
                -14 * ps,
                12 * ps,
                billow,
                sail_hi,
                sail_lo,
                stripe,
                ps,
                tattered=tattered,
                pattern=livery.sail_pattern,
                emblem=livery.flag_emblem if is_main else "none",
                flutter_phase=flut,
            )
            if up.sails >= 3 and (is_main or up.sails >= 4):
                _draw_square_sail(
                    cr,
                    mx,
                    -10 * ps - mast_h * 0.88,
                    main_top - 2 * ps,
                    9.5 * ps,
                    billow * 0.75,
                    sail_hi,
                    sail_lo,
                    stripe,
                    ps,
                    tattered=tattered,
                    pattern="band" if livery.sail_pattern == "emblem" else livery.sail_pattern,
                    flutter_phase=flut + 0.9,
                )

        if is_main and up.crew >= 2:
            cr.set_source_rgb(0.38, 0.24, 0.12)
            cr.rectangle(mx - 4.2 * ps, -8 * ps - mast_h * 0.62, 8.4 * ps, 3.2 * ps)
            cr.fill_preserve()
            cr.set_source_rgba(0.10, 0.07, 0.05, 0.85)
            cr.set_line_width(max(0.7, 0.8 * ps))
            cr.stroke()

        # Prominent Captain's Flag (larger default 26x14*ps) & Secondary Pennants
        if is_main:
            fy = -8 * ps - mast_h - 3 * ps
            # Short flagstaff finial above mainmast
            cr.set_source_rgb(0.36, 0.22, 0.12)
            cr.set_line_width(max(1.2, 1.8 * ps))
            cr.move_to(mx, -8 * ps - mast_h)
            cr.line_to(mx, fy - 1 * ps)
            cr.stroke()
            draw_livery_flag(
                cr,
                mx,
                fy,
                26.0 * ps,
                14.0 * ps,
                livery,
                t=t + idx * 0.4,
                flutter=ps,
                reverse_x=True,
                night=night,
            )
        elif up.sails >= 3:
            fy = -8 * ps - mast_h
            rib = math.sin(t * 7.5 + idx) * 2.2 * ps
            cr.set_source_rgb(*palette_rgb(livery.flag_fg))
            cr.set_line_width(max(1.4, 1.8 * ps))
            cr.move_to(mx, fy)
            _quad_to(cr, mx - 9 * ps, fy + rib, mx - 16 * ps, fy + 2.5 * ps - rib)
            cr.stroke()

    # Stacked cargo crates & chest + crew cameos on deck
    if up.hull >= 2:
        cr.set_source_rgb(0.64, 0.42, 0.20)
        cr.rectangle(4 * ps, -13 * ps, 5.5 * ps, 4.5 * ps)
        cr.rectangle(10 * ps, -12 * ps, 4.5 * ps, 3.5 * ps)
        cr.fill()
    if up.luck >= 2:
        cr.set_source_rgb(0.96, 0.78, 0.20)
        cr.rectangle(-18 * ps, -18 * ps, 5.5 * ps, 3.5 * ps)
        cr.fill()

    crew_count = 1 if night > 0.45 else min(5, 1 + up.crew // 2 + len(st.officers))
    officer_hats = {
        "cook": (0.98, 0.98, 0.98),
        "gunner": (0.88, 0.22, 0.20),
        "quartermaster": (0.96, 0.78, 0.22),
        "powder_monkey": (0.96, 0.52, 0.18),
    }
    for ci in range(crew_count):
        cx = (-18 + ci * 7.5) * ps + math.sin(t * 2.2 + ci * 2.1) * 1.8 * ps
        cy = -11 * ps
        # Cloaked maritime crew silhouette (tapered shoulders & coat + tricorne/bandana)
        cr.set_source_rgb(0.14, 0.16, 0.22)
        cr.move_to(cx - 2.1 * ps, cy + 0.4 * ps)
        _quad_to(cr, cx - 1.8 * ps, cy - 3.6 * ps, cx, cy - 4.2 * ps)
        _quad_to(cr, cx + 1.8 * ps, cy - 3.6 * ps, cx + 2.1 * ps, cy + 0.4 * ps)
        cr.close_path()
        cr.fill()
        cr.set_source_rgb(0.90, 0.76, 0.60)
        cr.arc(cx, cy - 5.4 * ps, 1.5 * ps, 0, math.tau)
        cr.fill()
        if ci < len(st.officers):
            hat = officer_hats.get(st.officers[ci], (0.92, 0.74, 0.24))
            cr.set_source_rgb(*hat)
            cr.move_to(cx - 2.8 * ps, cy - 6.4 * ps)
            _quad_to(cr, cx, cy - 9.0 * ps, cx + 2.8 * ps, cy - 6.4 * ps)
            cr.close_path()
            cr.fill()

    # Bowsprit + Dolphin-Striker Martingale + Swivel Chaser
    cr.set_source_rgb(0.38, 0.22, 0.10)
    cr.set_line_width(max(1.5, 2.3 * ps))
    cr.move_to(27 * ps, -9 * ps)
    cr.line_to(47 * ps, -19 * ps)
    cr.stroke()
    # Martingale spar & stays under bowsprit
    cr.set_source_rgba(0.24, 0.14, 0.08, 0.85)
    cr.set_line_width(max(0.8, 1.0 * ps))
    cr.move_to(37 * ps, -14 * ps)
    cr.line_to(36 * ps, -7 * ps)
    cr.line_to(47 * ps, -19 * ps)
    cr.move_to(36 * ps, -7 * ps)
    cr.line_to(29 * ps, -4 * ps)
    cr.stroke()
    if up.cannons >= 2:
        cr.set_source_rgb(0.82, 0.64, 0.22)
        cr.set_line_width(max(1.4, 2.0 * ps))
        cr.move_to(22 * ps, -10.5 * ps)
        cr.line_to(31 * ps, -12.5 * ps)
        cr.stroke()

    if sclass == "Dreadnought" and st.ship_id == "sloop":
        hull_top, hull_bot = (0.38, 0.20, 0.16), (0.18, 0.10, 0.09)
    else:
        hull_top, hull_bot = ship.hull_top_rgb, ship.hull_bot_rgb
    cabin_h = 8.5 if (up.hull >= 3 or sclass in ("Galleon", "Dreadnought")) else 6.0
    if up.hull >= 4:
        prow_kind = "iron_ram"
    elif st.ship_id == "phantom":
        prow_kind = "bone"
    elif st.ship_id == "cutter":
        prow_kind = "blade"
    elif st.ship_id == "corsair":
        prow_kind = "crown"
    elif st.ship_id == "bombard" or sclass in ("Galleon", "Dreadnought"):
        prow_kind = "lion"
    else:
        prow_kind = "scroll"
    dmg_ratio = max(0.0, min(1.0, (0.45 - st.hp / max(1.0, max_hp)) / 0.45))
    win_col = (0.40, 0.96, 0.80) if st.ship_id == "phantom" else (1.0, 0.86, 0.38)
    _draw_tall_hull_base(
        cr,
        ps,
        hull_top=hull_top,
        hull_bot=hull_bot,
        trim_rgb=ship.trim_rgb,
        ports=ports,
        double_deck=up.cannons >= 4,
        cabin_h=cabin_h,
        armored_ribs=up.hull >= 4,
        gold_keel=up.hull >= 2,
        hit_flash=st.player_hit_flash,
        win_col=win_col,
        night=night,
        prow_kind=prow_kind,
        damage_ratio=dmg_ratio,
    )

    # Ornate stern iron bracket + swinging transom & bowsprit lanterns
    swing = math.sin(t * 2.8) * 1.2 * ps - heel * 22.0 * ps
    lx = -37.5 * ps + swing
    ly = (-13.5 - cabin_h) * ps
    cr.set_source_rgb(0.24, 0.18, 0.12)
    cr.set_line_width(max(0.9, 1.1 * ps))
    cr.move_to(-36 * ps, (-9 - cabin_h) * ps)
    cr.line_to(lx, ly)
    cr.stroke()
    if night > 0.12 or up.luck >= 2 or st.ship_id == "phantom" or st.weather == "storm":
        l_col = (0.40, 0.96, 0.80) if st.ship_id == "phantom" else (1.0, 0.86, 0.36)
        glow_r = 9.0 * ps
        g = cairo.RadialGradient(lx, ly, 0.5 * ps, lx, ly, glow_r)
        g.add_color_stop_rgba(0.0, l_col[0], l_col[1], l_col[2], max(0.45, night * 0.72))
        g.add_color_stop_rgba(1.0, l_col[0], l_col[1], l_col[2], 0.0)
        cr.set_source(g)
        cr.arc(lx, ly, glow_r, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(*l_col)
        cr.arc(lx, ly, 2.3 * ps, 0, math.tau)
        cr.fill()

        if night > 0.20 or st.weather == "storm":
            bx = 42.5 * ps + swing * 0.65
            by = -15.5 * ps
            bg = cairo.RadialGradient(bx, by, 0.4 * ps, bx, by, 6.8 * ps)
            bg.add_color_stop_rgba(0.0, l_col[0], l_col[1], l_col[2], max(0.38, night * 0.65))
            bg.add_color_stop_rgba(1.0, l_col[0], l_col[1], l_col[2], 0.0)
            cr.set_source(bg)
            cr.arc(bx, by, 6.8 * ps, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(*l_col)
            cr.arc(bx, by, 1.7 * ps, 0, math.tau)
            cr.fill()

    if st.muzzle_flash > 0.0:
        mf = min(1.0, st.muzzle_flash / 0.24)
        mx0, my0 = 16 * ps, -6 * ps
        for ang_off, fl_len, fl_col in (
            (-0.22, 16.0 * mf, (1.0, 0.45, 0.12, 0.78 * mf)),
            (0.0, 21.0 * mf, (1.0, 0.78, 0.26, 0.92 * mf)),
            (0.18, 14.0 * mf, (1.0, 0.95, 0.68, 0.95 * mf)),
        ):
            cr.save()
            cr.translate(mx0, my0)
            cr.rotate(ang_off)
            cr.set_source_rgba(*fl_col)
            cr.move_to(0, -3.4 * ps * mf)
            cr.line_to(fl_len * ps, 0)
            cr.line_to(0, 3.4 * ps * mf)
            cr.close_path()
            cr.fill()
            cr.restore()

    if st.hp < max_hp:
        _draw_player_hp_bar(cr, ps, st.hp / max(1.0, max_hp))

    cr.restore()


def draw_ship_water_reflection(
    cr: cairo.Context,
    x: float,
    water_y: float,
    s: float,
    t: float,
    hull_rgb: Tuple[float, float, float],
    sail_rgb: Tuple[float, float, float],
    lantern_rgb: Optional[Tuple[float, float, float]] = None,
    width_scale: float = 1.0,
) -> None:
    """Render tapered ripple-broken water reflection streaks beneath hulls and lanterns."""
    ps = s * 0.50 * width_scale
    cr.save()
    for band in range(6):
        yy = water_y + (2.5 + band * 3.0) * ps
        wave_dx = math.sin(t * 3.2 + band * 1.45) * (2.2 + band * 0.65) * ps
        alpha = max(0.03, 0.20 - band * 0.028)
        if band < 2:
            w = (52.0 - band * 8.0) * ps
            c = (hull_rgb[0] * 0.50, hull_rgb[1] * 0.50, hull_rgb[2] * 0.62)
            a = alpha
        else:
            w = max(8.0 * ps, (30.0 - band * 4.2) * ps)
            c = (sail_rgb[0] * 0.74, sail_rgb[1] * 0.76, sail_rgb[2] * 0.86)
            a = alpha * 0.82
        rx = x + wave_dx
        lg = cairo.LinearGradient(rx - w * 0.5, yy, rx + w * 0.5, yy)
        lg.add_color_stop_rgba(0.0, c[0], c[1], c[2], 0.0)
        lg.add_color_stop_rgba(0.5, c[0], c[1], c[2], a)
        lg.add_color_stop_rgba(1.0, c[0], c[1], c[2], 0.0)
        cr.set_source(lg)
        cr.move_to(rx - w * 0.5, yy)
        cr.line_to(rx, yy - 1.1 * ps)
        cr.line_to(rx + w * 0.5, yy)
        cr.line_to(rx, yy + 1.1 * ps)
        cr.close_path()
        cr.fill()
        if lantern_rgb is not None:
            lx = x - 34.0 * ps + math.sin(t * 4.0 + band * 1.9) * 2.8 * ps
            la = max(0.03, 0.24 - band * 0.035)
            lg2 = cairo.LinearGradient(lx - 4.5 * ps, yy, lx + 4.5 * ps, yy)
            lg2.add_color_stop_rgba(0.0, lantern_rgb[0], lantern_rgb[1], lantern_rgb[2], 0.0)
            lg2.add_color_stop_rgba(0.5, lantern_rgb[0], lantern_rgb[1], lantern_rgb[2], la)
            lg2.add_color_stop_rgba(1.0, lantern_rgb[0], lantern_rgb[1], lantern_rgb[2], 0.0)
            cr.set_source(lg2)
            cr.move_to(lx - 4.5 * ps, yy)
            cr.line_to(lx, yy - 0.9 * ps)
            cr.line_to(lx + 4.5 * ps, yy)
            cr.line_to(lx, yy + 0.9 * ps)
            cr.close_path()
            cr.fill()
    cr.restore()


def _draw_player_hp_bar(cr: cairo.Context, ps: float, ratio: float) -> None:
    ratio = max(0.0, min(1.0, ratio))
    cr.set_source_rgba(0.08, 0.10, 0.14, 0.78)
    cr.rectangle(-24 * ps, 11 * ps, 48 * ps, 4.5 * ps)
    cr.fill()
    bar_col = (0.95, 0.35, 0.28) if ratio < 0.3 else (0.28, 0.85, 0.45)
    cr.set_source_rgb(*bar_col)
    cr.rectangle(-23 * ps, 11.8 * ps, 46 * ps * ratio, 2.9 * ps)
    cr.fill()


def draw_enemy_ship_detailed(
    cr: cairo.Context,
    enemy: EnemyShip,
    x: float,
    y: float,
    s: float,
    angle: float,
    night: float,
    t: float = 0.0,
) -> None:
    """Render detailed enemy vessels including Dragon Turtle, Brass Nautilus, War Junk & Xebec."""
    scale_map = {
        "gunboat": 0.76,
        "sloop": 0.92,
        "xebec": 1.02,
        "corvette": 1.04,
        "junk": 1.12,
        "brig": 1.15,
        "frigate": 1.28,
        "dragon_turtle": 1.32,
        "submersible": 1.24,
        "dutchman": 1.34,
        "galleon": 1.40,
        "boss_crimson": 1.46,
        "boss_ironclad": 1.48,
        "boss_ghost": 1.50,
    }
    es = s * scale_map.get(enemy.kind, 1.0)
    tele_prog = (
        1.0 - (enemy.telegraph_timer / max(0.1, enemy.telegraph_duration))
        if enemy.telegraph_timer > 0.0
        else 0.0
    )

    cr.save()
    cr.translate(x, y)
    cr.rotate(angle)
    _draw_wake(cr, es, t + enemy.uid, moving=not enemy.sinking)

    if enemy.kind == "dragon_turtle":
        _draw_dragon_turtle_vessel(
            cr,
            es,
            t + enemy.uid * 0.3,
            night,
            hit_flash=enemy.hit_flash,
            telegraph_prog=tele_prog,
            cannons_lv=3,
            double_deck=True,
            livery=enemy.pvp_livery,
        )
        if enemy.muzzle_flash > 0.0:
            cr.set_source_rgba(1.0, 0.65, 0.22, 0.9)
            cr.arc(-10 * es, -6 * es, 8.5 * es, 0, math.tau)
            cr.fill()
        cr.restore()
        return

    if enemy.kind == "submersible":
        _draw_submersible_vessel(cr, es, t + enemy.uid * 0.5, enemy.hit_flash, tele_prog)
        if enemy.muzzle_flash > 0.0:
            cr.set_source_rgba(1.0, 0.65, 0.22, 0.9)
            cr.arc(-10 * es, -4 * es, 7.5 * es, 0, math.tau)
            cr.fill()
        cr.restore()
        return

    is_ghost = enemy.kind in ("boss_ghost", "dutchman")
    is_ironclad = enemy.kind == "boss_ironclad"
    is_crimson = enemy.kind == "boss_crimson"
    is_junk = enemy.kind == "junk"
    is_xebec = enemy.kind == "xebec"
    pvp_liv = enemy.pvp_livery

    if is_ghost:
        aura = 0.20 + 0.08 * math.sin(t * 3.0)
        cr.set_source_rgba(0.28, 0.95, 0.78, aura)
        cr.arc(0, -14 * es, 40 * es, 0, math.tau)
        cr.fill()

    if enemy.kind in ("gunboat", "sloop"):
        mast_xs = [0.0]
    elif enemy.kind in ("corvette", "brig", "boss_ironclad", "junk"):
        mast_xs = [-12 * es, 11 * es]
    else:
        mast_xs = [-18 * es, 0.0, 17 * es]

    sail_palette = {
        "gunboat": (0.86, 0.68, 0.42),
        "sloop": (0.82, 0.28, 0.26),
        "xebec": (0.94, 0.88, 0.76),
        "corvette": (0.22, 0.22, 0.28),
        "junk": (0.78, 0.20, 0.18),
        "brig": (0.34, 0.24, 0.34),
        "frigate": (0.88, 0.85, 0.78),
        "dutchman": (0.34, 0.82, 0.68),
        "galleon": (0.54, 0.20, 0.50),
        "boss_crimson": (0.76, 0.14, 0.16),
        "boss_ironclad": (0.36, 0.22, 0.22),
        "boss_ghost": (0.35, 0.92, 0.80),
    }
    if pvp_liv is not None:
        sail_hi = palette_rgb(pvp_liv.sail_color)
    elif enemy.is_prize:
        sail_hi = (0.98, 0.94, 0.78)
    else:
        sail_hi = sail_palette.get(enemy.kind, (0.76, 0.24, 0.24))
    if not is_ghost:
        sail_hi = _lerp_rgb(sail_hi, (0.24, 0.14, 0.20), night * 0.55)
    sail_lo = (sail_hi[0] * 0.66, sail_hi[1] * 0.66, sail_hi[2] * 0.66)

    rat_col = (0.32, 0.92, 0.82, 0.45) if is_ghost else (0.14, 0.10, 0.08, 0.58)
    for idx, mx in enumerate(mast_xs):
        mh = (54 if (len(mast_xs) == 3 and idx == 1) else 44) * es
        _draw_ratlines(cr, mx, -9 * es, -8 * es - mh * 0.9, 8.5 * es, es, rat_col)

    if is_ironclad:
        cr.set_source_rgb(0.24, 0.26, 0.30)
        cr.rectangle(-5 * es, -34 * es, 8 * es, 24 * es)
        cr.fill()
        cr.set_source_rgb(0.82, 0.52, 0.18)
        cr.rectangle(-6 * es, -34 * es, 10 * es, 3 * es)
        cr.fill()
        for si in range(3):
            sx = (-3 - si * 7 - ((t * 14) % 10)) * es
            sy = (-38 - si * 6) * es
            cr.set_source_rgba(0.25, 0.25, 0.28, 0.45 - si * 0.12)
            cr.arc(sx, sy, (4.0 + si * 2.2) * es, 0, math.tau)
            cr.fill()

    for idx, mx in enumerate(mast_xs):
        is_main = len(mast_xs) == 1 or idx == len(mast_xs) // 2
        mh = (54 if (len(mast_xs) == 3 and idx == 1) else 44) * es
        cr.set_source_rgb(0.24, 0.55, 0.50) if is_ghost else cr.set_source_rgb(0.28, 0.18, 0.11)
        cr.set_line_width(max(1.5, 2.2 * es))
        cr.move_to(mx, -8 * es)
        cr.line_to(mx, -8 * es - mh)
        cr.stroke()

        if enemy.kind == "gunboat" or is_xebec:
            stripe = palette_rgb(pvp_liv.sail_trim) if (pvp_liv is not None and pvp_liv.sail_pattern != "seams") else ((0.86, 0.22, 0.18) if is_xebec else None)
            _draw_lateen_sail(cr, mx, -10 * es, mh, 5.2 * es, sail_hi, sail_lo, stripe, es)
        elif is_junk:
            trim = palette_rgb(pvp_liv.sail_trim) if pvp_liv is not None else (0.94, 0.76, 0.24)
            _draw_junk_sail(
                cr, mx, -12 * es - mh * 0.80, -14 * es, 12 * es, 6.2 * es, sail_hi, sail_lo, trim, es
            )
        else:
            if pvp_liv is not None:
                stripe = palette_rgb(pvp_liv.sail_trim) if pvp_liv.sail_pattern != "seams" else None
                pat = pvp_liv.sail_pattern
                emb = pvp_liv.flag_emblem if is_main else "none"
            else:
                stripe = (0.94, 0.78, 0.24) if (enemy.is_boss or enemy.is_prize or enemy.kind == "frigate") else None
                pat = "stripes" if enemy.is_prize else "band"
                emb = "crown" if (enemy.is_prize and is_main) else "none"
            _draw_square_sail(
                cr,
                mx,
                -12 * es - mh * 0.78,
                -14 * es,
                11.5 * es,
                6.8 * es,
                sail_hi,
                sail_lo,
                stripe,
                es,
                tattered=is_ghost,
                pattern=pat,
                emblem=emb,
            )

        if pvp_liv is not None and is_main:
            fy = -8 * es - mh - 2 * es
            draw_livery_flag(
                cr,
                mx,
                fy,
                22.0 * es,
                12.0 * es,
                pvp_liv,
                t=t + enemy.uid * 0.3,
                flutter=es,
                reverse_x=True,
                night=night,
            )
        elif (enemy.is_boss or is_junk) and is_main:
            fy = -8 * es - mh
            wave = math.sin(t * 5.0) * 2.2 * es
            p_col = (0.35, 0.98, 0.85) if is_ghost else (0.95, 0.76, 0.20)
            cr.set_source_rgb(*p_col)
            cr.move_to(mx, fy)
            cr.line_to(mx - 17 * es, fy + 2 * es + wave)
            cr.line_to(mx - 13 * es, fy + 7 * es + wave)
            cr.line_to(mx, fy + 6 * es)
            cr.close_path()
            cr.fill()

    if not is_ironclad and enemy.kind != "gunboat":
        cr.set_source_rgb(0.28, 0.20, 0.12)
        cr.set_line_width(max(1.4, 2.0 * es))
        cr.move_to(26 * es, -8 * es)
        cr.line_to(42 * es, -16 * es)
        cr.stroke()

    if is_ironclad:
        h0, h1, trim = (0.34, 0.37, 0.42), (0.18, 0.20, 0.24), (0.76, 0.80, 0.86)
        prow = "iron_ram"
    elif is_ghost:
        h0, h1, trim = (0.18, 0.48, 0.44), (0.08, 0.22, 0.24), (0.45, 0.98, 0.85)
        prow = "bone"
    elif is_crimson:
        h0, h1, trim = (0.44, 0.14, 0.14), (0.20, 0.06, 0.08), (0.92, 0.74, 0.24)
        prow = "scroll"
    elif is_junk:
        h0, h1, trim = (0.22, 0.40, 0.28), (0.12, 0.22, 0.16), (0.94, 0.76, 0.22)
        prow = "scroll"
    elif is_xebec:
        h0, h1, trim = (0.38, 0.24, 0.16), (0.20, 0.12, 0.08), (0.90, 0.68, 0.22)
        prow = "scroll"
    elif enemy.is_prize:
        h0, h1, trim = (0.56, 0.34, 0.14), (0.28, 0.16, 0.06), (0.98, 0.84, 0.30)
        prow = "crown"
    else:
        h0, h1, trim = (0.34, 0.22, 0.18), (0.16, 0.10, 0.08), (0.86, 0.66, 0.24)
        prow = "scroll"

    cabin_h = 8.0 if enemy.kind in ("frigate", "galleon", "boss_crimson", "boss_ghost", "dutchman", "junk") else 5.5
    ports = 3 if enemy.kind in ("frigate", "galleon", "dutchman", "boss_crimson", "boss_ironclad", "boss_ghost") else 2
    _draw_tall_hull_base(
        cr,
        es,
        hull_top=h0,
        hull_bot=h1,
        trim_rgb=trim,
        ports=ports,
        double_deck=enemy.kind in ("galleon", "boss_crimson", "boss_ironclad", "boss_ghost"),
        cabin_h=cabin_h,
        armored_ribs=is_ironclad,
        gold_keel=enemy.is_boss or enemy.kind in ("frigate", "galleon", "junk"),
        hit_flash=enemy.hit_flash,
        telegraph_prog=tele_prog,
        win_col=(0.45, 1.0, 0.88) if is_ghost else (1.0, 0.82, 0.30),
        night=night,
        prow_kind=prow,
    )

    if is_junk:
        # Red paper stern lantern on War Junk
        cr.set_source_rgb(0.95, 0.22, 0.18)
        cr.arc(-34 * es, (-10 - cabin_h) * es, 2.8 * es, 0, math.tau)
        cr.fill()

    if enemy.muzzle_flash > 0.0:
        mg = cairo.RadialGradient(-10 * es, -6 * es, 1.0 * es, -10 * es, -6 * es, 11.0 * es)
        mg.add_color_stop_rgba(0.0, 1.0, 0.96, 0.72, 0.95)
        mg.add_color_stop_rgba(0.45, 1.0, 0.55, 0.14, 0.68)
        mg.add_color_stop_rgba(1.0, 0.45, 0.18, 0.08, 0.0)
        cr.set_source(mg)
        cr.arc(-10 * es, -6 * es, 11.0 * es, 0, math.tau)
        cr.fill()

    if enemy.slow_timer > 0.0:
        cr.set_source_rgba(0.45, 0.90, 1.0, 0.70)
        cr.set_line_width(max(1.0, 1.5 * es))
        cr.arc(0, -18 * es, 24 * es, math.pi * 0.2, math.pi * 0.8)
        cr.stroke()

    if enemy.burn_timer > 0.0:
        fl = 0.72 + 0.28 * math.sin(t * 14.0)
        for fx_o, fr in ((-10, 11), (2, 14), (12, 9)):
            fg = cairo.RadialGradient(fx_o * es, -14 * es, 1.0 * es, fx_o * es, -14 * es, fr * es)
            fg.add_color_stop_rgba(0.0, 1.0, 0.86, 0.32, 0.65 * fl)
            fg.add_color_stop_rgba(0.55, 1.0, 0.38, 0.10, 0.42 * fl)
            fg.add_color_stop_rgba(1.0, 0.20, 0.08, 0.06, 0.0)
            cr.set_source(fg)
            cr.arc(fx_o * es, -14 * es, fr * es, 0, math.tau)
            cr.fill()

    cr.restore()
