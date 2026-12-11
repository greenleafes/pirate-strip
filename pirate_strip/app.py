"""GTK4 desktop strip application for Pirate Strip."""

from __future__ import annotations

import math
import os
import signal
import sys
import time
from pathlib import Path
from typing import Dict, Optional

import cairo

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from .engine import DEFAULT_SAVE_PATH, PirateEngine  # noqa: E402
from .models import (
    BOUNTY_CONTRACTS,
    DECKHAND_META,
    FLAG_EMBLEMS,
    FLAG_PATTERNS,
    FLAG_SHAPES,
    LIVERY_PALETTE,
    OFFICER_META,
    REGIONS,
    SAIL_PATTERNS,
    STARTER_SHIPS,
    UPGRADE_META,
    default_flag_pixel_grid,
    ship_class_name,
)  # noqa: E402
from .renderer import PirateRenderer  # noqa: E402
from .sfx import SoundBank  # noqa: E402
from .ship_art import draw_livery_flag, palette_rgb  # noqa: E402
from .window_top import apply_window_always_on_top  # noqa: E402


APP_CSS = """
.hud-pill {
  background-image: linear-gradient(180deg, rgba(11, 20, 32, 0.82) 0%, rgba(6, 11, 20, 0.90) 100%);
  color: #f6ead0;
  border: 1px solid rgba(220, 174, 82, 0.56);
  border-radius: 999px;
  padding: 1px 8px;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.3px;
  box-shadow: inset 0 1px 0 rgba(255, 228, 160, 0.18), 0 2px 6px rgba(0, 0, 0, 0.55);
}
.hud-pill-warn {
  background-image: linear-gradient(180deg, rgba(142, 22, 26, 0.92) 0%, rgba(76, 10, 14, 0.96) 100%);
  color: #fff1f2;
  border: 1px solid rgba(253, 164, 175, 0.85);
  border-radius: 999px;
  padding: 1px 8px;
  font-size: 9.5px;
  font-weight: 700;
  box-shadow: inset 0 1px 0 rgba(255, 205, 210, 0.28), 0 2px 8px rgba(153, 27, 27, 0.60);
}
.hud-pill-compact {
  padding: 0px 6px;
  font-size: 8.2px;
}
.hud-pill-micro {
  padding: 0px 5px;
  font-size: 7.2px;
}
.hud-btn {
  background-image: linear-gradient(180deg, rgba(28, 41, 60, 0.96) 0%, rgba(16, 25, 38, 0.97) 58%, rgba(10, 16, 26, 0.98) 100%);
  color: #f3e4c3;
  border: 1px solid rgba(204, 158, 74, 0.52);
  border-radius: 7px;
  padding: 3px 10px;
  min-height: 22px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.25px;
  box-shadow: inset 0 1px 0 rgba(255, 232, 178, 0.16), 0 2px 5px rgba(0, 0, 0, 0.55);
}
.icon-btn {
  background-image: radial-gradient(circle at 35% 28%, rgba(30, 44, 66, 0.90) 0%, rgba(9, 15, 24, 0.92) 100%);
  border: 1.5px solid rgba(218, 172, 82, 0.68);
  border-radius: 999px;
  padding: 2px;
  min-width: 26px;
  min-height: 26px;
  box-shadow: inset 0 1px 0 rgba(255, 232, 168, 0.28), 0 3px 8px rgba(0, 0, 0, 0.62);
}
.icon-btn:hover {
  background-image: radial-gradient(circle at 35% 28%, rgba(56, 74, 102, 0.96) 0%, rgba(18, 28, 44, 0.96) 100%);
  border-color: #fcd34d;
  box-shadow: inset 0 1px 0 rgba(255, 242, 196, 0.40), 0 0 10px rgba(245, 190, 66, 0.42);
}
.icon-btn:checked {
  background-image: radial-gradient(circle at 35% 28%, rgba(168, 44, 34, 0.96) 0%, rgba(76, 16, 18, 0.98) 100%);
  border-color: #fde047;
  box-shadow: inset 0 1px 0 rgba(255, 236, 179, 0.45), 0 0 11px rgba(245, 158, 11, 0.58);
}
.sail-pill {
  border-radius: 999px;
  padding: 2px 11px;
  min-height: 22px;
}
.hud-btn:hover {
  background-image: linear-gradient(180deg, rgba(44, 64, 92, 0.98) 0%, rgba(24, 38, 58, 0.98) 100%);
  border-color: #f6c959;
  color: #fff8e6;
  box-shadow: inset 0 1px 0 rgba(255, 236, 180, 0.26), 0 0 8px rgba(232, 180, 68, 0.28);
}
.hud-btn:checked {
  background-image: linear-gradient(180deg, #9a691e 0%, #684210 100%);
  color: #fff7dc;
  border-color: #fde047;
  box-shadow: inset 0 1px 0 rgba(255, 244, 196, 0.35), 0 0 8px rgba(234, 179, 8, 0.40);
}
.hud-btn-accent {
  background-image: linear-gradient(180deg, #c2252c 0%, #8e151a 56%, #610b0f 100%);
  color: #fff6dc;
  border: 1px solid rgba(246, 196, 86, 0.88);
  box-shadow: inset 0 1px 0 rgba(255, 218, 150, 0.32), 0 3px 8px rgba(0, 0, 0, 0.58);
}
.hud-btn-accent:hover {
  background-image: linear-gradient(180deg, #dc2f36 0%, #a51b21 100%);
  border-color: #fde68a;
  box-shadow: inset 0 1px 0 rgba(255, 230, 170, 0.42), 0 0 10px rgba(239, 68, 68, 0.45);
}
.hud-btn-danger {
  background-image: linear-gradient(180deg, rgba(132, 24, 30, 0.94) 0%, rgba(74, 11, 15, 0.97) 100%);
  color: #ffe4e6;
  border: 1px solid rgba(248, 113, 113, 0.58);
}
.hud-btn-danger:hover {
  background-image: linear-gradient(180deg, rgba(168, 30, 36, 0.98) 0%, rgba(98, 15, 20, 0.98) 100%);
  border-color: #fda4af;
}
.tab-pill {
  background-image: none;
  background-color: rgba(12, 20, 32, 0.65);
  color: #cbb996;
  border: 1px solid rgba(188, 146, 68, 0.36);
  border-radius: 999px;
  padding: 1px 10px;
  min-height: 18px;
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: 0.5px;
}
.tab-pill:hover {
  color: #fff3d6;
  border-color: rgba(234, 186, 84, 0.72);
}
.tab-pill:checked {
  background-image: linear-gradient(180deg, rgba(194, 142, 46, 0.94) 0%, rgba(132, 88, 22, 0.96) 100%);
  color: #120b04;
  border-color: #fde68a;
  box-shadow: 0 0 8px rgba(234, 179, 8, 0.35);
}
.raid-bar {
  background-image: linear-gradient(180deg, rgba(13, 22, 36, 0.96) 0%, rgba(7, 12, 21, 0.98) 100%);
  color: #faecd0;
  border: 1.5px solid #d49b3e;
  border-radius: 999px;
  padding: 4px 10px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.78), inset 0 1px 0 rgba(255, 226, 154, 0.18);
}
entry.pirate-entry {
  background-color: #070d16;
  color: #ffe8a3;
  border: 1px solid rgba(212, 164, 72, 0.72);
  border-radius: 999px;
  padding: 2px 10px;
  min-height: 22px;
  font-size: 11px;
  font-weight: 700;
}
popover > contents {
  background-image: linear-gradient(180deg, #0e1826 0%, #070d16 100%);
  color: #f6ead0;
  border: 1.5px solid #cfa046;
  border-radius: 12px;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.82), inset 0 0 0 1px rgba(248, 214, 134, 0.16);
}
popover button {
  background-image: linear-gradient(180deg, #1d2c42 0%, #101928 100%);
  color: #f4e6c8;
  border: 1px solid rgba(206, 160, 74, 0.56);
  border-radius: 7px;
  padding: 3px 9px;
  font-weight: 700;
}
popover button:hover {
  background-image: linear-gradient(180deg, #2b405e 0%, #172438 100%);
  border-color: #fbbf24;
  color: #fff9e8;
}
popover button:disabled {
  opacity: 0.40;
}
.shop-card {
  background-color: rgba(18, 29, 46, 0.76);
  border: 1px solid rgba(206, 160, 74, 0.28);
  border-radius: 8px;
  padding: 5px 8px;
}
.gameover-banner {
  background-image: linear-gradient(180deg, rgba(16, 24, 38, 0.96) 0%, rgba(8, 12, 20, 0.98) 100%);
  color: #f9ebd0;
  border: 2px solid #d49e40;
  border-radius: 12px;
  padding: 9px 16px;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.78);
}
.dialogue-banner {
  background-image: linear-gradient(180deg, rgba(13, 21, 34, 0.94) 0%, rgba(7, 12, 20, 0.97) 100%);
  color: #f8e9cb;
  border: 1px solid rgba(212, 164, 74, 0.65);
  border-radius: 10px;
  padding: 5px 10px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.65);
}
.menu-shell {
  padding: 7px 14px;
  color: #faecd0;
}
.menu-title {
  color: #ffe28c;
  font-family: Serif;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.9px;
}
.menu-sub {
  color: #d8cdb6;
  font-size: 10.5px;
  font-weight: 600;
}
.menu-parchment {
  background-image: linear-gradient(180deg, rgba(242, 224, 188, 0.96) 0%, rgba(218, 188, 134, 0.96) 100%);
  color: #241305;
  border: 1px solid rgba(152, 108, 52, 0.85);
  border-radius: 6px;
  padding: 2px 8px;
  box-shadow: inset 0 1px 0 rgba(255, 250, 232, 0.65), 0 1px 4px rgba(0, 0, 0, 0.35);
}
.pirate-charter-btn {
  background-image: linear-gradient(180deg, rgba(154, 106, 46, 0.22) 0%, rgba(112, 72, 28, 0.28) 100%);
  color: #311805;
  border: 1px solid rgba(116, 72, 28, 0.58);
  border-radius: 5px;
  padding: 1px 8px;
  min-height: 17px;
  font-size: 10.5px;
  font-weight: 800;
}
.pirate-charter-btn:hover {
  background-image: linear-gradient(180deg, rgba(178, 126, 62, 0.38) 0%, rgba(136, 90, 42, 0.44) 100%);
}
.menu-log {
  color: #3f240d;
  font-style: italic;
  font-size: 10px;
}
.port-section-title {
  font-weight: 800;
  font-size: 12px;
  font-family: Serif;
  letter-spacing: 0.4px;
  color: #ffd980;
}
"""


def _detect_resize_edge(
    x: float, y: float, w: float, h: float, margin: float = 9.0
) -> Optional[Gdk.SurfaceEdge]:
    left = x <= margin
    right = x >= w - margin
    top = y <= margin
    bottom = y >= h - margin
    if top and left:
        return Gdk.SurfaceEdge.NORTH_WEST
    if top and right:
        return Gdk.SurfaceEdge.NORTH_EAST
    if bottom and left:
        return Gdk.SurfaceEdge.SOUTH_WEST
    if bottom and right:
        return Gdk.SurfaceEdge.SOUTH_EAST
    if left:
        return Gdk.SurfaceEdge.WEST
    if right:
        return Gdk.SurfaceEdge.EAST
    if top:
        return Gdk.SurfaceEdge.NORTH
    if bottom:
        return Gdk.SurfaceEdge.SOUTH
    return None


def _edge_cursor_name(edge: Optional[Gdk.SurfaceEdge]) -> str:
    mapping = {
        Gdk.SurfaceEdge.NORTH_WEST: "nwse-resize",
        Gdk.SurfaceEdge.SOUTH_EAST: "nwse-resize",
        Gdk.SurfaceEdge.NORTH_EAST: "nesw-resize",
        Gdk.SurfaceEdge.SOUTH_WEST: "nesw-resize",
        Gdk.SurfaceEdge.WEST: "ew-resize",
        Gdk.SurfaceEdge.EAST: "ew-resize",
        Gdk.SurfaceEdge.NORTH: "ns-resize",
        Gdk.SurfaceEdge.SOUTH: "ns-resize",
    }
    return mapping.get(edge, "default")


