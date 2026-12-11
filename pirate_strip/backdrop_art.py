"""Ground-up painted maritime & lithograph-ink backdrop engine for Pirate Strip."""

from __future__ import annotations

import math
import random
from typing import Optional, Tuple

import cairo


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


def build_oil_canvas_pattern() -> cairo.SurfacePattern:
    """Create a seamless 256x256 warm archival parchment & fine oil-glaze texture."""
    size = 256
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surf)
    prng = random.Random(202)

    # Broad seamless pigment bloom patches
    for _ in range(32):
        bx = prng.uniform(0.0, size)
        by = prng.uniform(0.0, size)
        rad = prng.uniform(26.0, 56.0)
        warm = prng.random() > 0.44
        col = (0.98, 0.90, 0.74) if warm else (0.04, 0.07, 0.14)
        a = prng.uniform(0.010, 0.022)
        for ox in (-size, 0, size):
            for oy in (-size, 0, size):
                if -rad <= bx + ox <= size + rad and -rad <= by + oy <= size + rad:
                    rg = cairo.RadialGradient(bx + ox, by + oy, 0.0, bx + ox, by + oy, rad)
                    rg.add_color_stop_rgba(0.0, col[0], col[1], col[2], a)
                    rg.add_color_stop_rgba(1.0, col[0], col[1], col[2], 0.0)
                    cr.set_source(rg)
                    cr.arc(bx + ox, by + oy, rad, 0.0, math.tau)
                    cr.fill()

    pat = cairo.SurfacePattern(surf)
    pat.set_extend(cairo.EXTEND_REPEAT)
    return pat


def draw_painterly_sky_backdrop(
    cr: cairo.Context,
    w: float,
    water_y: float,
    s: float,
    dist: float,
    t: float,
    tod: float,
    top_rgb: Tuple[float, float, float],
    mid_rgb: Tuple[float, float, float],
    bot_rgb: Tuple[float, float, float],
    night: float,
    storm: bool,
    celestial_x: Optional[float],
    celestial_rgb: Tuple[float, float, float],
) -> None:
    """Render atmospheric horizon glare, sunlit stratus cloud strata & wind-swept sky bands."""
    cr.save()
    hx = celestial_x if celestial_x is not None else w * 0.68

    # Broad atmospheric scattering halo behind horizon
    bloom_col = _lerp_rgb(bot_rgb, celestial_rgb, 0.58 if not storm else 0.18)
    bloom_r = max(w * 0.52, 320.0 * s)
    bloom = cairo.RadialGradient(hx, water_y - 2.0 * s, 4.0 * s, hx, water_y - 2.0 * s, bloom_r)
    bloom_a = (0.18 if storm else 0.48) * (1.0 - night * 0.45)
    bloom.add_color_stop_rgba(0.0, bloom_col[0], bloom_col[1], bloom_col[2], bloom_a)
    bloom.add_color_stop_rgba(0.38, bot_rgb[0], bot_rgb[1], bot_rgb[2], bloom_a * 0.46)
    bloom.add_color_stop_rgba(1.0, top_rgb[0], top_rgb[1], top_rgb[2], 0.0)
    cr.set_source(bloom)
    cr.rectangle(0.0, 0.0, w, water_y + 4.0 * s)
    cr.fill()

    # Broad diagonal atmospheric cloud-veil washes (soft RadialGradients, zero lens seams)
    band_hi = _lerp_rgb(bot_rgb, celestial_rgb, 0.55) if not storm else (0.38, 0.44, 0.52)
    band_lo = _lerp_rgb(mid_rgb, (0.14, 0.18, 0.28), 0.55 if storm else 0.25 + night * 0.48)
    span = max(960.0, w + 360.0 * s)
    for bi in range(4):
        bx = ((bi * 310.0 * s - dist * 0.008 * s - t * (1.8 + bi * 0.3) * s) % span) - 180.0 * s
        by = water_y * (0.24 + (bi % 3) * 0.14)
        bw = (170.0 + (bi % 2) * 90.0) * s
        bh = (16.0 + (bi % 2) * 6.0) * s
        cr.save()
        cr.translate(bx + bw * 0.5, by)
        cr.scale(bw / max(1.0, bh), 1.0)
        wg = cairo.RadialGradient(0.0, -bh * 0.2, 1.0 * s, 0.0, 0.0, bh)
        wg.add_color_stop_rgba(0.0, band_hi[0], band_hi[1], band_hi[2], 0.22 if not storm else 0.14)
        wg.add_color_stop_rgba(0.55, band_lo[0], band_lo[1], band_lo[2], 0.11)
        wg.add_color_stop_rgba(1.0, band_lo[0], band_lo[1], band_lo[2], 0.0)
        cr.set_source(wg)
        cr.arc(0.0, 0.0, bh, 0.0, math.tau)
        cr.fill()
        cr.restore()

    # Distant stratified thunderhead / anvil cloud deck melting smoothly toward horizon mist
    step = max(14.0, 20.0 * max(0.45, s))
    for layer_i, spd, base_h, amp_s, alpha in (
        (0, 0.009, 22.0, 1.0, 0.34),
        (1, 0.016, 13.0, 0.75, 0.42),
    ):
        top_c = _lerp_rgb(band_lo, band_hi, 0.56 if layer_i == 1 else 0.34)
        mist_c = _lerp_rgb(bot_rgb, band_lo, 0.32)
        dg = cairo.LinearGradient(0.0, water_y - 36.0 * s, 0.0, water_y)
        dg.add_color_stop_rgba(0.0, top_c[0], top_c[1], top_c[2], alpha)
        dg.add_color_stop_rgba(0.55, band_lo[0], band_lo[1], band_lo[2], alpha * 0.68)
        dg.add_color_stop_rgba(1.0, mist_c[0], mist_c[1], mist_c[2], 0.02)
        cr.set_source(dg)
        cr.new_path()
        cr.move_to(0.0, water_y + 2.0 * s)
        x = 0.0
        while x <= w + step:
            wx = (x + dist * spd + layer_i * 310.0) * 0.0052
            shelf = (
                math.sin(wx * 1.2) * 7.5
                + math.cos(wx * 2.7 + layer_i * 1.4) * 4.2
                + (1.0 - abs(math.sin(wx * 1.9))) * 4.5
            )
            py = water_y - max(3.0, (base_h + shelf * amp_s)) * s
            cr.line_to(x, py)
            x += step
        cr.line_to(w, water_y + 4.0 * s)
        cr.close_path()
        cr.fill()
    cr.restore()


