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

# Paleta Yaru limpia exclusivamente para lienzos Cairo (gráficas vectoriales)
_YARU_LIGHT = {
    "canvas": "#FAFAFA",
    "surface": "#FFFFFF",
    "surface_subtle": "#F2F2F2",
    "border": "#D8D8D8",
    "text_primary": "#2C2C2C",
    "text_secondary": "#666666",
    "accent": "#E95420",
    "accent_ink": "#FFFFFF",
    "ok": "#2E7D32",
    "warn": "#C47000",
    "danger": "#C01C28",
    "chart_primary": "#E95420",
    "chart_secondary": "#0E8420",
    "chart_tertiary": "#77216F",
    "radius_px": 10,
    "surface_shape": "rounded",
}

_YARU_DARK = {
    "canvas": "#1E1E1E",
    "surface": "#2A2A2A",
    "surface_subtle": "#333333",
    "border": "#424242",
    "text_primary": "#F7F7F7",
    "text_secondary": "#B5B5B5",
    "accent": "#E95420",
    "accent_ink": "#FFFFFF",
    "ok": "#57E389",
    "warn": "#F8E45C",
    "danger": "#FF7B63",
    "chart_primary": "#E95420",
    "chart_secondary": "#57E389",
    "chart_tertiary": "#DC8ADD",
    "radius_px": 10,
    "surface_shape": "rounded",
}

CANONICAL_INTERFACES = [
    {"id": "yaru-split", "fallback_name": "Ubuntu Yaru", "density": "comfortable"},
]


def normalize_interface_id(_raw=None):
    return DEFAULT_INTERFACE_ID


def get_active_cairo_palette(is_dark=None):
    if is_dark is None:
        try:
            is_dark = bool(Adw.StyleManager.get_default().get_dark())
        except Exception:
            is_dark = False
    return dict(_YARU_DARK if is_dark else _YARU_LIGHT)


def hex_to_rgba(hex_color, alpha=1.0):
    s = str(hex_color or "#E95420").strip().lstrip("#")
    if len(s) != 6:
        s = "E95420"
    r = int(s[0:2], 16) / 255.0
    g = int(s[2:4], 16) / 255.0
    b = int(s[4:6], 16) / 255.0
    return (r, g, b, float(alpha))


def get_cairo_accent_rgba(alpha=1.0, is_dark=None):
    return hex_to_rgba(get_active_cairo_palette(is_dark)["accent"], alpha)


def get_cairo_series_color(index=0, alpha=1.0, is_dark=None):
    pal = get_active_cairo_palette(is_dark)
    slots = [pal["chart_primary"], pal["chart_secondary"], pal["chart_tertiary"], pal["warn"], pal["danger"]]
    return hex_to_rgba(slots[index % len(slots)], alpha)


def get_cairo_text_rgba(alpha=0.85, is_dark=None):
    return hex_to_rgba(get_active_cairo_palette(is_dark)["text_primary"], alpha)


def get_cairo_muted_rgba(alpha=0.75, is_dark=None):
    return hex_to_rgba(get_active_cairo_palette(is_dark)["text_secondary"], alpha)


def get_cairo_grid_rgba(alpha=0.22, is_dark=None):
    return hex_to_rgba(get_active_cairo_palette(is_dark)["border"], alpha)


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
        # Solo utilidades tipográficas/tabulares; el cromo, barras y botones son 100% nativos Yaru/GTK4
        css = """
        .tabular { font-variant-numeric: tabular-nums; }
        .mono-value { font-family: monospace; font-variant-numeric: tabular-nums; font-weight: 600; }
        .yaru-subtle-card { border-radius: 10px; }
        """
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

    def update_catalog(self, _catalog=None):
        return None

    def set_appearance(self, theme_id=None, interface_id=None, color_mode=None):
        if color_mode is not None:
            self.apply_color_mode(color_mode)

    def is_effective_dark(self):
        return bool(Adw.StyleManager.get_default().get_dark())

    def get_active_theme(self):
        return {"id": DEFAULT_THEME_ID, "name": "Ubuntu Yaru", "colorModePolicy": "dual"}

    def list_themes(self):
        return [self.get_active_theme()]

    def list_interfaces(self):
        return list(CANONICAL_INTERFACES)
