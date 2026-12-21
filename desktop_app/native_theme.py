#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Sistema visual nativo estricto Ubuntu Yaru / GTK 4 + Libadwaita.
Respeta el estilo nativo del escritorio GNOME/Ubuntu (claro/oscuro/sistema vía Adw.StyleManager),
sin skins dispares ni sobreescrituras artificiales de ventanas o botones.
"""

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk

DEFAULT_THEME_ID = "ubuntu-yaru"
DEFAULT_INTERFACE_ID = "yaru-split"

# Paleta Yaru limpia para lienzos Cairo (tuplas RGB float 0..1 con claves semánticas)
_YARU_LIGHT_HEX = {
    "canvas": "#FAFAFA",
    "surface": "#FFFFFF",
    "surface_subtle": "#F2F2F2",
    "border": "#D8D8D8",
    "text_primary": "#2C2C2C",
    "text_secondary": "#666666",
    "accent": "#E95420",
    "nominal": "#2E7D32",
    "warning": "#C47000",
    "critical": "#C01C28",
    "thermal": "#E95420",
    "info": "#1F6FEB",
    "secondary": "#77216F",
}

_YARU_DARK_HEX = {
    "canvas": "#1E1E1E",
    "surface": "#2A2A2A",
    "surface_subtle": "#333333",
    "border": "#424242",
    "text_primary": "#F7F7F7",
    "text_secondary": "#B5B5B5",
    "accent": "#E95420",
    "nominal": "#57E389",
    "warning": "#F8E45C",
    "critical": "#FF7B63",
    "thermal": "#FF9852",
    "info": "#58A6FF",
    "secondary": "#DC8ADD",
}


def _hex_to_rgb01(hex_color):
    s = str(hex_color or "#E95420").strip().lstrip("#")
    if len(s) != 6:
        s = "E95420"
    return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)


def get_active_cairo_palette(is_dark=None):
    if is_dark is None:
        try:
            is_dark = bool(Adw.StyleManager.get_default().get_dark())
        except Exception:
            is_dark = False
    src = _YARU_DARK_HEX if is_dark else _YARU_LIGHT_HEX
    out = {k: _hex_to_rgb01(v) for k, v in src.items()}
    out["fg"] = out["text_primary"]
    out["muted"] = out["text_secondary"]
    out["ok"] = out["nominal"]
    out["warn"] = out["warning"]
    out["danger"] = out["critical"]
    return out


class NativeThemeEngine:
    """Wrapper mínimo compatible que respeta estrictamente Ubuntu Yaru / Adw.StyleManager."""

    def __init__(self, display=None, theme_id=None, interface_id=None, color_mode="system"):
        self.active_theme_id = DEFAULT_THEME_ID
        self.active_interface_id = DEFAULT_INTERFACE_ID
        self.preferred_color_mode = str(color_mode or "system").strip().lower()
        if self.preferred_color_mode not in ("system", "light", "dark"):
            self.preferred_color_mode = "system"
        self.themes = []
        self._css_provider = None
        if display is not None:
            self._install_minimal_css(display)
        self.apply_color_mode(self.preferred_color_mode)

    def _install_minimal_css(self, display):
        # El cromo, barras y botones son 100% nativos Yaru/GTK4
        css = ".numeric { font-variant-numeric: tabular-nums; }"
        try:
            prov = Gtk.CssProvider()
            prov.load_from_data(css.encode("utf-8"))
            Gtk.StyleContext.add_provider_for_display(display, prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            self._css_provider = prov
        except Exception:
            pass

    def apply_color_mode(self, mode="system"):
        clean = str(mode or "system").strip().lower()
        if clean not in ("system", "light", "dark"):
            clean = "system"
        self.preferred_color_mode = clean
        sm = Adw.StyleManager.get_default()
        if clean == "dark":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        elif clean == "light":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
        else:
            sm.set_color_scheme(Adw.ColorScheme.DEFAULT)

    def get_active_theme(self):
        return {"id": DEFAULT_THEME_ID, "name": "Ubuntu Yaru", "colorModePolicy": "dual"}