def _draw_horizon_tall_ship(
    cr: cairo.Context,
    sx: float,
    sy: float,
    sc: float,
    col: Tuple[float, float, float],
    alpha: float,
) -> None:
    """Draw a faint atmospheric silhouette of a three-masted galleon on the horizon."""
    cr.save()
    cr.set_source_rgba(col[0], col[1], col[2], alpha)
    # Hull
    cr.move_to(sx - 9.0 * sc, sy - 0.5 * sc)
    cr.line_to(sx + 8.5 * sc, sy - 0.8 * sc)
    cr.line_to(sx + 12.5 * sc, sy - 2.5 * sc)  # Bowspit tip
    cr.line_to(sx + 6.5 * sc, sy + 2.0 * sc)
    cr.line_to(sx - 7.0 * sc, sy + 2.0 * sc)
    cr.close_path()
    cr.fill()
    # Fore, Main, Mizzen masts + square sail silhouettes
    for mx_o, mh, sw in ((-4.2, 11.5, 4.6), (0.4, 15.0, 5.8), (4.8, 12.0, 4.8)):
        mx = sx + mx_o * sc
        cr.set_line_width(max(0.7, 0.9 * sc))
        cr.move_to(mx, sy)
        cr.line_to(mx, sy - mh * sc)
        cr.stroke()
        # Two stacked square sails
        for y0, y1, fac in ((0.22, 0.58, 1.0), (0.62, 0.88, 0.72)):
            cr.move_to(mx - sw * 0.5 * fac * sc, sy - mh * y1 * sc)
            cr.line_to(mx + sw * 0.5 * fac * sc, sy - mh * y1 * sc)
            _quad_to(cr, mx + sw * 0.7 * fac * sc, sy - mh * ((y0 + y1) * 0.5) * sc, mx + sw * 0.45 * fac * sc, sy - mh * y0 * sc)
            cr.line_to(mx - sw * 0.45 * fac * sc, sy - mh * y0 * sc)
            cr.close_path()
            cr.fill()
    cr.restore()


