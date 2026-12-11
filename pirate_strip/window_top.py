"""Window stacking helpers to keep Pirate Strip above other desktop windows."""

from __future__ import annotations

import ctypes
import ctypes.util
from pathlib import Path
from typing import Optional

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

try:
    gi.require_version("GdkX11", "4.0")
    from gi.repository import GdkX11  # noqa: E402
except Exception:
    GdkX11 = None  # type: ignore[assignment]


_NET_WM_STATE_REMOVE = 0
_NET_WM_STATE_ADD = 1
_CLIENT_MESSAGE = 33
_SUBSTRUCTURE_NOTIFY = 1 << 19
_SUBSTRUCTURE_REDIRECT = 1 << 20
_KWIN_PLUGIN_NAME = "pirate_strip_above"


class _XClientMessageData(ctypes.Union):
    _fields_ = [
        ("b", ctypes.c_char * 20),
        ("s", ctypes.c_short * 10),
        ("l", ctypes.c_long * 5),
    ]


class _XClientMessageEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("serial", ctypes.c_ulong),
        ("send_event", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("window", ctypes.c_ulong),
        ("message_type", ctypes.c_ulong),
        ("format", ctypes.c_int),
        ("data", _XClientMessageData),
    ]


def kwin_keep_above_script(
    enabled: bool,
    app_id: str = "dev.antigravity.pirate_strip",
    title: str = "Pirate Strip",
) -> str:
    """Return a KWin 6 JavaScript snippet toggling keepAbove on Pirate Strip."""
    flag = "true" if enabled else "false"
    esc_id = app_id.replace("\\", "\\\\").replace('"', '\\"')
    esc_title = title.replace("\\", "\\\\").replace('"', '\\"')
    return (
        "for (const w of workspace.windowList()) {\n"
        '    const cls = String(w.resourceClass || "");\n'
        '    const desk = String(w.desktopFileName || "");\n'
        '    const cap = String(w.caption || "");\n'
        f'    const isSelf = (cls === "{esc_id}" || desk === "{esc_id}" || '
        f'(cap === "{esc_title}" && cls.toLowerCase().indexOf("python") !== -1));\n'
        "    if (isSelf) {\n"
        f"        w.keepAbove = {flag};\n"
        "    }\n"
        "}\n"
    )


def apply_x11_keep_above(surface: object, enabled: bool) -> bool:
    """Toggle _NET_WM_STATE_ABOVE on an X11/XWayland GdkSurface using libX11."""
    if GdkX11 is None or not isinstance(surface, GdkX11.X11Surface):
        return False
    lib_name = ctypes.util.find_library("X11") or "libX11.so.6"
    try:
        x11 = ctypes.CDLL(lib_name)
    except OSError:
        return False

    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
    x11.XDefaultRootWindow.restype = ctypes.c_ulong
    x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
    x11.XInternAtom.restype = ctypes.c_ulong
    x11.XSendEvent.argtypes = [
        ctypes.c_void_p,
        ctypes.c_ulong,
        ctypes.c_int,
        ctypes.c_long,
        ctypes.POINTER(_XClientMessageEvent),
    ]
    x11.XSendEvent.restype = ctypes.c_int
    x11.XFlush.argtypes = [ctypes.c_void_p]
    x11.XCloseDisplay.argtypes = [ctypes.c_void_p]

    disp_obj = surface.get_display()
    disp_name = disp_obj.get_name() if disp_obj is not None else None
    dpy = x11.XOpenDisplay(disp_name.encode("utf-8") if disp_name else None)
    if not dpy:
        return False
    try:
        xid = int(surface.get_xid())
        if xid <= 0:
            return False
        root = int(x11.XDefaultRootWindow(dpy))
        wm_state = x11.XInternAtom(dpy, b"_NET_WM_STATE", 0)
        wm_above = x11.XInternAtom(dpy, b"_NET_WM_STATE_ABOVE", 0)
        if not wm_state or not wm_above:
            return False

        ev = _XClientMessageEvent()
        ev.type = _CLIENT_MESSAGE
        ev.window = xid
        ev.message_type = wm_state
        ev.format = 32
        ev.data.l[0] = _NET_WM_STATE_ADD if enabled else _NET_WM_STATE_REMOVE
        ev.data.l[1] = wm_above
        ev.data.l[2] = 0
        ev.data.l[3] = 1
        ev.data.l[4] = 0

        mask = _SUBSTRUCTURE_NOTIFY | _SUBSTRUCTURE_REDIRECT
        sent = x11.XSendEvent(dpy, root, 0, mask, ctypes.byref(ev))
        x11.XFlush(dpy)
        return bool(sent)
    finally:
        x11.XCloseDisplay(dpy)


def apply_kwin_keep_above(
    enabled: bool,
    script_dir: Path,
    app_id: str = "dev.antigravity.pirate_strip",
    title: str = "Pirate Strip",
) -> bool:
    """Apply keepAbove on KDE Plasma Wayland via KWin Scripting D-Bus."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        script_dir.mkdir(parents=True, exist_ok=True)
        script_path = script_dir / "kwin_keep_above.js"
        script_path.write_text(
            kwin_keep_above_script(enabled, app_id=app_id, title=title),
            encoding="utf-8",
        )
        # Unload any leftover instance before loading a fresh script
        try:
            bus.call_sync(
                "org.kde.KWin",
                "/Scripting",
                "org.kde.kwin.Scripting",
                "unloadScript",
                GLib.Variant("(s)", (_KWIN_PLUGIN_NAME,)),
                None,
                Gio.DBusCallFlags.NONE,
                1500,
                None,
            )
        except Exception:
            pass
        loaded = bus.call_sync(
            "org.kde.KWin",
            "/Scripting",
            "org.kde.kwin.Scripting",
            "loadScript",
            GLib.Variant("(ss)", (str(script_path), _KWIN_PLUGIN_NAME)),
            GLib.VariantType("(i)"),
            Gio.DBusCallFlags.NONE,
            1500,
            None,
        )
        sid = int(loaded.unpack()[0])
        if sid < 0:
            return False
        try:
            bus.call_sync(
                "org.kde.KWin",
                f"/Scripting/Script{sid}",
                "org.kde.kwin.Script",
                "run",
                None,
                None,
                Gio.DBusCallFlags.NONE,
                1500,
                None,
            )
        finally:
            try:
                bus.call_sync(
                    "org.kde.KWin",
                    "/Scripting",
                    "org.kde.kwin.Scripting",
                    "unloadScript",
                    GLib.Variant("(s)", (_KWIN_PLUGIN_NAME,)),
                    None,
                    Gio.DBusCallFlags.NONE,
                    1500,
                    None,
                )
            except Exception:
                pass
        return True
    except Exception:
        return False


def apply_window_always_on_top(
    window: Gtk.Window,
    enabled: bool,
    script_dir: Path,
    app_id: str = "dev.antigravity.pirate_strip",
    title: str = "Pirate Strip",
) -> str:
    """Set always-on-top on X11/XWayland or KDE Plasma Wayland; returns backend name."""
    surface: Optional[Gdk.Surface] = window.get_surface()
    if surface is None:
        return "unsupported"
    display = window.get_display()
    disp_type = type(display).__name__ if display is not None else ""
    if "Broadway" in disp_type:
        return "unsupported"
    if "X11" in disp_type and apply_x11_keep_above(surface, enabled):
        return "x11"
    if apply_kwin_keep_above(enabled, script_dir=script_dir, app_id=app_id, title=title):
        return "kwin"
    return "unsupported"
