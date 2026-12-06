#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Motor Nativo de Temas e Interfaces para Ubuntu (GTK 4 + Libadwaita + Cairo)
Desacopla el Tema Visual (colores, formas y paleta de gráficas) de la Interfaz (6 disposiciones).
Soporta todos los temas del catálogo del servidor (/api/themes) con fallback offline desde themes_catalog.
"""

import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
for _cand_dir in (
    SCRIPT_DIR,
    os.path.abspath(os.path.join(SCRIPT_DIR, "..")),
    "/usr/lib/recursos-cockpit",
    "/usr/share/recursos-cockpit",
):
    if os.path.isdir(_cand_dir) and _cand_dir not in sys.path:
        sys.path.insert(0, _cand_dir)

from native_core import get_active_locale, i18n_t

try:
    import themes_catalog as _themes_catalog
except Exception:
    _themes_catalog = None

DEFAULT_THEME_ID = "alethia-matrix"
DEFAULT_INTERFACE_ID = "editorial-dock"

CANONICAL_INTERFACES = [
    {
        "id": "editorial-dock",
        "name_key": "more.interfaces.editorial_dock.name",
        "desc_key": "more.interfaces.editorial_dock.desc",
        "fallback_name": "Dock Flotante Editorial",
        "fallback_desc": "Barra inferior flotante clásica y cabecera editorial",
        "icon": "view-paged-symbolic",
        "density": "comfortable",
    },
    {
        "id": "pro-sidebar",
        "name_key": "more.interfaces.pro_sidebar.name",
        "desc_key": "more.interfaces.pro_sidebar.desc",
        "fallback_name": "Panel Lateral Pro",
        "fallback_desc": "Barra lateral izquierda fija con navegación profesional",
        "icon": "sidebar-show-symbolic",
        "density": "comfortable",
    },
    {
        "id": "tactical-corner",
        "name_key": "more.interfaces.tactical_corner.name",
        "desc_key": "more.interfaces.tactical_corner.desc",
        "fallback_name": "Cockpit Táctico GTA VI",
        "fallback_desc": "Dock flotante en esquina inferior izquierda y HUD táctico",
        "icon": "view-grid-symbolic",
        "density": "comfortable",
    },
    {
        "id": "top-command",
        "name_key": "more.interfaces.top_command.name",
        "desc_key": "more.interfaces.top_command.desc",
        "fallback_name": "Barra Superior Compacta",
        "fallback_desc": "Pestañas horizontales arriba para máximo ancho libre",
        "icon": "tab-new-symbolic",
        "density": "comfortable",
    },
    {
        "id": "right-modular",
        "name_key": "more.interfaces.right_modular.name",
        "desc_key": "more.interfaces.right_modular.desc",
        "fallback_name": "Vista Dividida Modular",
        "fallback_desc": "Contenido principal a la izquierda y rail de navegación a la derecha",
        "icon": "sidebar-show-right-symbolic",
        "density": "comfortable",
    },
    {
        "id": "kiosk-dense",
        "name_key": "more.interfaces.kiosk_dense.name",
        "desc_key": "more.interfaces.kiosk_dense.desc",
        "fallback_name": "Modo Kiosco · Cuadrícula Densa",
        "fallback_desc": "Cabecera mínima y tarjetas compactas con máxima densidad de datos",
        "icon": "view-fullscreen-symbolic",
        "density": "dense",
    },
]

ALLOWED_INTERFACE_IDS = frozenset(item["id"] for item in CANONICAL_INTERFACES)

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{6})$")

_FALLBACK_PALETTE_LIGHT = {
    "canvas": "#F5F4F2",
    "surface": "#FFFFFF",
    "surface_subtle": "#EEEDE9",
    "border": "#E0DFDA",
    "text_primary": "#0F1F10",
    "text_secondary": "#526054",
    "accent": "#1E6B38",
    "accent_ink": "#FFFFFF",
    "ok": "#1E6B38",
    "warn": "#B45309",
    "danger": "#C81E1E",
    "chart_primary": "#1E6B38",
    "chart_secondary": "#0284C7",
    "chart_tertiary": "#7C3AED",
    "radius_px": 14,
    "surface_shape": "rounded",
}

_FALLBACK_PALETTE_DARK = {
    "canvas": "#0A140B",
    "surface": "#111F13",
    "surface_subtle": "#18291A",
    "border": "#243827",
    "text_primary": "#F5F4F2",
    "text_secondary": "#A3B3A5",
    "accent": "#C6F19D",
    "accent_ink": "#0A140B",
    "ok": "#4ADE80",
    "warn": "#FBBF24",
    "danger": "#F87171",
    "chart_primary": "#C6F19D",
    "chart_secondary": "#38BDF8",
    "chart_tertiary": "#C084FC",
    "radius_px": 14,
    "surface_shape": "rounded",
}

_FALLBACK_THEMES = [
    {
        "id": "alethia-matrix",
        "name": "Alethia Matrix",
        "description": "Diseño editorial minimalista en piedra mineral y obsidiana botánica",
        "colorModePolicy": "dual",
        "defaultColorMode": "light",
        "preview": {
            "light": {"bg": "#F5F4F2", "surface": "#FFFFFF", "accent": "#1E6B38", "text": "#0F1F10"},
            "dark": {"bg": "#0A140B", "surface": "#111F13", "accent": "#C6F19D", "text": "#F5F4F2"},
        },
        "native_palette": {"light": dict(_FALLBACK_PALETTE_LIGHT), "dark": dict(_FALLBACK_PALETTE_DARK)},
    },
    {
        "id": "material-you",
        "name": "Material You (Google M3)",
        "description": "Estética oficial Material Design 3 con superficies tonales Google",
        "colorModePolicy": "dual",
        "defaultColorMode": "light",
        "preview": {
            "light": {"bg": "#F8F9FA", "surface": "#FFFFFF", "accent": "#0B57D0", "text": "#1F1F1F"},
            "dark": {"bg": "#111318", "surface": "#1D2024", "accent": "#A8C7FA", "text": "#E3E2E6"},
        },
        "native_palette": {
            "light": {
                **_FALLBACK_PALETTE_LIGHT,
                "canvas": "#F8F9FA",
                "surface": "#FFFFFF",
                "surface_subtle": "#EDF2FA",
                "border": "#DDE3EA",
                "text_primary": "#1F1F1F",
                "text_secondary": "#444746",
                "accent": "#0B57D0",
                "accent_ink": "#FFFFFF",
                "chart_primary": "#0B57D0",
                "chart_secondary": "#146C2E",
                "chart_tertiary": "#6750A4",
                "radius_px": 18,
            },
            "dark": {
                **_FALLBACK_PALETTE_DARK,
                "canvas": "#111318",
                "surface": "#1D2024",
                "surface_subtle": "#282A2F",
                "border": "#36393F",
                "text_primary": "#E3E2E6",
                "text_secondary": "#C4C7C5",
                "accent": "#A8C7FA",
                "accent_ink": "#062E6F",
                "chart_primary": "#A8C7FA",
                "chart_secondary": "#6DD58C",
                "chart_tertiary": "#D0BCFF",
                "radius_px": 18,
            },
        },
    },
]

_ACTIVE_CAIRO_PALETTE = {
    "light": dict(_FALLBACK_PALETTE_LIGHT),
    "dark": dict(_FALLBACK_PALETTE_DARK),
}


def normalize_interface_id(raw):
    clean = str(raw or "").strip().lower()
    if clean in ALLOWED_INTERFACE_IDS:
        return clean
    return DEFAULT_INTERFACE_ID


def get_interface_meta(interface_id):
    iid = normalize_interface_id(interface_id)
    for item in CANONICAL_INTERFACES:
        if item["id"] == iid:
            return item
    return CANONICAL_INTERFACES[0]


def resolve_localized_text(value, locale=None, fallback=""):
    """Resuelve campos multi-idioma (dict o JSON serializado o cadena) al idioma activo."""
    if value is None:
        return str(fallback or "")
    obj = value
    if isinstance(obj, str):
        s = obj.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, dict):
                    obj = parsed
            except Exception:
                return s or str(fallback or "")
        else:
            return s or str(fallback or "")
    if isinstance(obj, dict):
        lang = str(locale or get_active_locale() or "es").strip().lower().split("-")[0]
        for cand in (lang, "es", "en"):
            v = obj.get(cand)
            if isinstance(v, str) and v.strip():
                return v.strip()
        for v in obj.values():
            if isinstance(v, str) and v.strip():
                return v.strip()
        return str(fallback or "")
    return str(obj or fallback or "")


def get_interface_display_name(interface_id):
    meta = get_interface_meta(interface_id)
    return i18n_t(meta["name_key"], fallback=meta["fallback_name"])


def get_interface_display_desc(interface_id):
    meta = get_interface_meta(interface_id)
    return i18n_t(meta["desc_key"], fallback=meta["fallback_desc"])


def sanitize_hex(value, fallback="#1E6B38"):
    raw = str(value or "").strip()
    if _HEX_RE.match(raw):
        return raw.upper()
    if re.match(r"^#[0-9a-fA-F]{3}$", raw):
        return f"#{raw[1]*2}{raw[2]*2}{raw[3]*2}".upper()
    return fallback


def hex_to_rgb01(value, fallback=(0.12, 0.42, 0.22)):
    hx = sanitize_hex(value, "")
    if not hx:
        return fallback
    try:
        r = int(hx[1:3], 16) / 255.0
        g = int(hx[3:5], 16) / 255.0
        b = int(hx[5:7], 16) / 255.0
        return (r, g, b)
    except Exception:
        return fallback


def _sanitize_palette_dict(raw_pal, dark=False):
    base = _FALLBACK_PALETTE_DARK if dark else _FALLBACK_PALETTE_LIGHT
    src = raw_pal if isinstance(raw_pal, dict) else {}
    out = {}
    for k in (
        "canvas",
        "surface",
        "surface_subtle",
        "border",
        "text_primary",
        "text_secondary",
        "accent",
        "accent_ink",
        "ok",
        "warn",
        "danger",
        "chart_primary",
        "chart_secondary",
        "chart_tertiary",
    ):
        out[k] = sanitize_hex(src.get(k), base[k])
    try:
        rad = int(src.get("radius_px", base["radius_px"]))
        out["radius_px"] = max(2, min(24, rad))
    except Exception:
        out["radius_px"] = base["radius_px"]
    shape = str(src.get("surface_shape") or base["surface_shape"]).strip().lower()
    out["surface_shape"] = shape if shape in ("rounded", "sharp", "beveled", "frosted") else "rounded"
    return out


def _extract_theme_palette(theme_dict, dark=False):
    mode = "dark" if dark else "light"
    if isinstance(theme_dict, dict):
        np = theme_dict.get("native_palette")
        if isinstance(np, dict) and isinstance(np.get(mode), dict):
            return _sanitize_palette_dict(np.get(mode), dark=dark)
        prev = theme_dict.get("preview")
        if isinstance(prev, dict) and isinstance(prev.get(mode), dict):
            pm = prev[mode]
            base = _FALLBACK_PALETTE_DARK if dark else _FALLBACK_PALETTE_LIGHT
            return _sanitize_palette_dict(
                {
                    **base,
                    "canvas": pm.get("bg") or pm.get("canvas") or base["canvas"],
                    "surface": pm.get("surface") or base["surface"],
                    "accent": pm.get("accent") or base["accent"],
                    "chart_primary": pm.get("accent") or base["chart_primary"],
                    "text_primary": pm.get("text") or base["text_primary"],
                },
                dark=dark,
            )
    return _sanitize_palette_dict({}, dark=dark)


def get_active_cairo_palette(dark=False):
    mode = "dark" if dark else "light"
    pal = _ACTIVE_CAIRO_PALETTE.get(mode) or (_FALLBACK_PALETTE_DARK if dark else _FALLBACK_PALETTE_LIGHT)
    return {
        "nominal": hex_to_rgb01(pal.get("chart_primary") or pal.get("accent")),
        "accent": hex_to_rgb01(pal.get("accent")),
        "ok": hex_to_rgb01(pal.get("ok")),
        "warning": hex_to_rgb01(pal.get("warn")),
        "critical": hex_to_rgb01(pal.get("danger")),
        "thermal": (0.98, 0.57, 0.24) if dark else (0.92, 0.35, 0.05),
        "info": hex_to_rgb01(pal.get("chart_secondary")),
        "secondary": hex_to_rgb01(pal.get("chart_tertiary")),
        "fg": hex_to_rgb01(pal.get("text_primary")),
        "muted": hex_to_rgb01(pal.get("text_secondary")),
        "canvas": hex_to_rgb01(pal.get("canvas")),
        "surface": hex_to_rgb01(pal.get("surface")),
    }


def load_local_bundled_themes():
    if _themes_catalog is not None:
        for base_cand in (
            os.path.abspath(os.path.join(SCRIPT_DIR, "..")),
            SCRIPT_DIR,
            "/usr/lib/recursos-cockpit",
            "/usr/share/recursos-cockpit",
        ):
            themes_dir = os.path.join(base_cand, "themes")
            if os.path.isdir(themes_dir):
                try:
                    payload = _themes_catalog.get_themes_catalog_payload(base_cand)
                    items = payload.get("themes") if isinstance(payload, dict) else None
                    if isinstance(items, list) and items:
                        return items
                except Exception:
                    pass
    return list(_FALLBACK_THEMES)


class NativeThemeEngine:
    """Aplica temas JSON del catálogo y estilos de las 6 interfaces directamente en GTK 4 / Libadwaita."""

    def __init__(self):
        self._themes_by_id = {}
        self._themes_list = []
        self.active_theme_id = DEFAULT_THEME_ID
        self.active_interface_id = DEFAULT_INTERFACE_ID
        self.color_mode = "system"  # system | light | dark
        self._css_provider = None
        self._provider_installed = False
        self._system_dark_handler_id = 0
        self._system_dark_callback = None
        self.load_catalog(load_local_bundled_themes())

    def connect_system_theme_watcher(self, on_changed):
        """Observa cambios claro/oscuro de GNOME (notify::dark) cuando color_mode == 'system'."""
        self._system_dark_callback = on_changed
        try:
            import gi

            gi.require_version("Adw", "1")
            from gi.repository import Adw

            sm = Adw.StyleManager.get_default()
            if self._system_dark_handler_id:
                try:
                    sm.disconnect(self._system_dark_handler_id)
                except Exception:
                    pass
                self._system_dark_handler_id = 0

            def _on_dark_notify(_sm, _pspec):
                theme = self.get_active_theme()
                policy = str(theme.get("colorModePolicy") or "dual").strip().lower()
                if policy == "dual" and self.color_mode == "system" and callable(self._system_dark_callback):
                    self._system_dark_callback()

            self._system_dark_handler_id = sm.connect("notify::dark", _on_dark_notify)
        except Exception:
            pass

    def load_catalog(self, themes_list):
        if not isinstance(themes_list, list) or not themes_list:
            return
        by_id = {}
        ordered = []
        for item in themes_list:
            if not isinstance(item, dict):
                continue
            tid = str(item.get("id") or "").strip().lower()
            if not tid:
                continue
            by_id[tid] = item
            ordered.append(item)
        if ordered:
            self._themes_by_id = by_id
            self._themes_list = ordered

    def list_themes(self):
        return list(self._themes_list)

    def get_active_theme(self):
        t = self._themes_by_id.get(self.active_theme_id)
        if t:
            return t
        t = self._themes_by_id.get(DEFAULT_THEME_ID)
        if t:
            return t
        return self._themes_list[0] if self._themes_list else _FALLBACK_THEMES[0]

    def resolve_effective_dark(self, system_dark=False):
        theme = self.get_active_theme()
        policy = str(theme.get("colorModePolicy") or "dual").strip().lower()
        if policy == "locked-dark":
            return True
        if policy == "locked-light":
            return False
        if self.color_mode == "dark":
            return True
        if self.color_mode == "light":
            return False
        return bool(system_dark)

    def _build_gtk_css(self, pal, interface_id):
        rad = int(pal.get("radius_px", 14))
        shape = str(pal.get("surface_shape") or "rounded")
        if shape == "sharp":
            card_r = max(2, min(4, rad))
            btn_r = 3
        elif shape == "beveled":
            card_r = max(4, min(8, rad))
            btn_r = 5
        else:
            card_r = rad
            btn_r = max(8, min(14, rad))
        dock_r = 6 if shape in ("sharp", "beveled") else 999

        canvas = pal["canvas"]
        surface = pal["surface"]
        subtle = pal["surface_subtle"]
        border = pal["border"]
        fg = pal["text_primary"]
        muted = pal["text_secondary"]
        accent = pal["accent"]
        accent_ink = pal["accent_ink"]
        ok_c = pal["ok"]
        warn_c = pal["warn"]
        danger_c = pal["danger"]

        tactical_border = f"2px solid {accent}" if interface_id == "tactical-corner" else f"1px solid {border}"

        return f"""
