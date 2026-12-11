"""High-detail Cairo renderer for Pirate Strip."""

from __future__ import annotations

import math
from typing import Sequence, Tuple

import cairo

from .backdrop_art import (
    build_oil_canvas_pattern,
    draw_atmospheric_glaze,
    draw_celestial_water_path,
    draw_painterly_horizon_world,
    draw_painterly_ocean_wash,
    draw_painterly_sky_backdrop,
)
from .engine import PirateEngine, wave_angle, wave_height
from .living_sea_art import (
    _draw_coastal_palm,
    draw_crisp_crew_cheers,
    draw_harbor_extras,
    draw_landmark_extra,
    draw_ship_living_details,
    draw_sky_magic,
    draw_surface_creatures_and_props,
    draw_underwater_creatures,
)
from .models import EnemyShip, FloatingLoot, Landmark, STARTER_SHIPS, ship_class_name
from .ship_art import (
    draw_enemy_ship_detailed,
    draw_player_ship_detailed,
    draw_ship_water_reflection,
    palette_rgb,
)


def _lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def _quad_to(
    cr: cairo.Context, cx: float, cy: float, x: float, y: float
) -> None:
    x0, y0 = cr.get_current_point()
    cr.curve_to(
        x0 + (2.0 / 3.0) * (cx - x0),
        y0 + (2.0 / 3.0) * (cy - y0),
        x + (2.0 / 3.0) * (cx - x),
        y + (2.0 / 3.0) * (cy - y),
        x,
        y,
    )


def _lerp_rgb(
    c1: Tuple[float, float, float],
    c2: Tuple[float, float, float],
    t: float,
) -> Tuple[float, float, float]:
    return (_lerp(c1[0], c2[0], t), _lerp(c1[1], c2[1], t), _lerp(c1[2], c2[2], t))


def _clamp_rgb(rgb: Tuple[float, float, float]) -> Tuple[float, float, float]:
    return (
        max(0.0, min(1.0, rgb[0])),
        max(0.0, min(1.0, rgb[1])),
        max(0.0, min(1.0, rgb[2])),
    )


def _sample_gradient(
    stops: Sequence[Tuple[float, Tuple[float, float, float]]], t: float
) -> Tuple[float, float, float]:
    t = t % 1.0
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t0 <= t <= t1:
            span = max(1e-6, t1 - t0)
            return _lerp_rgb(c0, c1, (t - t0) / span)
    return stops[0][1]


SKY_TOP_STOPS = [
    (0.00, (0.02, 0.04, 0.10)),
    (0.18, (0.08, 0.12, 0.24)),
    (0.26, (0.11, 0.22, 0.38)),
    (0.45, (0.10, 0.26, 0.44)),
    (0.66, (0.14, 0.20, 0.36)),
    (0.75, (0.16, 0.10, 0.22)),
    (0.86, (0.05, 0.07, 0.14)),
    (1.00, (0.02, 0.04, 0.10)),
]

SKY_MID_STOPS = [
    (0.00, (0.05, 0.08, 0.16)),
    (0.18, (0.28, 0.22, 0.30)),
    (0.26, (0.28, 0.42, 0.56)),
    (0.45, (0.28, 0.48, 0.62)),
    (0.66, (0.44, 0.34, 0.40)),
    (0.75, (0.50, 0.24, 0.24)),
    (0.86, (0.10, 0.11, 0.20)),
    (1.00, (0.05, 0.08, 0.16)),
]

SKY_BOT_STOPS = [
    (0.00, (0.07, 0.11, 0.20)),
    (0.18, (0.64, 0.44, 0.36)),
    (0.26, (0.76, 0.68, 0.56)),
    (0.45, (0.62, 0.72, 0.78)),
    (0.66, (0.78, 0.56, 0.40)),
    (0.75, (0.86, 0.44, 0.24)),
    (0.86, (0.16, 0.15, 0.26)),
    (1.00, (0.07, 0.11, 0.20)),
]