def draw_painterly_horizon_world(
    cr: cairo.Context,
    w: float,
    water_y: float,
    dist: float,
    t: float,
    s: float,
    bot_rgb: Tuple[float, float, float],
    night: float,
    region_index: int,
) -> None:
    """Render jagged stratified coastal headlands, hazy cliffs, galleons & region citadel peaks."""
    cr.save()
    # Atmospheric horizon haze veil fading sky gently into coastline
    mist_col = _lerp_rgb(bot_rgb, (0.90, 0.86, 0.78), 0.34 * (1.0 - night))
    mist = cairo.LinearGradient(0.0, water_y - 36.0 * s, 0.0, water_y + 3.0 * s)
    mist.add_color_stop_rgba(0.0, mist_col[0], mist_col[1], mist_col[2], 0.0)
    mist.add_color_stop_rgba(1.0, mist_col[0], mist_col[1], mist_col[2], 0.44)
    cr.set_source(mist)
    cr.rectangle(0.0, water_y - 36.0 * s, w, 39.0 * s)
    cr.fill()

    # Three crisp atmospheric depth planes of coastal cliffs & craggy headlands
    sharp = 1.45 if region_index in (2, 4) else (1.20 if region_index == 3 else 1.05)
    for layer, spd, amp_s, tint, alpha in (
        (0, 0.014, 1.28, (0.18, 0.25, 0.36), 0.34),
        (1, 0.030, 0.94, (0.13, 0.20, 0.28), 0.50),
        (2, 0.058, 0.64, (0.08, 0.14, 0.20), 0.68),
    ):
        top_c = _lerp_rgb(bot_rgb, tint, 0.48 + night * 0.38)
        base_c = _lerp_rgb(top_c, bot_rgb, 0.58)
        rg = cairo.LinearGradient(0.0, water_y - 38.0 * s * amp_s, 0.0, water_y)
        rg.add_color_stop_rgba(0.0, top_c[0], top_c[1], top_c[2], alpha)
        rg.add_color_stop_rgba(0.65, top_c[0], top_c[1], top_c[2], alpha * 0.86)
        rg.add_color_stop_rgba(1.0, base_c[0], base_c[1], base_c[2], alpha * 0.30)
        cr.set_source(rg)

        cr.new_path()
        cr.move_to(0.0, water_y + 2.0 * s)
        step = max(8.0, 9.0 * max(0.5, s))
        x = 0.0
        off = dist * spd + layer * 520.0
        while x <= w + step:
            wx = (x + off) * 0.0052
            # Sculpted sea-cliff shelves + sharp peak folds (never round cartoon sine humps)
            ridge = (1.0 - abs(math.sin(wx * 1.18 + layer))) ** 1.65 * 16.0
            cliff = max(-1.0, math.sin(wx * 0.74 + math.sin(wx * 1.65) * 0.8)) * 9.5
            jag = math.sin(wx * 5.1 + layer * 1.9) * 3.4 + math.cos(wx * 9.3) * 1.6
            h_val = max(0.0, ridge + cliff + jag - 2.2)
            if region_index >= 2:
                h_val += max(0.0, math.sin(wx * 2.4 + layer * 2.0)) ** 3 * 12.0 * sharp
            cr.line_to(x, water_y - h_val * amp_s * s)
            x += step
        cr.line_to(w, water_y + 3.0 * s)
        cr.close_path()
        cr.fill()

    # Distant region landmark silhouette integrated cleanly on midground bluff
    sil_col = _lerp_rgb(bot_rgb, (0.08, 0.13, 0.18), 0.66 + night * 0.24)
    span = max(820.0, w * 0.80 + 160.0 * s)
    ax = ((740.0 * s - dist * 0.052 * s) % span) - 60.0 * s

    cr.set_source_rgba(sil_col[0], sil_col[1], sil_col[2], 0.62)
    if region_index == 0:
        # Stone cliffside fortress + stepped keep + cannon embrasures
        cr.move_to(ax - 38 * s, water_y)
        cr.line_to(ax - 28 * s, water_y - 24 * s)
        cr.line_to(ax + 30 * s, water_y - 24 * s)
        cr.line_to(ax + 44 * s, water_y)
        cr.close_path()
        cr.fill()
        cr.rectangle(ax - 18 * s, water_y - 34 * s, 28 * s, 10 * s)
        cr.rectangle(ax + 3 * s, water_y - 43 * s, 10 * s, 19 * s)
        cr.fill()
        # Crenellations + signal fire
        for cx_off in range(-18, 12, 5):
            cr.rectangle(ax + cx_off * s, water_y - 36.5 * s, 2.5 * s, 2.5 * s)
        cr.fill()
        if night > 0.20:
            cr.set_source_rgba(1.0, 0.72, 0.26, 0.68 * night)
            cr.arc(ax + 8.0 * s, water_y - 45.0 * s, 2.2 * s, 0.0, math.tau)
            cr.fill()
    elif region_index == 1:
        # Coastal trade cliff, aqueduct arches & towering harbor windmill
        cr.move_to(ax - 44 * s, water_y)
        _quad_to(cr, ax - 8 * s, water_y - 26 * s, ax + 46 * s, water_y)
        cr.close_path()
        cr.fill()
        # Stepped merchant roofs
        for rx_o, rw, rh in ((-24, 12, 12), (-9, 14, 16), (7, 11, 10)):
            cr.rectangle(ax + rx_o * s, water_y - (10 + rh) * s, rw * s, rh * s)
            cr.move_to(ax + (rx_o - 1) * s, water_y - (10 + rh) * s)
            cr.line_to(ax + (rx_o + rw * 0.5) * s, water_y - (15 + rh) * s)
            cr.line_to(ax + (rx_o + rw + 1) * s, water_y - (10 + rh) * s)
            cr.close_path()
        cr.fill()
        wx, wy = ax + 24 * s, water_y - 26 * s
        cr.move_to(wx - 4.5 * s, water_y - 7 * s)
        cr.line_to(wx - 2.0 * s, wy)
        cr.line_to(wx + 2.0 * s, wy)
        cr.line_to(wx + 4.5 * s, water_y - 7 * s)
        cr.fill()
        cr.set_line_width(max(0.9, 1.15 * s))
        for vi in range(4):
            va = t * 0.85 + vi * (math.pi * 0.5)
            cr.move_to(wx, wy)
            cr.line_to(wx + math.cos(va) * 10.5 * s, wy + math.sin(va) * 10.5 * s)
        cr.stroke()
    elif region_index == 2:
        # Craggy basalt sea-arch
        cr.move_to(ax - 36 * s, water_y)
        cr.line_to(ax - 26 * s, water_y - 34 * s)
        cr.line_to(ax - 8 * s, water_y - 39 * s)
        cr.line_to(ax + 16 * s, water_y - 36 * s)
        cr.line_to(ax + 34 * s, water_y)
        cr.line_to(ax + 13 * s, water_y)
        cr.arc_negative(ax, water_y - 1.5 * s, 13.5 * s, 0.0, math.pi)
        cr.close_path()
        cr.fill()
    elif region_index == 3:
        # Sunken gothic abbey spires in fog + eerie sea-green lancet glow
        cr.rectangle(ax - 22 * s, water_y - 23 * s, 44 * s, 23 * s)
        cr.fill()
        for spx, sph in ((-14, 39), (0, 50), (14, 35)):
            cr.move_to(ax + (spx - 5) * s, water_y - 23 * s)
            cr.line_to(ax + spx * s, water_y - sph * s)
            cr.line_to(ax + (spx + 5) * s, water_y - 23 * s)
            cr.close_path()
            cr.fill()
        cr.set_source_rgba(0.32, 0.94, 0.76, 0.44 + 0.22 * math.sin(t * 2.4))
        for wx_l in (-9, 0, 9):
            cr.arc(ax + wx_l * s, water_y - 13 * s, 1.7 * s, 0.0, math.tau)
        cr.fill()
    else:
        # Volcanic basalt caldera + glowing magma veins + billowing ash plume
        cr.move_to(ax - 50 * s, water_y)
        cr.line_to(ax - 16 * s, water_y - 37 * s)
        cr.line_to(ax - 5 * s, water_y - 32 * s)
        cr.line_to(ax + 8 * s, water_y - 38 * s)
        cr.line_to(ax + 48 * s, water_y)
        cr.close_path()
        cr.fill()
        lava_p = 0.55 + 0.35 * math.sin(t * 2.8)
        cr.set_source_rgba(1.0, 0.44, 0.12, 0.72 * lava_p)
        cr.set_line_width(max(1.2, 1.9 * s))
        cr.move_to(ax - 2 * s, water_y - 32 * s)
        _quad_to(cr, ax - 8 * s, water_y - 16 * s, ax + 5 * s, water_y - 2 * s)
        cr.stroke()
        for sp_i, (sx_o, sy_o, sr_o) in enumerate(((-2, -38, 12), (-9, -45, 14), (-16, -52, 16))):
            px_s = ax + (sx_o - math.sin(t * 0.75 + sp_i) * 2.4) * s
            py_s = water_y + sy_o * s
            pr_s = sr_o * s
            pg = cairo.RadialGradient(px_s, py_s, 1.0, px_s, py_s, pr_s)
            pg.add_color_stop_rgba(0.0, 1.0, 0.52 - sp_i * 0.14, 0.14, (0.34 - sp_i * 0.08) * lava_p)
            pg.add_color_stop_rgba(1.0, 0.20, 0.08, 0.08, 0.0)
            cr.set_source(pg)
            cr.arc(px_s, py_s, pr_s, 0.0, math.tau)
            cr.fill()

    # Ghosted distant horizon three-masted tall ships
    ship_col = _lerp_rgb(bot_rgb, (0.14, 0.21, 0.29), 0.58 + night * 0.25)
    for bi in range(3):
        sx = ((bi * 380.0 * s - dist * 0.042 * s + 140.0 * s) % span) - 50.0 * s
        _draw_horizon_tall_ship(cr, sx, water_y - 1.2 * s, (0.72 + 0.20 * (bi % 2)) * s, ship_col, 0.44 - night * 0.12)

    # Subtle glowing horizon glare line
    glare = _lerp_rgb(bot_rgb, (0.98, 0.94, 0.84), 0.48 * (1.0 - night))
    cr.set_source_rgba(glare[0], glare[1], glare[2], 0.36)
    cr.set_line_width(max(0.8, 1.1 * s))
    cr.move_to(0.0, water_y)
    cr.line_to(w, water_y)
    cr.stroke()
    cr.restore()


