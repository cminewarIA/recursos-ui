#!/usr/bin/env python3
"""
Catálogo centralizado de temas visuales espaciales (Schema v2) con paquete único
comprimido (themes-pack.rcpack.gz) y sincronización OTA desde GitHub para Recursos Cockpit.

Permite añadir, rediseñar o empaquetar temas (layouts, tipografías, gráficas, efectos e
ilustraciones WebP/JPEG embebidas) en un único archivo descargable desde GitHub sin
recompilar ni actualizar la aplicación principal.
"""

import gzip
import hashlib
import io
import json
import os
import re
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

GITHUB_THEMES_BASE_URL = os.environ.get(
    "RECURSOS_THEMES_GITHUB_URL",
    "https://raw.githubusercontent.com/cminewarIA/recursos-ui/main/themes",
).rstrip("/")

PACK_FILENAME = "themes-pack.rcpack.gz"
MAX_COMPRESSED_PACK_BYTES = 8 * 1024 * 1024     # 8 MB máximo comprimido
MAX_DECOMPRESSED_PACK_BYTES = 16 * 1024 * 1024  # 16 MB máximo descomprimido (anti gzip-bomb)
MAX_SINGLE_ASSET_CHARS = 1_200_000              # ~900 KB imagen base64 por fondo
MAX_PACK_ASSETS = 32

_ALLOWED_GITHUB_HOSTS = frozenset({
    "raw.githubusercontent.com",
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
})

_THEMES_LOCK = threading.Lock()
_THEMES_OTA_SYNC_LOCK = threading.Lock()
_THEMES_OTA_BG_STARTED = False
_THEMES_OTA_LAST_TRY = 0.0

_SAFE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_SAFE_FILE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}\.json$")
_UNSAFE_CSS_VALUE_RE = re.compile(r"[;{}<>`\\]|url\s*\(|expression\s*\(|@import|javascript:", re.IGNORECASE)
_SAFE_FONT_STACK_RE = re.compile(r"^[A-Za-z0-9\s,'\"_-]{1,120}$")
_SAFE_GOOGLE_FONTS_QUERY_RE = re.compile(r"^[A-Za-z0-9+:;.,@&=-]{1,260}$")
_SAFE_RASTER_DATA_URI_RE = re.compile(r"^data:image/(?:webp|jpeg|png);base64,[A-Za-z0-9+/=]+$")

_ALLOWED_CSS_TOKENS = frozenset({
    "--bg-canvas",
    "--bg-surface",
    "--bg-surface-solid",
    "--bg-subtle",
    "--bg-hover",
    "--surface-topbar",
    "--surface-bento",
    "--surface-subtile",
    "--surface-segmented",
    "--surface-dock",
    "--surface-hero-bg",
    "--surface-hero-grad-a",
    "--surface-hero-grad-b",
    "--surface-hero-dot",
    "--surface-blur",
    "--border-hairline",
    "--border-strong",
    "--frost-highlight",
    "--text-primary",
    "--text-secondary",
    "--text-muted",
    "--alethia-obsidian",
    "--alethia-obsidian-elevated",
    "--alethia-lime",
    "--alethia-lime-soft",
    "--alethia-lime-ink",
    "--accent",
    "--accent-blue",
    "--accent-sky",
    "--ok",
    "--warn",
    "--danger",
    "--violet",
    "--hud-accent-2",
    "--hud-accent-3",
    "--panel-radius",
    "--font-display",
    "--font-sans",
    "--font-mono",
    "--ui-shadow",
    "--ui-shadow-strong",
})

_ALLOWED_EFFECT_TYPES = frozenset({"matrix-telemetry", "snowfall", "cyber-grid", "urban-rain", "none"})
_ALLOWED_COLOR_MODE_POLICIES = frozenset({"dual", "locked-dark", "locked-light"})
_ALLOWED_NAV_POSITIONS = frozenset({
    "bottom-dock",
    "left-sidebar",
    "left-hud",
    "right-rail",
    "top-bar",
    "top-tabs",
    "corner-dock",
})
_ALLOWED_SURFACE_SHAPES = frozenset({"rounded", "frosted", "beveled", "sharp"})
_ALLOWED_HEADER_STYLES = frozenset({"editorial", "hud-tactical", "classic-compact", "minimal"})
_ALLOWED_CHART_LINE_STYLES = frozenset({"smooth", "crisp", "neon"})

DEFAULT_INTERFACE_ID = "editorial-dock"