class PirateRenderer:
    """Painterly oil-canvas renderer with multi-depth oceans, beacons, and crisp overlays."""

    def __init__(self) -> None:
        self._pixel_buf: cairo.ImageSurface | None = None
        self._buf_dims: Tuple[int, int] = (0, 0)
        self._oil_pattern = build_oil_canvas_pattern()

    def render(
        self, cr: cairo.Context, width: float, height: float, engine: PirateEngine
    ) -> None:
        engine.set_viewport(width, height)
        px_size = 1
        buf_w = max(140, int(math.ceil(width)))
        buf_h = max(48, int(math.ceil(height)))

        if self._pixel_buf is None or self._buf_dims != (buf_w, buf_h):
            self._pixel_buf = cairo.ImageSurface(cairo.FORMAT_ARGB32, buf_w, buf_h)
            self._buf_dims = (buf_w, buf_h)

        buf_cr = cairo.Context(self._pixel_buf)
        buf_cr.set_antialias(cairo.ANTIALIAS_GOOD)
        buf_cr.save()
        buf_cr.scale(1.0 / px_size, 1.0 / px_size)
        self._render_pixel_world(buf_cr, width, height, engine)
        buf_cr.restore()

        # Blit ocean world with crisp bilinear sampling
        cr.save()
        cr.scale(px_size, px_size)
        cr.set_source_surface(self._pixel_buf, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BILINEAR)
        cr.paint()
        cr.restore()

        # Crisp high-resolution text, boss nameplates, and Autopirate Flash
        self._render_crisp_overlays(cr, width, height, engine)

    def _render_pixel_world(
        self, cr: cairo.Context, width: float, height: float, engine: PirateEngine
    ) -> None:
        st = engine.state
        s = engine.render_scale()
        water_y = engine.waterline_y()
        ship_x = engine.ship_screen_x()
        storm = st.weather == "storm"
        region = engine.current_region()

        cr.save()
        if st.shake_timer > 0.0 and st.shake_strength > 0.0:
            sx = math.sin(st.ocean_time * 75.0) * st.shake_strength * s
            sy = math.cos(st.ocean_time * 93.0) * st.shake_strength * 0.7 * s
            cr.translate(sx, sy)

        # 1. Multi-stop Atmospheric Sky
        top_rgb = _sample_gradient(SKY_TOP_STOPS, st.time_of_day)
        mid_rgb = _sample_gradient(SKY_MID_STOPS, st.time_of_day)
        bot_rgb = _sample_gradient(SKY_BOT_STOPS, st.time_of_day)
        rt = region.sky_tint
        top_rgb = _clamp_rgb((top_rgb[0] + rt[0], top_rgb[1] + rt[1], top_rgb[2] + rt[2]))
        mid_rgb = _clamp_rgb((mid_rgb[0] + rt[0], mid_rgb[1] + rt[1], mid_rgb[2] + rt[2]))
        bot_rgb = _clamp_rgb((bot_rgb[0] + rt[0], bot_rgb[1] + rt[1], bot_rgb[2] + rt[2]))

        if storm:
            top_rgb = _lerp_rgb(top_rgb, (0.10, 0.14, 0.22), 0.66)
            mid_rgb = _lerp_rgb(mid_rgb, (0.15, 0.20, 0.28), 0.64)
            bot_rgb = _lerp_rgb(bot_rgb, (0.22, 0.27, 0.35), 0.60)
        if st.lightning_flash > 0.01:
            top_rgb = _lerp_rgb(top_rgb, (0.85, 0.90, 1.0), st.lightning_flash * 0.7)
            mid_rgb = _lerp_rgb(mid_rgb, (0.90, 0.94, 1.0), st.lightning_flash * 0.7)
            bot_rgb = _lerp_rgb(bot_rgb, (0.94, 0.96, 1.0), st.lightning_flash * 0.7)

        sky_grad = cairo.LinearGradient(0, 0, 0, water_y)
        sky_grad.add_color_stop_rgb(0.0, *top_rgb)
        sky_grad.add_color_stop_rgb(0.55, *mid_rgb)
        sky_grad.add_color_stop_rgb(1.0, *bot_rgb)
        cr.set_source(sky_grad)
        cr.rectangle(-12, -12, width + 24, water_y + 18)
        cr.fill()

        day_dist = abs(((st.time_of_day - 0.45 + 0.5) % 1.0) - 0.5)
        night_alpha = max(0.0, min(1.0, (day_dist - 0.22) * 4.0))

        # 2. Stars & Sun/Moon (+ track celestial X for sea reflection)
        if night_alpha > 0.02 and not storm:
            self._draw_stars(cr, width, water_y, st.ocean_time, night_alpha)
        celestial_x, celestial_rgb, moon_xy = (None, (1.0, 0.9, 0.6), (None, None))
        if not storm:
            celestial_x, celestial_rgb, moon_xy = self._draw_sun_moon(
                cr, width, water_y, st.time_of_day, s
            )

        draw_painterly_sky_backdrop(
            cr,
            width,
            water_y,
            s,
            st.distance,
            st.ocean_time,
            st.time_of_day,
            top_rgb,
            mid_rgb,
            bot_rgb,
            night_alpha,
            storm,
            celestial_x,
            celestial_rgb,
        )

        draw_sky_magic(cr, width, water_y, s, engine, night_alpha, storm, moon_xy)

        # Crepuscular atmospheric light shafts slanting through sky
        if celestial_x is not None or storm:
            self._draw_sun_beams(
                cr,
                width,
                water_y,
                s,
                st.ocean_time,
                celestial_x if celestial_x is not None else width * 0.62,
                celestial_rgb if celestial_x is not None else (0.58, 0.72, 0.90),
                night_alpha,
                storm,
            )

        # 3. Sculpted Rim-Lit Clouds, Seagulls, Tailwinds
        warm_rim = _lerp_rgb((1.0, 0.99, 0.94), bot_rgb, 0.35)
        cloud_hi = _lerp_rgb(warm_rim, (0.38, 0.44, 0.58), max(night_alpha, 0.58 if storm else 0.0))
        cloud_lo = _lerp_rgb((0.68, 0.76, 0.88), (0.18, 0.22, 0.32), max(night_alpha, 0.66 if storm else 0.0))
        for c in st.clouds:
            self._draw_cloud(
                cr,
                c.x_frac * width,
                c.y_frac * water_y,
                c.scale * s,
                cloud_hi,
                cloud_lo,
                0.88 - night_alpha * 0.32,
                celestial_x=celestial_x,
            )

        if st.weather == "tailwind":
            self._draw_tailwind(cr, width, water_y, st.ocean_time, s)
        elif not storm and night_alpha < 0.45 and st.phase != "port":
            self._draw_seagulls(cr, width, water_y, st.ocean_time, s)

        # Pass horizon render calls from _draw_horizon_ridge -> draw_painterly_horizon_world cleanly with time
        draw_painterly_horizon_world(cr, width, water_y, st.distance, st.ocean_time, s, bot_rgb, night_alpha, st.region_index)

        # 5. Mid-Distance Landmarks & Approaching Harbor
        for lm in st.landmarks:
            lx = ship_x + lm.dx * s
            if -160 * s <= lx <= width + 160 * s:
                self._draw_landmark(cr, lm, lx, water_y, s, night_alpha, st.ocean_time)

        if st.phase == "port":
            draw_harbor_extras(cr, ship_x + 102 * s, water_y, s, night_alpha, st.region_index)
            self._draw_harbor_dock(
                cr, ship_x + 102 * s, water_y, s, night_alpha, st.ocean_time, st.region_index
            )
        elif st.depart_slide > 0.0:
            hx = ship_x + (102 - (1.0 - st.depart_slide) * 380.0) * s
            draw_harbor_extras(cr, hx, water_y, s, night_alpha, st.region_index)
            self._draw_harbor_dock(
                cr, hx, water_y, s, night_alpha, st.ocean_time, st.region_index
            )
        elif st.port_heading and st.port_timer <= 30.0:
            approach_frac = max(0.0, min(1.0, st.port_timer / 30.0))
            hx = ship_x + (110 + approach_frac * (width - ship_x)) * 0.95
            draw_harbor_extras(cr, hx, water_y, s * 0.9, night_alpha, st.region_index)
            self._draw_harbor_dock(
                cr, hx, water_y, s * 0.9, night_alpha, st.ocean_time, st.region_index
            )

        # 6. Far Ocean Layer
        base_sea = region.water_rgb
        far_top = _lerp_rgb(
            _clamp_rgb((base_sea[0] * 0.95, base_sea[1] * 0.90, base_sea[2] * 0.95)),
            (0.04, 0.12, 0.26),
            max(night_alpha, 0.45 if storm else 0.0),
        )
        far_bot = _lerp_rgb(
            (base_sea[0] * 0.45, base_sea[1] * 0.45, base_sea[2] * 0.55),
            (0.02, 0.06, 0.15),
            max(night_alpha, 0.45 if storm else 0.0),
        )
        self._draw_wave_layer(
            cr,
            width,
            height,
            water_y - 9.5 * s,
            st.distance * 0.55,
            st.ocean_time * 0.72,
            s,
            far_top,
            far_bot,
            amp=3.4 if storm else 2.4,
            freq=0.022,
        )

        # Sun/Moon molten reflection highway + sparkling wave glints
        if celestial_x is not None:
            draw_celestial_water_path(
                cr, celestial_x, water_y, height, s, st.ocean_time, celestial_rgb, night_alpha
            )
            self._draw_sea_shimmer(
                cr, celestial_x, water_y, height, s, st.ocean_time, celestial_rgb
            )

        # 7. Enemy Ships & Sea Monsters (anchored directly onto Mid-Ocean surface so they never float above water)
        mid_base_y = water_y - 2.2 * s
        mid_off = st.distance * 0.82
        mid_t = st.ocean_time * 0.88
        mid_amp = 4.6 if storm else 3.4
        mid_freq = 0.028

        for enemy in st.enemies:
            ex = ship_x + enemy.dx * s
            if -140 * s <= ex <= width + 140 * s:
                mid_wy = self._wave_surface_y(
                    mid_base_y, mid_off, mid_t, ex, s, mid_amp, mid_freq
                )
                mid_wy_r = self._wave_surface_y(
                    mid_base_y, mid_off, mid_t, ex + 14.0 * s, s, mid_amp, mid_freq
                )
                mid_wy_l = self._wave_surface_y(
                    mid_base_y, mid_off, mid_t, ex - 14.0 * s, s, mid_amp, mid_freq
                )
                far_wy = self._wave_surface_y(
                    water_y - 9.5 * s,
                    st.distance * 0.55,
                    st.ocean_time * 0.72,
                    ex,
                    s,
                    3.4 if storm else 2.4,
                    0.022,
                )
                # Keep enemy waterline submerged in mid-ocean and safely below far-ocean horizon
                ey = (
                    max(mid_wy - 1.8 * s, far_wy + 2.2 * s)
                    + enemy.sink_progress * 36.0 * s
                )
                angle = math.atan2(mid_wy_r - mid_wy_l, 28.0 * s) * 0.80
                angle -= enemy.recoil * 0.09
                if enemy.sinking:
                    angle += enemy.sink_progress * 0.45
                if enemy.kind in ("kraken", "boss_kraken"):
                    k_scale = 0.78 if enemy.is_boss else 0.54
                    self._draw_kraken(cr, enemy, ex, ey + 1.5 * s, s * k_scale, st.ocean_time)
                elif enemy.kind in ("serpent", "boss_serpent"):
                    s_scale = 0.76 if enemy.is_boss else 0.54
                    self._draw_serpent(cr, enemy, ex, ey + 2.0 * s, s * s_scale, st.ocean_time)
                else:
                    self._draw_enemy_ship(
                        cr, enemy, ex, ey, s * 0.52, angle, night_alpha, st.ocean_time
                    )

        # Underwater creatures & sub-surface diagonal caustics
        draw_underwater_creatures(cr, engine, water_y, s, night_alpha)
        if not storm or night_alpha < 0.5:
            self._draw_underwater_caustics(
                cr, width, height, water_y, st.distance, st.ocean_time, s, night_alpha, celestial_rgb
            )

        # Subtle ripple-sliced reflections for surface enemy vessels
        for enemy in st.enemies:
            if enemy.sinking or enemy.kind in ("submersible", "kraken", "boss_kraken", "serpent", "boss_serpent"):
                continue
            ex = ship_x + enemy.dx * s
            if -120 * s <= ex <= width + 120 * s:
                draw_ship_water_reflection(
                    cr,
                    ex,
                    water_y + 1.5 * s,
                    s * 0.82,
                    st.ocean_time + enemy.uid * 0.3,
                    (0.18, 0.14, 0.14),
                    (0.55, 0.24, 0.24),
                    lantern_rgb=(0.95, 0.72, 0.28) if night_alpha > 0.25 else None,
                    width_scale=0.88,
                )

        # 8. Mid-Ocean Layer (separates enemy parallel lane from foreground ship)
        mid_top = _lerp_rgb(
            base_sea,
            (0.04, 0.14, 0.28),
            max(night_alpha, 0.45 if storm else 0.0),
        )
        mid_bot = _lerp_rgb(
            (base_sea[0] * 0.48, base_sea[1] * 0.48, base_sea[2] * 0.58),
            (0.02, 0.06, 0.14),
            max(night_alpha, 0.45 if storm else 0.0),
        )
        self._draw_wave_layer(
            cr,
            width,
            height,
            mid_base_y,
            mid_off,
            mid_t,
            s,
            mid_top,
            mid_bot,
            amp=mid_amp,
            freq=mid_freq,
            alpha=0.96,
        )

        draw_painterly_ocean_wash(
            cr,
            width,
            height,
            water_y,
            st.distance,
            st.ocean_time,
            s,
            base_sea,
            celestial_rgb,
            night_alpha,
        )
        draw_surface_creatures_and_props(cr, engine, water_y, s, night_alpha)

        # 9. Floating Loot & Powder Kegs
        for item in st.loot:
            ix, iy = engine.world_to_screen(
                item.dx,
                wave_height(st.distance + item.dx, st.ocean_time, storm)
                + math.sin(item.bob_phase) * 1.5,
            )
            if -60 <= ix <= width + 60:
                self._draw_loot(cr, item, ix, iy, s, st.ocean_time)

        # 10. Player Vessel (+ water reflection & weighted ocean pitch)
        player_wy = wave_height(st.distance + st.player_dx, st.ocean_time, storm) * 0.72
        player_angle = (
            wave_angle(st.distance + st.player_dx, st.ocean_time, storm) * 0.75
            + math.sin(st.ocean_time * 1.35) * 0.018
        )
        player_angle -= st.player_recoil * 0.085
        if st.phase == "sunk":
            player_wy += st.sink_progress * 34.0
            player_angle += st.sink_progress * 0.48
        px, py = engine.world_to_screen(st.player_dx, player_wy + st.player_dy)

        # Player ship hull, sail & lantern reflection undulating across waves
        ship_spec = STARTER_SHIPS.get(st.ship_id, STARTER_SHIPS["sloop"])
        sclass_w = {"Sloop": 1.0, "Brigantine": 1.08, "Galleon": 1.16, "Dreadnought": 1.24}.get(
            ship_class_name(st.level), 1.0
        )
        sail_col_ref = palette_rgb(engine.hall_of_fame.livery.sail_color)
        lant_col_ref = (
            ((0.40, 0.96, 0.80) if st.ship_id == "phantom" else (1.0, 0.84, 0.34))
            if (night_alpha > 0.14 or st.upgrades.luck >= 2 or st.weather == "storm")
            else None
        )
        draw_ship_water_reflection(
            cr,
            px,
            max(water_y + 2.0 * s, py + 4.0 * s),
            s,
            st.ocean_time,
            ship_spec.hull_top_rgb,
            sail_col_ref,
            lantern_rgb=lant_col_ref,
            width_scale=sclass_w,
        )

        self._draw_player_ship(
            cr,
            px,
            py,
            s,
            player_angle,
            engine,
            night_alpha,
        )
        draw_ship_living_details(
            cr, px, py, s, player_angle, engine, night_alpha
        )

        # 11. Cannonballs & Fiery/Smoke/Chain Ballistic Ribbons + Grappling Hooks
        if st.board_line_timer > 0.0:
            bt_x, bt_y = engine.world_to_screen(st.board_target_dx, -10.0)
            b_alpha = min(1.0, st.board_line_timer / 0.75)
            cr.set_source_rgba(0.92, 0.80, 0.46, 0.88 * b_alpha)
            cr.set_line_width(max(1.1, 1.7 * s))
            for yo in (-12.0, -4.0):
                cr.move_to(px + 12.0 * s, py + yo * s)
                _quad_to(cr, (px + bt_x) * 0.5, min(py, bt_y) + 6.0 * s, bt_x, bt_y + yo * 0.5 * s)
            cr.stroke()

        for ball in st.cannonballs:
            bx, by = engine.world_to_screen(ball.dx, ball.dy)
            ak = getattr(ball, "ammo_kind", "iron")
            if ball.trail:
                t_pts = [engine.world_to_screen(tx, ty) for tx, ty in ball.trail] + [(bx, by)]
                n_seg = len(t_pts) - 1
                for ti in range(n_seg):
                    frac = (ti + 1) / max(1, n_seg)
                    x0, y0 = t_pts[ti]
                    x1, y1 = t_pts[ti + 1]
                    if ak == "blaze":
                        cr.set_source_rgba(1.0, 0.44 + frac * 0.40, 0.12, 0.18 + frac * 0.65)
                        cr.set_line_width(max(1.4, (1.8 + frac * 4.2) * s))
                    elif ak == "chain":
                        cr.set_source_rgba(0.45, 0.90, 1.0, 0.14 + frac * 0.52)
                        cr.set_line_width(max(1.1, (1.1 + frac * 2.8) * s))
                    elif ball.crit:
                        cr.set_source_rgba(1.0, 0.56 + frac * 0.30, 0.16, 0.14 + frac * 0.56)
                        cr.set_line_width(max(1.2, (1.4 + frac * 3.8) * s))
                    else:
                        cr.set_source_rgba(0.84, 0.88, 0.94, 0.10 + frac * 0.34)
                        cr.set_line_width(max(1.0, (0.9 + frac * 2.5) * s))
                    cr.move_to(x0, y0)
                    cr.line_to(x1, y1)
                    cr.stroke()
            if ak == "chain":
                spin = st.ocean_time * 18.0 + ball.dx * 0.15
                dx_c = math.cos(spin) * 4.5 * s
                dy_c = math.sin(spin) * 4.5 * s
                cr.set_source_rgb(0.68, 0.88, 0.96)
                cr.set_line_width(max(1.1, 1.4 * s))
                cr.move_to(bx - dx_c, by - dy_c)
                cr.line_to(bx + dx_c, by + dy_c)
                cr.stroke()
                cr.set_source_rgb(0.16, 0.22, 0.28)
                cr.arc(bx - dx_c, by - dy_c, 2.8 * s, 0, math.tau)
                cr.arc(bx + dx_c, by + dy_c, 2.8 * s, 0, math.tau)
                cr.fill()
            elif ak == "blaze":
                cr.set_source_rgba(1.0, 0.45, 0.10, 0.55)
                cr.arc(bx, by, 8.2 * s, 0, math.tau)
                cr.fill()
                cr.set_source_rgb(1.0, 0.82, 0.24)
                cr.arc(bx, by, 4.4 * s, 0, math.tau)
                cr.fill()
            else:
                if ball.crit:
                    cr.set_source_rgba(1.0, 0.68, 0.18, 0.48)
                    cr.arc(bx, by, 7.6 * s, 0, math.tau)
                    cr.fill()
                cr.set_source_rgb(0.12, 0.14, 0.18)
                cr.arc(bx, by, (4.8 if ball.crit else 4.2) * s, 0, math.tau)
                cr.fill()
                cr.set_source_rgba(1.0, 0.88, 0.55, 0.72)
                cr.arc(bx - 1.1 * s, by - 1.1 * s, 1.5 * s, 0, math.tau)
                cr.fill()

        # 12. Foreground Ocean Layer with Gradient & Specular Crests
        front_top = _lerp_rgb(
            _clamp_rgb((base_sea[0] * 1.18, base_sea[1] * 1.12, base_sea[2] * 1.12)),
            (0.05, 0.17, 0.34),
            max(night_alpha, 0.45 if storm else 0.0),
        )
        front_bot = _lerp_rgb(
            (base_sea[0] * 0.38, base_sea[1] * 0.42, base_sea[2] * 0.52),
            (0.01, 0.05, 0.12),
            max(night_alpha, 0.45 if storm else 0.0),
        )
        crest = _lerp_rgb((0.78, 0.94, 1.0), (0.36, 0.56, 0.78), night_alpha)
        if getattr(st, "gold_rush_timer", 0.0) > 0.0:
            crest = _lerp_rgb(crest, (1.0, 0.88, 0.34), 0.72)
        self._draw_wave_layer(
            cr,
            width,
            height,
            water_y + 4.2 * s,
            st.distance,
            st.ocean_time,
            s,
            front_top,
            front_bot,
            amp=5.2 if storm else 3.8,
            freq=0.030,
            alpha=0.84,
            crest_color=crest,
        )

        if night_alpha > 0.35:
            self._draw_bioluminescence(cr, width, height, water_y, st.ocean_time, night_alpha, s)

        # Foreground molten sun/moon glints & broken reflection highlights on top of ocean swells
        if celestial_x is not None:
            draw_celestial_water_path(
                cr,
                celestial_x,
                water_y + 3.0 * s,
                height,
                s,
                st.ocean_time,
                celestial_rgb,
                night_alpha,
                foreground=True,
            )
            self._draw_sea_shimmer(
                cr, celestial_x, water_y + 4.0 * s, height, s, st.ocean_time, celestial_rgb
            )

        # Foreground surface shimmer reflections visible on ocean waves
        draw_ship_water_reflection(
            cr,
            px,
            max(water_y + 3.0 * s, py + 5.0 * s),
            s,
            st.ocean_time,
            ship_spec.hull_top_rgb,
            sail_col_ref,
            lantern_rgb=lant_col_ref,
            width_scale=sclass_w,
        )
        if st.phase == "port":
            hx_dock = ship_x + 102 * s
            for bi in range(4):
                ry = water_y + (5.5 + bi * 4.0) * s
                rx = hx_dock - 50 * s + math.sin(st.ocean_time * 3.8 + bi * 1.4) * 2.4 * s
                rw = (5.0 - bi * 0.7) * s
                la = max(0.05, (0.28 + night_alpha * 0.28) - bi * 0.06)
                lg_p = cairo.LinearGradient(rx - rw, ry, rx + rw, ry)
                lg_p.add_color_stop_rgba(0.0, 1.0, 0.80, 0.34, 0.0)
                lg_p.add_color_stop_rgba(0.5, 1.0, 0.80, 0.34, la)
                lg_p.add_color_stop_rgba(1.0, 1.0, 0.80, 0.34, 0.0)
                cr.set_source(lg_p)
                cr.move_to(rx - rw, ry)
                cr.line_to(rx, ry - 0.8 * s)
                cr.line_to(rx + rw, ry)
                cr.line_to(rx, ry + 0.8 * s)
                cr.close_path()
                cr.fill()

        if storm:
            self._draw_rain(cr, width, height, st.ocean_time, s)

        # 13. Particles (tumbling timber splinters, frothy water geysers & spray)
        for p in st.particles:
            px, py = engine.world_to_screen(p.dx, p.dy)
            alpha = max(0.0, min(1.0, p.life / p.max_life))
            if p.kind == "geyser":
                pw = max(0.9, p.size * s * 0.38 * alpha)
                ph = max(3.5, (5.5 + abs(p.vy) * 0.22) * s * alpha)
                cr.set_source_rgba(p.color[0], p.color[1], p.color[2], alpha * 0.62)
                cr.move_to(px - pw, py + ph * 0.3)
                cr.line_to(px, py - ph * 0.65)
                cr.line_to(px + pw, py + ph * 0.3)
                cr.close_path()
                cr.fill()
                cr.set_source_rgba(1.0, 1.0, 1.0, alpha * 0.84)
                cr.arc(px, py - ph * 0.62, max(0.9, pw * 0.9), 0, math.tau)
                cr.arc(px + pw * 0.6, py - ph * 0.38, max(0.7, pw * 0.55), 0, math.tau)
                cr.fill()
            elif p.kind == "debris":
                cr.save()
                cr.translate(px, py)
                spin = (p.max_life - p.life) * (7.5 if p.vx >= 0 else -7.5) + p.dx * 0.08
                cr.rotate(spin)
                w = max(2.2, p.size * s * 1.45)
                h = max(1.1, p.size * s * 0.55)
                cr.set_source_rgba(p.color[0], p.color[1], p.color[2], min(1.0, alpha * 1.05))
                cr.rectangle(-w * 0.5, -h * 0.5, w, h)
                cr.fill_preserve()
                cr.set_source_rgba(0.10, 0.06, 0.04, alpha * 0.72)
                cr.set_line_width(max(0.6, 0.7 * s))
                cr.stroke()
                cr.restore()
            else:
                cr.set_source_rgba(p.color[0], p.color[1], p.color[2], alpha * 0.88)
                cr.arc(px, py, max(1.0, p.size * s * (0.5 + 0.5 * alpha)), 0, math.tau)
                cr.fill()

        # 14. Oil-canvas glaze + atmospheric edge vignette + slim bottom progress bar
        draw_atmospheric_glaze(
            cr,
            width,
            height,
            night_alpha,
            storm,
            self._oil_pattern,
        )
        prog = max(0.0, min(1.0, st.region_progress / max(1.0, region.length)))
        cr.set_source_rgba(0.04, 0.06, 0.12, 0.55)
        cr.rectangle(0, height - 3.5, width, 3.5)
        cr.fill()
        boss_out = any(e.is_boss and not e.sinking for e in st.enemies)
        if boss_out:
            cr.set_source_rgb(0.95, 0.30, 0.28)
        else:
            cr.set_source_rgb(0.95, 0.78, 0.25)
        cr.rectangle(0, height - 3.5, width * prog, 3.5)
        cr.fill()

        cr.restore()

    def _render_crisp_overlays(
        self, cr: cairo.Context, width: float, height: float, engine: PirateEngine
    ) -> None:
        st = engine.state
        s = engine.render_scale()
        water_y = engine.waterline_y()
        ship_x = engine.ship_screen_x()
        storm = st.weather == "storm"

        # Floating Texts
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(max(11.0, 12.5 * s))
        for txt in st.texts:
            tx, ty = engine.world_to_screen(txt.dx, txt.dy)
            alpha = max(0.0, min(1.0, txt.life / txt.max_life))
            ext = cr.text_extents(txt.text)
            cr.set_source_rgba(0.0, 0.0, 0.0, alpha * 0.70)
            cr.move_to(tx - ext.width / 2 + 1, ty + 1)
            cr.show_text(txt.text)
            cr.set_source_rgba(txt.color[0], txt.color[1], txt.color[2], alpha)
            cr.move_to(tx - ext.width / 2, ty)
            cr.show_text(txt.text)

        draw_crisp_crew_cheers(cr, engine, s)

        # Boss, Prize & Board-Ready Nameplates
        for enemy in st.enemies:
            if enemy.sinking:
                continue
            can_board = engine.can_board_enemy(enemy) and st.board_cooldown <= 0.0
            if (enemy.is_boss and enemy.name) or enemy.is_prize or can_board:
                ex = ship_x + enemy.dx * s
                ey = (
                    water_y
                    - 9.5 * s
                    + wave_height(st.distance + enemy.dx, st.ocean_time, storm) * 0.85 * s
                )
                top_y = ey - (52 if enemy.is_boss else 46) * s
                cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.set_font_size(max(9.5, 10.5 * s))
                if can_board:
                    label = "⚔ BOARD [C]"
                    col = (0.42, 0.98, 0.72)
                elif enemy.is_prize:
                    label = "✦ GOLD PRIZE ✦"
                    col = (1.0, 0.88, 0.28)
                else:
                    label = f"★ {enemy.name}"
                    col = (1.0, 0.86, 0.34)
                ext = cr.text_extents(label)
                cr.set_source_rgba(0.0, 0.0, 0.0, 0.75)
                cr.move_to(ex - ext.width / 2 + 1, top_y + 1)
                cr.show_text(label)
                cr.set_source_rgb(*col)
                cr.move_to(ex - ext.width / 2, top_y)
                cr.show_text(label)

        # BIG FLASH: "AUTOPIRATE ENGAGED"
        if st.autopirate_flash_timer > 0.0:
            p = st.autopirate_flash_timer / 1.9
            flash_alpha = min(1.0, p * 1.4)
            # Screen-wide bright gold/cyan pulse in first 0.45s
            if p > 0.72:
                pulse = (p - 0.72) / 0.28
                cr.set_source_rgba(1.0, 0.90, 0.38, pulse * 0.36)
                cr.rectangle(0, 0, width, height)
                cr.fill()

            banner = "★ AUTOPIRATE ENGAGED ★"
            cr.select_font_face("Monospace", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(max(18.0, min(34.0, height * 0.17)))
            ext = cr.text_extents(banner)
            bx = width * 0.5 - ext.width * 0.5
            by = height * 0.52 + ext.height * 0.35

            # Backing pixel-styled banner strip
            pad_x, pad_y = 18.0, 10.0
            cr.set_source_rgba(0.05, 0.09, 0.16, flash_alpha * 0.84)
            cr.rectangle(
                bx - pad_x,
                by - ext.height - pad_y,
                ext.width + pad_x * 2,
                ext.height + pad_y * 2,
            )
            cr.fill()
            cr.set_source_rgba(1.0, 0.82, 0.22, flash_alpha * 0.95)
            cr.set_line_width(2.5)
            cr.rectangle(
                bx - pad_x,
                by - ext.height - pad_y,
                ext.width + pad_x * 2,
                ext.height + pad_y * 2,
            )
            cr.stroke()

            cr.set_source_rgba(0.0, 0.0, 0.0, flash_alpha * 0.85)
            cr.move_to(bx + 2, by + 2)
            cr.show_text(banner)
            cr.set_source_rgba(1.0, 0.90, 0.32, flash_alpha)
            cr.move_to(bx, by)
            cr.show_text(banner)

    def _draw_stars(
        self, cr: cairo.Context, w: float, water_y: float, t: float, alpha: float
    ) -> None:
        # Subtle diagonal Milky Way galactic haze at deep night
        if alpha > 0.25:
            mw = cairo.LinearGradient(w * 0.15, 0, w * 0.85, water_y * 0.85)
            mw.add_color_stop_rgba(0.0, 0.45, 0.58, 0.88, 0.0)
            mw.add_color_stop_rgba(0.5, 0.56, 0.68, 0.96, alpha * 0.09)
            mw.add_color_stop_rgba(1.0, 0.45, 0.58, 0.88, 0.0)
            cr.set_source(mw)
            cr.rectangle(0, 0, w, water_y * 0.9)
            cr.fill()
        for i in range(60):
            sx = ((i * 197 + 53) % 997) / 997.0 * w
            sy = ((i * 313 + 17) % 991) / 991.0 * (water_y * 0.85)
            twinkle = 0.48 + 0.52 * math.sin(t * 1.9 + i * 1.7)
            cr.set_source_rgba(0.95, 0.97, 1.0, alpha * twinkle)
            cr.arc(sx, sy, 0.8 + (i % 3) * 0.45, 0, math.tau)
            cr.fill()

    def _draw_sun_moon(
        self, cr: cairo.Context, w: float, water_y: float, tod: float, s: float
    ) -> Tuple[float | None, Tuple[float, float, float], Tuple[float | None, float | None]]:
        if 0.18 <= tod <= 0.80:
            p = (tod - 0.18) / 0.62
            sx = w * (0.12 + 0.76 * p)
            sy = water_y - math.sin(p * math.pi) * (water_y * 0.72) - 8 * s
            warmth = abs(p - 0.5) * 2.0
            glow_rgb = _lerp_rgb((1.0, 0.92, 0.62), (1.0, 0.56, 0.28), warmth * 0.8)
            rad = cairo.RadialGradient(sx, sy, 4 * s, sx, sy, 36 * s)
            rad.add_color_stop_rgba(0, 1.0, 0.96, 0.78, 0.58)
            rad.add_color_stop_rgba(0.45, glow_rgb[0], glow_rgb[1], glow_rgb[2], 0.26)
            rad.add_color_stop_rgba(1, glow_rgb[0], glow_rgb[1], glow_rgb[2], 0.0)
            cr.set_source(rad)
            cr.arc(sx, sy, 36 * s, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(1.0, 0.95, 0.72)
            cr.arc(sx, sy, 10.5 * s, 0, math.tau)
            cr.fill()
            return sx, glow_rgb, (None, None)

        night_p = ((tod - 0.78) % 1.0) / 0.40
        if 0.0 <= night_p <= 1.0:
            mx = w * (0.15 + 0.70 * night_p)
            my = water_y - math.sin(night_p * math.pi) * (water_y * 0.70) - 8 * s
            rad = cairo.RadialGradient(mx, my, 3 * s, mx, my, 26 * s)
            rad.add_color_stop_rgba(0, 0.92, 0.96, 1.0, 0.36)
            rad.add_color_stop_rgba(1, 0.70, 0.82, 1.0, 0.0)
            cr.set_source(rad)
            cr.arc(mx, my, 26 * s, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(0.94, 0.96, 1.0)
            cr.arc(mx, my, 9.2 * s, 0, math.tau)
            cr.fill()
            # Subtle lunar mare crater shading
            cr.set_source_rgba(0.68, 0.76, 0.88, 0.42)
            cr.arc(mx - 2.4 * s, my - 1.5 * s, 2.5 * s, 0, math.tau)
            cr.arc(mx + 2.8 * s, my + 2.2 * s, 1.8 * s, 0, math.tau)
            cr.fill()
            return mx, (0.78, 0.88, 1.0), (mx, my)
        return None, (1.0, 0.9, 0.6), (None, None)

    def _draw_sun_beams(
        self,
        cr: cairo.Context,
        w: float,
        water_y: float,
        s: float,
        t: float,
        cx: float,
        rgb: Tuple[float, float, float],
        night: float,
        storm: bool,
    ) -> None:
        """Render silky feathered diagonal light shafts slanting through atmosphere."""
        cr.save()
        beam_alpha = (0.026 if storm else 0.036) * (1.0 - night * 0.45)
        for bi in range(4):
            top_x = cx + (bi - 1.5) * 48.0 * s + math.sin(t * 0.22 + bi) * 8.0 * s
            top_w = (22.0 + bi * 6.0) * s
            bot_x = top_x + (86.0 + bi * 22.0) * s
            bot_w = top_w * 2.5
            # Outer soft sheath + inner brighter core prevents hard ruler edges
            for w_mul, a_mul in ((1.55, 0.42), (0.85, 0.72)):
                grad = cairo.LinearGradient(top_x, 0.0, bot_x, water_y)
                grad.add_color_stop_rgba(0.0, rgb[0], rgb[1], rgb[2], beam_alpha * a_mul)
                grad.add_color_stop_rgba(0.75, rgb[0], rgb[1], rgb[2], beam_alpha * a_mul * 0.25)
                grad.add_color_stop_rgba(1.0, rgb[0], rgb[1], rgb[2], 0.0)
                cr.set_source(grad)
                cr.move_to(top_x - top_w * 0.5 * w_mul, 0.0)
                cr.line_to(top_x + top_w * 0.5 * w_mul, 0.0)
                cr.line_to(bot_x + bot_w * 0.5 * w_mul, water_y + 2.0 * s)
                cr.line_to(bot_x - bot_w * 0.5 * w_mul, water_y + 2.0 * s)
                cr.close_path()
                cr.fill()
        cr.restore()

    def _draw_underwater_caustics(
        self,
        cr: cairo.Context,
        w: float,
        h: float,
        water_y: float,
        dist: float,
        t: float,
        s: float,
        night: float,
        rgb: Tuple[float, float, float],
    ) -> None:
        """Render translucent diagonal underwater light caustics below the surface."""
        depth = h - water_y
        if depth < 8.0 * s:
            return
        cr.save()
        base_a = 0.065 * (1.0 - night * 0.55)
        span = max(360.0, w + 180.0 * s)
        for i in range(6):
            rx = ((i * 195.0 * s - dist * 0.45 * s + t * 8.0 * s) % span) - 80.0 * s
            tw = (10.0 + (i % 3) * 5.0) * s
            grad = cairo.LinearGradient(rx, water_y, rx + 26.0 * s, h)
            grad.add_color_stop_rgba(0.0, rgb[0] * 0.7 + 0.3, 0.94, 1.0, base_a)
            grad.add_color_stop_rgba(1.0, 0.15, 0.65, 0.85, 0.0)
            cr.set_source(grad)
            cr.move_to(rx, water_y)
            cr.line_to(rx + tw, water_y)
            cr.line_to(rx + tw * 1.9 + 22.0 * s, h)
            cr.line_to(rx + 22.0 * s, h)
            cr.close_path()
            cr.fill()
        cr.restore()

    def _draw_sea_shimmer(
        self,
        cr: cairo.Context,
        cx: float,
        water_y: float,
        height: float,
        s: float,
        t: float,
        rgb: Tuple[float, float, float],
    ) -> None:
        for i in range(7):
            yy = water_y + (2.0 + i * 6.2) * s
            if yy >= height:
                break
            w_bar = (12.0 + i * 4.5 + math.sin(t * 2.4 + i) * 4.0) * s
            ox = math.sin(t * 1.8 + i * 1.35) * 6.0 * s
            alpha = max(0.04, 0.24 - i * 0.028)
            cr.set_source_rgba(rgb[0], rgb[1], rgb[2], alpha)
            cr.move_to(cx - w_bar * 0.5 + ox, yy)
            cr.line_to(cx + ox, yy - 0.9 * s)
            cr.line_to(cx + w_bar * 0.5 + ox, yy)
            cr.line_to(cx + ox, yy + 0.9 * s)
            cr.close_path()
            cr.fill()
            # Bright wave-crest diamond star sparkle
            if (i + int(t * 2.0)) % 2 == 0:
                sx = cx + ox + math.cos(t * 3.1 + i * 2.1) * (w_bar * 0.34)
                pulse = 0.55 + 0.45 * math.sin(t * 5.2 + i * 1.7)
                sr = (1.6 + 1.1 * pulse) * s
                cr.set_source_rgba(1.0, 0.98, 0.90, (0.35 + 0.45 * pulse) * (1.0 - i * 0.09))
                cr.move_to(sx - sr * 1.5, yy)
                cr.line_to(sx, yy - sr * 0.45)
                cr.line_to(sx + sr * 1.5, yy)
                cr.line_to(sx, yy + sr * 0.45)
                cr.close_path()
                cr.fill()

    def _draw_cloud(
        self,
        cr: cairo.Context,
        x: float,
        y: float,
        s: float,
        hi: Tuple[float, float, float],
        lo: Tuple[float, float, float],
        alpha: float,
        celestial_x: float | None = None,
    ) -> None:
        # Asymmetrical towering maritime cumulus formation with sunlit crests & soft mist base
        lit_side = 0.0 if celestial_x is None else max(-1.0, min(1.0, (celestial_x - x) / 360.0))
        mid_c = _lerp_rgb(lo, hi, 0.54)
        cr.save()

        # Soft diffused under-cloud shadow strata
        cr.save()
        cr.translate(x, y + 3.2 * s)
        cr.scale(2.15, 0.36)
        bg = cairo.RadialGradient(0.0, 0.0, 2.0 * s, 0.0, 0.0, 22.0 * s)
        bg.add_color_stop_rgba(0.0, lo[0], lo[1], lo[2], alpha * 0.52)
        bg.add_color_stop_rgba(0.65, lo[0], lo[1], lo[2], alpha * 0.22)
        bg.add_color_stop_rgba(1.0, lo[0], lo[1], lo[2], 0.0)
        cr.set_source(bg)
        cr.arc(0.0, 0.0, 22.0 * s, 0.0, math.tau)
        cr.fill()
        cr.restore()

        # Overlapping shaded cumulus crown clusters + wide trailing shelves
        for ox, oy, rx, ry, col_mix, a_mul in (
            (-22.0, 1.2, 16.0, 5.8, 0.28, 0.54),
            (20.0, 1.4, 15.0, 5.2, 0.42, 0.50),
            (-9.0, -1.6, 13.5, 9.2, 0.58, 0.68),
            (6.0, -0.8, 15.0, 8.6, 0.66, 0.70),
            (-2.0 + lit_side * 4.5, -5.0, 12.0, 9.6, 0.94, 0.80),
            (11.0 + lit_side * 3.8, -3.2, 10.5, 7.6, 0.88, 0.72),
        ):
            c = _lerp_rgb(mid_c, hi, col_mix)
            cr.save()
            cr.translate(x + ox * s, y + oy * s)
            cr.scale(rx / max(1.0, ry), 1.0)
            rg = cairo.RadialGradient(0.0, -ry * 0.25 * s, 0.6 * s, 0.0, 0.0, ry * s)
            rg.add_color_stop_rgba(0.0, c[0], c[1], c[2], alpha * a_mul)
            rg.add_color_stop_rgba(0.60, c[0], c[1], c[2], alpha * a_mul * 0.44)
            rg.add_color_stop_rgba(1.0, c[0], c[1], c[2], 0.0)
            cr.set_source(rg)
            cr.arc(0.0, 0.0, ry * s, 0.0, math.tau)
            cr.fill()
            cr.restore()
        cr.restore()

    def _draw_horizon_ridge(
        self,
        cr: cairo.Context,
        w: float,
        water_y: float,
        dist: float,
        s: float,
        bot_rgb: Tuple[float, float, float],
        night: float,
        region_index: int = 0,
    ) -> None:
        draw_painterly_horizon_world(
            cr,
            w,
            water_y,
            dist,
            0.0,
            s,
            bot_rgb,
            night,
            region_index,
        )

    def _draw_seagulls(
        self, cr: cairo.Context, w: float, water_y: float, t: float, s: float
    ) -> None:
        cr.set_source_rgba(0.98, 0.98, 1.0, 0.72)
        cr.set_line_width(max(0.8, 1.35 * s))
        span = w + 160.0 * s
        glide_speed = 9.5 * s
        for i in range(3):
            gx = span - ((t * glide_speed + i * (span / 3.0)) % span) - 60.0 * s
            if gx < -30.0 * s or gx > w + 30.0 * s:
                continue
            gy = water_y * (0.24 + i * 0.14) + math.sin(t * 0.85 + i * 1.4) * 3.2 * s
            # Lazy rhythmic flapping with soaring glides between strokes
            stroke_phase = math.sin(t * 2.1 + i * 2.0)
            flap = (stroke_phase * 2.6 if stroke_phase > -0.2 else -0.45) * s
            cr.move_to(gx - 6 * s, gy - flap)
            _quad_to(cr, gx - 2.5 * s, gy - 2.6 * s, gx, gy)
            _quad_to(cr, gx + 2.5 * s, gy - 2.6 * s, gx + 6 * s, gy - flap)
            cr.stroke()

    def _draw_tailwind(
        self, cr: cairo.Context, w: float, water_y: float, t: float, s: float
    ) -> None:
        cr.save()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for i in range(6):
            rx = ((t * 170 + i * 230) % (w + 180)) - 90
            ry = water_y * (0.20 + (i % 4) * 0.15)
            wlen = (48.0 + (i % 3) * 16.0) * s
            wg = cairo.LinearGradient(rx, ry, rx + wlen, ry)
            wg.add_color_stop_rgba(0.0, 0.82, 0.96, 1.0, 0.0)
            wg.add_color_stop_rgba(0.45, 0.86, 0.98, 1.0, 0.24)
            wg.add_color_stop_rgba(1.0, 0.82, 0.96, 1.0, 0.0)
            cr.set_source(wg)
            cr.set_line_width(max(1.0, 1.8 * s))
            cr.move_to(rx, ry)
            _quad_to(cr, rx + wlen * 0.55, ry - 4.0 * s * math.sin(i + 0.6), rx + wlen, ry - 1.2 * s)
            cr.stroke()
        cr.restore()

    def _draw_rain(
        self, cr: cairo.Context, w: float, h: float, t: float, s: float
    ) -> None:
        cr.set_line_width(max(0.7, 0.9 * s))
        for i in range(42):
            spd = 1.0 + (i % 5) * 0.14
            rx = ((i * 173.0 + (i % 7) * 29.0 - t * 235.0 * spd) % (w + 90)) - 25
            ry = ((i * 89.0 + (i % 5) * 19.0 + t * 390.0 * spd) % (h + 45)) - 20
            rlen = (9.0 + (i % 4) * 3.5) * s
            cr.set_source_rgba(0.74, 0.84, 0.94, 0.14 + (i % 3) * 0.07)
            cr.move_to(rx, ry)
            cr.line_to(rx - rlen * 0.42, ry + rlen)
            cr.stroke()

    def _draw_bioluminescence(
        self,
        cr: cairo.Context,
        w: float,
        h: float,
        water_y: float,
        t: float,
        night_alpha: float,
        s: float,
    ) -> None:
        for i in range(18):
            bx = (i * 151 + t * 18) % w
            by = water_y + 10 * s + ((i * 43) % max(12, int(h - water_y - 12)))
            pulse = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 2.4 + i))
            cr.set_source_rgba(0.32, 0.92, 0.95, night_alpha * 0.30 * pulse)
            cr.arc(bx, by, 1.6 * s, 0, math.tau)
            cr.fill()

    def _draw_harbor_dock(
        self,
        cr: cairo.Context,
        x: float,
        water_y: float,
        s: float,
        night: float,
        t: float,
        region_index: int = 0,
    ) -> None:
        cr.save()
        cr.translate(x, water_y + 2 * s)
        # Region-specific weathered timber, masonry & slate wharf palette
        wall_day = [
            (0.60, 0.52, 0.42),  # Port Nassau weathered sandstone
            (0.46, 0.44, 0.44),  # Ironhaven dark brick/granite
            (0.50, 0.54, 0.58),  # Stormwatch sea-slate
            (0.28, 0.36, 0.34),  # Gallow's Cove mossy oak
            (0.24, 0.20, 0.24),  # Abyssal Reach basalt
        ][min(4, max(0, region_index))]
        roof_day = [
            (0.26, 0.29, 0.34),  # Weathered coastal slate shingles
            (0.24, 0.22, 0.26),
            (0.20, 0.26, 0.34),
            (0.16, 0.24, 0.22),
            (0.36, 0.16, 0.16),
        ][min(4, max(0, region_index))]
        banner_day = [
            (0.54, 0.16, 0.16),
            (0.22, 0.36, 0.50),
            (0.26, 0.38, 0.46),
            (0.18, 0.48, 0.40),
            (0.62, 0.18, 0.14),
        ][min(4, max(0, region_index))]
        lantern_col = (
            (0.42, 0.98, 0.80)
            if region_index == 3
            else ((1.0, 0.48, 0.18) if region_index >= 4 else (1.0, 0.80, 0.36))
        )

        # Weathered oak pilings with dark barnacle/algae waterline stains
        pile_c = _lerp_rgb((0.26, 0.17, 0.11), (0.14, 0.10, 0.08), night)
        cr.set_source_rgb(*pile_c)
        for px in (-56, -26, 6, 38, 60):
            cr.rectangle((px - 2.6) * s, -12 * s, 5.2 * s, 19 * s)
            cr.fill()
            cr.set_source_rgba(0.06, 0.14, 0.12, 0.72)
            cr.rectangle((px - 2.8) * s, 0.0, 5.6 * s, 4.5 * s)
            cr.fill()
            cr.set_source_rgb(*pile_c)

        # Diagonal wharf bracing & stone breakwater base under tavern
        cr.set_source_rgba(pile_c[0] * 0.72, pile_c[1] * 0.72, pile_c[2] * 0.72, 0.85)
        cr.set_line_width(max(1.0, 1.4 * s))
        for px in (-56, -26, 6):
            cr.move_to(px * s, -9 * s)
            cr.line_to((px + 30) * s, -1 * s)
        cr.stroke()

        # Plank deck with shaded timber edge
        deck_c = _lerp_rgb((0.38, 0.25, 0.15), (0.18, 0.13, 0.09), night)
        deck_grad = cairo.LinearGradient(0, -15 * s, 0, -9 * s)
        deck_grad.add_color_stop_rgb(0.0, min(1.0, deck_c[0] * 1.18), min(1.0, deck_c[1] * 1.14), min(1.0, deck_c[2] * 1.10))
        deck_grad.add_color_stop_rgb(1.0, deck_c[0] * 0.70, deck_c[1] * 0.70, deck_c[2] * 0.72)
        cr.set_source(deck_grad)
        cr.rectangle(-66 * s, -14.5 * s, 136 * s, 5.8 * s)
        cr.fill_preserve()
        cr.set_source_rgba(0.08, 0.05, 0.04, 0.86)
        cr.set_line_width(max(0.9, 1.0 * s))
        cr.stroke()

        # Shipyard derrick crane on east pier
        cr.set_source_rgb(*_lerp_rgb((0.28, 0.18, 0.11), (0.14, 0.10, 0.07), night))
        cr.set_line_width(max(1.4, 2.2 * s))
        cr.move_to(48 * s, -14 * s)
        cr.line_to(48 * s, -45 * s)
        cr.line_to(64 * s, -37 * s)
        cr.stroke()
        cr.set_source_rgba(0.68, 0.60, 0.44, 0.75)
        cr.set_line_width(max(0.8, 1.0 * s))
        cr.move_to(62 * s, -38 * s)
        cr.line_to(62 * s + math.sin(t * 1.8) * 1.5 * s, -22 * s)
        cr.stroke()
        cr.set_source_rgb(*_lerp_rgb((0.46, 0.32, 0.18), (0.22, 0.16, 0.10), night))
        cr.rectangle(57 * s + math.sin(t * 1.8) * 1.5 * s, -23 * s, 9 * s, 7.5 * s)
        cr.fill_preserve()
        cr.set_source_rgba(0.09, 0.06, 0.04, 0.8)
        cr.stroke()

        # Oak rum barrels & banded cargo crate
        cr.set_source_rgb(*_lerp_rgb((0.42, 0.27, 0.15), (0.20, 0.14, 0.09), night))
        for bx, by in ((-44, -18), (-35, -18), (-39, -25)):
            cr.arc(bx * s, by * s, 4.0 * s, 0, math.tau)
            cr.fill_preserve()
            cr.set_source_rgba(0.10, 0.07, 0.04, 0.78)
            cr.set_line_width(max(0.6, 0.75 * s))
            cr.stroke()
            cr.set_source_rgb(*_lerp_rgb((0.42, 0.27, 0.15), (0.20, 0.14, 0.09), night))

        # Flagpole & weathered swallowtail harbor banner
        cr.set_source_rgb(0.24, 0.16, 0.10)
        cr.set_line_width(max(1.2, 1.6 * s))
        cr.move_to(-56 * s, -14 * s)
        cr.line_to(-56 * s, -52 * s)
        cr.stroke()
        wave = math.sin(t * 4.5) * 2.0 * s
        cr.set_source_rgb(*banner_day)
        cr.move_to(-56 * s, -52 * s)
        cr.line_to(-35 * s, -49 * s + wave)
        cr.line_to(-41 * s, -46 * s + wave * 0.7)
        cr.line_to(-36 * s, -42.5 * s + wave)
        cr.line_to(-56 * s, -42 * s)
        cr.close_path()
        cr.fill_preserve()
        cr.set_source_rgba(0.08, 0.05, 0.05, 0.7)
        cr.set_line_width(max(0.7, 0.8 * s))
        cr.stroke()

        # Feathered chimney smoke wisps rising into sea breeze (no sharp grey circles)
        for si in range(4):
            ph = (t * 0.42 + si * 0.25) % 1.0
            sx_smoke = (17.5 + ph * 16.0 + math.sin(t * 1.8 + si * 2.0) * 2.4) * s
            sy_smoke = (-57.0 - ph * 25.0) * s
            sr = (5.2 + ph * 8.0) * s
            sg_sm = cairo.RadialGradient(sx_smoke, sy_smoke, 0.5 * s, sx_smoke, sy_smoke, sr)
            sg_sm.add_color_stop_rgba(0.0, 0.82, 0.84, 0.88, 0.24 * (1.0 - ph))
            sg_sm.add_color_stop_rgba(1.0, 0.70, 0.74, 0.80, 0.0)
            cr.set_source(sg_sm)
            cr.arc(sx_smoke, sy_smoke, sr, 0, math.tau)
            cr.fill()

        cr.set_source_rgb(*_lerp_rgb((0.30, 0.24, 0.22), (0.16, 0.14, 0.15), night))
        cr.rectangle(14 * s, -57 * s, 7 * s, 19 * s)
        cr.fill_preserve()
        cr.set_source_rgba(0.09, 0.07, 0.06, 0.82)
        cr.stroke()

        # Admirality Harbor Tavern facade (half-timbered stone plinth + weathered plaster)
        w_base = _lerp_rgb(wall_day, (0.20, 0.20, 0.25), night * 0.72)
        w_grad = cairo.LinearGradient(-18 * s, -42 * s, 28 * s, -14 * s)
        w_grad.add_color_stop_rgb(0.0, w_base[0], w_base[1], w_base[2])
        w_grad.add_color_stop_rgb(1.0, w_base[0] * 0.70, w_base[1] * 0.70, w_base[2] * 0.74)
        cr.set_source(w_grad)
        cr.rectangle(-18 * s, -42 * s, 46 * s, 28 * s)
        cr.fill_preserve()
        cr.set_source_rgba(0.08, 0.06, 0.05, 0.88)
        cr.set_line_width(max(0.9, 1.0 * s))
        cr.stroke()

        # Stone masonry base & timber framing beams
        cr.set_source_rgb(*_lerp_rgb((0.34, 0.34, 0.34), (0.14, 0.15, 0.18), night))
        cr.rectangle(-18 * s, -20 * s, 46 * s, 6 * s)
        cr.fill()
        cr.set_source_rgba(0.20, 0.13, 0.08, 0.88)
        cr.set_line_width(max(0.9, 1.2 * s))
        cr.move_to(-18 * s, -36 * s)
        cr.line_to(28 * s, -36 * s)
        cr.move_to(4 * s, -42 * s)
        cr.line_to(4 * s, -14 * s)
        cr.stroke()

        # Steep weathered slate roof with flared eaves & gable cap
        r_col = _lerp_rgb(roof_day, (0.14, 0.14, 0.18), night * 0.70)
        r_grad = cairo.LinearGradient(0, -63 * s, 0, -40 * s)
        r_grad.add_color_stop_rgb(0.0, min(1.0, r_col[0] * 1.22), min(1.0, r_col[1] * 1.18), min(1.0, r_col[2] * 1.16))
        r_grad.add_color_stop_rgb(1.0, r_col[0] * 0.74, r_col[1] * 0.74, r_col[2] * 0.78)
        cr.set_source(r_grad)
        cr.move_to(-25 * s, -40.5 * s)
        _quad_to(cr, -10 * s, -47 * s, 5 * s, -62 * s)
        _quad_to(cr, 20 * s, -47 * s, 35 * s, -40.5 * s)
        cr.close_path()
        cr.fill_preserve()
        cr.set_source_rgba(0.08, 0.06, 0.06, 0.88)
        cr.stroke()

        # Swinging inn sign + iron lantern over quay
        sign_sway = math.sin(t * 2.4) * 1.4 * s
        cr.set_source_rgb(0.20, 0.14, 0.08)
        cr.move_to(-18 * s, -35 * s)
        cr.line_to(-27 * s, -35 * s)
        cr.stroke()
        cr.set_source_rgb(*_lerp_rgb((0.62, 0.48, 0.24), (0.30, 0.24, 0.14), night))
        cr.rectangle(-26 * s + sign_sway, -34 * s, 7 * s, 5.5 * s)
        cr.fill()

        # Weathered canvas striped tavern awning
        cr.set_source_rgb(0.76, 0.70, 0.58)
        cr.rectangle(-28 * s, -27 * s, 10 * s, 4 * s)
        cr.fill()
        cr.set_source_rgb(*banner_day)
        cr.rectangle(-28 * s, -27 * s, 5 * s, 4 * s)
        cr.fill()

        # Warm glowing leaded windows + soft radial dock lantern halo
        flick = 0.86 + 0.14 * math.sin(t * 7.8)
        win_c = (lantern_col[0] * flick, lantern_col[1] * flick, lantern_col[2] * flick)
        wg = cairo.RadialGradient(5 * s, -30 * s, 2 * s, 5 * s, -30 * s, 24 * s)
        wg.add_color_stop_rgba(0.0, lantern_col[0], lantern_col[1], lantern_col[2], 0.18 + night * 0.30)
        wg.add_color_stop_rgba(1.0, lantern_col[0], lantern_col[1], lantern_col[2], 0.0)
        cr.set_source(wg)
        cr.arc(5 * s, -30 * s, 24 * s, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(*win_c)
        cr.rectangle(-10 * s, -32 * s, 9 * s, 9 * s)
        cr.rectangle(9 * s, -32 * s, 9 * s, 9 * s)
        cr.arc(5 * s, -48 * s, 2.6 * s, 0, math.tau)
        cr.fill()
        cr.set_source_rgba(0.16, 0.10, 0.06, 0.84)
        cr.set_line_width(max(0.7, 0.8 * s))
        for wx in (-10, 9):
            cr.move_to((wx + 4.5) * s, -32 * s)
            cr.line_to((wx + 4.5) * s, -23 * s)
            cr.move_to(wx * s, -27.5 * s)
            cr.line_to((wx + 9) * s, -27.5 * s)
        cr.stroke()
        lg_d = cairo.RadialGradient(-50 * s, -22 * s, 1 * s, -50 * s, -22 * s, 14 * s)
        lg_d.add_color_stop_rgba(0.0, lantern_col[0], lantern_col[1], lantern_col[2], 0.56 + night * 0.34)
        lg_d.add_color_stop_rgba(0.45, lantern_col[0], lantern_col[1], lantern_col[2], 0.20 + night * 0.18)
        lg_d.add_color_stop_rgba(1.0, lantern_col[0], lantern_col[1], lantern_col[2], 0.0)
        cr.set_source(lg_d)
        cr.arc(-50 * s, -22 * s, 14 * s, 0, math.tau)
        cr.fill()
        cr.set_source_rgb(*lantern_col)
        cr.arc(-50 * s, -22 * s, 2.0 * s, 0, math.tau)
        cr.fill()
        # Dancing dock lantern reflection on harbor water
        for bi in range(4):
            ry = (5.0 + bi * 3.8) * s
            rx = -50 * s + math.sin(t * 3.8 + bi * 1.4) * 2.2 * s
            cr.set_source_rgba(lantern_col[0], lantern_col[1], lantern_col[2], max(0.06, (0.28 + night * 0.28) - bi * 0.07))
            cr.rectangle(rx - (4.5 - bi * 0.6) * s, ry, (9.0 - bi * 1.2) * s, 1.6 * s)
            cr.fill()
        cr.restore()

    def _draw_landmark(
        self,
        cr: cairo.Context,
        lm: Landmark,
        x: float,
        water_y: float,
        s: float,
        night: float,
        t: float,
    ) -> None:
        if draw_landmark_extra(cr, lm, x, water_y, s, night, t):
            return

        ls = s * lm.scale
        cr.save()
        cr.translate(x, water_y + 2 * s)

        sand_hi = _lerp_rgb((0.68, 0.58, 0.42), (0.28, 0.26, 0.24), night)
        sand_lo = _lerp_rgb((0.46, 0.38, 0.26), (0.18, 0.16, 0.17), night)
        sg = cairo.LinearGradient(0, -24 * ls, 0, 0)
        sg.add_color_stop_rgb(0, *sand_hi)
        sg.add_color_stop_rgb(1, *sand_lo)
        cr.set_source(sg)
        # Craggy asymmetric headland reef & sandbank instead of uniform dome
        cr.move_to(-54 * ls, 0)
        cr.line_to(-36 * ls, -14 * ls)
        cr.line_to(-18 * ls, -23 * ls)
        cr.line_to(12 * ls, -22 * ls)
        cr.line_to(34 * ls, -12 * ls)
        cr.line_to(54 * ls, 0)
        cr.close_path()
        cr.fill()
        # Faceted coastal boulders
        rock_c = _lerp_rgb((0.32, 0.31, 0.32), (0.14, 0.16, 0.20), night)
        cr.set_source_rgb(*rock_c)
        cr.move_to(-38 * ls, 0)
        cr.line_to(-34 * ls, -11 * ls)
        cr.line_to(-25 * ls, -13 * ls)
        cr.line_to(-18 * ls, 0)
        cr.close_path()
        cr.fill()
        # Soft sea-foam wash ribbon along shore
        foam_w = (48 + math.sin(t * 2.2 + lm.seed) * 3.5) * ls
        fg_surf = cairo.LinearGradient(-foam_w, 0.5 * ls, foam_w, 0.5 * ls)
        fg_surf.add_color_stop_rgba(0.0, 0.90, 0.96, 0.98, 0.0)
        fg_surf.add_color_stop_rgba(0.5, 0.94, 0.98, 1.0, 0.42)
        fg_surf.add_color_stop_rgba(1.0, 0.90, 0.96, 0.98, 0.0)
        cr.set_source(fg_surf)
        cr.set_line_width(max(1.0, 1.6 * ls))
        cr.move_to(-foam_w, 0.5 * ls)
        cr.line_to(foam_w, 0.5 * ls)
        cr.stroke()

        if lm.kind == "island":
            # Stratified dark coastal rock ledge + deep olive headland shrub cover
            cliff_c = _lerp_rgb((0.28, 0.27, 0.28), (0.12, 0.13, 0.16), night)
            cr.set_source_rgb(*cliff_c)
            cr.move_to(-32 * ls, -4 * ls)
            cr.line_to(-22 * ls, -23 * ls)
            cr.line_to(-6 * ls, -25 * ls)
            cr.line_to(14 * ls, -22 * ls)
            cr.line_to(30 * ls, -5 * ls)
            cr.close_path()
            cr.fill()
            g_hi = _lerp_rgb((0.15, 0.30, 0.19), (0.06, 0.14, 0.11), night)
            g_lo = _lerp_rgb((0.09, 0.20, 0.13), (0.04, 0.09, 0.08), night)
            gg = cairo.LinearGradient(0, -27 * ls, 0, -9 * ls)
            gg.add_color_stop_rgb(0, *g_hi)
            gg.add_color_stop_rgb(1, *g_lo)
            cr.set_source(gg)
            cr.move_to(-26 * ls, -12 * ls)
            _quad_to(cr, -15 * ls, -26 * ls, -2 * ls, -26 * ls)
            _quad_to(cr, 12 * ls, -24 * ls, 24 * ls, -11 * ls)
            _quad_to(cr, 2 * ls, -15 * ls, -26 * ls, -12 * ls)
            cr.close_path()
            cr.fill()

            # Wind-swept coastal olive-sage palms with ink shadows
            flip = -1.0 if (lm.seed % 2 == 0) else 1.0
            for px0, top_x, top_y, lw in ((-6, 11, -41, 3.0), (-16, -25, -31, 2.3)):
                _draw_coastal_palm(
                    cr,
                    px0 * flip * ls,
                    -12 * ls,
                    top_x * flip * ls,
                    top_y * ls,
                    lw,
                    ls,
                    night,
                )

            # Warm beach campfire glow
            if night > 0.20:
                cg_f = cairo.RadialGradient(14 * ls, -11 * ls, 0.5 * ls, 14 * ls, -11 * ls, 9 * ls)
                cg_f.add_color_stop_rgba(0, 1.0, 0.80, 0.32, night * 0.85)
                cg_f.add_color_stop_rgba(0.5, 1.0, 0.48, 0.14, night * 0.40)
                cg_f.add_color_stop_rgba(1, 0.40, 0.14, 0.06, 0.0)
                cr.set_source(cg_f)
                cr.arc(14 * ls, -11 * ls, 9 * ls, 0, math.tau)
                cr.fill()

        elif lm.kind == "lighthouse":
            # Stratified basalt sea-bluff under beacon tower
            bluff_g = cairo.LinearGradient(0, -18 * ls, 0, 0)
            bluff_g.add_color_stop_rgb(0, *_lerp_rgb((0.36, 0.36, 0.40), (0.16, 0.18, 0.24), night))
            bluff_g.add_color_stop_rgb(1, *_lerp_rgb((0.20, 0.22, 0.25), (0.09, 0.10, 0.14), night))
            cr.set_source(bluff_g)
            cr.move_to(-34 * ls, 0)
            cr.line_to(-23 * ls, -17 * ls)
            cr.line_to(18 * ls, -16 * ls)
            cr.line_to(32 * ls, 0)
            cr.close_path()
            cr.fill()

            # Weathered stone keeper's cottage + dark slate roof
            cr.set_source_rgb(*_lerp_rgb((0.64, 0.60, 0.54), (0.28, 0.28, 0.34), night))
            cr.rectangle(7 * ls, -25 * ls, 12 * ls, 9 * ls)
            cr.fill()
            cr.set_source_rgb(*_lerp_rgb((0.26, 0.28, 0.32), (0.14, 0.14, 0.18), night))
            cr.move_to(5 * ls, -25 * ls)
            cr.line_to(13 * ls, -31 * ls)
            cr.line_to(21 * ls, -25 * ls)
            cr.close_path()
            cr.fill()
            if night > 0.15:
                cr.set_source_rgb(1.0, 0.82, 0.34)
                cr.rectangle(11 * ls, -22 * ls, 3.2 * ls, 3.4 * ls)
                cr.fill()

            # Weathered sandstone/granite lighthouse tower + dark iron lantern cage & copper dome
            tw_g = cairo.LinearGradient(-8 * ls, -47 * ls, 8 * ls, -14 * ls)
            tw_g.add_color_stop_rgb(0, *_lerp_rgb((0.78, 0.74, 0.68), (0.36, 0.38, 0.44), night))
            tw_g.add_color_stop_rgb(1, *_lerp_rgb((0.52, 0.49, 0.46), (0.22, 0.24, 0.30), night))
            cr.set_source(tw_g)
            cr.move_to(-8 * ls, -14 * ls)
            cr.line_to(-4.5 * ls, -47 * ls)
            cr.line_to(4.5 * ls, -47 * ls)
            cr.line_to(8 * ls, -14 * ls)
            cr.close_path()
            cr.fill_preserve()
            cr.set_source_rgba(0.10, 0.09, 0.10, 0.80)
            cr.set_line_width(max(0.7, 0.8 * ls))
            cr.stroke()
            cr.set_source_rgb(0.46, 0.16, 0.14)
            cr.rectangle(-6.2 * ls, -28 * ls, 12.4 * ls, 5.5 * ls)
            cr.rectangle(-5.0 * ls, -41 * ls, 10.0 * ls, 4.5 * ls)
            cr.fill()
            cr.set_source_rgb(0.14, 0.16, 0.20)
            cr.rectangle(-6 * ls, -48 * ls, 12 * ls, 2.2 * ls)
            cr.fill()
            # Glowing lighthouse beacon + verdigris copper cap
            bg_l = cairo.RadialGradient(0, -50.5 * ls, 0.5 * ls, 0, -50.5 * ls, 10.0 * ls)
            bg_l.add_color_stop_rgba(0, 1.0, 0.92, 0.48, 0.90)
            bg_l.add_color_stop_rgba(1, 1.0, 0.72, 0.22, 0.0)
            cr.set_source(bg_l)
            cr.arc(0, -50.5 * ls, 10.0 * ls, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(0.20, 0.36, 0.34)
            cr.move_to(-4.6 * ls, -52.5 * ls)
            cr.line_to(0, -57.5 * ls)
            cr.line_to(4.6 * ls, -52.5 * ls)
            cr.close_path()
            cr.fill()
            if night > 0.12:
                beam_dir = math.sin(t * 1.1 + lm.seed) * 0.35
                cr.save()
                cr.translate(0, -50.5 * ls)
                cr.rotate(beam_dir)
                b_grad = cairo.LinearGradient(0, 0, 108 * ls, 0)
                b_grad.add_color_stop_rgba(0.0, 1.0, 0.92, 0.54, night * 0.38)
                b_grad.add_color_stop_rgba(1.0, 1.0, 0.88, 0.42, 0.0)
                cr.set_source(b_grad)
                cr.move_to(0, 0)
                cr.line_to(108 * ls, -18 * ls)
                cr.line_to(108 * ls, 18 * ls)
                cr.close_path()
                cr.fill()
                cr.restore()

        cr.restore()

    @staticmethod
    def _wave_surface_y(
        base_y: float,
        world_offset: float,
        t: float,
        x: float,
        s: float,
        amp: float,
        freq: float,
    ) -> float:
        """Exact Y screen coordinate of a wave layer at screen position x."""
        wx = world_offset + x / s
        return base_y + (
            math.sin(wx * freq + t * 1.15) * amp
            + math.sin(wx * (freq * 0.53) - t * 0.80) * (amp * 0.55)
        ) * s

    def _draw_wave_layer(
        self,
        cr: cairo.Context,
        width: float,
        height: float,
        base_y: float,
        world_offset: float,
        t: float,
        s: float,
        top_color: Tuple[float, float, float],
        bot_color: Tuple[float, float, float],
        amp: float,
        freq: float,
        alpha: float = 1.0,
        crest_color: Tuple[float, float, float] | None = None,
    ) -> None:
        step = max(8.0, 11.0 * s)
        cr.new_path()
        cr.move_to(0, height)
        x = 0.0
        pts = []
        while x <= width + step:
            wy = self._wave_surface_y(base_y, world_offset, t, x, s, amp, freq)
            pts.append((x, wy))
            cr.line_to(x, wy)
            x += step
        cr.line_to(width, height)
        cr.close_path()

        mid_stop = _lerp_rgb(top_color, bot_color, 0.36)
        wgrad = cairo.LinearGradient(0, base_y - amp * s, 0, height)
        wgrad.add_color_stop_rgba(0.0, top_color[0], top_color[1], top_color[2], alpha)
        wgrad.add_color_stop_rgba(0.28, mid_stop[0], mid_stop[1], mid_stop[2], alpha)
        wgrad.add_color_stop_rgba(1.0, bot_color[0], bot_color[1], bot_color[2], alpha)
        cr.set_source(wgrad)
        cr.fill()

        if crest_color is not None and pts:
            # Translucent backlit teal-emerald subsurface shoulder along upper wave face
            cr.new_path()
            cr.move_to(pts[0][0], pts[0][1] + 2.8 * s)
            for px, py in pts[1:]:
                cr.line_to(px, py + 2.8 * s)
            cr.set_line_width(max(2.6, 5.4 * s))
            cr.set_source_rgba(
                min(1.0, top_color[0] * 1.55),
                min(1.0, top_color[1] * 1.78),
                min(1.0, top_color[2] * 1.62),
                0.28,
            )
            cr.stroke()

            cr.new_path()
            cr.move_to(pts[0][0], pts[0][1])
            for px, py in pts[1:]:
                cr.line_to(px, py)
            cr.set_line_width(max(0.9, 1.3 * s))
            cr.set_source_rgba(crest_color[0], crest_color[1], crest_color[2], 0.20)
            cr.stroke()

            # Irregular breaking whitecap foam curls & spray beads across surging crests
            peak_thresh = base_y - amp * 0.45 * s
            for idx in range(2, len(pts) - 2):
                x0, y0 = pts[idx - 1]
                x1, y1 = pts[idx]
                foam_gate = math.sin((x1 + world_offset) * 0.023 + t * 0.4)
                if y1 < peak_thresh and y1 <= pts[idx - 1][1] and y1 <= pts[idx + 1][1] and foam_gate > -0.35:
                    f_a = 0.24 + 0.34 * max(0.0, foam_gate)
                    fg = cairo.LinearGradient(x0 - 11.0 * s, y1, pts[idx + 1][0] + 11.0 * s, y1)
                    fg.add_color_stop_rgba(0.0, 0.90, 0.97, 0.99, 0.0)
                    fg.add_color_stop_rgba(0.45, 0.96, 0.99, 1.0, f_a)
                    fg.add_color_stop_rgba(1.0, 0.90, 0.97, 0.99, 0.0)
                    cr.set_source(fg)
                    cr.set_line_width(max(1.0, 2.0 * s))
                    cr.move_to(x0 - 11.0 * s, y0 + 0.8 * s)
                    _quad_to(cr, x1, y1 - 1.2 * s, pts[idx + 1][0] + 10.0 * s, pts[idx + 1][1] + 0.8 * s)
                    cr.stroke()
                    if foam_gate > 0.15:
                        cr.set_source_rgba(1.0, 1.0, 1.0, f_a * 0.90)
                        cr.arc(x1 + 3.8 * s * foam_gate, y1 - 1.4 * s, max(0.6, 1.0 * s), 0, math.tau)
                        cr.arc(x1 - 3.2 * s, y1 - 0.7 * s, max(0.5, 0.72 * s), 0, math.tau)
                        cr.fill()

    def _draw_loot(
        self,
        cr: cairo.Context,
        item: FloatingLoot,
        x: float,
        y: float,
        s: float,
        t: float,
    ) -> None:
        cr.save()
        cr.translate(x, y)
        cr.rotate(math.sin(item.bob_phase) * 0.12)

        if item.kind == "doubloon":
            spin_w = max(0.32, abs(math.cos(t * 4.2 + item.uid)))
            glow = 0.38 + 0.18 * math.sin(t * 5.0 + item.uid)
            cr.set_source_rgba(0.38, 0.95, 0.88, glow)
            cr.arc(0, -4 * s, 13 * s, 0, math.tau)
            cr.fill()
            cr.save()
            cr.translate(0, -4 * s)
            cr.scale(spin_w, 1.0)
            cr.set_source_rgb(0.98, 0.80, 0.22)
            cr.arc(0, 0, 6.2 * s, 0, math.tau)
            cr.fill_preserve()
            cr.set_source_rgb(0.55, 0.36, 0.08)
            cr.set_line_width(max(0.9, 1.1 * s))
            cr.stroke()
            cr.set_source_rgb(1.0, 0.96, 0.68)
            cr.arc(-1.2 * s, -1.4 * s, 1.8 * s, 0, math.tau)
            cr.fill()
            cr.restore()
        elif item.kind == "chest":
            glow = 0.30 + 0.15 * math.sin(t * 3.8 + item.uid)
            cr.set_source_rgba(1.0, 0.85, 0.25, glow)
            cr.arc(0, -4 * s, 15 * s, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(0.55, 0.32, 0.14)
            cr.rectangle(-8 * s, -9 * s, 16 * s, 10 * s)
            cr.fill()
            cr.set_source_rgb(0.95, 0.78, 0.22)
            cr.rectangle(-8 * s, -5 * s, 16 * s, 2.4 * s)
            cr.fill()
        elif item.kind == "keg":
            cr.set_source_rgb(0.32, 0.24, 0.20)
            cr.arc(0, -3 * s, 7.2 * s, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(0.86, 0.20, 0.18)
            cr.rectangle(-7 * s, -4.5 * s, 14 * s, 2.8 * s)
            cr.fill()
            cr.set_source_rgb(0.85, 0.78, 0.65)
            cr.set_line_width(1.4 * s)
            cr.move_to(0, -10 * s)
            cr.line_to(3 * s, -14 * s)
            cr.stroke()
            spark = 0.65 + 0.35 * math.sin(t * 24.0 + item.uid)
            cr.set_source_rgba(1.0, 0.78, 0.20, spark)
            cr.arc(3.5 * s, -14.5 * s, 3.2 * s, 0, math.tau)
            cr.fill()
        elif item.kind == "barrel":
            cr.set_source_rgb(0.58, 0.36, 0.18)
            cr.arc(0, -3 * s, 6.8 * s, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(0.28, 0.75, 0.42)
            cr.rectangle(-6.4 * s, -4.5 * s, 12.8 * s, 2.4 * s)
            cr.fill()
        elif item.kind == "bottle":
            # #52 Sparkling bottle water ripples
            rip = (t * 14 + item.uid * 3) % 12
            cr.set_source_rgba(0.55, 0.96, 0.86, 0.35 * (1.0 - rip / 12.0))
            cr.set_line_width(1.1 * s)
            cr.arc(0, 0, (6 + rip) * s, math.pi * 0.1, math.pi * 0.9)
            cr.stroke()
            cr.set_source_rgba(0.45, 0.92, 0.78, 0.28)
            cr.arc(0, -4 * s, 11 * s, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(0.32, 0.72, 0.56)
            cr.rectangle(-3.5 * s, -9 * s, 7 * s, 10 * s)
            cr.fill()
            cr.set_source_rgb(0.95, 0.90, 0.75)
            cr.rectangle(-1.5 * s, -6 * s, 3 * s, 4 * s)
            cr.fill()
        else:
            cr.set_source_rgb(0.66, 0.44, 0.22)
            cr.rectangle(-6.5 * s, -8 * s, 13 * s, 10 * s)
            cr.fill()
            cr.set_source_rgb(0.45, 0.28, 0.12)
            cr.set_line_width(1.4 * s)
            cr.rectangle(-6.5 * s, -8 * s, 13 * s, 10 * s)
            cr.move_to(-6.5 * s, -8 * s)
            cr.line_to(6.5 * s, 2 * s)
            cr.stroke()

        cr.restore()

    def _draw_player_ship(
        self,
        cr: cairo.Context,
        x: float,
        y: float,
        s: float,
        angle: float,
        engine: PirateEngine,
        night: float,
    ) -> None:
        draw_player_ship_detailed(cr, x, y, s, angle, engine, night)

    def _draw_enemy_ship(
        self,
        cr: cairo.Context,
        enemy: EnemyShip,
        x: float,
        y: float,
        s: float,
        angle: float,
        night: float,
        t: float = 0.0,
    ) -> None:
        draw_enemy_ship_detailed(cr, enemy, x, y, s, angle, night, t)
        self._draw_enemy_hp(cr, enemy, x, y - 56 * s, 48 * s, s)

    def _draw_kraken(
        self,
        cr: cairo.Context,
        enemy: EnemyShip,
        x: float,
        y: float,
        s: float,
        t: float,
    ) -> None:
        cr.save()
        cr.translate(x, y)

        if enemy.is_boss:
            cr.set_source_rgba(0.55, 0.12, 0.35, 0.24)
            cr.arc(0, -10 * s, 32 * s, 0, math.tau)
            cr.fill()

        # Shaded mantle
        mgrad = cairo.RadialGradient(-4 * s, -18 * s, 2 * s, 0, -8 * s, 22 * s)
        mgrad.add_color_stop_rgb(0, 0.72 if enemy.is_boss else 0.62, 0.18, 0.48)
        mgrad.add_color_stop_rgb(1, 0.28, 0.08, 0.26)
        cr.set_source(mgrad)
        cr.arc(0, -8 * s, 18 * s, math.pi, 0)
        cr.close_path()
        cr.fill()

        cr.set_source_rgb(1.0, 0.32, 0.28) if enemy.is_boss else cr.set_source_rgb(1.0, 0.85, 0.22)
        cr.arc(-6 * s, -12 * s, 2.8 * s, 0, math.tau)
        cr.arc(5 * s, -12 * s, 2.8 * s, 0, math.tau)
        cr.fill()

        if enemy.telegraph_timer > 0.0:
            cr.set_source_rgba(1.0, 0.45, 0.25, 0.70)
            cr.arc(0, -14 * s, 24 * s, math.pi, 0)
            cr.stroke()

        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        tentacles = (-34, -20, -8, 6, 19, 32) if enemy.is_boss else (-30, -16, -2, 14, 28)
        for idx, ox in enumerate(tentacles):
            sway = math.sin(t * 2.8 + idx * 1.4) * 9 * s
            th = (36 + (idx % 2) * 11) * s
            cr.set_source_rgb(0.54, 0.15, 0.44)
            cr.set_line_width(5.6 * s)
            cr.move_to(ox * s, 4 * s)
            _quad_to(cr, ox * s + sway, -th * 0.55, ox * s - sway * 0.6, -th)
            cr.stroke()
            cr.set_source_rgba(0.95, 0.72, 0.85, 0.75)
            for k in (0.35, 0.65):
                cr.arc(ox * s + sway * k * 0.4, -th * k, 1.4 * s, 0, math.tau)
                cr.fill()

        cr.restore()
        self._draw_enemy_hp(cr, enemy, x, y - 56 * s, 56 * s, s)

    def _draw_serpent(
        self,
        cr: cairo.Context,
        enemy: EnemyShip,
        x: float,
        y: float,
        s: float,
        t: float,
    ) -> None:
        cr.save()
        cr.translate(x, y)
        spine_col = (1.0, 0.82, 0.28) if enemy.is_boss else (0.24, 0.82, 0.62)
        body_col = (0.10, 0.40, 0.56) if enemy.is_boss else (0.10, 0.46, 0.40)

        for cx, phase in ((20, 0.0), (4, 1.5), (-12, 3.0)):
            cy = math.sin(t * 3.0 + phase) * 3 * s
            cr.set_source_rgb(*body_col)
            cr.arc(cx * s, cy - 3 * s, 9.5 * s, math.pi, 0)
            cr.fill()
            cr.set_source_rgb(*spine_col)
            cr.move_to((cx - 3) * s, cy - 11 * s)
            cr.line_to(cx * s, cy - 19 * s)
            cr.line_to((cx + 3) * s, cy - 11 * s)
            cr.close_path()
            cr.fill()

        bob = math.sin(t * 3.2) * 4 * s
        cr.set_source_rgb(body_col[0] * 1.3, body_col[1] * 1.3, body_col[2] * 1.3)
        cr.set_line_width(7.5 * s)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(-18 * s, 2 * s)
        _quad_to(cr, -24 * s, -22 * s, -28 * s, -28 * s + bob)
        cr.stroke()

        cr.set_source_rgb(body_col[0] * 1.4, body_col[1] * 1.4, body_col[2] * 1.4)
        cr.arc(-29 * s, -28 * s + bob, 6.8 * s, 0, math.tau)
        cr.fill()
        if enemy.telegraph_timer > 0.0:
            cr.set_source_rgba(1.0, 0.55, 0.22, 0.85)
            cr.arc(-34 * s, -28 * s + bob, 4.8 * s, 0, math.tau)
            cr.fill()
        cr.set_source_rgb(1.0, 0.85, 0.22)
        cr.arc(-31 * s, -30 * s + bob, 1.8 * s, 0, math.tau)
        cr.fill()
        cr.restore()
        self._draw_enemy_hp(cr, enemy, x, y - 50 * s, 52 * s, s)

    def _draw_enemy_hp(
        self,
        cr: cairo.Context,
        enemy: EnemyShip,
        x: float,
        top_y: float,
        bw: float,
        s: float,
    ) -> None:
        if enemy.sinking:
            return
        ratio = max(0.0, min(1.0, enemy.hp / enemy.max_hp))
        cr.set_source_rgba(0.08, 0.08, 0.12, 0.78)
        cr.rectangle(x - bw / 2, top_y, bw, 5.5 * s)
        cr.fill()
        bar_rgb = (0.98, 0.62, 0.18) if enemy.is_boss else (0.92, 0.26, 0.26)
        cr.set_source_rgb(*bar_rgb)
        cr.rectangle(x - bw / 2 + 1, top_y + 1, (bw - 2) * ratio, max(1.8, 3.5 * s))
        cr.fill()

        if enemy.telegraph_timer > 0.0:
            t_ratio = 1.0 - (enemy.telegraph_timer / max(0.1, enemy.telegraph_duration))
            cr.set_source_rgb(1.0, 0.65, 0.18)
            cr.rectangle(x - bw / 2, top_y - 3.5 * s, bw * t_ratio, max(1.5, 2.4 * s))
            cr.fill()