@define-color window_bg_color {canvas};
@define-color window_fg_color {fg};
@define-color view_bg_color {surface};
@define-color view_fg_color {fg};
@define-color headerbar_bg_color {surface};
@define-color headerbar_fg_color {fg};
@define-color headerbar_border_color {border};
@define-color card_bg_color {surface};
@define-color card_fg_color {fg};
@define-color popover_bg_color {surface};
@define-color popover_fg_color {fg};
@define-color dialog_bg_color {surface};
@define-color dialog_fg_color {fg};
@define-color sidebar_bg_color {subtle};
@define-color sidebar_fg_color {fg};
@define-color secondary_sidebar_bg_color {subtle};
@define-color secondary_sidebar_fg_color {fg};
@define-color accent_bg_color {accent};
@define-color accent_color {accent};
@define-color accent_fg_color {accent_ink};
@define-color success_color {ok_c};
@define-color warning_color {warn_c};
@define-color error_color {danger_c};

window {{
    background-color: {canvas};
    color: {fg};
}}

headerbar {{
    background-color: {surface};
    color: {fg};
    border-bottom: {tactical_border};
    box-shadow: none;
}}

.dim-label {{
    color: {muted};
}}

.card,
list.boxed-list {{
    background-color: {surface};
    color: {fg};
    border-radius: {card_r}px;
    border: 1px solid {border};
}}