def draw_celestial_water_path(
    cr: cairo.Context,
    cx: float,
    water_y: float,
    height: float,
    s: float,
    t: float,
    rgb: Tuple[float, float, float],
    night: float,
    foreground: bool = False,
) -> None:
    """Render an atmospheric shattered reflection path of molten sunlight/moonlight across swells."""
    cr.save()
    depth = max(10.0, height - water_y)
    if not foreground:
        w_glow = max(65.0 * s, 3.0 * depth)
        wg = cairo.RadialGradient(cx, water_y + depth * 0.20, 4.0 * s, cx, water_y + depth * 0.30, w_glow)
        wg.add_color_stop_rgba(0.0, rgb[0], rgb[1], rgb[2], 0.24 if night < 0.4 else 0.18)
        wg.add_color_stop_rgba(1.0, rgb[0], rgb[1], rgb[2], 0.0)
        cr.set_source(wg)
        cr.rectangle(cx - w_glow, water_y, w_glow * 2.0, depth)
        cr.fill()

    rows = 12 if foreground else 14
    a_mul = 0.78 if foreground else 1.0
    for i in range(rows):
        frac = i / rows
        yy = water_y + (2.4 + frac * (depth * 0.90))
        w_span = (11.0 + frac * 68.0 + math.sin(t * 2.2 + i * 0.9) * 5.0) * s
        ox = math.sin(t * 1.7 + i * 1.35) * (3.2 + frac * 8.0) * s
        alpha = max(0.03, (0.34 - frac * 0.25) * (0.86 if night > 0.3 else 1.0)) * a_mul
        rh = (0.85 + frac * 0.85) * s
        rg = cairo.LinearGradient(cx - w_span * 0.5 + ox, yy, cx + w_span * 0.5 + ox, yy)
        rg.add_color_stop_rgba(0.0, rgb[0], rgb[1], rgb[2], 0.0)
        rg.add_color_stop_rgba(0.5, min(1.0, rgb[0] * 1.15), min(1.0, rgb[1] * 1.10), rgb[2], alpha)
        rg.add_color_stop_rgba(1.0, rgb[0], rgb[1], rgb[2], 0.0)
        cr.set_source(rg)
        cr.move_to(cx - w_span * 0.5 + ox, yy)
        cr.line_to(cx + ox, yy - rh)
        cr.line_to(cx + w_span * 0.5 + ox, yy)
        cr.line_to(cx + ox, yy + rh)
        cr.close_path()
        cr.fill()
    cr.restore()