INTERFACE_DEFINITIONS = [
    {
        "id": "editorial-dock",
        "navPosition": "bottom-dock",
        "headerStyle": "editorial",
        "density": "comfortable",
        "name": {
            "es": "Dock Flotante Editorial",
            "en": "Editorial Floating Dock",
            "fr": "Dock Flottant Éditorial",
            "de": "Redaktionelles Floating-Dock",
            "it": "Dock Flottante Editoriale",
            "pt": "Dock Flutuante Editorial",
        },
        "description": {
            "es": "Navegación clásica en dock flotante inferior, cabecera editorial y espaciado equilibrado.",
            "en": "Classic floating bottom dock navigation, editorial header, and balanced breathing room.",
            "fr": "Navigation classique par dock inférieur flottant, en-tête éditorial et espacement équilibré.",
            "de": "Klassisches schwebendes unteres Dock, redaktionelle Kopfzeile und ausgewogener Abstand.",
            "it": "Navigazione classica con dock inferiore flottante, intestazione editoriale e spazi equilibrati.",
            "pt": "Navegação clássica com dock inferior flutuante, cabeçalho editorial e espaçamento equilibrado.",
        },
    },
    {
        "id": "pro-sidebar",
        "navPosition": "left-sidebar",
        "headerStyle": "minimal",
        "density": "comfortable",
        "name": {
            "es": "Panel Lateral Pro",
            "en": "Pro Left Sidebar",
            "fr": "Barre Latérale Pro",
            "de": "Pro-Seitenleiste Links",
            "it": "Barra Laterale Pro",
            "pt": "Barra Lateral Pro",
        },
        "description": {
            "es": "Barra lateral izquierda fija con acceso inmediato a todas las vistas y cabecera limpia.",
            "en": "Persistent left workspace sidebar with instant section switching and streamlined top bar.",
            "fr": "Barre latérale gauche fixe avec accès direct aux sections et en-tête épuré.",
            "de": "Feste linke Seitenleiste für schnellen Bereichswechsel und klare Kopfzeile.",
            "it": "Barra laterale sinistra fissa con accesso rapido alle sezioni e testata pulita.",
            "pt": "Barra lateral esquerda fixa com acesso direto às seções e cabeçalho limpo.",
        },
    },
    {
        "id": "tactical-corner",
        "navPosition": "corner-dock",
        "headerStyle": "hud-tactical",
        "density": "comfortable",
        "name": {
            "es": "Cockpit Táctico GTA VI",
            "en": "GTA VI Tactical Cockpit",
            "fr": "Cockpit Tactique GTA VI",
            "de": "GTA VI Taktik-Cockpit",
            "it": "Cockpit Tattico GTA VI",
            "pt": "Cockpit Tático GTA VI",
        },
        "description": {
            "es": "Dock táctico compacto anclado en la esquina inferior izquierda y cabecera HUD condensada.",
            "en": "Compact tactical dock anchored to the bottom-left corner with condensed HUD header.",
            "fr": "Dock tactique compact ancré en bas à gauche avec en-tête HUD condensé.",
            "de": "Kompaktes taktisches Eck-Dock unten links mit kompakter HUD-Kopfzeile.",
            "it": "Dock tattico compatto nell'angolo inferiore sinistro con intestazione HUD condensata.",
            "pt": "Dock tático compacto no canto inferior esquerdo com cabeçalho HUD condensado.",
        },
    },
    {
        "id": "top-command",
        "navPosition": "top-tabs",
        "headerStyle": "classic-compact",
        "density": "comfortable",
        "name": {
            "es": "Barra Superior Compacta",
            "en": "Compact Top Command Bar",
            "fr": "Barre Supérieure Compacte",
            "de": "Kompakte Obere Befehlsleiste",
            "it": "Barra Superiore Compatta",
            "pt": "Barra Superior Compacta",
        },
        "description": {
            "es": "Pestañas horizontales integradas arriba para liberar el 100 % del ancho en tablas y gráficas.",
            "en": "Horizontal top tab strip freeing 100% of screen width for telemetry tables and charts.",
            "fr": "Onglets horizontaux en haut libérant toute la largeur pour les tableaux et graphiques.",
            "de": "Horizontale obere Tab-Leiste für maximale Bildschirmbreite bei Tabellen und Diagrammen.",
            "it": "Schede orizzontali in alto che liberano tutta la larghezza per tabelle e grafici.",
            "pt": "Abas horizontais no topo liberando 100% da largura para tabelas e gráficos.",
        },
    },
    {
        "id": "right-modular",
        "navPosition": "right-rail",
        "headerStyle": "editorial",
        "density": "comfortable",
        "name": {
            "es": "Vista Dividida Modular",
            "en": "Modular Split View",
            "fr": "Vue Modulaire Scindée",
            "de": "Modulare Geteilte Ansicht",
            "it": "Vista Modulare Divisa",
            "pt": "Vista Modular Dividida",
        },
        "description": {
            "es": "Raíl vertical de navegación a la derecha con foco total sobre el lienzo principal.",
            "en": "Right-hand vertical navigation rail giving full priority to the primary content canvas.",
            "fr": "Rail vertical de navigation à droite mettant le contenu principal au premier plan.",
            "de": "Vertikale Navigationsleiste rechts mit vollem Fokus auf die Hauptansicht.",
            "it": "Barra verticale destra con priorità visiva assoluta al contenuto principale.",
            "pt": "Menu vertical à direita priorizando totalmente a área principal de conteúdo.",
        },
    },
    {
        "id": "kiosk-dense",
        "navPosition": "top-bar",
        "headerStyle": "minimal",
        "density": "dense",
        "name": {
            "es": "Modo Kiosco · Cuadrícula Densa",
            "en": "Kiosk Mode · Dense Grid",
            "fr": "Mode Kiosque · Grille Dense",
            "de": "Kiosk-Modus · Dichte Datenansicht",
            "it": "Modalità Chiosco · Griglia Densa",
            "pt": "Modo Quiosque · Grade Densa",
        },
        "description": {
            "es": "Cromo ultracompacto y cuadrícula de alta densidad para maximizar métricas visibles en pantalla.",
            "en": "Ultra-compact chrome and high-density grid maximizing visible live telemetry on screen.",
            "fr": "Interface ultracompacte et grille haute densité pour afficher un maximum de métriques.",
            "de": "Ultrakompakte Oberfläche und dichte Kacheln für maximale sichtbare Telemetriedaten.",
            "it": "Interfaccia ultracompatta e griglia ad alta densità per massimizzare le metriche visibili.",
            "pt": "Moldura ultracompacta e grade densa para maximizar métricas visíveis na tela.",
        },
    },
]

ALLOWED_INTERFACE_IDS = frozenset(item["id"] for item in INTERFACE_DEFINITIONS)


def is_valid_interface_id(interface_id):
    return bool(isinstance(interface_id, str) and interface_id.strip().lower() in ALLOWED_INTERFACE_IDS)


def get_interfaces_catalog():
    return [dict(item) for item in INTERFACE_DEFINITIONS]


def _parse_css_color_to_rgba(raw, fallback=(17, 31, 19, 1.0)):
    if not isinstance(raw, str):
        return fallback
    s = raw.strip()
    if s.startswith("#"):
        hx = s[1:]
        if len(hx) == 3:
            try:
                return (int(hx[0] * 2, 16), int(hx[1] * 2, 16), int(hx[2] * 2, 16), 1.0)
            except ValueError:
                return fallback
        if len(hx) in (6, 8):
            try:
                r = int(hx[0:2], 16)
                g = int(hx[2:4], 16)
                b = int(hx[4:6], 16)
                a = int(hx[6:8], 16) / 255.0 if len(hx) == 8 else 1.0
                return (r, g, b, a)
            except ValueError:
                return fallback
    m = re.match(r"^rgba?\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)(?:\s*,\s*([0-9.]+))?\s*\)$", s, re.IGNORECASE)
    if m:
        try:
            r = max(0, min(255, int(round(float(m.group(1))))))
            g = max(0, min(255, int(round(float(m.group(2))))))
            b = max(0, min(255, int(round(float(m.group(3))))))
            a = max(0.0, min(1.0, float(m.group(4)))) if m.group(4) is not None else 1.0
            return (r, g, b, a)
        except ValueError:
            return fallback
    return fallback