list.navigation-sidebar {{
    background-color: {subtle};
    color: {fg};
}}

list.navigation-sidebar row:selected {{
    background-color: {accent};
    color: {accent_ink};
    border-radius: {btn_r}px;
}}

button.suggested-action {{
    background-color: {accent};
    color: {accent_ink};
    border-radius: {btn_r}px;
}}

/* Contenedores específicos de las 6 interfaces */
.cockpit-editorial-dock {{
    background-color: {surface};
    border: 1px solid {border};
    border-radius: {dock_r}px;
    padding: 5px 8px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.22);
}}

.cockpit-corner-dock {{
    background-color: {surface};
    border: 1.5px solid {accent};
    border-radius: {card_r}px;
    padding: 6px 8px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.34);
}}

.cockpit-top-tabs {{
    background-color: {subtle};
    border-bottom: 1px solid {border};
    padding: 4px 12px;
}}

.cockpit-right-rail {{
    background-color: {subtle};
    border-left: 1px solid {border};
    padding: 10px 8px;
}}

.cockpit-kiosk-bar {{
    background-color: {surface};
    border-bottom: 1px solid {border};
    padding: 3px 10px;
}}

button.cockpit-nav-btn {{
    background: transparent;
    color: {muted};
    border: 1px solid transparent;
    border-radius: {btn_r}px;
    padding: 6px 12px;
    font-weight: 600;
}}