class PirateStripWindow(Gtk.ApplicationWindow):
    """Resizable ocean strip window with combat, food/hull, and port shop."""

    def __init__(
        self, app: Gtk.Application, reset_run: bool = True, persist: bool = False
    ) -> None:
        super().__init__(application=app, title="Pirate Strip")
        self._persist = bool(persist)
        if not self._persist:
            _clear_saved_state()
        self.engine = PirateEngine(save_path=DEFAULT_SAVE_PATH if self._persist else None)
        loaded = self.engine.load() if (self._persist and not reset_run) else False
        if not loaded:
            self.engine.restart_voyage(dock_at_harbor=True)
            if not self._persist:
                self.engine.state.menu_open = False
        self.renderer = PirateRenderer()
        self.sfx = SoundBank(enabled=self.engine.hall_of_fame.sound_enabled)
        self.borderless = False
        self._last_tick = time.monotonic()
        self._save_accum = 0.0
        self._reset_confirm_timer = 0.0
        self._held_keys: set[int] = set()
        self._markup_cache: Dict[int, str] = {}
        self._cur_portrait: str = ""
        self._dlg_choice_ids: tuple[str, str] = ("", "")
        self._upgrade_rows: Dict[str, tuple[Gtk.Label, Gtk.Button]] = {}
        self._officer_rows: Dict[str, tuple[Gtk.Label, Gtk.Button]] = {}
        self._deckhand_rows: Dict[str, tuple[Gtk.Label, Gtk.Button, Gtk.Button]] = {}
        self._ship_rows: Dict[str, tuple[Gtk.Label, Gtk.Button, Gtk.Button]] = {}
        self._active_swatch_idx: int = 3
        self._pixel_drag_val: int = 3

        self.set_default_size(1440, 160)
        self.set_size_request(320, 48)
        self.set_resizable(True)

        self._install_css()
        self._build_ui()
        self._bind_events()

        self.connect("close-request", self._on_close_request)
        self.connect("map", self._on_window_mapped)
        self._tick_id = GLib.timeout_add(33, self._on_tick)

    def _install_css(self) -> None:
        provider = Gtk.CssProvider()
        if hasattr(provider, "load_from_string"):
            provider.load_from_string(APP_CSS)
        else:
            provider.load_from_data(APP_CSS.encode("utf-8"))
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def _build_ui(self) -> None:
        overlay = Gtk.Overlay()
        self.overlay = overlay
        self.set_child(overlay)

        self.canvas = Gtk.DrawingArea()
        self.canvas.set_hexpand(True)
        self.canvas.set_vexpand(True)
        self.canvas.set_draw_func(self._on_draw)
        overlay.set_child(self.canvas)

        # Shared Popovers anchored cleanly to main overlay (callable from Dock, Menu, End screen, or hotkeys)
        self.port_shop_pop = self._build_port_popover()
        self.port_shop_pop.set_parent(overlay)
        self.shipyard_pop = self._build_shipyard_popover()
        self.shipyard_pop.set_parent(overlay)
        self.livery_pop = self._build_livery_popover()
        self.livery_pop.set_parent(overlay)
        self.cheat_pop = self._build_cheat_popover()
        self.cheat_pop.set_parent(overlay)

        # Ultra-clean Top-Left Skull & Crossbones Medallion (Autopirate toggle)
        self.autopirate_btn = Gtk.ToggleButton()
        self.autopirate_btn.add_css_class("icon-btn")
        self.autopirate_btn.set_halign(Gtk.Align.START)
        self.autopirate_btn.set_valign(Gtk.Align.START)
        self.autopirate_btn.set_margin_top(4)
        self.autopirate_btn.set_margin_start(6)
        self.autopirate_btn.set_tooltip_text("Autopirate AI Helm & Cannons (T)")
        self.skull_icon = Gtk.DrawingArea()
        self.skull_icon.set_content_width(22)
        self.skull_icon.set_content_height(20)
        self.skull_icon.set_draw_func(self._draw_skull_icon)
        self.autopirate_btn.set_child(self.skull_icon)
        self.autopirate_btn.set_active(self.engine.state.autopirate)
        self.autopirate_btn.connect("toggled", self._on_toggle_autopirate)
        overlay.add_overlay(self.autopirate_btn)

        # Compact, resizable Status Numbers pill (Top-Center default; spot cycleable in Menu)
        self.stats_label = Gtk.Label()
        self.stats_label.add_css_class("hud-pill")
        self.stats_label.set_halign(Gtk.Align.CENTER)
        self.stats_label.set_valign(Gtk.Align.START)
        self.stats_label.set_margin_top(5)
        self.stats_label.set_ellipsize(Pango.EllipsizeMode.END)
        overlay.add_overlay(self.stats_label)

        # Ultra-clean Top-Right Cluster: Dock Medallion (+ Port Sail pills while docked) + Helm Menu Medallion
        right_hud = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        right_hud.set_margin_top(4)
        right_hud.set_margin_end(6)
        right_hud.set_halign(Gtk.Align.END)
        right_hud.set_valign(Gtk.Align.START)

        self.set_sail_btn = Gtk.Button(label="Sail")
        self.set_sail_btn.add_css_class("hud-btn")
        self.set_sail_btn.add_css_class("sail-pill")
        self.set_sail_btn.connect("clicked", lambda *_: self._on_leave_port(False))
        right_hud.append(self.set_sail_btn)

        self.next_sea_btn = Gtk.Button(label="Next Sea")
        self.next_sea_btn.add_css_class("hud-btn")
        self.next_sea_btn.add_css_class("hud-btn-accent")
        self.next_sea_btn.add_css_class("sail-pill")
        self.next_sea_btn.connect("clicked", lambda *_: self._on_leave_port(True))
        right_hud.append(self.next_sea_btn)

        self.dock_btn = Gtk.Button()
        self.dock_btn.add_css_class("icon-btn")
        self.dock_btn.set_tooltip_text("Sail to Dock / Open Port Shop when docked (G / U)")
        self.dock_icon = Gtk.DrawingArea()
        self.dock_icon.set_content_width(22)
        self.dock_icon.set_content_height(20)
        self.dock_icon.set_draw_func(self._draw_dock_icon)
        self.dock_btn.set_child(self.dock_icon)
        self.dock_btn.connect("clicked", lambda *_: self._on_dock_clicked())
        right_hud.append(self.dock_btn)

        self.menu_btn = Gtk.ToggleButton()
        self.menu_btn.add_css_class("icon-btn")
        self.menu_btn.set_tooltip_text("Captain's Quarters Menu & Settings (Esc)")
        self.helm_icon = Gtk.DrawingArea()
        self.helm_icon.set_content_width(22)
        self.helm_icon.set_content_height(20)
        self.helm_icon.set_draw_func(self._draw_helm_icon)
        self.menu_btn.set_child(self.helm_icon)
        self.menu_btn.set_active(self.engine.state.menu_open)
        self.menu_btn.connect("toggled", self._on_toggle_menu)
        right_hud.append(self.menu_btn)

        overlay.add_overlay(right_hud)

        # Press-Enter PvP Battle Code Raid Bar (hidden until Enter or Menu button)
        self.raid_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.raid_bar.add_css_class("raid-bar")
        self.raid_bar.set_halign(Gtk.Align.CENTER)
        self.raid_bar.set_valign(Gtk.Align.CENTER)
        self.raid_bar.set_visible(False)

        self.raid_my_code_btn = Gtk.Button(label=f"Your Code: {self.engine.hall_of_fame.fleet_code}")
        self.raid_my_code_btn.add_css_class("hud-btn")
        self.raid_my_code_btn.set_tooltip_text("Click to copy your Fleet Code")
        self.raid_my_code_btn.connect("clicked", lambda *_: self._on_copy_fleet_code())
        self.raid_bar.append(self.raid_my_code_btn)

        self.raid_entry = Gtk.Entry()
        self.raid_entry.add_css_class("pirate-entry")
        self.raid_entry.set_placeholder_text("Enter Rival Code (e.g. SUN-719)")
        self.raid_entry.set_width_chars(21)
        self.raid_entry.connect("activate", lambda *_: self._on_submit_raid_code())
        self.raid_bar.append(self.raid_entry)

        self.raid_go_btn = Gtk.Button(label="Intercept")
        self.raid_go_btn.add_css_class("hud-btn")
        self.raid_go_btn.add_css_class("hud-btn-accent")
        self.raid_go_btn.connect("clicked", lambda *_: self._on_submit_raid_code())
        self.raid_bar.append(self.raid_go_btn)

        self.raid_close_btn = Gtk.Button(label="X")
        self.raid_close_btn.add_css_class("hud-btn")
        self.raid_close_btn.connect("clicked", lambda *_: self._toggle_raid_bar(False))
        self.raid_bar.append(self.raid_close_btn)
        overlay.add_overlay(self.raid_bar)

        # Harbor Start / Captain's Quarters Bespoke Pirate Plaque
        self.menu_banner = Gtk.Overlay()
        self.menu_banner.set_halign(Gtk.Align.CENTER)
        self.menu_banner.set_valign(Gtk.Align.CENTER)

        self.menu_frame = Gtk.DrawingArea()
        self.menu_frame.set_can_target(False)
        self.menu_frame.set_draw_func(self._draw_menu_frame)
        self.menu_banner.set_child(self.menu_frame)

        menu_content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        menu_content.add_css_class("menu-shell")

        self.menu_crest = Gtk.DrawingArea()
        self.menu_crest.set_content_width(72)
        self.menu_crest.set_content_height(78)
        self.menu_crest.set_valign(Gtk.Align.CENTER)
        self.menu_crest.set_draw_func(self._draw_menu_crest)
        menu_content.append(self.menu_crest)

        menu_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        menu_info.set_valign(Gtk.Align.CENTER)
        self.menu_title_lbl = Gtk.Label(xalign=0.0)
        self.menu_title_lbl.add_css_class("menu-title")
        self.menu_ship_lbl = Gtk.Label(xalign=0.0)
        self.menu_ship_lbl.add_css_class("menu-sub")
        self.menu_stats_lbl = Gtk.Label(xalign=0.0)
        self.menu_stats_lbl.add_css_class("menu-sub")
        self.menu_stats_lbl.set_opacity(0.86)

        parchment_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        parchment_box.add_css_class("menu-parchment")
        self.menu_bounty_btn = Gtk.Button(label="Charter: Corsair Hunt")
        self.menu_bounty_btn.add_css_class("pirate-charter-btn")
        self.menu_bounty_btn.set_halign(Gtk.Align.START)
        self.menu_bounty_btn.set_tooltip_text("Click at Harbor to cycle roguelite Bounty Charter")
        self.menu_bounty_btn.connect("clicked", lambda *_: self._on_cycle_bounty())
        self.menu_log_lbl = Gtk.Label(xalign=0.0)
        self.menu_log_lbl.add_css_class("menu-log")
        self.menu_log_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.menu_log_lbl.set_max_width_chars(42)
        parchment_box.append(self.menu_bounty_btn)
        parchment_box.append(self.menu_log_lbl)

        menu_info.append(self.menu_title_lbl)
        menu_info.append(self.menu_ship_lbl)
        menu_info.append(self.menu_stats_lbl)
        menu_info.append(parchment_box)

        menu_right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        menu_right.set_valign(Gtk.Align.CENTER)

        tab_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        tab_row.set_halign(Gtk.Align.END)
        self.menu_tab_cmd_btn = Gtk.ToggleButton(label="COMMAND")
        self.menu_tab_cmd_btn.add_css_class("tab-pill")
        self.menu_tab_cmd_btn.set_active(True)
        self.menu_tab_set_btn = Gtk.ToggleButton(label="HELM & STRIP")
        self.menu_tab_set_btn.add_css_class("tab-pill")
        self.menu_tab_set_btn.set_group(self.menu_tab_cmd_btn)
        tab_row.append(self.menu_tab_cmd_btn)
        tab_row.append(self.menu_tab_set_btn)

        self.menu_stack = Gtk.Stack()
        self.menu_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.menu_stack.set_transition_duration(140)
        self.menu_stack.set_vhomogeneous(False)

        cmd_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        cmd_r1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        cmd_r2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)

        self.menu_play_btn = Gtk.Button(label="Weigh Anchor!")
        self.menu_play_btn.add_css_class("hud-btn")
        self.menu_play_btn.add_css_class("hud-btn-accent")
        self.menu_play_btn.connect("clicked", lambda *_: self._on_menu_play())
        cmd_r1.append(self.menu_play_btn)

        self.menu_shipyard_btn = Gtk.Button(label="Drydock")
        self.menu_shipyard_btn.add_css_class("hud-btn")
        self.menu_shipyard_btn.connect("clicked", lambda b: self._toggle_overlay_popover(self.shipyard_pop, b))
        cmd_r1.append(self.menu_shipyard_btn)

        self.menu_flags_btn = Gtk.Button(label="Jolly Roger")
        self.menu_flags_btn.add_css_class("hud-btn")
        self.menu_flags_btn.connect("clicked", lambda b: self._toggle_overlay_popover(self.livery_pop, b))
        cmd_r1.append(self.menu_flags_btn)

        self.ammo_btn = Gtk.Button(label="Ammo: Iron")
        self.ammo_btn.add_css_class("hud-btn")
        self.ammo_btn.set_tooltip_text("Switch Cannon Ammo (Q): Heavy Iron / Chain Slow / Greek Fire")
        self.ammo_btn.connect("clicked", lambda *_: self._on_cycle_ammo())
        cmd_r2.append(self.ammo_btn)

        self.menu_raid_btn = Gtk.Button(label="Raid Code")
        self.menu_raid_btn.add_css_class("hud-btn")
        self.menu_raid_btn.set_tooltip_text("Enter a friend's Battle Code or copy yours (Enter)")
        self.menu_raid_btn.connect("clicked", lambda *_: self._toggle_raid_bar(True))
        cmd_r2.append(self.menu_raid_btn)

        self.pvp_btn = Gtk.ToggleButton(
            label="PvP: Auto" if self.engine.hall_of_fame.autopirate_pvp else "PvP: OFF"
        )
        self.pvp_btn.add_css_class("hud-btn")
        self.pvp_btn.set_tooltip_text("Toggle automatic Shared Sea PvP skirmishes")
        self.pvp_btn.set_active(self.engine.hall_of_fame.autopirate_pvp)
        self.pvp_btn.connect("toggled", self._on_toggle_pvp)
        cmd_r2.append(self.pvp_btn)

        self.reset_btn = Gtk.Button(label="Scuttle Run")
        self.reset_btn.add_css_class("hud-btn")
        self.reset_btn.set_tooltip_text("Click twice to scuttle this voyage and return to Home Harbor")
        self.reset_btn.connect("clicked", lambda *_: self._on_click_reset())
        cmd_r2.append(self.reset_btn)

        cmd_box.append(cmd_r1)
        cmd_box.append(cmd_r2)

        set_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        set_r1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        set_r2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)

        self.strip_btn = Gtk.ToggleButton(label="Deck Strip")
        self.strip_btn.add_css_class("hud-btn")
        self.strip_btn.set_tooltip_text("Borderless strip mode (B). Right-drag to move, edge-drag to resize.")
        self.strip_btn.connect("toggled", self._on_toggle_strip)
        set_r1.append(self.strip_btn)

        self.on_top_btn = Gtk.ToggleButton(label="On Top")
        self.on_top_btn.add_css_class("hud-btn")
        self.on_top_btn.set_tooltip_text("Keep Pirate Strip floating above other windows (O)")
        self.on_top_btn.set_active(self.engine.hall_of_fame.always_on_top)
        self.on_top_btn.connect("toggled", self._on_toggle_on_top)
        set_r1.append(self.on_top_btn)

        self.stats_pos_btn = Gtk.Button(label="Stats Spot")
        self.stats_pos_btn.add_css_class("hud-btn")
        self.stats_pos_btn.set_tooltip_text("Move compact status numbers pill")
        self.stats_pos_btn.connect("clicked", lambda *_: self._on_cycle_stats_pos())
        set_r1.append(self.stats_pos_btn)

        self.kite_btn = Gtk.ToggleButton(label="Kite")
        self.kite_btn.add_css_class("hud-btn")
        self.kite_btn.set_tooltip_text("Fly or reel in the Pirate Kite (K)")
        self.kite_btn.set_active(self.engine.state.kite_enabled)
        self.kite_btn.connect("toggled", self._on_toggle_kite)
        set_r1.append(self.kite_btn)

        self.sfx_btn = Gtk.ToggleButton(label="SFX")
        self.sfx_btn.add_css_class("hud-btn")
        self.sfx_btn.set_tooltip_text("Toggle pirate sound effects (M)")
        self.sfx_btn.set_active(self.engine.hall_of_fame.sound_enabled)
        self.sfx_btn.connect("toggled", self._on_toggle_sfx)
        set_r2.append(self.sfx_btn)

        self.pause_btn = Gtk.ToggleButton(label="Drop Anchor")
        self.pause_btn.add_css_class("hud-btn")
        self.pause_btn.connect("toggled", self._on_toggle_pause)
        set_r2.append(self.pause_btn)

        self.cheat_btn = Gtk.Button(label="Cheats")
        self.cheat_btn.add_css_class("hud-btn")
        self.cheat_btn.set_tooltip_text("Sandbox Cheat Screen for testing ships, upgrades & bosses (F9)")
        self.cheat_btn.connect("clicked", lambda b: self._toggle_overlay_popover(self.cheat_pop, b))
        set_r2.append(self.cheat_btn)

        self.refresh_btn = Gtk.Button(label="Refresh")
        self.refresh_btn.add_css_class("hud-btn")
        self.refresh_btn.set_tooltip_text("Reload Pirate Strip cleanly without saving progress")
        self.refresh_btn.connect("clicked", lambda *_: self._on_refresh_app())
        set_r2.append(self.refresh_btn)

        self.menu_quit_btn = Gtk.Button(label="Abandon Ship")
        self.menu_quit_btn.add_css_class("hud-btn")
        self.menu_quit_btn.add_css_class("hud-btn-danger")
        self.menu_quit_btn.connect("clicked", lambda *_: self.close())
        set_r2.append(self.menu_quit_btn)

        set_box.append(set_r1)
        set_box.append(set_r2)

        self.menu_stack.add_named(cmd_box, "command")
        self.menu_stack.add_named(set_box, "settings")
        self.menu_tab_cmd_btn.connect(
            "toggled",
            lambda b: self.menu_stack.set_visible_child_name("command") if b.get_active() else None,
        )
        self.menu_tab_set_btn.connect(
            "toggled",
            lambda b: self.menu_stack.set_visible_child_name("settings") if b.get_active() else None,
        )

        menu_right.append(tab_row)
        menu_right.append(self.menu_stack)
        menu_content.append(menu_info)
        menu_content.append(menu_right)
        self.menu_banner.add_overlay(menu_content)
        self.menu_banner.set_measure_overlay(menu_content, True)
        overlay.add_overlay(self.menu_banner)

        # Bottom Maritime Portrait Dialogue Box
        self.dialogue_banner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.dialogue_banner.add_css_class("dialogue-banner")
        self.dialogue_banner.set_halign(Gtk.Align.CENTER)
        self.dialogue_banner.set_valign(Gtk.Align.END)
        self.dialogue_banner.set_margin_bottom(6)

        self.dlg_portrait = Gtk.DrawingArea()
        self.dlg_portrait.set_content_width(34)
        self.dlg_portrait.set_content_height(34)
        self.dlg_portrait.set_valign(Gtk.Align.CENTER)
        self.dlg_portrait.set_draw_func(self._draw_dialogue_portrait)
        self.dialogue_banner.append(self.dlg_portrait)

        dlg_text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        dlg_text_col.set_valign(Gtk.Align.CENTER)
        self.dlg_speaker_lbl = Gtk.Label(xalign=0.0)
        self.dlg_text_lbl = Gtk.Label(xalign=0.0)
        self.dlg_text_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.dlg_text_lbl.set_max_width_chars(74)
        dlg_text_col.append(self.dlg_speaker_lbl)
        dlg_text_col.append(self.dlg_text_lbl)
        self.dialogue_banner.append(dlg_text_col)

        self.dlg_choice1_btn = Gtk.Button(label="Option 1")
        self.dlg_choice1_btn.add_css_class("hud-btn")
        self.dlg_choice1_btn.add_css_class("hud-btn-accent")
        self.dlg_choice1_btn.set_valign(Gtk.Align.CENTER)
        self.dlg_choice1_btn.connect("clicked", lambda *_: self._on_dialogue_choice(0))

        self.dlg_choice2_btn = Gtk.Button(label="Option 2")
        self.dlg_choice2_btn.add_css_class("hud-btn")
        self.dlg_choice2_btn.set_valign(Gtk.Align.CENTER)
        self.dlg_choice2_btn.connect("clicked", lambda *_: self._on_dialogue_choice(1))

        self.dlg_next_btn = Gtk.Button(label="OK")
        self.dlg_next_btn.add_css_class("hud-btn")
        self.dlg_next_btn.set_valign(Gtk.Align.CENTER)
        self.dlg_next_btn.connect("clicked", lambda *_: self._on_dialogue_next())

        self.dialogue_banner.append(self.dlg_choice1_btn)
        self.dialogue_banner.append(self.dlg_choice2_btn)
        self.dialogue_banner.append(self.dlg_next_btn)
        overlay.add_overlay(self.dialogue_banner)

        # End-of-voyage banner (Sunk / Victory)
        self.end_banner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.end_banner.add_css_class("gameover-banner")
        self.end_banner.set_halign(Gtk.Align.CENTER)
        self.end_banner.set_valign(Gtk.Align.CENTER)

        end_text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.end_title_lbl = Gtk.Label(xalign=0.0)
        self.end_detail_lbl = Gtk.Label(xalign=0.0)
        self.end_hof_lbl = Gtk.Label(xalign=0.0)
        self.end_hof_lbl.set_opacity(0.80)
        end_text_box.append(self.end_title_lbl)
        end_text_box.append(self.end_detail_lbl)
        end_text_box.append(self.end_hof_lbl)

        self.end_shipyard_btn = Gtk.Button(label="Drydock")
        self.end_shipyard_btn.add_css_class("hud-btn")
        self.end_shipyard_btn.set_valign(Gtk.Align.CENTER)
        self.end_shipyard_btn.connect("clicked", lambda b: self._toggle_overlay_popover(self.shipyard_pop, b))

        self.restart_btn = Gtk.Button(label="Home Harbor")
        self.restart_btn.add_css_class("hud-btn")
        self.restart_btn.add_css_class("hud-btn-accent")
        self.restart_btn.set_valign(Gtk.Align.CENTER)
        self.restart_btn.connect("clicked", lambda *_: self._on_restart_voyage())

        self.end_banner.append(end_text_box)
        self.end_banner.append(self.end_shipyard_btn)
        self.end_banner.append(self.restart_btn)
        overlay.add_overlay(self.end_banner)

        # Allow the strip window to shrink below ~100px without overlays inflating min height.
        for ov in (
            self.autopirate_btn,
            self.stats_label,
            right_hud,
            self.raid_bar,
            self.menu_banner,
            self.dialogue_banner,
            self.end_banner,
        ):
            overlay.set_measure_overlay(ov, False)

        # Keep keyboard focus off HUD buttons so WASD/Arrows/Space always pilot the ship.
        for btn in (
            self.autopirate_btn,
            self.dock_btn,
            self.set_sail_btn,
            self.next_sea_btn,
            self.menu_btn,
            self.raid_my_code_btn,
            self.raid_go_btn,
            self.raid_close_btn,
            self.pvp_btn,
            self.menu_raid_btn,
            self.stats_pos_btn,
            self.kite_btn,
            self.strip_btn,
            self.on_top_btn,
            self.pause_btn,
            self.sfx_btn,
            self.menu_play_btn,
            self.menu_tab_cmd_btn,
            self.menu_tab_set_btn,
            self.menu_shipyard_btn,
            self.menu_flags_btn,
            self.ammo_btn,
            self.cheat_btn,
            self.menu_bounty_btn,
            self.refresh_btn,
            self.menu_quit_btn,
            self.dlg_choice1_btn,
            self.dlg_choice2_btn,
            self.dlg_next_btn,
            self.reset_btn,
            self.end_shipyard_btn,
            self.restart_btn,
        ):
            btn.set_can_focus(False)

        self._refresh_hud()

    def _toggle_overlay_popover(self, pop: Gtk.Popover, anchor: Optional[Gtk.Widget] = None) -> None:
        if pop.get_visible():
            pop.popdown()
            return
        for other in (self.port_shop_pop, self.shipyard_pop, self.livery_pop, self.cheat_pop):
            if other is not pop and other.get_visible():
                other.popdown()
        rect = Gdk.Rectangle()
        if anchor is not None and anchor.get_mapped() and anchor.get_visible():
            ok, bounds = anchor.compute_bounds(self.overlay)
            if ok:
                rect.x = int(bounds.get_x() + bounds.get_width() * 0.5)
                rect.y = int(bounds.get_y() + bounds.get_height() * 0.5)
                rect.width = 2
                rect.height = 2
                pop.set_pointing_to(rect)
                pop.popup()
                return
        w = max(200, self.overlay.get_width() or 1440)
        h = max(100, self.overlay.get_height() or 180)
        rect.x = w // 2
        rect.y = max(16, h // 4)
        rect.width = 2
        rect.height = 2
        pop.set_pointing_to(rect)
        pop.popup()

    def _build_port_popover(self) -> Gtk.Popover:
        pop = Gtk.Popover()
        pop.set_autohide(True)
        pop.connect("closed", lambda *_: self.set_focus(None))

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_propagate_natural_width(True)
        scroller.set_propagate_natural_height(True)
        scroller.set_max_content_height(340)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_top(10)
        root.set_margin_bottom(10)
        root.set_margin_start(12)
        root.set_margin_end(12)

        self.shop_status_lbl = Gtk.Label(xalign=0.0)
        self.shop_status_lbl.add_css_class("port-section-title")
        root.append(self.shop_status_lbl)

        self.shop_manifest_lbl = Gtk.Label(xalign=0.0)
        self.shop_manifest_lbl.set_opacity(0.84)
        root.append(self.shop_manifest_lbl)

        cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        left_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        right_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cols.append(left_col)
        cols.append(right_col)
        root.append(cols)

        # Left Column: Supplies & Ship Upgrades
        supply_hdr = Gtk.Label(label="Harbor Supplies & Shipwright", xalign=0.0)
        supply_hdr.add_css_class("port-section-title")
        left_col.append(supply_hdr)

        supply_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.buy_food_btn = Gtk.Button(label="+20 Food (10g)")
        self.buy_food_btn.connect("clicked", lambda *_: self._on_port_action(self.engine.buy_food))
        self.buy_repair_btn = Gtk.Button(label="+40 Hull (14g)")
        self.buy_repair_btn.connect("clicked", lambda *_: self._on_port_action(self.engine.buy_repair))
        supply_row.append(self.buy_food_btn)
        supply_row.append(self.buy_repair_btn)
        left_col.append(supply_row)

        upg_hdr = Gtk.Label(label="Ship Upgrades", xalign=0.0)
        upg_hdr.add_css_class("port-section-title")
        upg_hdr.set_margin_top(4)
        left_col.append(upg_hdr)

        for key, meta in UPGRADE_META.items():
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.add_css_class("shop-card")
            info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            info_box.set_hexpand(True)
            title = Gtk.Label(xalign=0.0)
            desc = Gtk.Label(label=str(meta["desc"]), xalign=0.0)
            desc.set_opacity(0.78)
            info_box.append(title)
            info_box.append(desc)
            buy_btn = Gtk.Button()
            buy_btn.set_valign(Gtk.Align.CENTER)
            buy_btn.connect("clicked", self._on_buy_upgrade, key)
            row.append(info_box)
            row.append(buy_btn)
            left_col.append(row)
            self._upgrade_rows[key] = (title, buy_btn)

        # Right Column: Crew Officers
        self.officer_hdr = Gtk.Label(label="Crew Officers (0/2)", xalign=0.0)
        self.officer_hdr.add_css_class("port-section-title")
        right_col.append(self.officer_hdr)

        for key, meta in OFFICER_META.items():
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.add_css_class("shop-card")
            info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            info_box.set_hexpand(True)
            title = Gtk.Label(label=str(meta["label"]), xalign=0.0)
            desc = Gtk.Label(label=str(meta["desc"]), xalign=0.0)
            desc.set_opacity(0.78)
            info_box.append(title)
            info_box.append(desc)
            btn = Gtk.Button()
            btn.set_valign(Gtk.Align.CENTER)
            btn.connect("clicked", self._on_toggle_officer, key)
            row.append(info_box)
            row.append(btn)
            right_col.append(row)
            self._officer_rows[key] = (title, btn)

        self.deckhand_hdr = Gtk.Label(label="Tavern Deckhands (0/4)", xalign=0.0)
        self.deckhand_hdr.add_css_class("port-section-title")
        self.deckhand_hdr.set_margin_top(6)
        right_col.append(self.deckhand_hdr)

        for role, meta in DECKHAND_META.items():
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            row.add_css_class("shop-card")
            info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            info_box.set_hexpand(True)
            title = Gtk.Label(label=f"{meta['label']}: 0", xalign=0.0)
            desc = Gtk.Label(label=str(meta["desc"]), xalign=0.0)
            desc.set_opacity(0.78)
            info_box.append(title)
            info_box.append(desc)
            sub_btn = Gtk.Button(label="-")
            sub_btn.set_valign(Gtk.Align.CENTER)
            sub_btn.connect("clicked", self._on_deckhand_delta, role, -1)
            add_btn = Gtk.Button(label="+")
            add_btn.set_valign(Gtk.Align.CENTER)
            add_btn.connect("clicked", self._on_deckhand_delta, role, 1)
            row.append(info_box)
            row.append(sub_btn)
            row.append(add_btn)
            right_col.append(row)
            self._deckhand_rows[role] = (title, sub_btn, add_btn)

        scroller.set_child(root)
        pop.set_child(scroller)
        return pop

    def _build_shipyard_popover(self) -> Gtk.Popover:
        pop = Gtk.Popover()
        pop.set_autohide(True)
        pop.connect("closed", lambda *_: self.set_focus(None))

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_propagate_natural_width(True)
        scroller.set_propagate_natural_height(True)
        scroller.set_max_content_height(340)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_top(10)
        root.set_margin_bottom(10)
        root.set_margin_start(12)
        root.set_margin_end(12)

        self.shipyard_hdr_lbl = Gtk.Label(xalign=0.0)
        self.shipyard_hdr_lbl.add_css_class("port-section-title")
        root.append(self.shipyard_hdr_lbl)

        hint_lbl = Gtk.Label(
            label="Earn Doubloons by sinking bosses & finishing runs. Launch starts a fresh voyage.",
            xalign=0.0,
        )
        hint_lbl.set_opacity(0.75)
        root.append(hint_lbl)

        for ship_id, spec in STARTER_SHIPS.items():
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.add_css_class("shop-card")
            info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            info_box.set_hexpand(True)
            title = Gtk.Label(xalign=0.0)
            desc = Gtk.Label(label=spec.tagline, xalign=0.0)
            desc.set_opacity(0.78)
            info_box.append(title)
            info_box.append(desc)

            action_btn = Gtk.Button()
            action_btn.set_valign(Gtk.Align.CENTER)
            action_btn.connect("clicked", self._on_unlock_or_select_ship, ship_id)

            launch_btn = Gtk.Button(label="Launch")
            launch_btn.add_css_class("hud-btn-accent")
            launch_btn.set_valign(Gtk.Align.CENTER)
            launch_btn.connect("clicked", self._on_launch_ship, ship_id)

            row.append(info_box)
            row.append(action_btn)
            row.append(launch_btn)
            root.append(row)
            self._ship_rows[ship_id] = (title, action_btn, launch_btn)

        scroller.set_child(root)
        pop.set_child(scroller)
        return pop

    def _build_livery_popover(self) -> Gtk.Popover:
        pop = Gtk.Popover()
        pop.set_autohide(True)
        pop.connect("closed", lambda *_: self.set_focus(None))

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_propagate_natural_width(True)
        scroller.set_propagate_natural_height(True)
        scroller.set_max_content_height(360)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_top(10)
        root.set_margin_bottom(10)
        root.set_margin_start(12)
        root.set_margin_end(12)

        hdr = Gtk.Label(label="Flag & Sail Studio  (Heraldry + 12x8 Pixel Art)", xalign=0.0)
        hdr.add_css_class("port-section-title")
        root.append(hdr)

        cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        left_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        right_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        cols.append(left_col)
        cols.append(right_col)
        root.append(cols)

        # Left Column: Live Flag Preview, Heraldry Layers & Sail Styling
        self.livery_preview = Gtk.DrawingArea()
        self.livery_preview.set_content_width(156)
        self.livery_preview.set_content_height(64)
        self.livery_preview.set_draw_func(self._draw_livery_preview)
        left_col.append(self.livery_preview)

        self.livery_mode_btn = Gtk.Button()
        self.livery_mode_btn.add_css_class("hud-btn-accent")
        self.livery_mode_btn.connect("clicked", lambda *_: self._toggle_livery_pixel_mode())
        left_col.append(self.livery_mode_btn)

        row_shape = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.livery_shape_btn = Gtk.Button()
        self.livery_shape_btn.set_hexpand(True)
        self.livery_shape_btn.connect("clicked", lambda *_: self._cycle_livery_choice("flag_shape", FLAG_SHAPES))
        self.livery_pattern_btn = Gtk.Button()
        self.livery_pattern_btn.set_hexpand(True)
        self.livery_pattern_btn.connect("clicked", lambda *_: self._cycle_livery_choice("flag_pattern", FLAG_PATTERNS))
        row_shape.append(self.livery_shape_btn)
        row_shape.append(self.livery_pattern_btn)
        left_col.append(row_shape)

        row_flag_cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.livery_bg_btn = Gtk.Button()
        self.livery_bg_btn.set_hexpand(True)
        self.livery_bg_btn.connect("clicked", lambda *_: self._cycle_livery_color("flag_bg"))
        self.livery_fg_btn = Gtk.Button()
        self.livery_fg_btn.set_hexpand(True)
        self.livery_fg_btn.connect("clicked", lambda *_: self._cycle_livery_color("flag_fg"))
        row_flag_cols.append(self.livery_bg_btn)
        row_flag_cols.append(self.livery_fg_btn)
        left_col.append(row_flag_cols)

        row_emb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.livery_emblem_btn = Gtk.Button()
        self.livery_emblem_btn.set_hexpand(True)
        self.livery_emblem_btn.connect("clicked", lambda *_: self._cycle_livery_choice("flag_emblem", FLAG_EMBLEMS))
        self.livery_emblem_col_btn = Gtk.Button()
        self.livery_emblem_col_btn.set_hexpand(True)
        self.livery_emblem_col_btn.connect("clicked", lambda *_: self._cycle_livery_color("flag_emblem_col"))
        row_emb.append(self.livery_emblem_btn)
        row_emb.append(self.livery_emblem_col_btn)
        left_col.append(row_emb)

        sail_hdr = Gtk.Label(label="Sail Dye, Pattern & Trim", xalign=0.0)
        sail_hdr.add_css_class("port-section-title")
        sail_hdr.set_margin_top(2)
        left_col.append(sail_hdr)

        row_sail = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.livery_sail_col_btn = Gtk.Button()
        self.livery_sail_col_btn.set_hexpand(True)
        self.livery_sail_col_btn.connect("clicked", lambda *_: self._cycle_livery_color("sail_color"))
        self.livery_sail_pat_btn = Gtk.Button()
        self.livery_sail_pat_btn.set_hexpand(True)
        self.livery_sail_pat_btn.connect("clicked", lambda *_: self._cycle_livery_choice("sail_pattern", SAIL_PATTERNS))
        self.livery_sail_trim_btn = Gtk.Button()
        self.livery_sail_trim_btn.set_hexpand(True)
        self.livery_sail_trim_btn.connect("clicked", lambda *_: self._cycle_livery_color("sail_trim"))
        row_sail.append(self.livery_sail_col_btn)
        row_sail.append(self.livery_sail_pat_btn)
        row_sail.append(self.livery_sail_trim_btn)
        left_col.append(row_sail)

        # Right Column: Click- & Drag-Paintable 12x8 Pixel Flag Grid
        px_hdr = Gtk.Label(label="12x8 Pixel Canvas (Left Paint / Right Erase)", xalign=0.0)
        px_hdr.add_css_class("port-section-title")
        right_col.append(px_hdr)

        self.livery_pixel_grid = Gtk.DrawingArea()
        self.livery_pixel_grid.set_content_width(216)
        self.livery_pixel_grid.set_content_height(144)
        self.livery_pixel_grid.set_draw_func(self._draw_livery_pixel_grid)
        drag = Gtk.GestureDrag()
        drag.set_button(0)
        drag.connect("drag-begin", self._on_pixel_drag_begin)
        drag.connect("drag-update", self._on_pixel_drag_update)
        self.livery_pixel_grid.add_controller(drag)
        right_col.append(self.livery_pixel_grid)

        # 12-Color Brush Palette (2x6 compact swatches) + Tools
        self._swatch_buttons: list[Gtk.Button] = []
        for row_start in (0, 6):
            srow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            for idx in range(row_start, row_start + 6):
                _name, rgb = LIVERY_PALETTE[idx]
                sw = Gtk.Button()
                sw.set_tooltip_text(_name)
                swatch_da = Gtk.DrawingArea()
                swatch_da.set_content_width(18)
                swatch_da.set_content_height(14)
                swatch_da.set_draw_func(
                    lambda _a, cr, w, h, c=rgb: (
                        cr.set_source_rgb(*c),
                        cr.rectangle(0, 0, w, h),
                        cr.fill(),
                    )
                )
                sw.set_child(swatch_da)
                sw.connect("clicked", lambda _b, i=idx: self._select_swatch(i))
                srow.append(sw)
                self._swatch_buttons.append(sw)
            right_col.append(srow)

        tool_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.livery_brush_lbl = Gtk.Label(xalign=0.0)
        self.livery_brush_lbl.set_hexpand(True)
        eraser_btn = Gtk.Button(label="Erase")
        eraser_btn.connect("clicked", lambda *_: self._select_swatch(-1))
        skull_btn = Gtk.Button(label="Skull")
        skull_btn.connect("clicked", lambda *_: self._reset_pixel_grid(skull=True))
        clear_btn = Gtk.Button(label="Clear")
        clear_btn.connect("clicked", lambda *_: self._reset_pixel_grid(skull=False))
        tool_row.append(self.livery_brush_lbl)
        tool_row.append(eraser_btn)
        tool_row.append(skull_btn)
        tool_row.append(clear_btn)
        right_col.append(tool_row)

        scroller.set_child(root)
        pop.set_child(scroller)
        return pop

    def _build_cheat_popover(self) -> Gtk.Popover:
        pop = Gtk.Popover()
        pop.set_autohide(True)
        pop.connect("closed", lambda *_: self.set_focus(None))

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.set_propagate_natural_width(True)
        scroller.set_propagate_natural_height(True)
        scroller.set_max_content_height(340)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        root.set_margin_top(10)
        root.set_margin_bottom(10)
        root.set_margin_start(12)
        root.set_margin_end(12)

        self.cheat_status_lbl = Gtk.Label(
            label="Sandbox / Cheat Screen (F9)", xalign=0.0
        )
        self.cheat_status_lbl.add_css_class("port-section-title")
        root.append(self.cheat_status_lbl)

        cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        left_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        right_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        cols.append(left_col)
        cols.append(right_col)
        root.append(cols)

        def add_cheat_btn(parent: Gtk.Box, label: str, fn) -> Gtk.Button:
            b = Gtk.Button(label=label)
            b.connect("clicked", lambda *_: self._run_cheat(fn))
            parent.append(b)
            return b

        l_hdr = Gtk.Label(label="Ship & Currencies", xalign=0.0)
        l_hdr.add_css_class("port-section-title")
        left_col.append(l_hdr)
        add_cheat_btn(left_col, "+500 Gold", lambda: self.engine.cheat_add_gold(500))
        add_cheat_btn(left_col, "+50 Doubloons", lambda: self.engine.cheat_add_doubloons(50))
        add_cheat_btn(left_col, "Refill HP & Food", self.engine.cheat_refill)
        add_cheat_btn(left_col, "+1 Captain Level", lambda: self.engine.cheat_level_up(1))
        add_cheat_btn(left_col, "All Upgrades +1", lambda: self.engine.cheat_upgrade_all(step=1))
        add_cheat_btn(left_col, "Max Ship (Lv.5)", lambda: self.engine.cheat_upgrade_all(max_out=True))
        self.cheat_godmode_btn = add_cheat_btn(left_col, "Godmode: OFF", self.engine.cheat_toggle_godmode)

        r_hdr = Gtk.Label(label="World & Combat", xalign=0.0)
        r_hdr.add_css_class("port-section-title")
        right_col.append(r_hdr)
        add_cheat_btn(right_col, "Cycle Weather", self.engine.cheat_cycle_weather)
        add_cheat_btn(right_col, "Advance Sky (+6h)", lambda: self.engine.cheat_advance_time(0.25))
        add_cheat_btn(right_col, "Dock Port Instantly", lambda: self.engine.go_to_port(ignore_timer=True))
        add_cheat_btn(right_col, "Unlock All 5 Seas", self.engine.cheat_unlock_all_seas)
        add_cheat_btn(
            right_col,
            "Warp Next Sea",
            lambda: self.engine.cheat_warp_region(
                (self.engine.state.region_index + 1) % len(REGIONS)
            ),
        )
        add_cheat_btn(right_col, "Spawn Enemy Ship", lambda: self.engine.cheat_spawn_enemy("corvette"))
        add_cheat_btn(right_col, "Spawn Dragon Turtle", lambda: self.engine.cheat_spawn_enemy("dragon_turtle"))
        add_cheat_btn(right_col, "Spawn Brass Nautilus", lambda: self.engine.cheat_spawn_enemy("submersible"))
        add_cheat_btn(right_col, "Spawn War Junk", lambda: self.engine.cheat_spawn_enemy("junk"))
        add_cheat_btn(right_col, "Spawn Corsair Xebec", lambda: self.engine.cheat_spawn_enemy("xebec"))
        add_cheat_btn(right_col, "Spawn Kraken", lambda: self.engine.cheat_spawn_enemy("kraken"))
        add_cheat_btn(right_col, "Spawn Region Boss", self.engine.cheat_spawn_boss)
        add_cheat_btn(right_col, "Instant Kill Enemies", self.engine.cheat_clear_enemies)
        add_cheat_btn(right_col, "Spawn Treasure Chest", lambda: self.engine.cheat_spawn_loot("chest"))

        scroller.set_child(root)
        pop.set_child(scroller)
        return pop

    def _run_cheat(self, fn) -> None:
        fn()
        self._flush_sounds()
        self._refresh_hud()
        self.canvas.queue_draw()

    def _bind_events(self) -> None:
        click = Gtk.GestureClick()
        click.set_button(0)
        click.connect("pressed", self._on_canvas_pressed)
        self.canvas.add_controller(click)

        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_canvas_motion)
        self.canvas.add_controller(motion)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        key_ctrl.connect("key-released", self._on_key_released)
        self.add_controller(key_ctrl)
        self.connect("notify::is-active", self._on_focus_changed)

    def _on_canvas_motion(
        self, _ctrl: Gtk.EventControllerMotion, x: float, y: float
    ) -> None:
        if not self.borderless:
            self.canvas.set_cursor_from_name("default")
            return
        w = self.canvas.get_width()
        h = self.canvas.get_height()
        edge = _detect_resize_edge(x, y, w, h)
        self.canvas.set_cursor_from_name(_edge_cursor_name(edge))

    def _on_canvas_pressed(
        self, gesture: Gtk.GestureClick, _n_press: int, x: float, y: float
    ) -> None:
        btn = gesture.get_current_button()
        event = gesture.get_current_event()
        surface = self.get_surface()
        w = self.canvas.get_width()
        h = self.canvas.get_height()

        if self.borderless and isinstance(surface, Gdk.Toplevel) and event is not None:
            edge = _detect_resize_edge(x, y, w, h)
            if btn == 1 and edge is not None:
                surface.begin_resize(
                    edge, event.get_device(), btn, x, y, event.get_time()
                )
                return
            if btn in (2, 3):
                surface.begin_move(event.get_device(), btn, x, y, event.get_time())
                return

        if btn == 1:
            self.engine.handle_click(x, y)
            self._refresh_hud()
            self.canvas.queue_draw()

    def _sync_steer_from_keys(self) -> None:
        left = any(k in self._held_keys for k in (Gdk.KEY_Left, Gdk.KEY_a, Gdk.KEY_A))
        right = any(k in self._held_keys for k in (Gdk.KEY_Right, Gdk.KEY_d, Gdk.KEY_D))
        up = any(k in self._held_keys for k in (Gdk.KEY_Up, Gdk.KEY_w, Gdk.KEY_W))
        down = any(k in self._held_keys for k in (Gdk.KEY_Down, Gdk.KEY_s, Gdk.KEY_S))
        mx = (1.0 if right else 0.0) - (1.0 if left else 0.0)
        my = (1.0 if down else 0.0) - (1.0 if up else 0.0)
        self.engine.set_steer_input(mx, my)

    def _on_focus_changed(self, _win, _pspec) -> None:
        if not self.is_active():
            self._held_keys.clear()
            self.engine.set_steer_input(0.0, 0.0)

    def _on_key_released(
        self,
        _ctrl: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        _state: Gdk.ModifierType,
    ) -> None:
        if keyval in self._held_keys:
            self._held_keys.discard(keyval)
            self._sync_steer_from_keys()

    def _on_key_pressed(
        self,
        _ctrl: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        _state: Gdk.ModifierType,
    ) -> bool:
        focus = self.get_focus()
        in_entry = isinstance(focus, Gtk.Text) or self.raid_entry.has_focus()
        if in_entry:
            if keyval == Gdk.KEY_Escape:
                self._toggle_raid_bar(False)
                return True
            return False

        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._toggle_raid_bar()
            return True

        steer_keys = (
            Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down,
            Gdk.KEY_a, Gdk.KEY_A, Gdk.KEY_d, Gdk.KEY_D,
            Gdk.KEY_w, Gdk.KEY_W, Gdk.KEY_s, Gdk.KEY_S,
        )
        if keyval in steer_keys:
            self._held_keys.add(keyval)
            self._sync_steer_from_keys()
            return True
        if keyval == Gdk.KEY_space:
            self.engine.trigger_manual_broadside()
            return True
        if keyval in (Gdk.KEY_t, Gdk.KEY_T):
            self.autopirate_btn.set_active(not self.autopirate_btn.get_active())
            return True
        if keyval in (Gdk.KEY_r, Gdk.KEY_R):
            self.engine.trigger_barrage()
            return True
        if keyval in (Gdk.KEY_q, Gdk.KEY_Q):
            self._on_cycle_ammo()
            return True
        if keyval in (Gdk.KEY_c, Gdk.KEY_C):
            self.engine.trigger_board()
            return True
        if keyval in (Gdk.KEY_e, Gdk.KEY_E):
            self.engine.trigger_patch()
            return True
        if keyval in (Gdk.KEY_f, Gdk.KEY_F):
            self.engine.trigger_flee()
            return True
        if keyval in (Gdk.KEY_g, Gdk.KEY_G):
            self._on_go_to_port()
            return True
        if keyval in (Gdk.KEY_u, Gdk.KEY_U) and self.engine.state.phase == "port":
            self._toggle_overlay_popover(self.port_shop_pop, self.dock_btn)
            return True
        if keyval in (Gdk.KEY_k, Gdk.KEY_K):
            self.kite_btn.set_active(not self.kite_btn.get_active())
            return True
        if keyval in (Gdk.KEY_b, Gdk.KEY_B):
            self.strip_btn.set_active(not self.strip_btn.get_active())
            return True
        if keyval in (Gdk.KEY_o, Gdk.KEY_O):
            self.on_top_btn.set_active(not self.on_top_btn.get_active())
            return True
        if keyval in (Gdk.KEY_p, Gdk.KEY_P):
            self.pause_btn.set_active(not self.pause_btn.get_active())
            return True
        if keyval in (Gdk.KEY_m, Gdk.KEY_M):
            self.sfx_btn.set_active(not self.sfx_btn.get_active())
            return True
        if keyval == Gdk.KEY_Escape:
            if self.raid_bar.get_visible():
                self._toggle_raid_bar(False)
                return True
            self.engine.state.menu_open = not self.engine.state.menu_open
            self._refresh_hud()
            return True
        if keyval in (Gdk.KEY_F9, Gdk.KEY_grave):
            self._toggle_overlay_popover(self.cheat_pop, self.cheat_btn)
            return True
        return False

    def _on_go_to_port(self) -> None:
        self.engine.go_to_port()
        self._refresh_hud()

    def _on_leave_port(self, advance: bool = False) -> None:
        self.port_shop_pop.popdown()
        self.engine.leave_port(advance_region=advance)
        self._refresh_hud()

    def _on_port_action(self, fn) -> None:
        if fn():
            self.engine.save()
            self._refresh_hud()
            self.canvas.queue_draw()

    def _on_buy_upgrade(self, _btn: Gtk.Button, key: str) -> None:
        if self.engine.buy_upgrade(key):
            self._refresh_hud()
            self.canvas.queue_draw()

    def _on_toggle_officer(self, _btn: Gtk.Button, key: str) -> None:
        if self.engine.has_officer(key):
            changed = self.engine.dismiss_officer(key)
        else:
            changed = self.engine.hire_officer(key)
        if changed:
            self._refresh_hud()
            self.canvas.queue_draw()

    def _on_deckhand_delta(self, _btn: Gtk.Button, role: str, delta: int) -> None:
        changed = (
            self.engine.hire_deckhand(role)
            if delta > 0
            else self.engine.dismiss_deckhand(role)
        )
        if changed:
            self._flush_sounds()
            self._refresh_hud()
            self.canvas.queue_draw()

    @staticmethod
    def _set_label_if_changed(btn: Gtk.Button, text: str) -> None:
        if btn.get_label() != text:
            btn.set_label(text)

    @staticmethod
    def _set_text_if_changed(lbl: Gtk.Label, text: str) -> None:
        if lbl.get_text() != text:
            lbl.set_text(text)

    def _set_markup_if_changed(self, lbl: Gtk.Label, markup: str) -> None:
        key = id(lbl)
        if self._markup_cache.get(key) != markup:
            self._markup_cache[key] = markup
            lbl.set_markup(markup)

    @staticmethod
    def _set_visible_if_changed(widget: Gtk.Widget, visible: bool) -> None:
        if widget.get_visible() != visible:
            widget.set_visible(visible)

    @staticmethod
    def _set_sensitive_if_changed(widget: Gtk.Widget, sensitive: bool) -> None:
        if widget.get_sensitive() != sensitive:
            widget.set_sensitive(sensitive)

    def _on_restart_voyage(self) -> None:
        self._reset_confirm_timer = 0.0
        self.engine.restart_voyage(dock_at_harbor=True)
        self._flush_sounds()
        self._refresh_hud()
        self.canvas.queue_draw()

    def _on_unlock_or_select_ship(self, _btn: Gtk.Button, ship_id: str) -> None:
        if self.engine.is_ship_unlocked(ship_id):
            changed = self.engine.select_ship(ship_id)
            if changed and self.engine.state.phase == "port" and self.engine.state.menu_open:
                self.engine.restart_voyage(ship_id=ship_id, dock_at_harbor=True)
        else:
            changed = self.engine.unlock_ship(ship_id)
        if changed:
            self._refresh_hud()
            self.canvas.queue_draw()

    def _on_launch_ship(self, _btn: Gtk.Button, ship_id: str) -> None:
        if not self.engine.is_ship_unlocked(ship_id):
            return
        self.shipyard_pop.popdown()
        self._reset_confirm_timer = 0.0
        self.engine.restart_voyage(ship_id=ship_id, dock_at_harbor=False)
        self._flush_sounds()
        self._refresh_hud()
        self.canvas.queue_draw()

    def _on_toggle_menu(self, btn: Gtk.ToggleButton) -> None:
        self.engine.state.menu_open = btn.get_active()
        self.helm_icon.queue_draw()
        self._refresh_hud()

    def _on_menu_play(self) -> None:
        st = self.engine.state
        st.menu_open = False
        if st.phase == "port":
            self.engine.leave_port(False)
        self._flush_sounds()
        self._refresh_hud()
        self.canvas.queue_draw()

    def _on_cycle_bounty(self) -> None:
        keys = list(BOUNTY_CONTRACTS.keys())
        cur = self.engine.state.bounty_id
        nxt = keys[(keys.index(cur) + 1) % len(keys)] if cur in keys else keys[0]
        self.engine.select_bounty(nxt)
        self.sfx.play("coin")
        self._refresh_hud()

    def _on_dialogue_next(self) -> None:
        self.engine.advance_dialogue()
        self.sfx.play("curiosity")
        self._refresh_hud()

    def _on_dialogue_choice(self, idx: int) -> None:
        cid = self._dlg_choice_ids[idx] if 0 <= idx < 2 else ""
        if cid:
            self.engine.choose_dialogue(cid)
            self._flush_sounds()
            self._refresh_hud()
            self.canvas.queue_draw()

    def _draw_dialogue_portrait(
        self, _area: Gtk.DrawingArea, cr, width: int, height: int
    ) -> None:
        role = self._cur_portrait or "captain"
        w, h = float(width), float(height)
        cr.set_source_rgb(0.08, 0.14, 0.24)
        cr.rectangle(0, 0, w, h)
        cr.fill()
        cr.set_source_rgb(0.86, 0.68, 0.26)
        cr.set_line_width(2.0)
        cr.rectangle(1, 1, w - 2, h - 2)
        cr.stroke()

        # Stylized pixel-inspired character portrait head + hat/collar
        cx, cy = w * 0.5, h * 0.56
        skin = (0.48, 0.86, 0.72) if role == "mystery" else ((0.76, 0.26, 0.24) if role == "boss" else (0.94, 0.78, 0.64))
        coat = {
            "harbor_master": (0.20, 0.42, 0.62),
            "captain": (0.18, 0.24, 0.44),
            "gunner": (0.68, 0.20, 0.18),
            "cook": (0.92, 0.92, 0.94),
            "quartermaster": (0.46, 0.30, 0.14),
            "boss": (0.22, 0.10, 0.14),
            "mystery": (0.16, 0.48, 0.46),
        }.get(role, (0.22, 0.28, 0.40))
        cr.set_source_rgb(*coat)
        cr.rectangle(cx - 9, cy + 5, 18, 10)
        cr.fill()
        cr.set_source_rgb(*skin)
        cr.arc(cx, cy, 6.5, 0, math.tau)
        cr.fill()
        # Eyes
        cr.set_source_rgb(0.10, 0.10, 0.12)
        cr.arc(cx - 2.2, cy - 0.5, 1.1, 0, math.tau)
        cr.arc(cx + 2.2, cy - 0.5, 1.1, 0, math.tau)
        cr.fill()
        # Signature hat
        if role in ("captain", "harbor_master", "boss"):
            hat = (0.14, 0.16, 0.22) if role != "harbor_master" else (0.16, 0.34, 0.50)
            cr.set_source_rgb(*hat)
            cr.move_to(cx - 10, cy - 4)
            cr.line_to(cx, cy - 12)
            cr.line_to(cx + 10, cy - 4)
            cr.close_path()
            cr.fill()
        elif role == "cook":
            cr.set_source_rgb(0.98, 0.98, 1.0)
            cr.rectangle(cx - 5.5, cy - 12, 11, 7)
            cr.fill()
        elif role == "gunner":
            cr.set_source_rgb(0.86, 0.22, 0.20)
            cr.rectangle(cx - 7, cy - 7, 14, 3.2)
            cr.fill()
        elif role == "quartermaster":
            cr.set_source_rgb(0.96, 0.78, 0.22)
            cr.rectangle(cx - 7.5, cy - 8, 15, 3.5)
            cr.fill()

    def _on_click_reset(self) -> None:
        if self._reset_confirm_timer > 0.0:
            self._on_restart_voyage()
        else:
            self._reset_confirm_timer = 3.0
            self._refresh_hud()

    def _on_toggle_autopirate(self, btn: Gtk.ToggleButton) -> None:
        active = btn.get_active()
        if active != self.engine.state.autopirate:
            self.engine.toggle_autopirate(active)
            self.skull_icon.queue_draw()
            self._refresh_hud()
            self.canvas.queue_draw()

    def _on_toggle_pvp(self, btn: Gtk.ToggleButton) -> None:
        active = btn.get_active()
        if active != self.engine.hall_of_fame.autopirate_pvp:
            self.engine.toggle_autopirate_pvp(active)
            self._refresh_hud()
            self.canvas.queue_draw()

    def _on_dock_clicked(self) -> None:
        if self.engine.state.phase == "port":
            self._toggle_overlay_popover(self.port_shop_pop, self.dock_btn)
        else:
            self._on_go_to_port()

    def _toggle_raid_bar(self, show: Optional[bool] = None) -> None:
        visible = (not self.raid_bar.get_visible()) if show is None else show
        if visible and self.engine.state.menu_open:
            self.engine.state.menu_open = False
        self.raid_bar.set_visible(visible)
        if visible:
            self._set_label_if_changed(
                self.raid_my_code_btn,
                f"Your Code: {self.engine.hall_of_fame.fleet_code}",
            )
            self.raid_entry.grab_focus()
        else:
            self.set_focus(None)
        self._refresh_hud()

    def _on_copy_fleet_code(self) -> None:
        code = self.engine.hall_of_fame.fleet_code
        display = self.get_display()
        if display is not None:
            display.get_clipboard().set(code)
        self.engine.spawn_text(
            self.engine.state.player_dx, -46.0, f"Copied {code}", (0.48, 0.92, 0.96)
        )
        self.sfx.play("coin")

    def _on_submit_raid_code(self) -> None:
        res = self.engine.start_pvp_intercept(self.raid_entry.get_text())
        self._flush_sounds()
        if res == "intercepting":
            self.raid_entry.set_text("")
            self._toggle_raid_bar(False)
        else:
            self.raid_entry.grab_focus()
            self._refresh_hud()
        self.canvas.queue_draw()

    def _on_cycle_stats_pos(self) -> None:
        self.engine.cycle_stats_position()
        self.sfx.play("coin")
        self._refresh_hud()

    def _on_cycle_ammo(self) -> None:
        self.engine.cycle_ammo()
        self.sfx.play("coin")
        self._refresh_hud()
        self.canvas.queue_draw()

    def _draw_skull_icon(
        self, _area: Gtk.DrawingArea, cr, width: int, height: int
    ) -> None:
        """Render a crisp minimalist skull & crossbones emblem for Autopirate."""
        cx = width * 0.5
        cy = height * 0.5
        u = min(width / 20.0, height / 16.0)
        active = self.engine.state.autopirate
        cr.save()
        if active:
            cr.set_source_rgba(0.98, 0.78, 0.28, 0.24)
            cr.arc(cx, cy, 7.6 * u, 0.0, math.tau)
            cr.fill()
            bone_col = (1.0, 0.91, 0.62, 0.98)
            eye_col = (0.16, 0.07, 0.04, 0.96)
        else:
            bone_col = (0.76, 0.82, 0.90, 0.86)
            eye_col = (0.10, 0.12, 0.16, 0.94)

        # Crossed bones
        cr.set_source_rgba(*bone_col)
        cr.set_line_width(1.65 * u)
        cr.move_to(cx - 6.4 * u, cy - 3.6 * u)
        cr.line_to(cx + 6.4 * u, cy + 5.2 * u)
        cr.move_to(cx + 6.4 * u, cy - 3.6 * u)
        cr.line_to(cx - 6.4 * u, cy + 5.2 * u)
        cr.stroke()
        for kx, ky in (
            (cx - 6.4 * u, cy - 3.6 * u),
            (cx + 6.4 * u, cy + 5.2 * u),
            (cx + 6.4 * u, cy - 3.6 * u),
            (cx - 6.4 * u, cy + 5.2 * u),
        ):
            cr.arc(kx, ky, 1.05 * u, 0.0, math.tau)
            cr.fill()

        # Cranium & jaw
        cr.arc(cx, cy - 1.4 * u, 4.1 * u, math.pi * 0.82, math.pi * 2.18)
        cr.line_to(cx + 2.4 * u, cy + 2.6 * u)
        cr.line_to(cx + 2.1 * u, cy + 4.3 * u)
        cr.line_to(cx - 2.1 * u, cy + 4.3 * u)
        cr.line_to(cx - 2.4 * u, cy + 2.6 * u)
        cr.close_path()
        cr.fill()

        # Eye sockets & tooth notches
        cr.set_source_rgba(*eye_col)
        cr.arc(cx - 1.55 * u, cy - 1.1 * u, 1.15 * u, 0.0, math.tau)
        cr.arc(cx + 1.55 * u, cy - 1.1 * u, 1.15 * u, 0.0, math.tau)
        cr.fill()
        cr.set_line_width(0.85 * u)
        cr.move_to(cx, cy + 0.3 * u)
        cr.line_to(cx - 0.5 * u, cy + 1.4 * u)
        cr.line_to(cx + 0.5 * u, cy + 1.4 * u)
        cr.close_path()
        cr.fill()
        for tx in (-0.95, 0.0, 0.95):
            cr.move_to(cx + tx * u, cy + 3.0 * u)
            cr.line_to(cx + tx * u, cy + 4.3 * u)
        cr.stroke()
        cr.restore()

    def _draw_dock_icon(
        self, _area: Gtk.DrawingArea, cr, width: int, height: int
    ) -> None:
        """Render a harbor pier & anchor emblem indicating dock state."""
        cx = width * 0.5
        cy = height * 0.5
        u = min(width / 20.0, height / 16.0)
        st = self.engine.state
        in_port = st.phase == "port"
        heading = st.port_heading
        cr.save()
        if in_port:
            col = (0.42, 0.94, 0.84, 0.98)
            cr.set_source_rgba(0.24, 0.78, 0.70, 0.22)
            cr.arc(cx, cy, 7.6 * u, 0.0, math.tau)
            cr.fill()
        elif heading:
            col = (1.0, 0.80, 0.34, 0.96)
        else:
            col = (0.86, 0.90, 0.96, 0.90)

        cr.set_source_rgba(*col)
        # Pier pilings & timber deck
        cr.rectangle(cx - 7.4 * u, cy + 1.4 * u, 14.8 * u, 1.6 * u)
        cr.rectangle(cx - 5.6 * u, cy + 0.2 * u, 1.8 * u, 5.4 * u)
        cr.rectangle(cx + 3.8 * u, cy + 0.2 * u, 1.8 * u, 5.4 * u)
        cr.fill()

        # Crisp miniature anchor above pier
        cr.set_line_width(1.35 * u)
        cr.arc(cx, cy - 4.2 * u, 1.45 * u, 0.0, math.tau)
        cr.stroke()
        cr.move_to(cx - 2.6 * u, cy - 1.9 * u)
        cr.line_to(cx + 2.6 * u, cy - 1.9 * u)
        cr.move_to(cx, cy - 2.75 * u)
        cr.line_to(cx, cy + 1.2 * u)
        cr.stroke()
        cr.arc(cx, cy - 0.8 * u, 3.2 * u, math.pi * 0.18, math.pi * 0.82)
        cr.stroke()
        cr.restore()

    def _draw_helm_icon(
        self, _area: Gtk.DrawingArea, cr, width: int, height: int
    ) -> None:
        """Render a compact brass ship helm wheel for the Captain's Menu."""
        cx = width * 0.5
        cy = height * 0.5
        r = min(width, height) * 0.30
        active = self.engine.state.menu_open
        cr.save()
        if active:
            col = (0.98, 0.82, 0.36, 0.98)
        else:
            col = (0.82, 0.87, 0.93, 0.88)
        cr.set_source_rgba(*col)
        cr.set_line_width(1.55)
        cr.arc(cx, cy, r, 0.0, math.tau)
        cr.stroke()
        cr.set_line_width(1.2)
        for i in range(6):
            ang = i * (math.pi / 3.0)
            cr.move_to(cx + math.cos(ang) * (r * 0.25), cy + math.sin(ang) * (r * 0.25))
            cr.line_to(cx + math.cos(ang) * (r * 1.42), cy + math.sin(ang) * (r * 1.42))
        cr.stroke()
        cr.arc(cx, cy, max(1.3, r * 0.28), 0.0, math.tau)
        cr.fill()
        cr.restore()

    def _draw_menu_frame(self, _area: Gtk.DrawingArea, cr, width: int, height: int) -> None:
        """Render a chamfered obsidian-and-brass quarterdeck plaque behind Captain's Menu."""
        w = float(width)
        h = float(height)
        if w < 16 or h < 16:
            return
        cut = min(11.0, w * 0.06, h * 0.14)
        p = 1.5

        def chamfer_path(ins: float) -> None:
            c = max(2.0, cut - ins * 0.4)
            x0, y0 = ins, ins
            x1, y1 = w - ins, h - ins
            cr.new_path()
            cr.move_to(x0 + c, y0)
            cr.line_to(x1 - c, y0)
            cr.line_to(x1, y0 + c)
            cr.line_to(x1, y1 - c)
            cr.line_to(x1 - c, y1)
            cr.line_to(x0 + c, y1)
            cr.line_to(x0, y1 - c)
            cr.line_to(x0, y0 + c)
            cr.close_path()

        cr.save()
        # Abyssal slate gradient body
        chamfer_path(p)
        bg = cairo.LinearGradient(0.0, 0.0, 0.0, h)
        bg.add_color_stop_rgba(0.0, 0.06, 0.11, 0.19, 0.96)
        bg.add_color_stop_rgba(0.45, 0.04, 0.07, 0.13, 0.97)
        bg.add_color_stop_rgba(1.0, 0.02, 0.04, 0.08, 0.98)
        cr.set_source(bg)
        cr.fill_preserve()

        # Clipped nautical compass watermark & sea latitude filigree
        cr.save()
        cr.clip()
        rose_x, rose_y = w * 0.80, h * 0.52
        rose_r = min(w * 0.22, h * 0.62)
        cr.set_source_rgba(0.88, 0.68, 0.28, 0.075)
        cr.set_line_width(1.0)
        cr.arc(rose_x, rose_y, rose_r, 0.0, math.tau)
        cr.arc(rose_x, rose_y, rose_r * 0.62, 0.0, math.tau)
        cr.stroke()
        for i in range(8):
            ang = i * (math.pi / 4.0)
            tip = rose_r * (1.28 if i % 2 == 0 else 0.92)
            cr.move_to(rose_x, rose_y)
            cr.line_to(rose_x + math.cos(ang) * tip, rose_y + math.sin(ang) * tip)
        cr.stroke()
        # Subtle top skylight reflection
        glint = cairo.LinearGradient(0.0, 0.0, 0.0, h * 0.35)
        glint.add_color_stop_rgba(0.0, 1.0, 0.86, 0.54, 0.10)
        glint.add_color_stop_rgba(1.0, 1.0, 0.86, 0.54, 0.0)
        cr.set_source(glint)
        cr.rectangle(0.0, 0.0, w, h * 0.35)
        cr.fill()
        cr.restore()

        # Forged antique brass outer rim + hairline inner bezel
        chamfer_path(p)
        rim = cairo.LinearGradient(0.0, 0.0, w, h)
        rim.add_color_stop_rgba(0.0, 0.98, 0.82, 0.42, 0.92)
        rim.add_color_stop_rgba(0.5, 0.72, 0.51, 0.19, 0.88)
        rim.add_color_stop_rgba(1.0, 0.94, 0.76, 0.36, 0.92)
        cr.set_source(rim)
        cr.set_line_width(1.6)
        cr.stroke()

        chamfer_path(p + 3.2)
        cr.set_source_rgba(0.95, 0.78, 0.38, 0.24)
        cr.set_line_width(0.8)
        cr.stroke()

        # 4 sculpted Brass Corner Brackets + Rivets
        arm = 9.0
        bracket_paths = (
            ((p, p + cut + arm), (p, p + cut), (p + cut, p), (p + cut + arm, p)),
            ((w - p - cut - arm, p), (w - p - cut, p), (w - p, p + cut), (w - p, p + cut + arm)),
            ((w - p, h - p - cut - arm), (w - p, h - p - cut), (w - p - cut, h - p), (w - p - cut - arm, h - p)),
            ((p + cut + arm, h - p), (p + cut, h - p), (p, h - p - cut), (p, h - p - cut - arm)),
        )
        cr.set_source_rgba(0.98, 0.82, 0.42, 0.96)
        cr.set_line_width(2.4)
        for pts in bracket_paths:
            cr.move_to(pts[0][0], pts[0][1])
            for px, py in pts[1:]:
                cr.line_to(px, py)
            cr.stroke()
        riv = p + cut * 0.85
        for rx, ry in (
            (riv, riv),
            (w - riv, riv),
            (riv, h - riv),
            (w - riv, h - riv),
        ):
            cr.set_source_rgba(0.14, 0.08, 0.03, 0.92)
            cr.arc(rx, ry, 2.2, 0.0, math.tau)
            cr.fill()
            cr.set_source_rgba(1.0, 0.88, 0.52, 0.98)
            cr.arc(rx - 0.35, ry - 0.35, 1.45, 0.0, math.tau)
            cr.fill()
        cr.restore()

    def _draw_menu_crest(self, _area: Gtk.DrawingArea, cr, width: int, height: int) -> None:
        """Draw an obsidian brass-rimmed medallion with cutlasses, live flag & skull seal."""
        cx, cy = width * 0.5, height * 0.50
        r = min(width, height) * 0.40

        # Dark Obsidian Medallion + Burnished Brass Ring
        med = cairo.RadialGradient(cx - r * 0.2, cy - r * 0.2, 2.0, cx, cy, r * 1.15)
        med.add_color_stop_rgba(0.0, 0.14, 0.22, 0.34, 0.92)
        med.add_color_stop_rgba(1.0, 0.04, 0.07, 0.13, 0.96)
        cr.set_source(med)
        cr.arc(cx, cy, r * 1.05, 0.0, math.tau)
        cr.fill_preserve()
        cr.set_source_rgba(0.90, 0.68, 0.28, 0.78)
        cr.set_line_width(1.6)
        cr.stroke()

        # Helm spokes rimming the medallion
        cr.set_source_rgba(0.88, 0.68, 0.28, 0.52)
        cr.set_line_width(1.4)
        for i in range(8):
            ang = i * (math.pi / 4.0)
            cr.move_to(cx + math.cos(ang) * (r * 0.85), cy + math.sin(ang) * (r * 0.85))
            cr.line_to(cx + math.cos(ang) * (r * 1.18), cy + math.sin(ang) * (r * 1.18))
        cr.stroke()

        # Crossed steel cutlasses behind flag
        cr.set_source_rgba(0.88, 0.93, 0.98, 0.92)
        cr.set_line_width(2.2)
        cr.move_to(cx - r * 0.92, cy + r * 0.84)
        cr.curve_to(
            cx - r * 0.08, cy + r * 0.28,
            cx + r * 0.42, cy - r * 0.20,
            cx + r * 0.88, cy - r * 0.84,
        )
        cr.move_to(cx + r * 0.92, cy + r * 0.84)
        cr.curve_to(
            cx + r * 0.08, cy + r * 0.28,
            cx - r * 0.42, cy - r * 0.20,
            cx - r * 0.88, cy - r * 0.84,
        )
        cr.stroke()
        cr.set_source_rgb(0.92, 0.70, 0.24)
        cr.set_line_width(2.5)
        cr.move_to(cx - r * 0.98, cy + r * 0.62)
        cr.line_to(cx - r * 0.62, cy + r * 0.96)
        cr.move_to(cx + r * 0.98, cy + r * 0.62)
        cr.line_to(cx + r * 0.62, cy + r * 0.96)
        cr.stroke()

        # Brass flagpole & live animated Ship Flag
        cr.set_source_rgb(0.76, 0.56, 0.22)
        cr.set_line_width(2.3)
        cr.move_to(12, height - 10)
        cr.line_to(12, 8)
        cr.stroke()
        cr.set_source_rgb(1.0, 0.84, 0.36)
        cr.arc(12, 7.5, 2.3, 0.0, math.tau)
        cr.fill()
        draw_livery_flag(
            cr,
            13.0,
            12.0,
            float(width - 21),
            27.0,
            self.engine.hall_of_fame.livery,
            t=self.engine.state.ocean_time,
            flutter=0.85,
            reverse_x=False,
        )

        # Crimson Wax Seal stamp bottom-right
        sx, sy = width - 12.0, height - 12.0
        cr.set_source_rgb(0.74, 0.11, 0.14)
        cr.arc(sx, sy, 8.2, 0.0, math.tau)
        cr.fill_preserve()
        cr.set_source_rgb(0.96, 0.78, 0.32)
        cr.set_line_width(1.2)
        cr.stroke()
        cr.arc(sx, sy, 4.0, 0.0, math.tau)
        cr.stroke()

    def _draw_livery_preview(self, _area: Gtk.DrawingArea, cr, width: int, height: int) -> None:
        cr.set_source_rgb(0.08, 0.14, 0.24)
        cr.rectangle(0, 0, width, height)
        cr.fill()
        cr.set_source_rgb(0.36, 0.22, 0.12)
        cr.set_line_width(3.0)
        cr.move_to(16, height - 6)
        cr.line_to(16, 6)
        cr.stroke()
        draw_livery_flag(
            cr,
            18.0,
            10.0,
            float(width - 34),
            float(height - 20),
            self.engine.hall_of_fame.livery,
            t=self.engine.state.ocean_time,
            flutter=1.0,
            reverse_x=False,
        )

    def _draw_livery_pixel_grid(self, _area: Gtk.DrawingArea, cr, width: int, height: int) -> None:
        liv = self.engine.hall_of_fame.livery
        rows = max(1, len(liv.flag_pixels))
        cols = max(1, len(liv.flag_pixels[0]) if rows > 0 else 12)
        cw = width / cols
        ch = height / rows
        bg_rgb = palette_rgb(liv.flag_bg)
        for r_idx in range(rows):
            for c_idx in range(cols):
                pid = liv.flag_pixels[r_idx][c_idx]
                x0, y0 = c_idx * cw, r_idx * ch
                if 0 <= pid < len(LIVERY_PALETTE):
                    cr.set_source_rgb(*palette_rgb(pid))
                    cr.rectangle(x0, y0, cw, ch)
                    cr.fill()
                else:
                    # Subtle checkerboard + base field tint to show transparent cell
                    cr.set_source_rgb(
                        bg_rgb[0] * 0.65 + (0.08 if (r_idx + c_idx) % 2 == 0 else 0.03),
                        bg_rgb[1] * 0.65 + (0.08 if (r_idx + c_idx) % 2 == 0 else 0.03),
                        bg_rgb[2] * 0.65 + (0.08 if (r_idx + c_idx) % 2 == 0 else 0.03),
                    )
                    cr.rectangle(x0, y0, cw, ch)
                    cr.fill()
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.16)
        cr.set_line_width(1.0)
        for c_idx in range(cols + 1):
            cr.move_to(c_idx * cw, 0)
            cr.line_to(c_idx * cw, height)
        for r_idx in range(rows + 1):
            cr.move_to(0, r_idx * ch)
            cr.line_to(width, r_idx * ch)
        cr.stroke()

    def _paint_pixel_at(self, x: float, y: float, val: int) -> None:
        liv = self.engine.hall_of_fame.livery
        rows = len(liv.flag_pixels)
        cols = len(liv.flag_pixels[0]) if rows > 0 else 12
        w = max(1.0, float(self.livery_pixel_grid.get_width() or 216))
        h = max(1.0, float(self.livery_pixel_grid.get_height() or 144))
        c_idx = int(x * cols / w)
        r_idx = int(y * rows / h)
        if 0 <= r_idx < rows and 0 <= c_idx < cols:
            if liv.flag_pixels[r_idx][c_idx] != val or not liv.flag_use_pixels:
                liv.flag_pixels[r_idx][c_idx] = val
                liv.flag_use_pixels = True
                self.engine.save()
                self._refresh_hud()
                self.livery_pixel_grid.queue_draw()
                self.livery_preview.queue_draw()
                self.canvas.queue_draw()

    def _on_pixel_drag_begin(self, gesture: Gtk.GestureDrag, start_x: float, start_y: float) -> None:
        self._drag_origin_x = start_x
        self._drag_origin_y = start_y
        btn = gesture.get_current_button()
        self._pixel_drag_val = -1 if btn == 3 else self._active_swatch_idx
        self._paint_pixel_at(start_x, start_y, self._pixel_drag_val)

    def _on_pixel_drag_update(self, _gesture: Gtk.GestureDrag, off_x: float, off_y: float) -> None:
        self._paint_pixel_at(self._drag_origin_x + off_x, self._drag_origin_y + off_y, self._pixel_drag_val)

    def _select_swatch(self, idx: int) -> None:
        self._active_swatch_idx = idx
        self._refresh_hud()

    def _reset_pixel_grid(self, skull: bool) -> None:
        liv = self.engine.hall_of_fame.livery
        liv.flag_pixels = default_flag_pixel_grid() if skull else [[-1] * 12 for _ in range(8)]
        liv.flag_use_pixels = True
        self.engine.save()
        self._refresh_hud()
        self.livery_pixel_grid.queue_draw()
        self.livery_preview.queue_draw()
        self.canvas.queue_draw()

    def _toggle_livery_pixel_mode(self) -> None:
        liv = self.engine.hall_of_fame.livery
        liv.flag_use_pixels = not liv.flag_use_pixels
        self.engine.save()
        self._refresh_hud()
        self.livery_preview.queue_draw()
        self.livery_pixel_grid.queue_draw()
        self.canvas.queue_draw()

    def _cycle_livery_choice(self, attr: str, options: tuple[str, ...]) -> None:
        liv = self.engine.hall_of_fame.livery
        cur = getattr(liv, attr)
        idx = (options.index(cur) + 1) % len(options) if cur in options else 0
        setattr(liv, attr, options[idx])
        self.engine.save()
        self._refresh_hud()
        self.livery_preview.queue_draw()
        self.livery_pixel_grid.queue_draw()
        self.canvas.queue_draw()

    def _cycle_livery_color(self, attr: str) -> None:
        liv = self.engine.hall_of_fame.livery
        cur = int(getattr(liv, attr))
        setattr(liv, attr, (cur + 1) % len(LIVERY_PALETTE))
        self.engine.save()
        self._refresh_hud()
        self.livery_preview.queue_draw()
        self.livery_pixel_grid.queue_draw()
        self.canvas.queue_draw()

    def _on_toggle_kite(self, btn: Gtk.ToggleButton) -> None:
        self.engine.toggle_kite(btn.get_active())
        self._flush_sounds()
        self.canvas.queue_draw()

    def _on_toggle_strip(self, btn: Gtk.ToggleButton) -> None:
        self.borderless = btn.get_active()
        self.set_decorated(not self.borderless)
        if self.engine.hall_of_fame.always_on_top:
            self._schedule_always_on_top_sync()

    def _on_toggle_on_top(self, btn: Gtk.ToggleButton) -> None:
        active = btn.get_active()
        if active != self.engine.hall_of_fame.always_on_top:
            self.engine.toggle_always_on_top(active)
        self._apply_always_on_top_now()
        self._refresh_hud()

    def _on_window_mapped(self, _win: Gtk.Window) -> None:
        if self.engine.hall_of_fame.always_on_top:
            self._schedule_always_on_top_sync()

    def _schedule_always_on_top_sync(self) -> None:
        GLib.timeout_add(160, self._apply_always_on_top_once)
        if self.engine.hall_of_fame.always_on_top:
            GLib.timeout_add(620, self._apply_always_on_top_once)

    def _apply_always_on_top_once(self) -> bool:
        self._apply_always_on_top_now()
        return False

    def _apply_always_on_top_now(self) -> str:
        script_dir = (
            self.engine.save_path.parent
            if self.engine.save_path is not None
            else Path.home() / ".local" / "share" / "pirate_strip"
        )
        return apply_window_always_on_top(
            self,
            self.engine.hall_of_fame.always_on_top,
            script_dir=script_dir,
            app_id="dev.antigravity.pirate_strip",
            title=self.get_title() or "Pirate Strip",
        )

    def _on_toggle_pause(self, btn: Gtk.ToggleButton) -> None:
        self.engine.state.paused = btn.get_active()

    def _on_toggle_sfx(self, btn: Gtk.ToggleButton) -> None:
        enabled = btn.get_active()
        self.sfx.enabled = enabled
        self.engine.hall_of_fame.sound_enabled = enabled
        if enabled:
            self.sfx.play("coin")
        self.engine.save()

    def _flush_sounds(self) -> None:
        for name in self.engine.pop_sounds():
            self.sfx.play(name)

    def _on_draw(
        self, _area: Gtk.DrawingArea, cr, width: int, height: int
    ) -> None:
        self.renderer.render(cr, float(width), float(height), self.engine)

    def _on_tick(self) -> bool:
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now

        self.engine.step(dt)
        self._flush_sounds()
        if self._reset_confirm_timer > 0.0:
            self._reset_confirm_timer = max(0.0, self._reset_confirm_timer - dt)
        if self._persist:
            self._save_accum += dt
            if self._save_accum >= 15.0:
                self._save_accum = 0.0
                self.engine.save()

        self._refresh_hud()
        self.canvas.queue_draw()
        return True

    def _refresh_hud(self) -> None:
        st = self.engine.state
        hof = self.engine.hall_of_fame
        region = self.engine.current_region()
        pct = int(min(100, round(100.0 * st.region_progress / max(1.0, region.length))))

        max_hp = self.engine.effective_max_hp()
        hp_num = int(round(st.hp))
        food_num = int(round(st.food))
        hp_str = f"{hp_num}/{int(round(max_hp))}"
        food_str = f"{food_num}/{int(round(st.upgrades.max_food))}"
        cargo_cnt = self.engine.cargo_count()
        cargo_cap = self.engine.cargo_capacity()

        win_w = self.get_width() or 1440
        win_h = self.get_height() or 160
        is_micro = win_w < 460 or win_h < 68
        is_compact = (not is_micro) and (win_w < 780 or win_h < 94)

        if is_micro:
            parts = [f"{int(st.gold)}g", f"F{food_num}", f"H{hp_num}", f"{pct}%"]
        else:
            parts = [
                f"{int(st.gold)}g",
                f"F{food_num}",
                f"H{hp_num}",
                f"{cargo_cnt}/{cargo_cap}",
                f"{pct}%",
            ]
        if st.intercept_timer > 0.0 and st.intercept_code:
            rem_s = max(1, int(math.ceil(st.intercept_timer)))
            parts.append(f"{st.intercept_code} {rem_s}s")
        elif st.port_heading:
            if st.port_timer > 0.0:
                rem = max(1, int(math.ceil(st.port_timer)))
                parts.append(f"Port {rem // 60}:{rem % 60:02d}")
            else:
                parts.append("Harbor")
        elif not is_micro:
            if st.gold_rush_timer > 0.0:
                parts.append(f"2xGOLD {int(math.ceil(st.gold_rush_timer))}s")
            elif st.fever_timer > 0.0:
                parts.append(f"FEVER {int(math.ceil(st.fever_timer))}s")
            elif st.ammo_kind != "iron":
                parts.append("Chain" if st.ammo_kind == "chain" else "Fire")
            elif st.weather == "storm":
                parts.append("Storm")
            elif st.combo > 1:
                parts.append(f"x{self.engine.combo_multiplier():.1f}")
        self._set_text_if_changed(self.stats_label, " · ".join(parts))

        low_warning = st.food <= 12.0 or st.hp <= max_hp * 0.28
        if low_warning and st.phase not in ("sunk", "victory", "port"):
            if not self.stats_label.has_css_class("hud-pill-warn"):
                self.stats_label.remove_css_class("hud-pill")
                self.stats_label.add_css_class("hud-pill-warn")
        else:
            if not self.stats_label.has_css_class("hud-pill"):
                self.stats_label.remove_css_class("hud-pill-warn")
                self.stats_label.add_css_class("hud-pill")

        for cls, want in (
            ("hud-pill-micro", is_micro),
            ("hud-pill-compact", is_compact),
        ):
            has = self.stats_label.has_css_class(cls)
            if want and not has:
                self.stats_label.add_css_class(cls)
            elif not want and has:
                self.stats_label.remove_css_class(cls)

        stats_pos = hof.stats_position
        if getattr(self, "_last_stats_pos", None) != stats_pos:
            self._last_stats_pos = stats_pos
            if stats_pos == "bottom_left":
                self.stats_label.set_halign(Gtk.Align.START)
                self.stats_label.set_valign(Gtk.Align.END)
                self.stats_label.set_margin_top(0)
                self.stats_label.set_margin_bottom(3)
                self.stats_label.set_margin_start(6)
                self.stats_label.set_margin_end(0)
            elif stats_pos == "bottom_right":
                self.stats_label.set_halign(Gtk.Align.END)
                self.stats_label.set_valign(Gtk.Align.END)
                self.stats_label.set_margin_top(0)
                self.stats_label.set_margin_bottom(3)
                self.stats_label.set_margin_start(0)
                self.stats_label.set_margin_end(6)
            else:
                self.stats_label.set_halign(Gtk.Align.CENTER)
                self.stats_label.set_valign(Gtk.Align.START)
                self.stats_label.set_margin_top(4)
                self.stats_label.set_margin_bottom(0)
                self.stats_label.set_margin_start(0)
                self.stats_label.set_margin_end(0)

        # Minimalist HUD visibility & icon sync
        in_port = st.phase == "port"
        ended = st.phase in ("sunk", "victory")

        self._set_visible_if_changed(self.autopirate_btn, not ended)
        if self.autopirate_btn.get_active() != st.autopirate:
            self.autopirate_btn.set_active(st.autopirate)
        if getattr(self, "_last_skull_active", None) != st.autopirate:
            self._last_skull_active = st.autopirate
            self.skull_icon.queue_draw()

        self._set_visible_if_changed(self.dock_btn, not ended)
        self._set_sensitive_if_changed(self.dock_btn, not ended)
        if in_port or st.port_heading:
            if not self.dock_btn.has_css_class("hud-btn-accent"):
                self.dock_btn.add_css_class("hud-btn-accent")
        else:
            if self.dock_btn.has_css_class("hud-btn-accent"):
                self.dock_btn.remove_css_class("hud-btn-accent")

        dock_key = (st.phase, st.port_heading)
        if getattr(self, "_last_dock_visual", None) != dock_key:
            self._last_dock_visual = dock_key
            if in_port:
                self.dock_btn.set_tooltip_text("Port Shop (U)")
            elif st.port_heading:
                self.dock_btn.set_tooltip_text("Sailing toward Dock...")
            else:
                self.dock_btn.set_tooltip_text("Sail to Dock (G)")
            self.dock_icon.queue_draw()

        self._set_visible_if_changed(self.set_sail_btn, in_port)
        can_advance = in_port and st.unlocked_region_index > st.region_index
        self._set_visible_if_changed(self.next_sea_btn, can_advance)
        if can_advance:
            next_name = REGIONS[st.region_index + 1].name
            self._set_label_if_changed(self.next_sea_btn, f"Sail: {next_name}")

        self._set_label_if_changed(
            self.raid_my_code_btn, f"Your Code: {hof.fleet_code}"
        )
        pos_names = {
            "top_center": "Stats: Top",
            "bottom_left": "Stats: Bot-L",
            "bottom_right": "Stats: Bot-R",
        }
        self._set_label_if_changed(
            self.stats_pos_btn, pos_names.get(stats_pos, "Stats: Top")
        )

        ammo_names = {"iron": "Ammo: Iron", "chain": "Ammo: Chain", "blaze": "Ammo: Fire"}
        self._set_label_if_changed(self.ammo_btn, ammo_names.get(st.ammo_kind, "Ammo: Iron"))

        pvp_on = hof.autopirate_pvp
        self._set_visible_if_changed(self.pvp_btn, not ended)
        self._set_label_if_changed(self.pvp_btn, "PvP: Auto" if pvp_on else "PvP: OFF")
        if self.pvp_btn.get_active() != pvp_on:
            self.pvp_btn.set_active(pvp_on)
        self._set_visible_if_changed(self.kite_btn, not ended)
        if self.kite_btn.get_active() != st.kite_enabled:
            self.kite_btn.set_active(st.kite_enabled)
        self._set_visible_if_changed(self.on_top_btn, not ended)
        if self.on_top_btn.get_active() != hof.always_on_top:
            self.on_top_btn.set_active(hof.always_on_top)
        self._set_visible_if_changed(self.pause_btn, not ended)
        if self.menu_btn.get_active() != st.menu_open:
            self.menu_btn.set_active(st.menu_open)
        if getattr(self, "_last_helm_open", None) != st.menu_open:
            self._last_helm_open = st.menu_open
            self.helm_icon.queue_draw()
        self._set_visible_if_changed(self.reset_btn, not ended)
        if self._reset_confirm_timer > 0.0:
            self._set_label_if_changed(self.reset_btn, "Sure?")
            if not self.reset_btn.has_css_class("hud-btn-danger"):
                self.reset_btn.add_css_class("hud-btn-danger")
        else:
            self._set_label_if_changed(self.reset_btn, "Scuttle Run")
            if self.reset_btn.has_css_class("hud-btn-danger"):
                self.reset_btn.remove_css_class("hud-btn-danger")

        # Port shop popover state
        hot_map = {"fish": "Fish", "crate": "Crates", "treasure": "Treasures"}
        hot_lbl = hot_map.get(st.port_hot_cargo, "Treasures")
        self._set_text_if_changed(
            self.shop_status_lbl,
            f"Port Shop  —  {int(st.gold)}g  |  Food: {food_str}  |  Hull: {hp_str}  |  Hot +55%: {hot_lbl}",
        )
        self._set_text_if_changed(
            self.shop_manifest_lbl,
            self.engine.ship_manifest_summary(),
        )
        self._set_sensitive_if_changed(
            self.buy_food_btn,
            in_port and st.gold >= 10 and st.food < st.upgrades.max_food,
        )
        self._set_sensitive_if_changed(
            self.buy_repair_btn,
            in_port and st.gold >= 14 and st.hp < max_hp,
        )

        upg_cap = self.engine.max_upgrade_level()
        for key, (title_lbl, buy_btn) in self._upgrade_rows.items():
            lvl = st.upgrades.level_of(key)
            cost = st.upgrades.cost_of(key)
            label = GLib.markup_escape_text(str(UPGRADE_META[key]["label"]), -1)
            self._set_markup_if_changed(title_lbl, f"<b>{label}</b>  Lv.{lvl}/{upg_cap}")
            if lvl >= upg_cap:
                self._set_label_if_changed(buy_btn, "CAP")
                self._set_sensitive_if_changed(buy_btn, False)
            else:
                self._set_label_if_changed(buy_btn, f"{cost}g")
                self._set_sensitive_if_changed(buy_btn, in_port and st.gold >= cost)

        self._set_text_if_changed(
            self.officer_hdr,
            f"Crew Officers ({len(st.officers)}/{self.engine.max_officers()})",
        )
        for key, (_title_lbl, btn) in self._officer_rows.items():
            cost = int(OFFICER_META[key]["cost"])
            if self.engine.has_officer(key):
                self._set_label_if_changed(btn, "Dismiss")
                self._set_sensitive_if_changed(btn, in_port)
            else:
                self._set_label_if_changed(btn, f"Hire {cost}g")
                self._set_sensitive_if_changed(
                    btn,
                    in_port
                    and st.gold >= cost
                    and len(st.officers) < self.engine.max_officers(),
                )

        max_hands = self.engine.max_deckhands()
        cur_hands = st.crew_roster.total()
        self._set_text_if_changed(
            self.deckhand_hdr,
            f"Tavern Deckhands ({cur_hands}/{max_hands} Berths)",
        )
        for role, (title_lbl, sub_btn, add_btn) in self._deckhand_rows.items():
            cnt = st.crew_roster.count_of(role)
            cost = self.engine.deckhand_hire_cost(role)
            self._set_text_if_changed(title_lbl, f"{DECKHAND_META[role]['label']}: {cnt}")
            self._set_sensitive_if_changed(sub_btn, in_port and cnt > 0)
            self._set_label_if_changed(add_btn, f"+ ({cost}g)")
            self._set_sensitive_if_changed(
                add_btn, in_port and cur_hands < max_hands and st.gold >= cost
            )

        # Shipyard button & popover state
        hof = self.engine.hall_of_fame
        sy_label = f"Drydock ({hof.doubloons}d)" if hof.doubloons > 0 else "Drydock"
        self._set_label_if_changed(self.menu_shipyard_btn, sy_label)
        cur_ship = self.engine.starter_ship()
        self._set_text_if_changed(
            self.shipyard_hdr_lbl,
            f"Royal Shipyard  —  Doubloons: {hof.doubloons}d   |   Sailing: {cur_ship.name}",
        )
        for ship_id, (title_lbl, action_btn, launch_btn) in self._ship_rows.items():
            spec = STARTER_SHIPS[ship_id]
            unlocked = self.engine.is_ship_unlocked(ship_id)
            selected = hof.selected_ship == ship_id
            esc_name = GLib.markup_escape_text(spec.name, -1)
            if selected:
                self._set_markup_if_changed(title_lbl, f"<b>{esc_name}</b>  [Next Run]")
            elif unlocked:
                self._set_markup_if_changed(title_lbl, f"<b>{esc_name}</b>")
            else:
                self._set_markup_if_changed(title_lbl, f"<b>{esc_name}</b>  ({spec.cost}d)")

            if unlocked:
                self._set_label_if_changed(action_btn, "Selected" if selected else "Select")
                self._set_sensitive_if_changed(action_btn, not selected)
            else:
                self._set_label_if_changed(action_btn, f"Unlock {spec.cost}d")
                self._set_sensitive_if_changed(action_btn, hof.doubloons >= spec.cost)

            self._set_visible_if_changed(launch_btn, unlocked)
            self._set_sensitive_if_changed(launch_btn, unlocked)

        # Cheat screen dynamic state
        self._set_label_if_changed(
            self.cheat_godmode_btn,
            "Godmode: ON" if st.godmode else "Godmode: OFF",
        )
        self._set_text_if_changed(
            self.cheat_status_lbl,
            f"Sandbox Cheat Screen (F9)  —  {cur_ship.name} ({ship_class_name(st.level)} Lv.{st.level})",
        )

        # Flag & Sail Studio dynamic state
        liv = hof.livery
        self._set_label_if_changed(
            self.livery_mode_btn,
            "Flag Layer: 12x8 Pixels" if liv.flag_use_pixels else "Flag Layer: Heraldry Emblem",
        )
        self._set_label_if_changed(self.livery_shape_btn, f"Shape: {liv.flag_shape}")
        self._set_label_if_changed(self.livery_pattern_btn, f"Field: {liv.flag_pattern}")
        self._set_label_if_changed(self.livery_bg_btn, f"Base: {LIVERY_PALETTE[liv.flag_bg % len(LIVERY_PALETTE)][0]}")
        self._set_label_if_changed(self.livery_fg_btn, f"Trim: {LIVERY_PALETTE[liv.flag_fg % len(LIVERY_PALETTE)][0]}")
        self._set_label_if_changed(self.livery_emblem_btn, f"Crest: {liv.flag_emblem}")
        self._set_label_if_changed(self.livery_emblem_col_btn, f"Ink: {LIVERY_PALETTE[liv.flag_emblem_col % len(LIVERY_PALETTE)][0]}")
        self._set_label_if_changed(self.livery_sail_col_btn, f"Sail: {LIVERY_PALETTE[liv.sail_color % len(LIVERY_PALETTE)][0]}")
        self._set_label_if_changed(self.livery_sail_pat_btn, f"Style: {liv.sail_pattern}")
        self._set_label_if_changed(self.livery_sail_trim_btn, f"Band: {LIVERY_PALETTE[liv.sail_trim % len(LIVERY_PALETTE)][0]}")
        brush_name = "Eraser" if self._active_swatch_idx < 0 else LIVERY_PALETTE[self._active_swatch_idx][0]
        self._set_text_if_changed(self.livery_brush_lbl, f"Brush: {brush_name}")
        if self.livery_pop.get_visible():
            self.livery_preview.queue_draw()

        # Launch / Voyage Menu card state
        show_menu = st.menu_open and not ended
        self._set_visible_if_changed(self.menu_banner, show_menu)
        if show_menu:
            self.menu_frame.queue_draw()
            self.menu_crest.queue_draw()
            loc = self.engine.harbor_name() if in_port else f"{region.name} ({pct}%)"
            self._set_markup_if_changed(
                self.menu_title_lbl,
                f"<b>CAPTAIN'S QUARTERS</b>  —  {GLib.markup_escape_text(loc, -1)}",
            )
            self._set_text_if_changed(
                self.menu_ship_lbl,
                f"Vessel: {cur_ship.name} ({ship_class_name(st.level)} Lv.{st.level})   |   Treasury: {hof.doubloons}d",
            )
            self._set_text_if_changed(
                self.menu_stats_lbl,
                self.engine.ship_manifest_summary(),
            )
            bounty = self.engine.current_bounty()
            if st.bounty_claimed:
                b_txt = f"Charter: {bounty.title} [Claimed +{bounty.reward_doubloons}d]"
            else:
                b_txt = f"Charter: {bounty.title} ({st.bounty_progress}/{bounty.target}) -> +{bounty.reward_doubloons}d"
            self._set_label_if_changed(self.menu_bounty_btn, b_txt)
            self._set_sensitive_if_changed(self.menu_bounty_btn, in_port)
            last_log = st.dialogue_log[-1] if st.dialogue_log else "Ship's Log: Fair winds & calm swells at Harbor."
            self._set_text_if_changed(self.menu_log_lbl, last_log)
            self._set_label_if_changed(self.menu_play_btn, "Weigh Anchor!" if in_port else "Back to Helm")

        # Bottom Portrait Dialogue Bar state
        dlg = self.engine.active_dialogue() if (not ended and not show_menu) else None
        self._set_visible_if_changed(self.dialogue_banner, dlg is not None)
        if dlg is not None:
            if self._cur_portrait != dlg.portrait:
                self._cur_portrait = dlg.portrait
                self.dlg_portrait.queue_draw()
            esc_spk = GLib.markup_escape_text(dlg.speaker, -1)
            self._set_markup_if_changed(self.dlg_speaker_lbl, f"<b>{esc_spk}</b>")
            self._set_text_if_changed(self.dlg_text_lbl, dlg.text)
            has_choices = len(dlg.choices) >= 2
            self._set_visible_if_changed(self.dlg_choice1_btn, has_choices)
            self._set_visible_if_changed(self.dlg_choice2_btn, has_choices)
            self._set_visible_if_changed(self.dlg_next_btn, not has_choices)
            if has_choices:
                self._set_label_if_changed(self.dlg_choice1_btn, dlg.choices[0][0])
                self._set_label_if_changed(self.dlg_choice2_btn, dlg.choices[1][0])
                self._dlg_choice_ids = (dlg.choices[0][1], dlg.choices[1][1])
            else:
                self._dlg_choice_ids = ("", "")

        # End-of-voyage banner
        self._set_visible_if_changed(self.end_banner, ended)
        if ended:
            earned_txt = (
                f"  |  +{st.last_run_doubloons} Doubloons"
                if st.last_run_doubloons > 0
                else ""
            )
            if st.phase == "victory":
                self._set_markup_if_changed(
                    self.end_title_lbl, "<b>VICTORY — SEAS CONQUERED!</b>"
                )
                self._set_text_if_changed(
                    self.end_detail_lbl,
                    f"{cur_ship.name} ({ship_class_name(st.level)} Lv.{st.level})  |  "
                    f"Sunk {st.ships_sunk}  |  Total Gold {int(st.total_gold)}g{earned_txt}",
                )
            else:
                self._set_markup_if_changed(
                    self.end_title_lbl, "<b>SHIP SUNK — VOYAGE ENDED</b>"
                )
                self._set_text_if_changed(
                    self.end_detail_lbl,
                    f"{st.sunk_reason}  |  Sunk {st.ships_sunk}  |  "
                    f"Gold {int(st.total_gold)}g{earned_txt}",
                )
            self._set_text_if_changed(
                self.end_hof_lbl,
                f"Doubloons: {hof.doubloons}d  |  Voyages: {hof.voyages} ({hof.victories} Wins)  |  "
                f"Best Region {hof.best_region}/5  |  Best Gold {hof.best_gold}g",
            )

    def _on_refresh_app(self) -> None:
        """Close the current window cleanly without saving and reload a fresh process."""
        if getattr(self, "_tick_id", None):
            GLib.source_remove(self._tick_id)
            self._tick_id = None
        if not self._persist:
            _clear_saved_state()
        self.destroy()
        script_path = Path(sys.argv[0]).resolve() if sys.argv else None
        if script_path is not None and script_path.exists():
            os.execv(sys.executable, [sys.executable, str(script_path), *sys.argv[1:]])
        self.engine.restart_voyage(dock_at_harbor=True)
        self.engine.state.menu_open = False

    def _on_close_request(self, _win: Gtk.Window) -> bool:
        if getattr(self, "_tick_id", None):
            GLib.source_remove(self._tick_id)
            self._tick_id = None
        if self._persist:
            self.engine.save()
        else:
            # Wipe any stale save and reset voyage state cleanly so every close refreshes the game
            _clear_saved_state()
            self.engine.restart_voyage(dock_at_harbor=True)
            self.engine.state.menu_open = False
        app = self.get_application()
        if app is not None:
            app.quit()
        return False