def _blend_over(fg_rgba, bg_rgb):
    fr, fg, fb, fa = fg_rgba
    br, bg, bb = bg_rgb
    r = int(round(fr * fa + br * (1.0 - fa)))
    g = int(round(fg * fa + bg * (1.0 - fa)))
    b = int(round(fb * fa + bb * (1.0 - fa)))
    return (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


def _rgb_to_hex(rgb):
    return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"


def _resolve_solid_hex(raw, bg_rgb, fallback_hex):
    if not isinstance(raw, str) or not raw.strip():
        return fallback_hex
    rgba = _parse_css_color_to_rgba(raw, fallback=None)
    if rgba is None:
        return fallback_hex
    return _rgb_to_hex(_blend_over(rgba, bg_rgb))


def _contrast_ink_for_hex(hex_color):
    r, g, b, _ = _parse_css_color_to_rgba(hex_color, fallback=(30, 107, 56, 1.0))
    # Relative luminance (WCAG)
    def _lin(c):
        x = c / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    lum = 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)
    return "#0a140b" if lum > 0.36 else "#ffffff"


def _parse_radius_px(raw, surface_shape):
    if isinstance(raw, str):
        m = re.search(r"(\d+)", raw)
        if m:
            return max(0, min(28, int(m.group(1))))
    if surface_shape in ("sharp", "beveled"):
        return 3
    if surface_shape == "frosted":
        return 18
    return 14


def _build_native_mode_palette(tokens, chart_mode_pal, surface_shape, is_dark):
    default_canvas = "#0a140b" if is_dark else "#f5f4f2"
    canvas_rgba = _parse_css_color_to_rgba(tokens.get("--bg-canvas") or default_canvas, fallback=(10, 20, 11, 1.0) if is_dark else (245, 244, 242, 1.0))
    canvas_rgb = (canvas_rgba[0], canvas_rgba[1], canvas_rgba[2])
    canvas_hex = _rgb_to_hex(canvas_rgb)

    surface_raw = tokens.get("--bg-surface-solid") or tokens.get("--surface-bento") or tokens.get("--bg-surface")
    surface_hex = _resolve_solid_hex(surface_raw, canvas_rgb, "#111f13" if is_dark else "#ffffff")
    surface_rgb = _parse_css_color_to_rgba(surface_hex)[:3]

    subtle_raw = tokens.get("--bg-subtle") or tokens.get("--surface-subtile")
    subtle_hex = _resolve_solid_hex(subtle_raw, surface_rgb, "#18291a" if is_dark else "#eeede9")

    border_raw = tokens.get("--border-hairline") or tokens.get("--border-strong")
    border_hex = _resolve_solid_hex(border_raw, surface_rgb, "#2a3e2c" if is_dark else "#d6d5d0")

    text_primary = _resolve_solid_hex(tokens.get("--text-primary"), surface_rgb, "#f5f4f2" if is_dark else "#0f1f10")
    text_secondary = _resolve_solid_hex(tokens.get("--text-secondary") or tokens.get("--text-muted"), surface_rgb, "#a6b8a8" if is_dark else "#4d5e4f")

    accent = _resolve_solid_hex(tokens.get("--accent") or tokens.get("--alethia-lime"), canvas_rgb, "#c6f19d" if is_dark else "#1e6b38")
    accent_ink = _contrast_ink_for_hex(accent)
    ok_hex = _resolve_solid_hex(tokens.get("--ok"), canvas_rgb, "#34d399" if is_dark else "#15803d")
    warn_hex = _resolve_solid_hex(tokens.get("--warn"), canvas_rgb, "#fbbf24" if is_dark else "#b45309")
    danger_hex = _resolve_solid_hex(tokens.get("--danger"), canvas_rgb, "#f87171" if is_dark else "#dc2626")

    cp = chart_mode_pal if isinstance(chart_mode_pal, dict) else {}
    chart_primary = _resolve_solid_hex(cp.get("primary") or accent, canvas_rgb, accent)
    chart_secondary = _resolve_solid_hex(cp.get("secondary") or tokens.get("--hud-accent-2") or tokens.get("--accent-blue"), canvas_rgb, "#38bdf8" if is_dark else "#0284c7")
    chart_tertiary = _resolve_solid_hex(cp.get("tertiary") or tokens.get("--hud-accent-3") or tokens.get("--violet"), canvas_rgb, "#c084fc" if is_dark else "#7c3aed")

    return {
        "canvas": canvas_hex,
        "surface": surface_hex,
        "surface_subtle": subtle_hex,
        "border": border_hex,
        "text_primary": text_primary,
        "text_secondary": text_secondary,
        "accent": accent,
        "accent_ink": accent_ink,
        "ok": ok_hex,
        "warn": warn_hex,
        "danger": danger_hex,
        "chart_primary": chart_primary,
        "chart_secondary": chart_secondary,
        "chart_tertiary": chart_tertiary,
        "radius_px": _parse_radius_px(tokens.get("--panel-radius"), surface_shape),
        "surface_shape": surface_shape,
    }


def is_allowed_github_url(url_str):
    """Restringe descargas OTA únicamente a orígenes HTTPS oficiales de GitHub."""
    if not isinstance(url_str, str):
        return False
    try:
        parsed = urllib.parse.urlparse(url_str.strip())
        return (
            parsed.scheme == "https"
            and (parsed.hostname or "").lower() in _ALLOWED_GITHUB_HOSTS
        )
    except Exception:
        return False


def resolve_themes_base_dir(hint_path=None):
    """Resuelve dinámicamente la raíz del proyecto o paquete instalado sin rutas fijas."""
    candidates = []
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(here)
    if hint_path:
        abs_hint = os.path.abspath(hint_path)
        if os.path.isdir(abs_hint):
            candidates.append(abs_hint)
        else:
            hdir = os.path.dirname(abs_hint)
            candidates.extend([hdir, os.path.abspath(os.path.join(hdir, ".."))])
    candidates.extend([
        os.getcwd(),
        "/usr/lib/recursos-cockpit",
        "/usr/share/recursos-cockpit",
    ])
    for root in candidates:
        if os.path.isfile(os.path.join(root, "themes", PACK_FILENAME)) or os.path.isfile(
            os.path.join(root, "themes", "themes.json")
        ):
            return root
    return here


def _get_ota_themes_cache_dir():
    """Devuelve directorio de caché OTA fuera del árbol Git con fallback a /tmp."""
    candidates = []
    xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
    if xdg:
        candidates.append(os.path.join(xdg, "recursos-cockpit", "themes"))
    home = os.path.expanduser("~")
    if home and home != "~" and not home.startswith("/nonexistent"):
        candidates.append(os.path.join(home, ".cache", "recursos-cockpit", "themes"))
    candidates.append(os.path.join(tempfile.gettempdir(), f"recursos-cockpit-themes-{os.getuid() if hasattr(os, 'getuid') else 0}"))

    for cdir in candidates:
        try:
            os.makedirs(cdir, mode=0o700, exist_ok=True)
            fd, probe = tempfile.mkstemp(prefix=".probe_", dir=cdir)
            with os.fdopen(fd, "w", encoding="utf-8") as fp:
                fp.write("1")
            os.unlink(probe)
            return cdir
        except Exception:
            continue
    fallback = os.path.join(tempfile.gettempdir(), "recursos-cockpit-themes")
    os.makedirs(fallback, exist_ok=True)
    return fallback