button.cockpit-nav-btn:hover {{
    background-color: {subtle};
    color: {fg};
}}

button.cockpit-nav-btn.cockpit-nav-active {{
    background-color: {accent};
    color: {accent_ink};
    border-color: {accent};
}}

/* Modo Kiosco · Cuadrícula Densa */
window.cockpit-dense .card,
window.cockpit-dense list.boxed-list > row {{
    padding-top: 2px;
    padding-bottom: 2px;
}}

window.cockpit-dense headerbar {{
    min-height: 36px;
}}

window.cockpit-dense button.cockpit-nav-btn {{
    padding: 4px 9px;
    font-size: 12px;
}}
"""

    def apply_to_gtk(self, window=None, theme_id=None, interface_id=None, color_mode=None):
        import gi

        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gdk, Gtk

        if theme_id:
            tid = str(theme_id).strip().lower()
            if tid:
                self.active_theme_id = tid
        if interface_id:
            self.active_interface_id = normalize_interface_id(interface_id)
        if color_mode in ("system", "light", "dark"):
            self.color_mode = color_mode

        theme = self.get_active_theme()
        policy = str(theme.get("colorModePolicy") or "dual").strip().lower()

        sm = Adw.StyleManager.get_default()
        if policy == "locked-dark":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
            effective_dark = True
        elif policy == "locked-light":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
            effective_dark = False
        elif self.color_mode == "dark":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
            effective_dark = True
        elif self.color_mode == "light":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
            effective_dark = False
        else:
            sm.set_color_scheme(Adw.ColorScheme.DEFAULT)
            effective_dark = bool(sm.get_dark())

        pal_light = _extract_theme_palette(theme, dark=False)
        pal_dark = _extract_theme_palette(theme, dark=True)
        _ACTIVE_CAIRO_PALETTE["light"] = pal_light
        _ACTIVE_CAIRO_PALETTE["dark"] = pal_dark

        active_pal = pal_dark if effective_dark else pal_light
        css_str = self._build_gtk_css(active_pal, self.active_interface_id)

        if self._css_provider is None:
            self._css_provider = Gtk.CssProvider()
        try:
            self._css_provider.load_from_data(css_str.encode("utf-8"))
        except TypeError:
            self._css_provider.load_from_string(css_str)

        if not self._provider_installed:
            display = Gdk.Display.get_default()
            if display is not None:
                Gtk.StyleContext.add_provider_for_display(
                    display,
                    self._css_provider,
                    Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
                )
                self._provider_installed = True

        if window is not None:
            for item in CANONICAL_INTERFACES:
                cls = f"cockpit-if-{item['id']}"
                if item["id"] == self.active_interface_id:
                    window.add_css_class(cls)
                else:
                    window.remove_css_class(cls)
            if self.active_interface_id == "kiosk-dense":
                window.add_css_class("cockpit-dense")
            else:
                window.remove_css_class("cockpit-dense")
            window.queue_draw()

        return active_pal, effective_dark