def draw_painterly_ocean_wash(
    cr: cairo.Context,
    w: float,
    h: float,
    water_y: float,
    dist: float,
    t: float,
    s: float,
    base_sea: Tuple[float, float, float],
    celestial_rgb: Tuple[float, float, float],
    night: float,
) -> None:
    """Render perspective sea-chop ribbons, trough shadow strokes & sunlit subsurface glow."""
    depth = h - water_y
    if depth < 8.0 * s:
        return
    cr.save()
    lit_sea = _lerp_rgb(
        (min(1.0, base_sea[0] * 1.48), min(1.0, base_sea[1] * 1.66), min(1.0, base_sea[2] * 1.56)),
        celestial_rgb,
        0.22 * (1.0 - night),
    )
    trough_col = (base_sea[0] * 0.22, base_sea[1] * 0.26, base_sea[2] * 0.38)
    span = max(560.0, w + 180.0 * s)
    for i in range(14):
        frac = (i % 7) / 6.5
        rx = ((i * 135.0 * s - dist * (0.64 + frac * 0.45) * s) % span) - 80.0 * s
        ry = water_y + (4.5 + frac * max(6.0, depth * 0.72)) * s
        rw = (26.0 + (i % 4) * 14.0) * s
        c_col = lit_sea if i % 2 == 0 else trough_col
        c_a = (0.19 * (1.0 - night * 0.32)) if i % 2 == 0 else 0.24
        lg = cairo.LinearGradient(rx - rw * 0.5, ry, rx + rw * 0.5, ry)
        lg.add_color_stop_rgba(0.0, c_col[0], c_col[1], c_col[2], 0.0)
        lg.add_color_stop_rgba(0.5, c_col[0], c_col[1], c_col[2], c_a)
        lg.add_color_stop_rgba(1.0, c_col[0], c_col[1], c_col[2], 0.0)
        cr.set_source(lg)
        cr.set_line_width(max(1.4, (2.0 + frac * 2.0) * s))
        cr.move_to(rx - rw * 0.5, ry)
        _quad_to(cr, rx, ry - 2.6 * s * math.sin(t * 1.5 + i), rx + rw * 0.5, ry)
        cr.stroke()
    cr.restore()


def draw_atmospheric_glaze(
    cr: cairo.Context,
    w: float,
    h: float,
    night: float,
    storm: bool,
    grain_pattern: cairo.SurfacePattern,
) -> None:
    """Apply warm parchment oil-glaze and cinematic edge framing vignette."""
    cr.save()
    cr.set_source(grain_pattern)
    cr.paint_with_alpha(0.16 if not storm else 0.22)

    vig_a = 0.30 if storm else (0.26 if night > 0.4 else 0.16)
    vig = cairo.LinearGradient(0.0, 0.0, w, 0.0)
    vig.add_color_stop_rgba(0.0, 0.02, 0.03, 0.06, vig_a)
    vig.add_color_stop_rgba(0.09, 0.02, 0.03, 0.06, 0.0)
    vig.add_color_stop_rgba(0.91, 0.02, 0.03, 0.06, 0.0)
    vig.add_color_stop_rgba(1.0, 0.02, 0.03, 0.06, vig_a)
    cr.set_source(vig)
    cr.rectangle(0.0, 0.0, w, h)
    cr.fill()
    cr.restore()