def is_valid_theme_id(theme_id):
    return bool(isinstance(theme_id, str) and _SAFE_ID_RE.match(theme_id.strip()))


def _is_safe_css_val(val):
    if not isinstance(val, str):
        return False
    cleaned = val.strip()
    if not cleaned or len(cleaned) > 120:
        return False
    return not _UNSAFE_CSS_VALUE_RE.search(cleaned)


def _sanitize_token_map(raw_map):
    if not isinstance(raw_map, dict):
        return {}
    clean = {}
    for k, v in raw_map.items():
        if isinstance(k, str) and k in _ALLOWED_CSS_TOKENS and _is_safe_css_val(v):
            clean[k] = str(v).strip()
    return clean


def _sanitize_localized_text(raw_val, fallback=""):
    if isinstance(raw_val, str):
        return {"es": raw_val.strip()[:280], "en": raw_val.strip()[:280]}
    if isinstance(raw_val, dict):
        out = {}
        for k, v in raw_val.items():
            if isinstance(k, str) and isinstance(v, str) and len(k.strip()) <= 16:
                val = v.strip()[:360]
                if val:
                    out[k.strip().lower()] = val
        if out:
            return out
    return {"es": fallback, "en": fallback} if fallback else {}


def _sanitize_effect_palette(raw_pal):
    if not isinstance(raw_pal, dict):
        return {}
    out = {}
    for key in ("baseFill", "trailColor", "midColor", "headColor", "glowColor"):
        val = raw_pal.get(key)
        if _is_safe_css_val(val):
            out[key] = str(val).strip()
    for key, lo, hi in (("fadeAlpha", 0.03, 0.45), ("speedMultiplier", 0.25, 2.5), ("opacity", 0.1, 1.0)):
        val = raw_pal.get(key)
        if isinstance(val, (int, float)):
            out[key] = max(lo, min(hi, float(val)))
    return out


def _sanitize_background_effect(raw_eff):
    if not isinstance(raw_eff, dict):
        return {"type": "none"}
    eff_type = str(raw_eff.get("type") or "none").strip().lower()
    if eff_type not in _ALLOWED_EFFECT_TYPES:
        eff_type = "none"
    out = {"type": eff_type}
    if eff_type != "none":
        fps = raw_eff.get("fps", 28)
        out["fps"] = max(12, min(60, int(fps) if isinstance(fps, (int, float)) else 28))
        if eff_type == "matrix-telemetry":
            col_px = raw_eff.get("columnSpacingPx", 22)
            font_px = raw_eff.get("fontSizePx", 13)
            out["columnSpacingPx"] = max(14, min(48, int(col_px) if isinstance(col_px, (int, float)) else 22))
            out["fontSizePx"] = max(10, min(20, int(font_px) if isinstance(font_px, (int, float)) else 13))
        out["light"] = _sanitize_effect_palette(raw_eff.get("light"))
        out["dark"] = _sanitize_effect_palette(raw_eff.get("dark"))
    return out


def _sanitize_layout(raw_layout):
    if not isinstance(raw_layout, dict):
        return {
            "navPosition": "bottom-dock",
            "surfaceShape": "rounded",
            "headerStyle": "editorial",
        }
    nav = str(raw_layout.get("navPosition") or "bottom-dock").strip().lower()
    shape = str(raw_layout.get("surfaceShape") or "rounded").strip().lower()
    header = str(raw_layout.get("headerStyle") or "editorial").strip().lower()
    return {
        "navPosition": nav if nav in _ALLOWED_NAV_POSITIONS else "bottom-dock",
        "surfaceShape": shape if shape in _ALLOWED_SURFACE_SHAPES else "rounded",
        "headerStyle": header if header in _ALLOWED_HEADER_STYLES else "editorial",
    }


def _sanitize_typography(raw_typo):
    if not isinstance(raw_typo, dict):
        return {}
    out = {}
    for key in ("displayFont", "bodyFont", "monoFont"):
        val = raw_typo.get(key)
        if isinstance(val, str) and _SAFE_FONT_STACK_RE.match(val.strip()) and not _UNSAFE_CSS_VALUE_RE.search(val):
            out[key] = val.strip()
    gf = raw_typo.get("googleFontsFamily")
    if isinstance(gf, str) and _SAFE_GOOGLE_FONTS_QUERY_RE.match(gf.strip()):
        out["googleFontsFamily"] = gf.strip()
    return out


def _sanitize_backdrop(raw_bg, valid_asset_ids=None):
    if not isinstance(raw_bg, dict):
        return {}
    out = {}
    asset_id = str(raw_bg.get("assetId") or "").strip().lower()
    if asset_id and is_valid_theme_id(asset_id):
        if valid_asset_ids is None or asset_id in valid_asset_ids:
            out["assetId"] = asset_id
    for key in ("scrimLight", "scrimDark"):
        if _is_safe_css_val(raw_bg.get(key)):
            out[key] = str(raw_bg.get(key)).strip()
    blur = raw_bg.get("blurPx")
    if isinstance(blur, (int, float)):
        out["blurPx"] = max(0, min(24, int(blur)))
    return out


def _sanitize_chart_mode_palette(raw_pal):
    if not isinstance(raw_pal, dict):
        return {}
    out = {}
    for key in ("primary", "secondary", "tertiary", "quaternary", "grid", "averageLine"):
        if _is_safe_css_val(raw_pal.get(key)):
            out[key] = str(raw_pal.get(key)).strip()
    if isinstance(raw_pal.get("glow"), bool):
        out["glow"] = raw_pal["glow"]
    ls = str(raw_pal.get("lineStyle") or "").strip().lower()
    if ls in _ALLOWED_CHART_LINE_STYLES:
        out["lineStyle"] = ls
    return out


def _sanitize_chart_palette(raw_cp):
    if not isinstance(raw_cp, dict):
        return None
    light = _sanitize_chart_mode_palette(raw_cp.get("light"))
    dark = _sanitize_chart_mode_palette(raw_cp.get("dark"))
    if not light and not dark:
        return None
    return {"light": light or dark, "dark": dark or light}


def sanitize_assets_map(raw_assets):
    """Sanea mapa de recursos gráficos embebidos: únicamente raster webp/jpeg/png en base64 (cero SVG/scripts)."""
    if not isinstance(raw_assets, dict):
        return {}
    clean = {}
    for k, v in raw_assets.items():
        if len(clean) >= MAX_PACK_ASSETS:
            break
        aid = str(k or "").strip().lower()
        if not is_valid_theme_id(aid):
            continue
        if not isinstance(v, str) or len(v) > MAX_SINGLE_ASSET_CHARS:
            continue
        val = v.strip()
        if _SAFE_RASTER_DATA_URI_RE.match(val):
            clean[aid] = val
    return clean