def _clear_saved_state(save_path: Path = DEFAULT_SAVE_PATH) -> None:
    """Remove saved voyage and tmp files so sessions stay fresh without saving."""
    for target in (save_path, save_path.with_suffix(".tmp")):
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass


def terminate_stale_instances(marker: str = "pirate_strip/main.py") -> int:
    """Terminate older running Pirate Strip processes so relaunch always shows newest code."""
    proc_root = Path("/proc")
    if not proc_root.exists():
        return 0
    my_pid = os.getpid()
    parent_pid = os.getppid()
    my_uid = os.getuid()
    killed = 0
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid in (my_pid, parent_pid):
            continue
        try:
            if entry.stat().st_uid != my_uid:
                continue
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        cmd = " ".join(part.decode("utf-8", errors="ignore") for part in raw.split(b"\x00") if part)
        if marker in cmd:
            try:
                os.kill(pid, signal.SIGTERM)
                killed += 1
            except OSError:
                pass
    if killed:
        time.sleep(0.18)
    return killed


class PirateStripApp(Gtk.Application):
    """GTK4 Application wrapper."""

    def __init__(self, reset_run: bool = True, persist: bool = False) -> None:
        super().__init__(
            application_id="dev.antigravity.pirate_strip",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self._reset_run = reset_run
        self._persist = persist

    def do_activate(self) -> None:
        win = self.props.active_window
        if win is None:
            win = PirateStripWindow(self, reset_run=self._reset_run, persist=self._persist)
            self._reset_run = False
        win.present()


def run(reset_run: bool = True, persist: bool = False) -> int:
    app = PirateStripApp(reset_run=reset_run, persist=persist)
    return app.run(None)