def sanitize_theme_definition(raw_theme, source="local", fallback_id=None, valid_asset_ids=None):
    """Valida y sanea estrictamente una definición JSON de tema independiente (Schema v1 y v2)."""
    if not isinstance(raw_theme, dict):
        return None
    theme_id = str(raw_theme.get("id") or fallback_id or "").strip().lower()
    if not is_valid_theme_id(theme_id):
        return None

    tokens_raw = raw_theme.get("tokens")
    if not isinstance(tokens_raw, dict):
        return None
    light_tokens = _sanitize_token_map(tokens_raw.get("light"))
    dark_tokens = _sanitize_token_map(tokens_raw.get("dark"))
    if not light_tokens and not dark_tokens:
        return None
    if not light_tokens:
        light_tokens = dict(dark_tokens)
    if not dark_tokens:
        dark_tokens = dict(light_tokens)

    bg_effect = _sanitize_background_effect(raw_theme.get("backgroundEffect"))
    layout = _sanitize_layout(raw_theme.get("layout"))
    typography = _sanitize_typography(raw_theme.get("typography"))
    backdrop = _sanitize_backdrop(raw_theme.get("backdrop"), valid_asset_ids=valid_asset_ids)
    chart_palette = _sanitize_chart_palette(raw_theme.get("chartPalette"))

    policy_raw = str(raw_theme.get("colorModePolicy") or "dual").strip().lower()
    color_mode_policy = policy_raw if policy_raw in _ALLOWED_COLOR_MODE_POLICIES else "dual"

    raw_tags = raw_theme.get("tags") if isinstance(raw_theme.get("tags"), list) else []
    tags = [str(t).strip().lower()[:24] for t in raw_tags if isinstance(t, str) and t.strip()][:8]

    preview_light = {
        "canvas": light_tokens.get("--bg-canvas", "#eef4eb"),
        "surface": light_tokens.get("--surface-bento", light_tokens.get("--bg-surface", "rgba(255,255,255,0.52)")),
        "accent": light_tokens.get("--accent", "#1e6b38"),
        "rain": (bg_effect.get("light") or {}).get("headColor", light_tokens.get("--accent", "#1e6b38")),
    }
    preview_dark = {
        "canvas": dark_tokens.get("--bg-canvas", "#061007"),
        "surface": dark_tokens.get("--surface-bento", dark_tokens.get("--bg-surface", "rgba(11,23,13,0.75)")),
        "accent": dark_tokens.get("--accent", "#c6f19d"),
        "rain": (bg_effect.get("dark") or {}).get("headColor", dark_tokens.get("--accent", "#c6f19d")),
    }

    native_light = _build_native_mode_palette(
        light_tokens,
        (chart_palette or {}).get("light") if chart_palette else None,
        layout["surfaceShape"],
        is_dark=False,
    )
    native_dark = _build_native_mode_palette(
        dark_tokens,
        (chart_palette or {}).get("dark") if chart_palette else None,
        layout["surfaceShape"],
        is_dark=True,
    )

    result = {
        "schema_version": 2,
        "id": theme_id,
        "version": str(raw_theme.get("version") or "1.0.0").strip()[:24],
        "author": str(raw_theme.get("author") or "Recursos Cockpit").strip()[:64],
        "source": source,
        "colorModePolicy": color_mode_policy,
        "name": _sanitize_localized_text(raw_theme.get("name"), fallback=theme_id),
        "description": _sanitize_localized_text(raw_theme.get("description"), fallback=""),
        "tags": tags,
        "has_animation": bg_effect.get("type") != "none",
        "layout": layout,
        "typography": typography,
        "backdrop": backdrop,
        "preview": {"light": preview_light, "dark": preview_dark},
        "native_palette": {"light": native_light, "dark": native_dark},
        "backgroundEffect": bg_effect,
        "tokens": {
            "light": light_tokens,
            "dark": dark_tokens,
        },
    }
    if chart_palette:
        result["chartPalette"] = chart_palette
    return result


def _read_json_file(path):
    try:
        if not os.path.isfile(path):
            return None
        with open(path, "r", encoding="utf-8") as fp:
            return json.load(fp)
    except Exception:
        return None


def _write_json_atomic(path, data):
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _write_bytes_atomic(path, raw_bytes):
    tmp = f"{path}.tmp"
    with open(tmp, "wb") as fp:
        fp.write(raw_bytes)
    os.replace(tmp, path)


def safe_decompress_pack_bytes(gz_bytes):
    """Descomprime un paquete .rcpack.gz con protección estricta contra bombas gzip."""
    if not isinstance(gz_bytes, (bytes, bytearray)):
        return None
    if len(gz_bytes) == 0 or len(gz_bytes) > MAX_COMPRESSED_PACK_BYTES:
        return None
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(gz_bytes), mode="rb") as gz:
            chunks = []
            total = 0
            while True:
                chunk = gz.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_DECOMPRESSED_PACK_BYTES:
                    return None
                chunks.append(chunk)
            raw_json = b"".join(chunks)
        parsed = json.loads(raw_json.decode("utf-8"))
        if not isinstance(parsed, dict):
            return None
        return parsed
    except Exception:
        return None


def _parse_pack_dict(raw_pack, source="local"):
    """Valida y sanea un paquete único de temas completo (assets + themes + metadatos)."""
    if not isinstance(raw_pack, dict):
        return None
    assets = sanitize_assets_map(raw_pack.get("assets"))
    valid_asset_ids = set(assets.keys())
    raw_themes = raw_pack.get("themes")
    if not isinstance(raw_themes, list) or not raw_themes:
        return None

    themes = {}
    ordered_ids = []
    for item in raw_themes:
        sanitized = sanitize_theme_definition(item, source=source, valid_asset_ids=valid_asset_ids)
        if sanitized:
            tid = sanitized["id"]
            if tid not in themes:
                ordered_ids.append(tid)
            themes[tid] = sanitized

    if not themes:
        return None

    cand_def = str(raw_pack.get("default_theme") or "alethia-matrix").strip().lower()
    default_theme = cand_def if cand_def in themes else ordered_ids[0]
    return {
        "pack_version": str(raw_pack.get("pack_version") or "2.0.0").strip()[:24],
        "pack_sha256": str(raw_pack.get("pack_sha256") or "").strip()[:64],
        "generated_at": int(raw_pack.get("generated_at") or 0) if isinstance(raw_pack.get("generated_at"), (int, float)) else None,
        "default_theme": default_theme,
        "ordered_ids": ordered_ids,
        "assets": assets,
        "themes": themes,
    }


def _load_pack_from_file(pack_path, source="local"):
    try:
        if not os.path.isfile(pack_path):
            return None
        size = os.path.getsize(pack_path)
        if size <= 0 or size > MAX_COMPRESSED_PACK_BYTES:
            return None
        with open(pack_path, "rb") as fp:
            gz_bytes = fp.read(MAX_COMPRESSED_PACK_BYTES + 1)
        parsed = safe_decompress_pack_bytes(gz_bytes)
        if not parsed:
            return None
        return _parse_pack_dict(parsed, source=source)
    except Exception:
        return None


def _load_legacy_directory_catalog(themes_dir, source="local"):
    """Fallback de compatibilidad para archivos JSON individuales sueltos."""
    manifest = _read_json_file(os.path.join(themes_dir, "themes.json"))
    default_theme = "alethia-matrix"
    themes = {}

    if isinstance(manifest, dict):
        cand_def = str(manifest.get("default_theme") or "").strip().lower()
        if is_valid_theme_id(cand_def):
            default_theme = cand_def
        entries = manifest.get("themes") if isinstance(manifest.get("themes"), list) else []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            tid = str(entry.get("id") or "").strip().lower()
            tfile = str(entry.get("file") or "").strip()
            if not is_valid_theme_id(tid) or not _SAFE_FILE_RE.match(tfile):
                continue
            raw_theme = _read_json_file(os.path.join(themes_dir, tfile))
            sanitized = sanitize_theme_definition(raw_theme, source=source, fallback_id=tid)
            if sanitized:
                themes[tid] = sanitized

    if os.path.isdir(themes_dir):
        try:
            for fname in sorted(os.listdir(themes_dir)):
                if fname == "themes.json" or not _SAFE_FILE_RE.match(fname):
                    continue
                if fname.endswith(".meta.json"):
                    continue
                raw_theme = _read_json_file(os.path.join(themes_dir, fname))
                sanitized = sanitize_theme_definition(raw_theme, source=source)
                if sanitized and sanitized["id"] not in themes:
                    themes[sanitized["id"]] = sanitized
        except Exception:
            pass

    return default_theme, themes


def _fetch_remote_bytes(url, etag=None, timeout=8.0, max_bytes=MAX_COMPRESSED_PACK_BYTES):
    if not is_allowed_github_url(url):
        return 403, None, ""
    headers = {
        "User-Agent": "Recursos-Cockpit-Themes-OTA",
        "Accept": "application/octet-stream, application/gzip, application/json",
    }
    if etag:
        headers["If-None-Match"] = etag
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            final_url = resp.geturl()
            if not is_allowed_github_url(final_url):
                return 403, None, ""
            raw = resp.read(max_bytes + 1)
            if len(raw) > max_bytes:
                return 413, None, ""
            new_etag = resp.headers.get("ETag") or ""
            return 200, raw, new_etag
    except urllib.error.HTTPError as he:
        try:
            if he.code == 304:
                return 304, None, etag or ""
            return he.code, None, ""
        finally:
            try:
                he.close()
            except Exception:
                pass
    except Exception:
        return 0, None, ""


MAX_SINGLE_THEME_JSON_BYTES = 512 * 1024


def _parse_theme_semver(ver_str):
    parts = re.findall(r"\d+", str(ver_str or ""))
    nums = [int(p) for p in parts[:3]]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def _get_ota_loose_themes_dir():
    loose_dir = os.path.join(_get_ota_themes_cache_dir(), "loose")
    os.makedirs(loose_dir, exist_ok=True)
    return loose_dir


def _sync_loose_themes_from_manifest(pack_themes, valid_asset_ids, meta, force=False, timeout=8.0):
    """
    Fase B (híbrida): consulta themes/themes.json en GitHub y descarga los JSON
    individuales nuevos o con versión superior a la del paquete compilado.
    """
    loose_dir = _get_ota_loose_themes_dir()
    manifest_url = f"{GITHUB_THEMES_BASE_URL}/themes.json"
    prev_etag = None if force else meta.get("manifest_etag")
    status, raw_bytes, new_etag = _fetch_remote_bytes(
        manifest_url,
        etag=prev_etag,
        timeout=timeout,
        max_bytes=MAX_SINGLE_THEME_JSON_BYTES,
    )
    if status == 304:
        return {
            "ok": True,
            "not_modified": True,
            "manifest_etag": prev_etag or "",
            "synced_ids": [],
        }
    if status != 200 or not raw_bytes:
        return {
            "ok": False,
            "status": status,
            "manifest_etag": meta.get("manifest_etag") or "",
            "synced_ids": [],
        }
    try:
        manifest = json.loads(raw_bytes.decode("utf-8"))
    except Exception:
        return {
            "ok": False,
            "status": 422,
            "manifest_etag": meta.get("manifest_etag") or "",
            "synced_ids": [],
        }
    if not isinstance(manifest, dict):
        return {
            "ok": False,
            "status": 422,
            "manifest_etag": meta.get("manifest_etag") or "",
            "synced_ids": [],
        }

    entries = manifest.get("themes") if isinstance(manifest.get("themes"), list) else []
    synced_ids = []
    manifest_entries_out = []
    keep_files = {"themes.json"}

    for entry in entries:
        if not isinstance(entry, dict):
            continue
        tid = str(entry.get("id") or "").strip().lower()
        tfile = str(entry.get("file") or f"{tid}.json").strip()
        tver = str(entry.get("version") or "").strip()
        if not is_valid_theme_id(tid) or not _SAFE_FILE_RE.match(tfile):
            continue

        # Confinar estrictamente al directorio loose/
        resolved_target = os.path.realpath(os.path.join(loose_dir, tfile))
        resolved_base = os.path.realpath(loose_dir)
        if not resolved_target.startswith(resolved_base + os.sep):
            continue

        pack_item = pack_themes.get(tid) if isinstance(pack_themes, dict) else None
        needs_download = False
        if pack_item is None:
            needs_download = True
        elif tver and _parse_theme_semver(tver) > _parse_theme_semver(pack_item.get("version")):
            needs_download = True

        if not needs_download:
            continue

        # Comprobar si ya existe en caché loose con la misma o superior versión (salvo force)
        if not force and os.path.isfile(resolved_target):
            cached_raw = _read_json_file(resolved_target)
            cached_san = sanitize_theme_definition(
                cached_raw, source="github", fallback_id=tid, valid_asset_ids=valid_asset_ids
            )
            if cached_san and (not tver or _parse_theme_semver(cached_san.get("version")) >= _parse_theme_semver(tver)):
                keep_files.add(tfile)
                manifest_entries_out.append({"id": tid, "file": tfile, "version": cached_san.get("version", tver or "1.0.0")})
                continue

        theme_url = f"{GITHUB_THEMES_BASE_URL}/{tfile}"
        t_status, t_bytes, _ = _fetch_remote_bytes(
            theme_url,
            etag=None,
            timeout=timeout,
            max_bytes=MAX_SINGLE_THEME_JSON_BYTES,
        )
        if t_status != 200 or not t_bytes:
            continue
        try:
            raw_theme = json.loads(t_bytes.decode("utf-8"))
        except Exception:
            continue
        sanitized = sanitize_theme_definition(
            raw_theme, source="github", fallback_id=tid, valid_asset_ids=valid_asset_ids
        )
        if not sanitized:
            continue
        # Confirmar versión real tras leer el JSON (por si themes.json no declaraba version)
        if pack_item is not None and _parse_theme_semver(sanitized.get("version")) <= _parse_theme_semver(pack_item.get("version")):
            continue
        try:
            _write_json_atomic(resolved_target, sanitized)
            keep_files.add(tfile)
            synced_ids.append(tid)
            manifest_entries_out.append({"id": tid, "file": tfile, "version": sanitized.get("version", "1.0.0")})
        except Exception:
            continue

    # Limpiar JSONs obsoletos en caché loose que ya están incorporados en el paquete o eliminados del índice
    try:
        for fname in os.listdir(loose_dir):
            if fname in keep_files:
                continue
            fpath = os.path.join(loose_dir, fname)
            if os.path.isfile(fpath) and fname.endswith(".json"):
                os.remove(fpath)
    except Exception:
        pass

    try:
        _write_json_atomic(
            os.path.join(loose_dir, "themes.json"),
            {
                "default_theme": str(manifest.get("default_theme") or "alethia-matrix").strip().lower(),
                "themes": manifest_entries_out,
                "synced_at": int(time.time()),
            },
        )
    except Exception:
        pass

    return {
        "ok": True,
        "not_modified": False,
        "manifest_etag": new_etag,
        "synced_ids": synced_ids,
    }


def sync_themes_from_github(base_dir=None, force=False, timeout=8.0):
    """
    Sincronización OTA híbrida desde GitHub:
      - Fase A: descarga atómica del paquete compilado `themes-pack.rcpack.gz` (temas + imágenes WebP).
      - Fase B: consulta `themes/themes.json` y descarga cualquier tema JSON individual nuevo o más reciente.
    Valida origen HTTPS, tamaño máximo, descompresión segura y saneamiento estricto sin tocar código ni versiones.
    """
    global _THEMES_OTA_LAST_TRY
    now = time.time()
    if not force and (now - _THEMES_OTA_LAST_TRY) < 60.0:
        return {"ok": True, "skipped": True, "source": "cache"}

    with _THEMES_OTA_SYNC_LOCK:
        if not force and (time.time() - _THEMES_OTA_LAST_TRY) < 60.0:
            return {"ok": True, "skipped": True, "source": "cache"}
        _THEMES_OTA_LAST_TRY = time.time()
        root = resolve_themes_base_dir(base_dir)
        cache_dir = _get_ota_themes_cache_dir()
        meta_path = os.path.join(cache_dir, "themes_ota.meta.json")
        meta = _read_json_file(meta_path) or {}
        prev_etag = None if force else meta.get("pack_etag")

        pack_url = f"{GITHUB_THEMES_BASE_URL}/{PACK_FILENAME}"
        status, gz_bytes, new_etag = _fetch_remote_bytes(
            pack_url,
            etag=prev_etag,
            timeout=timeout,
            max_bytes=MAX_COMPRESSED_PACK_BYTES,
        )

        pack_updated = False
        pack_not_modified = (status == 304)
        sanitized_pack = None

        if status == 200 and gz_bytes:
            parsed_raw = safe_decompress_pack_bytes(gz_bytes)
            sanitized_pack = _parse_pack_dict(parsed_raw, source="github") if parsed_raw else None
            if sanitized_pack:
                try:
                    _write_bytes_atomic(os.path.join(cache_dir, PACK_FILENAME), gz_bytes)
                    pack_updated = True
                except Exception:
                    return {"ok": False, "status": 500, "source": "local"}

        # Cargar el paquete activo para comparar versiones contra themes/themes.json
        active_pack = (
            sanitized_pack
            or _load_pack_from_file(os.path.join(cache_dir, PACK_FILENAME), source="github")
            or _load_pack_from_file(os.path.join(root, "themes", PACK_FILENAME), source="local")
        )
        pack_themes = (active_pack or {}).get("themes", {})
        valid_asset_ids = set(((active_pack or {}).get("assets") or {}).keys())

        # Fase B: sincronizar temas JSON individuales declarados en themes/themes.json
        loose_res = _sync_loose_themes_from_manifest(
            pack_themes=pack_themes,
            valid_asset_ids=valid_asset_ids,
            meta=meta,
            force=force,
            timeout=timeout,
        )

        any_github_ok = pack_updated or pack_not_modified or bool(loose_res.get("ok"))
        if not any_github_ok:
            return {"ok": False, "status": status or loose_res.get("status", 0), "source": "local"}

        now_ts = int(time.time())
        updated_meta = dict(meta)
        updated_meta["checked_at"] = now_ts
        if pack_updated and sanitized_pack:
            updated_meta["pack_etag"] = new_etag
            updated_meta["pack_version"] = sanitized_pack["pack_version"]
            updated_meta["pack_sha256"] = sanitized_pack["pack_sha256"] or hashlib.sha256(gz_bytes).hexdigest()
            updated_meta["themes_count"] = len(sanitized_pack["themes"])
            updated_meta["assets_count"] = len(sanitized_pack["assets"])
            updated_meta["source_url"] = pack_url
            updated_meta["synced_at"] = now_ts
        if loose_res.get("ok"):
            if loose_res.get("manifest_etag"):
                updated_meta["manifest_etag"] = loose_res["manifest_etag"]
            if loose_res.get("synced_ids"):
                updated_meta["loose_synced_ids"] = loose_res["synced_ids"]
                updated_meta["synced_at"] = now_ts
        elif "synced_at" not in updated_meta:
            updated_meta["synced_at"] = now_ts

        try:
            _write_json_atomic(meta_path, updated_meta)
        except Exception:
            pass

        loose_ids = list(loose_res.get("synced_ids") or [])
        all_ids = list((active_pack or {}).get("ordered_ids") or [])
        for tid in loose_ids:
            if tid not in all_ids:
                all_ids.append(tid)

        return {
            "ok": True,
            "not_modified": bool(pack_not_modified and loose_res.get("not_modified") and not loose_ids),
            "source": "github",
            "pack_updated": pack_updated,
            "pack_version": (active_pack or {}).get("pack_version", "2.0.0"),
            "loose_synced_count": len(loose_ids),
            "loose_theme_ids": loose_ids,
            "synced_count": len(all_ids),
            "theme_ids": all_ids,
            "synced_at": updated_meta.get("synced_at") or now_ts,
        }


def start_background_themes_ota_sync(base_dir=None):
    """Lanza una sincronización OTA no bloqueante al arrancar el servidor."""
    global _THEMES_OTA_BG_STARTED
    with _THEMES_LOCK:
        if _THEMES_OTA_BG_STARTED:
            return
        _THEMES_OTA_BG_STARTED = True

    def _worker():
        try:
            sync_themes_from_github(base_dir=base_dir, force=False, timeout=6.0)
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True, name="themes-ota-sync").start()


def get_theme_pack_bytes(base_dir=None):
    """Devuelve los bytes del paquete único .rcpack.gz activo (OTA si válido y >= local, o local)."""
    root = resolve_themes_base_dir(base_dir)
    cache_pack = os.path.join(_get_ota_themes_cache_dir(), PACK_FILENAME)
    local_pack = os.path.join(root, "themes", PACK_FILENAME)
    candidates = []
    for cand_path, src in ((cache_pack, "github"), (local_pack, "local")):
        try:
            if os.path.isfile(cand_path) and 0 < os.path.getsize(cand_path) <= MAX_COMPRESSED_PACK_BYTES:
                meta = _load_pack_from_file(cand_path, source=src)
                ver = _parse_theme_semver((meta or {}).get("pack_version")) if meta else (0, 0, 0)
                candidates.append((ver, 1 if src == "local" else 0, cand_path))
        except Exception:
            continue
    candidates.sort(key=lambda it: (it[0], it[1]), reverse=True)
    for _ver, _prio, cand_path in candidates:
        try:
            with open(cand_path, "rb") as fp:
                return fp.read()
        except Exception:
            continue
    return None


def get_themes_catalog_payload(base_dir=None):
    """
    Devuelve el catálogo unificado Schema v2 combinando:
      1. Paquete local `themes/themes-pack.rcpack.gz`
      2. Paquete OTA descargado desde GitHub
      3. Temas JSON individuales nuevos o más recientes desde `themes/themes.json` (local y OTA)
    """
    root = resolve_themes_base_dir(base_dir)
    local_dir = os.path.join(root, "themes")
    cache_dir = _get_ota_themes_cache_dir()
    ota_loose_dir = os.path.join(cache_dir, "loose")

    local_pack = _load_pack_from_file(os.path.join(local_dir, PACK_FILENAME), source="local")
    ota_pack = _load_pack_from_file(os.path.join(cache_dir, PACK_FILENAME), source="github")
    meta = _read_json_file(os.path.join(cache_dir, "themes_ota.meta.json")) or {}

    merged_themes = {}
    merged_assets = {}
    ordered_ids = []

    def _merge_theme_if_newer(tid, tdef):
        existing = merged_themes.get(tid)
        if existing is None or _parse_theme_semver(tdef.get("version")) > _parse_theme_semver(existing.get("version")):
            merged_themes[tid] = tdef
            if tid not in ordered_ids:
                ordered_ids.append(tid)

    if local_pack:
        merged_assets.update(local_pack["assets"])
        for tid in local_pack["ordered_ids"]:
            merged_themes[tid] = local_pack["themes"][tid]
            ordered_ids.append(tid)

    # Mezclar JSONs locales sueltos de themes/themes.json si son nuevos o más recientes que el paquete
    _, local_loose = _load_legacy_directory_catalog(local_dir, source="local")
    for tid, tdef in local_loose.items():
        _merge_theme_if_newer(tid, tdef)

    if ota_pack:
        for ak, av in (ota_pack.get("assets") or {}).items():
            if ak not in merged_assets:
                merged_assets[ak] = av
        for tid in ota_pack["ordered_ids"]:
            _merge_theme_if_newer(tid, ota_pack["themes"][tid])

    # Mezclar JSONs OTA sueltos sincronizados desde themes/themes.json en GitHub
    ota_loose_count = 0
    if os.path.isdir(ota_loose_dir):
        _, ota_loose = _load_legacy_directory_catalog(ota_loose_dir, source="github")
        for tid, tdef in ota_loose.items():
            prev = merged_themes.get(tid)
            if prev is None or _parse_theme_semver(tdef.get("version")) > _parse_theme_semver(prev.get("version")):
                merged_themes[tid] = tdef
                if tid not in ordered_ids:
                    ordered_ids.append(tid)
                ota_loose_count += 1

    active_pack = ota_pack or local_pack
    default_theme = (
        active_pack["default_theme"]
        if active_pack and active_pack["default_theme"] in merged_themes
        else ("alethia-matrix" if "alethia-matrix" in merged_themes else (ordered_ids[0] if ordered_ids else "alethia-matrix"))
    )

    ordered = []
    if default_theme in merged_themes:
        ordered.append(merged_themes[default_theme])
    for tid in ordered_ids:
        if tid != default_theme and tid in merged_themes:
            ordered.append(merged_themes[tid])

    return {
        "ok": True,
        "schema_version": 2,
        "pack_version": (active_pack or {}).get("pack_version", "2.0.0"),
        "pack_file": PACK_FILENAME,
        "pack_sha256": (active_pack or {}).get("pack_sha256", ""),
        "default_theme": default_theme,
        "default_interface": DEFAULT_INTERFACE_ID,
        "source": "github" if (ota_pack or ota_loose_count > 0) else "local",
        "synced_at": meta.get("synced_at") or None,
        "loose_themes_count": ota_loose_count,
        "github_base_url": GITHUB_THEMES_BASE_URL,
        "interfaces": get_interfaces_catalog(),
        "assets": merged_assets,
        "themes": ordered,
    }


def get_single_theme_payload(theme_id, base_dir=None):
    """Devuelve un único tema saneado por su ID."""
    clean_id = str(theme_id or "").strip().lower()
    if clean_id.endswith(".json"):
        clean_id = clean_id[:-5]
    if not is_valid_theme_id(clean_id):
        return None
    catalog = get_themes_catalog_payload(base_dir=base_dir)
    for item in catalog.get("themes", []):
        if item.get("id") == clean_id:
            return item
    return None
