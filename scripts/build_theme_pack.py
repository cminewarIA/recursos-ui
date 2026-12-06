#!/usr/bin/env python3
"""
Compilador reproducible del paquete único de temas OTA para Recursos Cockpit.

Genera un único archivo compacto y autosuficiente:
  ./themes/themes-pack.rcpack.gz

Contiene:
  - Manifiesto y metadatos del paquete (pack_version, schema_version=2, pack_sha256)
  - Las 9 definiciones completas de temas (Alethia Matrix v1.1.0, Navidad Escarcha,
    Cyberpunk 2077, GTA III, GTA: Vice City, GTA: San Andreas, GTA IV, GTA V y GTA VI)
  - Reglas declarativas de reubicación espacial de menús, geometría de paneles,
    tipografías, efectos animados de fondo y paletas de gráficas
  - Las 8 ilustraciones temáticas optimizadas en WebP/JPEG embebidas como Data URIs

También actualiza ./themes/alethia-matrix.json (fallback ligero embebido en bundle)
y ./themes/themes.json (manifiesto ligero de compatibilidad) sin tocar nunca
./VERSION, ./UBUNTU_VERSION ni ./ANDROID_VERSION.
"""

import base64
import glob
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
THEMES_DIR = os.path.join(BASE_DIR, "themes")
IMAGES_DIR = os.path.join(BASE_DIR, "src", "assets", "images")
PACK_FILENAME = "themes-pack.rcpack.gz"
PACK_VERSION = "2.1.0"

ASSET_GLOBS = {
    "bg-navidad": "theme_bg_navidad_*.jpg",
    "bg-cyberpunk": "theme_bg_cyberpunk_*.jpg",
    "bg-gta-iii": "theme_bg_gta_iii_*.jpg",
    "bg-gta-vice-city": "theme_bg_gta_vice_city_*.jpg",
    "bg-gta-san-andreas": "theme_bg_gta_san_andreas_*.jpg",
    "bg-gta-iv": "theme_bg_gta_iv_*.jpg",
    "bg-gta-v": "theme_bg_gta_v_*.jpg",
    "bg-gta-vi": "theme_bg_gta_vi_*.jpg",
}


def encode_optimized_backdrop(src_path: str, max_width: int = 1280) -> tuple[str, int, str]:
    """Comprime y redimensiona una ilustración a WebP (o JPEG fallback) y devuelve (data_uri, bytes, mime)."""
    convert_bin = shutil.which("convert") or shutil.which("magick")
    ffmpeg_bin = shutil.which("ffmpeg")

    with tempfile.TemporaryDirectory(prefix="rcpack_img_") as tmpdir:
        webp_out = os.path.join(tmpdir, "out.webp")
        jpg_out = os.path.join(tmpdir, "out.jpg")

        # 1. Preferir WebP con ImageMagick o ffmpeg para tamaño mínimo y gran nitidez
        if convert_bin:
            res = subprocess.run(
                [
                    convert_bin,
                    src_path,
                    "-resize",
                    f"{max_width}x>",
                    "-strip",
                    "-quality",
                    "78",
                    webp_out,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=30,
            )
            if res.returncode == 0 and os.path.isfile(webp_out) and os.path.getsize(webp_out) > 4096:
                with open(webp_out, "rb") as _fp:
                    raw = _fp.read()
                b64 = base64.b64encode(raw).decode("ascii")
                return f"data:image/webp;base64,{b64}", len(raw), "image/webp"

        if ffmpeg_bin:
            res = subprocess.run(
                [
                    ffmpeg_bin,
                    "-y",
                    "-i",
                    src_path,
                    "-vf",
                    f"scale='min({max_width},iw)':-2",
                    "-c:v",
                    "libwebp",
                    "-quality",
                    "76",
                    webp_out,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=30,
            )
            if res.returncode == 0 and os.path.isfile(webp_out) and os.path.getsize(webp_out) > 4096:
                with open(webp_out, "rb") as _fp:
                    raw = _fp.read()
                b64 = base64.b64encode(raw).decode("ascii")
                return f"data:image/webp;base64,{b64}", len(raw), "image/webp"

        # 2. Fallback JPEG optimizado
        if convert_bin:
            res = subprocess.run(
                [
                    convert_bin,
                    src_path,
                    "-resize",
                    f"{max_width}x>",
                    "-strip",
                    "-interlace",
                    "Plane",
                    "-quality",
                    "76",
                    jpg_out,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                timeout=30,
            )
            if res.returncode == 0 and os.path.isfile(jpg_out) and os.path.getsize(jpg_out) > 4096:
                with open(jpg_out, "rb") as _fp:
                    raw = _fp.read()
                b64 = base64.b64encode(raw).decode("ascii")
                return f"data:image/jpeg;base64,{b64}", len(raw), "image/jpeg"

        # 3. Último recurso: archivo original directo
        with open(src_path, "rb") as _fp:
            raw = _fp.read()
        b64 = base64.b64encode(raw).decode("ascii")
        return f"data:image/jpeg;base64,{b64}", len(raw), "image/jpeg"


def collect_assets() -> dict[str, str]:
    assets: dict[str, str] = {}
    for asset_id, pattern in ASSET_GLOBS.items():
        matches = sorted(glob.glob(os.path.join(IMAGES_DIR, pattern)))
        if not matches:
            raise FileNotFoundError(f"Falta ilustración fuente para {asset_id} ({pattern}) en {IMAGES_DIR}")
        src = matches[-1]
        data_uri, size_bytes, mime = encode_optimized_backdrop(src)
        assets[asset_id] = data_uri
        print(f"  [asset] {asset_id:20s} <- {os.path.basename(src)} ({size_bytes // 1024} KB, {mime})")
    return assets


def build_theme_definitions() -> list[dict]:
    """Devuelve las 9 definiciones completas de temas Schema v2."""
    return [
        # 1. ALETHIA MATRIX v1.1.0 (Mayor transparencia en modo claro)
        {
            "schema_version": 2,
            "id": "alethia-matrix",
            "version": "1.1.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "dual",
            "name": {
                "es": "Alethia Matrix",
                "en": "Alethia Matrix",
                "fr": "Alethia Matrix",
                "de": "Alethia Matrix",
                "it": "Alethia Matrix",
                "pt": "Alethia Matrix",
            },
            "description": {
                "es": "Estética botánica con lluvia de terminal alimentada por métricas reales y paneles claros de mayor transparencia para apreciar el fondo animado con gran luminosidad.",
                "en": "Botanical aesthetic with live telemetry rain and enhanced light-mode panel translucency so the animated background shines through clearly.",
                "fr": "Esthétique botanique avec pluie de télémétrie en direct et panneaux translucides éclaircis en mode clair.",
                "de": "Botanische Ästhetik mit Live-Telemetrie-Regen und erhöhter Panel-Transparenz im hellen Modus.",
                "it": "Estetica botanica con pioggia di telemetria live e pannelli chiari più trasparenti per valorizzare lo sfondo animato.",
                "pt": "Estética botânica com chuva de telemetria real e painéis claros mais translúcidos para realçar o fundo animado.",
            },
            "tags": ["matrix", "telemetry", "botanical", "translucent"],
            "layout": {
                "navPosition": "bottom-dock",
                "surfaceShape": "rounded",
                "headerStyle": "editorial",
            },
            "typography": {
                "displayFont": "'Geist', 'Inter', system-ui, sans-serif",
                "bodyFont": "'Geist', 'Inter', system-ui, sans-serif",
                "monoFont": "'Geist Mono', ui-monospace, SFMono-Regular, Menlo, monospace",
            },
            "backdrop": {
                "assetId": "",
                "scrimLight": "rgba(234, 244, 230, 0.0)",
                "scrimDark": "rgba(6, 16, 7, 0.0)",
                "blurPx": 0,
            },
            "chartPalette": {
                "light": {
                    "primary": "#1e6b38",
                    "secondary": "#0e7490",
                    "tertiary": "#d97706",
                    "quaternary": "#6366f1",
                    "grid": "rgba(15, 31, 16, 0.09)",
                    "averageLine": "rgba(30, 107, 56, 0.34)",
                    "glow": False,
                    "lineStyle": "smooth",
                },
                "dark": {
                    "primary": "#c6f19d",
                    "secondary": "#5eead4",
                    "tertiary": "#fbbf24",
                    "quaternary": "#a5b4fc",
                    "grid": "rgba(198, 241, 157, 0.11)",
                    "averageLine": "rgba(198, 241, 157, 0.36)",
                    "glow": False,
                    "lineStyle": "smooth",
                },
            },
            "backgroundEffect": {
                "type": "matrix-telemetry",
                "fps": 28,
                "columnSpacingPx": 22,
                "fontSizePx": 13,
                "light": {
                    "baseFill": "#edf6e9",
                    "fadeAlpha": 0.12,
                    "trailColor": "rgba(26, 146, 70, 0.48)",
                    "midColor": "rgba(18, 122, 56, 0.74)",
                    "headColor": "rgba(10, 78, 36, 0.96)",
                    "glowColor": "rgba(34, 156, 78, 0.30)",
                    "speedMultiplier": 0.94,
                    "opacity": 0.96,
                },
                "dark": {
                    "baseFill": "#061007",
                    "fadeAlpha": 0.13,
                    "trailColor": "rgba(56, 178, 92, 0.42)",
                    "midColor": "rgba(114, 224, 132, 0.68)",
                    "headColor": "rgba(206, 252, 168, 0.96)",
                    "glowColor": "rgba(198, 241, 157, 0.38)",
                    "speedMultiplier": 1.0,
                    "opacity": 0.92,
                },
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#edf6e9",
                    "--bg-surface": "rgba(255, 255, 255, 0.50)",
                    "--bg-surface-solid": "#ffffff",
                    "--bg-subtle": "rgba(244, 251, 241, 0.44)",
                    "--bg-hover": "rgba(224, 242, 218, 0.62)",
                    "--surface-topbar": "rgba(255, 255, 255, 0.52)",
                    "--surface-bento": "rgba(255, 255, 255, 0.50)",
                    "--surface-subtile": "rgba(244, 251, 241, 0.44)",
                    "--surface-segmented": "rgba(255, 255, 255, 0.50)",
                    "--surface-dock": "rgba(255, 255, 255, 0.58)",
                    "--surface-hero-bg": "rgba(249, 254, 246, 0.46)",
                    "--surface-hero-grad-a": "rgba(198, 241, 157, 0.24)",
                    "--surface-hero-grad-b": "rgba(30, 107, 56, 0.07)",
                    "--surface-hero-dot": "rgba(30, 107, 56, 0.08)",
                    "--surface-blur": "9px",
                    "--border-hairline": "rgba(20, 82, 42, 0.18)",
                    "--border-strong": "rgba(20, 82, 42, 0.32)",
                    "--text-primary": "#081709",
                    "--text-secondary": "#1d3521",
                    "--text-muted": "#39523d",
                    "--accent": "#1e6b38",
                    "--accent-blue": "#1e6b38",
                    "--accent-sky": "#0e7490",
                    "--ok": "#15803d",
                    "--warn": "#b45309",
                    "--danger": "#b91c1c",
                    "--violet": "#4f46e5",
                    "--panel-radius": "18px",
                },
                "dark": {
                    "--bg-canvas": "#061007",
                    "--bg-surface": "rgba(11, 23, 13, 0.75)",
                    "--bg-surface-solid": "#0e1d10",
                    "--bg-subtle": "rgba(18, 36, 21, 0.66)",
                    "--bg-hover": "rgba(27, 51, 30, 0.78)",
                    "--surface-topbar": "rgba(10, 22, 12, 0.74)",
                    "--surface-bento": "rgba(11, 23, 13, 0.75)",
                    "--surface-subtile": "rgba(18, 36, 21, 0.66)",
                    "--surface-segmented": "rgba(11, 23, 13, 0.75)",
                    "--surface-dock": "rgba(9, 20, 11, 0.80)",
                    "--surface-hero-bg": "rgba(10, 21, 12, 0.72)",
                    "--surface-hero-grad-a": "rgba(198, 241, 157, 0.14)",
                    "--surface-hero-grad-b": "rgba(56, 168, 86, 0.12)",
                    "--surface-hero-dot": "rgba(198, 241, 157, 0.10)",
                    "--surface-blur": "14px",
                    "--border-hairline": "rgba(198, 241, 157, 0.16)",
                    "--border-strong": "rgba(198, 241, 157, 0.30)",
                    "--text-primary": "#f4f7f2",
                    "--text-secondary": "#cad7c8",
                    "--text-muted": "#8fa391",
                    "--accent": "#c6f19d",
                    "--accent-blue": "#c6f19d",
                    "--accent-sky": "#5eead4",
                    "--ok": "#86efac",
                    "--warn": "#fbbf24",
                    "--danger": "#fb7185",
                    "--violet": "#a5b4fc",
                    "--panel-radius": "18px",
                },
            },
        },
        # 2. NAVIDAD · ESCARCHA INVERNAL (Modo Claro y Oscuro)
        {
            "schema_version": 2,
            "id": "navidad-escarcha",
            "version": "1.0.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "dual",
            "name": {
                "es": "Navidad · Escarcha Invernal",
                "en": "Christmas · Winter Frost",
                "fr": "Noël · Givre Hivernal",
                "de": "Weihnachten · Winterfrost",
                "it": "Natale · Brina Invernale",
                "pt": "Natal · Geada de Inverno",
            },
            "description": {
                "es": "Estética navideña e invernal con paneles de hielo escarchado, nieve cayendo en profundidad sobre aurora alpina y gráficas en rojo acebo, pino boreal y dorado.",
                "en": "Complete winter Christmas transformation with crystalline frosted-ice panels, multi-depth falling snow, alpine aurora backdrop, and festive holly-pine-gold charts.",
                "fr": "Transformation hivernale et festive avec panneaux givrés, neige animée en profondeur et graphiques aux tons houx, sapin et or.",
                "de": "Winterliche Weihnachtsgestaltung mit vereisten Frost-Panels, fallendem Schnee in mehreren Ebenen und festlichen Diagrammfarben.",
                "it": "Estetica natalizia invernale con pannelli effetto ghiaccio/brina, neve animata sullo sfondo e grafici in rosso agrifoglio, pino e oro.",
                "pt": "Estética natalina de inverno com painéis de gelo fosco, neve caindo em camadas e gráficos em vermelho azevinho, pinheiro e dourado.",
            },
            "tags": ["christmas", "winter", "frost", "snow", "dual"],
            "layout": {
                "navPosition": "bottom-dock",
                "surfaceShape": "frosted",
                "headerStyle": "editorial",
            },
            "typography": {
                "displayFont": "'Playfair Display', Georgia, serif",
                "bodyFont": "'Plus Jakarta Sans', system-ui, sans-serif",
                "monoFont": "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace",
                "googleFontsFamily": "Playfair+Display:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700",
            },
            "backdrop": {
                "assetId": "bg-navidad",
                "scrimLight": "rgba(232, 245, 255, 0.40)",
                "scrimDark": "rgba(6, 17, 32, 0.56)",
                "blurPx": 1,
            },
            "chartPalette": {
                "light": {
                    "primary": "#c81e32",
                    "secondary": "#146c43",
                    "tertiary": "#0284c7",
                    "quaternary": "#d97706",
                    "grid": "rgba(14, 72, 118, 0.13)",
                    "averageLine": "rgba(200, 30, 50, 0.42)",
                    "glow": True,
                    "lineStyle": "smooth",
                },
                "dark": {
                    "primary": "#ff6b7d",
                    "secondary": "#4ade80",
                    "tertiary": "#7dd3fc",
                    "quaternary": "#fcd34d",
                    "grid": "rgba(186, 230, 253, 0.14)",
                    "averageLine": "rgba(252, 211, 77, 0.45)",
                    "glow": True,
                    "lineStyle": "smooth",
                },
            },
            "backgroundEffect": {
                "type": "snowfall",
                "fps": 30,
                "light": {
                    "headColor": "rgba(255, 255, 255, 0.96)",
                    "midColor": "rgba(219, 241, 255, 0.85)",
                    "glowColor": "rgba(125, 211, 252, 0.45)",
                    "speedMultiplier": 0.9,
                    "opacity": 0.92,
                },
                "dark": {
                    "headColor": "rgba(248, 252, 255, 0.95)",
                    "midColor": "rgba(186, 230, 253, 0.78)",
                    "glowColor": "rgba(186, 230, 253, 0.52)",
                    "speedMultiplier": 1.0,
                    "opacity": 0.95,
                },
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#dceefb",
                    "--bg-surface": "rgba(243, 250, 255, 0.64)",
                    "--bg-surface-solid": "#f4faff",
                    "--bg-subtle": "rgba(232, 245, 255, 0.56)",
                    "--bg-hover": "rgba(214, 237, 255, 0.72)",
                    "--surface-topbar": "rgba(244, 251, 255, 0.68)",
                    "--surface-bento": "rgba(243, 250, 255, 0.64)",
                    "--surface-subtile": "rgba(230, 244, 255, 0.56)",
                    "--surface-segmented": "rgba(243, 250, 255, 0.66)",
                    "--surface-dock": "rgba(244, 251, 255, 0.74)",
                    "--surface-hero-bg": "rgba(240, 249, 255, 0.62)",
                    "--surface-hero-grad-a": "rgba(125, 211, 252, 0.30)",
                    "--surface-hero-grad-b": "rgba(200, 30, 50, 0.12)",
                    "--surface-hero-dot": "rgba(14, 116, 144, 0.12)",
                    "--surface-blur": "16px",
                    "--border-hairline": "rgba(255, 255, 255, 0.72)",
                    "--border-strong": "rgba(125, 211, 252, 0.72)",
                    "--frost-highlight": "rgba(255, 255, 255, 0.85)",
                    "--text-primary": "#0c2238",
                    "--text-secondary": "#1e3d59",
                    "--text-muted": "#446582",
                    "--accent": "#c81e32",
                    "--accent-blue": "#0284c7",
                    "--accent-sky": "#0369a1",
                    "--ok": "#146c43",
                    "--warn": "#d97706",
                    "--danger": "#be123c",
                    "--violet": "#2563eb",
                    "--hud-accent-2": "#146c43",
                    "--hud-accent-3": "#d97706",
                    "--panel-radius": "20px",
                },
                "dark": {
                    "--bg-canvas": "#071426",
                    "--bg-surface": "rgba(12, 30, 52, 0.66)",
                    "--bg-surface-solid": "#0d2138",
                    "--bg-subtle": "rgba(18, 42, 70, 0.58)",
                    "--bg-hover": "rgba(28, 60, 96, 0.74)",
                    "--surface-topbar": "rgba(10, 27, 48, 0.72)",
                    "--surface-bento": "rgba(12, 30, 52, 0.66)",
                    "--surface-subtile": "rgba(18, 42, 70, 0.58)",
                    "--surface-segmented": "rgba(12, 30, 52, 0.68)",
                    "--surface-dock": "rgba(10, 26, 46, 0.78)",
                    "--surface-hero-bg": "rgba(11, 28, 50, 0.66)",
                    "--surface-hero-grad-a": "rgba(125, 211, 252, 0.22)",
                    "--surface-hero-grad-b": "rgba(255, 107, 125, 0.16)",
                    "--surface-hero-dot": "rgba(186, 230, 253, 0.14)",
                    "--surface-blur": "16px",
                    "--border-hairline": "rgba(186, 230, 253, 0.28)",
                    "--border-strong": "rgba(186, 230, 253, 0.52)",
                    "--frost-highlight": "rgba(224, 242, 254, 0.42)",
                    "--text-primary": "#f0f9ff",
                    "--text-secondary": "#bae6fd",
                    "--text-muted": "#7fb1d3",
                    "--accent": "#ff6b7d",
                    "--accent-blue": "#7dd3fc",
                    "--accent-sky": "#38bdf8",
                    "--ok": "#4ade80",
                    "--warn": "#fcd34d",
                    "--danger": "#fb7185",
                    "--violet": "#93c5fd",
                    "--hud-accent-2": "#4ade80",
                    "--hud-accent-3": "#fcd34d",
                    "--panel-radius": "20px",
                },
            },
        },
        # 3. CYBERPUNK 2077 · NIGHT CITY HUD (Menú lateral izquierdo HUD Netrunner)
        {
            "schema_version": 2,
            "id": "cyberpunk-2077",
            "version": "1.0.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "locked-dark",
            "name": {
                "es": "Cyberpunk 2077 · Night City HUD",
                "en": "Cyberpunk 2077 · Night City HUD",
                "fr": "Cyberpunk 2077 · Night City HUD",
                "de": "Cyberpunk 2077 · Night City HUD",
                "it": "Cyberpunk 2077 · Night City HUD",
                "pt": "Cyberpunk 2077 · Night City HUD",
            },
            "description": {
                "es": "Interfaz HUD Netrunner completa: navegación vertical fija a la izquierda, paneles biselados con cortes diagonales, amarillo cibernético #FCEE09, cian #00F0FF y gráficas neón.",
                "en": "Full Night City Netrunner HUD: fixed left tactical sidebar, beveled angled panels, cyber yellow #FCEE09, netrunner cyan #00F0FF, crimson trim, and neon telemetry charts.",
                "fr": "HUD Netrunner complet avec barre latérale gauche tactique, panneaux biseautés jaune cyber et cyan néon.",
                "de": "Komplettes Night-City-HUD mit fester linker Seitenleiste, abgeschrägten Panels und Neon-Telemetriediagrammen.",
                "it": "Interfaccia HUD Netrunner con menu verticale sinistro, pannelli smussati giallo cyber e grafici al neon.",
                "pt": "HUD Netrunner completo com menu lateral esquerdo fixo, painéis chanfrados amarelo cyber e gráficos neon.",
            },
            "tags": ["cyberpunk", "hud", "neon", "left-hud", "beveled"],
            "layout": {
                "navPosition": "left-hud",
                "surfaceShape": "beveled",
                "headerStyle": "hud-tactical",
            },
            "typography": {
                "displayFont": "'Rajdhani', 'Chakra Petch', sans-serif",
                "bodyFont": "'Chakra Petch', system-ui, sans-serif",
                "monoFont": "'Share Tech Mono', ui-monospace, monospace",
                "googleFontsFamily": "Rajdhani:wght@600;700&family=Chakra+Petch:wght@400;500;600;700&family=Share+Tech+Mono",
            },
            "backdrop": {
                "assetId": "bg-cyberpunk",
                "scrimLight": "rgba(8, 7, 16, 0.56)",
                "scrimDark": "rgba(8, 7, 16, 0.56)",
                "blurPx": 1,
            },
            "chartPalette": {
                "light": {
                    "primary": "#fcee09",
                    "secondary": "#00f0ff",
                    "tertiary": "#ff003c",
                    "quaternary": "#a855f7",
                    "grid": "rgba(0, 240, 255, 0.16)",
                    "averageLine": "rgba(252, 238, 9, 0.55)",
                    "glow": True,
                    "lineStyle": "neon",
                },
                "dark": {
                    "primary": "#fcee09",
                    "secondary": "#00f0ff",
                    "tertiary": "#ff003c",
                    "quaternary": "#a855f7",
                    "grid": "rgba(0, 240, 255, 0.16)",
                    "averageLine": "rgba(252, 238, 9, 0.55)",
                    "glow": True,
                    "lineStyle": "neon",
                },
            },
            "backgroundEffect": {
                "type": "cyber-grid",
                "fps": 26,
                "dark": {
                    "headColor": "rgba(252, 238, 9, 0.50)",
                    "midColor": "rgba(0, 240, 255, 0.24)",
                    "trailColor": "rgba(255, 0, 60, 0.18)",
                    "glowColor": "rgba(0, 240, 255, 0.35)",
                    "speedMultiplier": 1.0,
                    "opacity": 0.78,
                },
                "light": {
                    "headColor": "rgba(252, 238, 9, 0.50)",
                    "midColor": "rgba(0, 240, 255, 0.24)",
                    "trailColor": "rgba(255, 0, 60, 0.18)",
                    "glowColor": "rgba(0, 240, 255, 0.35)",
                    "speedMultiplier": 1.0,
                    "opacity": 0.78,
                },
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#090812",
                    "--bg-surface": "rgba(13, 12, 24, 0.74)",
                    "--bg-surface-solid": "#0d0c18",
                    "--bg-subtle": "rgba(20, 18, 36, 0.68)",
                    "--bg-hover": "rgba(252, 238, 9, 0.14)",
                    "--surface-topbar": "rgba(11, 10, 20, 0.80)",
                    "--surface-bento": "rgba(13, 12, 24, 0.74)",
                    "--surface-subtile": "rgba(20, 18, 36, 0.66)",
                    "--surface-segmented": "rgba(14, 12, 26, 0.78)",
                    "--surface-dock": "rgba(10, 9, 18, 0.86)",
                    "--surface-hero-bg": "rgba(14, 12, 26, 0.76)",
                    "--surface-hero-grad-a": "rgba(252, 238, 9, 0.16)",
                    "--surface-hero-grad-b": "rgba(255, 0, 60, 0.18)",
                    "--surface-hero-dot": "rgba(0, 240, 255, 0.16)",
                    "--surface-blur": "12px",
                    "--border-hairline": "rgba(252, 238, 9, 0.32)",
                    "--border-strong": "rgba(0, 240, 255, 0.68)",
                    "--text-primary": "#f8fafc",
                    "--text-secondary": "#d8e6f5",
                    "--text-muted": "#8da9c4",
                    "--accent": "#fcee09",
                    "--accent-blue": "#00f0ff",
                    "--accent-sky": "#00f0ff",
                    "--ok": "#00f0ff",
                    "--warn": "#fcee09",
                    "--danger": "#ff003c",
                    "--violet": "#c084fc",
                    "--hud-accent-2": "#00f0ff",
                    "--hud-accent-3": "#ff003c",
                    "--panel-radius": "2px",
                },
                "dark": {
                    "--bg-canvas": "#090812",
                    "--bg-surface": "rgba(13, 12, 24, 0.74)",
                    "--bg-surface-solid": "#0d0c18",
                    "--bg-subtle": "rgba(20, 18, 36, 0.68)",
                    "--bg-hover": "rgba(252, 238, 9, 0.14)",
                    "--surface-topbar": "rgba(11, 10, 20, 0.80)",
                    "--surface-bento": "rgba(13, 12, 24, 0.74)",
                    "--surface-subtile": "rgba(20, 18, 36, 0.66)",
                    "--surface-segmented": "rgba(14, 12, 26, 0.78)",
                    "--surface-dock": "rgba(10, 9, 18, 0.86)",
                    "--surface-hero-bg": "rgba(14, 12, 26, 0.76)",
                    "--surface-hero-grad-a": "rgba(252, 238, 9, 0.16)",
                    "--surface-hero-grad-b": "rgba(255, 0, 60, 0.18)",
                    "--surface-hero-dot": "rgba(0, 240, 255, 0.16)",
                    "--surface-blur": "12px",
                    "--border-hairline": "rgba(252, 238, 9, 0.32)",
                    "--border-strong": "rgba(0, 240, 255, 0.68)",
                    "--text-primary": "#f8fafc",
                    "--text-secondary": "#d8e6f5",
                    "--text-muted": "#8da9c4",
                    "--accent": "#fcee09",
                    "--accent-blue": "#00f0ff",
                    "--accent-sky": "#00f0ff",
                    "--ok": "#00f0ff",
                    "--warn": "#fcee09",
                    "--danger": "#ff003c",
                    "--violet": "#c084fc",
                    "--hud-accent-2": "#00f0ff",
                    "--hud-accent-3": "#ff003c",
                    "--panel-radius": "2px",
                },
            },
        },
        # 4. GTA III · LIBERTY CITY 2001 (Barra superior compacta HUD + lluvia nocturna)
        {
            "schema_version": 2,
            "id": "gta-iii",
            "version": "1.0.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "locked-dark",
            "name": {
                "es": "GTA III · Liberty City 2001",
                "en": "GTA III · Liberty City 2001",
                "fr": "GTA III · Liberty City 2001",
                "de": "GTA III · Liberty City 2001",
                "it": "GTA III · Liberty City 2001",
                "pt": "GTA III · Liberty City 2001",
            },
            "description": {
                "es": "Atmósfera noir lluviosa de Liberty City 2001: barra de navegación superior compacta, paneles rectos gris-asfalto, verde dólar clásico #4ADE80, azul policía y lluvia urbana.",
                "en": "2001 Liberty City rainy noir HUD: compact top navigation bar, sharp asphalt-dark panels, classic HUD dollar green #4ADE80, police blue, and subtle urban rain.",
                "fr": "Atmosphère noir pluvieuse de Liberty City 2001 avec barre supérieure compacte, vert dollar classique et pluie urbaine.",
                "de": "Düstere Liberty-City-2001-Atmosphäre mit kompakter oberer Navigationsleiste, klassischem HUD-Grün und Stadtregen.",
                "it": "Atmosfera noir piovosa di Liberty City 2001 con barra superiore compatta, verde dollaro classico e pioggia urbana.",
                "pt": "Atmosfera noir chuvosa de Liberty City 2001 com barra superior compacta, verde dólar clássico e chuva urbana.",
            },
            "tags": ["gta", "gta-iii", "noir", "top-bar", "rain"],
            "layout": {
                "navPosition": "top-bar",
                "surfaceShape": "sharp",
                "headerStyle": "classic-compact",
            },
            "typography": {
                "displayFont": "'Oswald', Impact, sans-serif",
                "bodyFont": "'Public Sans', system-ui, sans-serif",
                "monoFont": "'IBM Plex Mono', ui-monospace, monospace",
                "googleFontsFamily": "Oswald:wght@500;600;700&family=Public+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500;600;700",
            },
            "backdrop": {
                "assetId": "bg-gta-iii",
                "scrimLight": "rgba(8, 13, 18, 0.56)",
                "scrimDark": "rgba(8, 13, 18, 0.56)",
                "blurPx": 1,
            },
            "chartPalette": {
                "light": {
                    "primary": "#4ade80",
                    "secondary": "#60a5fa",
                    "tertiary": "#fbbf24",
                    "quaternary": "#f87171",
                    "grid": "rgba(148, 163, 184, 0.16)",
                    "averageLine": "rgba(74, 222, 128, 0.45)",
                    "glow": False,
                    "lineStyle": "crisp",
                },
                "dark": {
                    "primary": "#4ade80",
                    "secondary": "#60a5fa",
                    "tertiary": "#fbbf24",
                    "quaternary": "#f87171",
                    "grid": "rgba(148, 163, 184, 0.16)",
                    "averageLine": "rgba(74, 222, 128, 0.45)",
                    "glow": False,
                    "lineStyle": "crisp",
                },
            },
            "backgroundEffect": {
                "type": "urban-rain",
                "fps": 30,
                "dark": {
                    "headColor": "rgba(186, 212, 232, 0.34)",
                    "midColor": "rgba(120, 152, 178, 0.20)",
                    "speedMultiplier": 1.15,
                    "opacity": 0.72,
                },
                "light": {
                    "headColor": "rgba(186, 212, 232, 0.34)",
                    "midColor": "rgba(120, 152, 178, 0.20)",
                    "speedMultiplier": 1.15,
                    "opacity": 0.72,
                },
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#0a0f14",
                    "--bg-surface": "rgba(16, 22, 28, 0.76)",
                    "--bg-surface-solid": "#11181f",
                    "--bg-subtle": "rgba(24, 33, 42, 0.70)",
                    "--bg-hover": "rgba(74, 222, 128, 0.14)",
                    "--surface-topbar": "rgba(12, 17, 22, 0.84)",
                    "--surface-bento": "rgba(16, 22, 28, 0.76)",
                    "--surface-subtile": "rgba(24, 33, 42, 0.70)",
                    "--surface-segmented": "rgba(14, 20, 26, 0.80)",
                    "--surface-dock": "rgba(12, 17, 22, 0.88)",
                    "--surface-hero-bg": "rgba(14, 20, 26, 0.78)",
                    "--surface-hero-grad-a": "rgba(74, 222, 128, 0.14)",
                    "--surface-hero-grad-b": "rgba(96, 165, 250, 0.14)",
                    "--surface-hero-dot": "rgba(148, 163, 184, 0.12)",
                    "--surface-blur": "10px",
                    "--border-hairline": "rgba(148, 163, 184, 0.24)",
                    "--border-strong": "rgba(74, 222, 128, 0.50)",
                    "--text-primary": "#eef3f7",
                    "--text-secondary": "#c3d0dc",
                    "--text-muted": "#8396a8",
                    "--accent": "#4ade80",
                    "--accent-blue": "#60a5fa",
                    "--accent-sky": "#38bdf8",
                    "--ok": "#4ade80",
                    "--warn": "#fbbf24",
                    "--danger": "#f87171",
                    "--violet": "#818cf8",
                    "--hud-accent-2": "#60a5fa",
                    "--hud-accent-3": "#fbbf24",
                    "--panel-radius": "3px",
                },
                "dark": {
                    "--bg-canvas": "#0a0f14",
                    "--bg-surface": "rgba(16, 22, 28, 0.76)",
                    "--bg-surface-solid": "#11181f",
                    "--bg-subtle": "rgba(24, 33, 42, 0.70)",
                    "--bg-hover": "rgba(74, 222, 128, 0.14)",
                    "--surface-topbar": "rgba(12, 17, 22, 0.84)",
                    "--surface-bento": "rgba(16, 22, 28, 0.76)",
                    "--surface-subtile": "rgba(24, 33, 42, 0.70)",
                    "--surface-segmented": "rgba(14, 20, 26, 0.80)",
                    "--surface-dock": "rgba(12, 17, 22, 0.88)",
                    "--surface-hero-bg": "rgba(14, 20, 26, 0.78)",
                    "--surface-hero-grad-a": "rgba(74, 222, 128, 0.14)",
                    "--surface-hero-grad-b": "rgba(96, 165, 250, 0.14)",
                    "--surface-hero-dot": "rgba(148, 163, 184, 0.12)",
                    "--surface-blur": "10px",
                    "--border-hairline": "rgba(148, 163, 184, 0.24)",
                    "--border-strong": "rgba(74, 222, 128, 0.50)",
                    "--text-primary": "#eef3f7",
                    "--text-secondary": "#c3d0dc",
                    "--text-muted": "#8396a8",
                    "--accent": "#4ade80",
                    "--accent-blue": "#60a5fa",
                    "--accent-sky": "#38bdf8",
                    "--ok": "#4ade80",
                    "--warn": "#fbbf24",
                    "--danger": "#f87171",
                    "--violet": "#818cf8",
                    "--hud-accent-2": "#60a5fa",
                    "--hud-accent-3": "#fbbf24",
                    "--panel-radius": "3px",
                },
            },
        },
        # 5. GTA: VICE CITY · NEON 1986 (Raíl lateral derecho vertical neón)
        {
            "schema_version": 2,
            "id": "gta-vice-city",
            "version": "1.0.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "locked-dark",
            "name": {
                "es": "GTA: Vice City · Neon 1986",
                "en": "GTA: Vice City · Neon 1986",
                "fr": "GTA: Vice City · Néon 1986",
                "de": "GTA: Vice City · Neon 1986",
                "it": "GTA: Vice City · Neon 1986",
                "pt": "GTA: Vice City · Neon 1986",
            },
            "description": {
                "es": "Atardecer ochentero de Ocean Beach: raíl vertical de navegación a la derecha, paneles violeta medianoche con filo rosa neón #FF4FD8, turquesa #00E5FF y gráficas synthwave.",
                "en": "1986 Ocean Beach sunset HUD: vertical right-side neon rail menu, midnight-violet glass panels trimmed in hot pink #FF4FD8 and electric cyan #00E5FF.",
                "fr": "Ambiance Miami 1986 avec rail vertical droit néon, panneaux violet nuit, rose vif #FF4FD8 et cyan électrique.",
                "de": "1986er-Sonnenuntergangs-HUD mit vertikaler rechter Neon-Leiste, Mitternachtsviolett, Pink #FF4FD8 und Cyan.",
                "it": "Tramonto anni '80 a Vice City con barra verticale destra al neon, viola mezzanotte, rosa #FF4FD8 e turchese.",
                "pt": "Pôr do sol anos 80 de Vice City com menu vertical à direita em neon rosa #FF4FD8 e turquesa #00E5FF.",
            },
            "tags": ["gta", "vice-city", "80s", "neon", "right-rail"],
            "layout": {
                "navPosition": "right-rail",
                "surfaceShape": "rounded",
                "headerStyle": "editorial",
            },
            "typography": {
                "displayFont": "'Righteous', cursive, sans-serif",
                "bodyFont": "'Outfit', system-ui, sans-serif",
                "monoFont": "'JetBrains Mono', ui-monospace, monospace",
                "googleFontsFamily": "Righteous&family=Outfit:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700",
            },
            "backdrop": {
                "assetId": "bg-gta-vice-city",
                "scrimLight": "rgba(18, 7, 34, 0.48)",
                "scrimDark": "rgba(18, 7, 34, 0.48)",
                "blurPx": 1,
            },
            "chartPalette": {
                "light": {
                    "primary": "#ff4fd8",
                    "secondary": "#00e5ff",
                    "tertiary": "#fbbf24",
                    "quaternary": "#c084fc",
                    "grid": "rgba(255, 79, 216, 0.16)",
                    "averageLine": "rgba(0, 229, 255, 0.48)",
                    "glow": True,
                    "lineStyle": "neon",
                },
                "dark": {
                    "primary": "#ff4fd8",
                    "secondary": "#00e5ff",
                    "tertiary": "#fbbf24",
                    "quaternary": "#c084fc",
                    "grid": "rgba(255, 79, 216, 0.16)",
                    "averageLine": "rgba(0, 229, 255, 0.48)",
                    "glow": True,
                    "lineStyle": "neon",
                },
            },
            "backgroundEffect": {
                "type": "none",
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#140826",
                    "--bg-surface": "rgba(28, 12, 50, 0.72)",
                    "--bg-surface-solid": "#1b0c31",
                    "--bg-subtle": "rgba(42, 18, 72, 0.64)",
                    "--bg-hover": "rgba(255, 79, 216, 0.18)",
                    "--surface-topbar": "rgba(24, 10, 44, 0.78)",
                    "--surface-bento": "rgba(28, 12, 50, 0.72)",
                    "--surface-subtile": "rgba(42, 18, 72, 0.64)",
                    "--surface-segmented": "rgba(26, 11, 48, 0.76)",
                    "--surface-dock": "rgba(22, 9, 42, 0.84)",
                    "--surface-hero-bg": "rgba(30, 12, 54, 0.72)",
                    "--surface-hero-grad-a": "rgba(255, 79, 216, 0.24)",
                    "--surface-hero-grad-b": "rgba(0, 229, 255, 0.18)",
                    "--surface-hero-dot": "rgba(255, 79, 216, 0.16)",
                    "--surface-blur": "14px",
                    "--border-hairline": "rgba(255, 79, 216, 0.30)",
                    "--border-strong": "rgba(0, 229, 255, 0.56)",
                    "--text-primary": "#fff5fd",
                    "--text-secondary": "#f1d2f7",
                    "--text-muted": "#c393d4",
                    "--accent": "#ff4fd8",
                    "--accent-blue": "#00e5ff",
                    "--accent-sky": "#00e5ff",
                    "--ok": "#00e5ff",
                    "--warn": "#fbbf24",
                    "--danger": "#ff3b7f",
                    "--violet": "#c084fc",
                    "--hud-accent-2": "#00e5ff",
                    "--hud-accent-3": "#fbbf24",
                    "--panel-radius": "16px",
                },
                "dark": {
                    "--bg-canvas": "#140826",
                    "--bg-surface": "rgba(28, 12, 50, 0.72)",
                    "--bg-surface-solid": "#1b0c31",
                    "--bg-subtle": "rgba(42, 18, 72, 0.64)",
                    "--bg-hover": "rgba(255, 79, 216, 0.18)",
                    "--surface-topbar": "rgba(24, 10, 44, 0.78)",
                    "--surface-bento": "rgba(28, 12, 50, 0.72)",
                    "--surface-subtile": "rgba(42, 18, 72, 0.64)",
                    "--surface-segmented": "rgba(26, 11, 48, 0.76)",
                    "--surface-dock": "rgba(22, 9, 42, 0.84)",
                    "--surface-hero-bg": "rgba(30, 12, 54, 0.72)",
                    "--surface-hero-grad-a": "rgba(255, 79, 216, 0.24)",
                    "--surface-hero-grad-b": "rgba(0, 229, 255, 0.18)",
                    "--surface-hero-dot": "rgba(255, 79, 216, 0.16)",
                    "--surface-blur": "14px",
                    "--border-hairline": "rgba(255, 79, 216, 0.30)",
                    "--border-strong": "rgba(0, 229, 255, 0.56)",
                    "--text-primary": "#fff5fd",
                    "--text-secondary": "#f1d2f7",
                    "--text-muted": "#c393d4",
                    "--accent": "#ff4fd8",
                    "--accent-blue": "#00e5ff",
                    "--accent-sky": "#00e5ff",
                    "--ok": "#00e5ff",
                    "--warn": "#fbbf24",
                    "--danger": "#ff3b7f",
                    "--violet": "#c084fc",
                    "--hud-accent-2": "#00e5ff",
                    "--hud-accent-3": "#fbbf24",
                    "--panel-radius": "16px",
                },
            },
        },
        # 6. GTA: SAN ANDREAS · LOS SANTOS 1992 (Menú lateral izquierdo clásico de pausa)
        {
            "schema_version": 2,
            "id": "gta-san-andreas",
            "version": "1.0.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "locked-dark",
            "name": {
                "es": "GTA: San Andreas · Los Santos 1992",
                "en": "GTA: San Andreas · Los Santos 1992",
                "fr": "GTA: San Andreas · Los Santos 1992",
                "de": "GTA: San Andreas · Los Santos 1992",
                "it": "GTA: San Andreas · Los Santos 1992",
                "pt": "GTA: San Andreas · Los Santos 1992",
            },
            "description": {
                "es": "Estética clásica de Los Santos 1992: menú lateral izquierdo estilo pausa en lista de alto contraste, paneles carbón rectos con borde nítido, verde Grove #22C55E y dorado cálido.",
                "en": "1992 Los Santos classic pause UI: crisp left-side vertical pause menu, high-contrast charcoal sharp panels, Grove Street green #22C55E, and warm West Coast amber.",
                "fr": "Menu pause classique à gauche de Los Santos 1992, panneaux anthracite nets, vert Grove #22C55E et doré.",
                "de": "Klassisches linkes Pausenmenü im Los-Santos-1992-Stil mit kontrastreichen Panels, Grove-Grün und Gold.",
                "it": "Menu pausa sinistro classico di Los Santos 1992 con pannelli neri ad alto contrasto, verde Grove e oro.",
                "pt": "Menu lateral esquerdo clássico de Los Santos 1992 com painéis escuros retos, verde Grove #22C55E e dourado.",
            },
            "tags": ["gta", "san-andreas", "classic", "left-sidebar", "sharp"],
            "layout": {
                "navPosition": "left-sidebar",
                "surfaceShape": "sharp",
                "headerStyle": "classic-compact",
            },
            "typography": {
                "displayFont": "'Anton', Impact, sans-serif",
                "bodyFont": "'Barlow', system-ui, sans-serif",
                "monoFont": "'JetBrains Mono', ui-monospace, monospace",
                "googleFontsFamily": "Anton&family=Barlow:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700",
            },
            "backdrop": {
                "assetId": "bg-gta-san-andreas",
                "scrimLight": "rgba(12, 10, 8, 0.56)",
                "scrimDark": "rgba(12, 10, 8, 0.56)",
                "blurPx": 1,
            },
            "chartPalette": {
                "light": {
                    "primary": "#22c55e",
                    "secondary": "#f59e0b",
                    "tertiary": "#f8fafc",
                    "quaternary": "#ef4444",
                    "grid": "rgba(255, 255, 255, 0.14)",
                    "averageLine": "rgba(245, 158, 11, 0.52)",
                    "glow": False,
                    "lineStyle": "crisp",
                },
                "dark": {
                    "primary": "#22c55e",
                    "secondary": "#f59e0b",
                    "tertiary": "#f8fafc",
                    "quaternary": "#ef4444",
                    "grid": "rgba(255, 255, 255, 0.14)",
                    "averageLine": "rgba(245, 158, 11, 0.52)",
                    "glow": False,
                    "lineStyle": "crisp",
                },
            },
            "backgroundEffect": {
                "type": "none",
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#0e0c0a",
                    "--bg-surface": "rgba(14, 14, 14, 0.78)",
                    "--bg-surface-solid": "#111111",
                    "--bg-subtle": "rgba(24, 22, 20, 0.74)",
                    "--bg-hover": "rgba(34, 197, 94, 0.18)",
                    "--surface-topbar": "rgba(10, 10, 10, 0.86)",
                    "--surface-bento": "rgba(14, 14, 14, 0.78)",
                    "--surface-subtile": "rgba(24, 22, 20, 0.74)",
                    "--surface-segmented": "rgba(14, 14, 14, 0.84)",
                    "--surface-dock": "rgba(10, 10, 10, 0.90)",
                    "--surface-hero-bg": "rgba(14, 13, 12, 0.80)",
                    "--surface-hero-grad-a": "rgba(245, 158, 11, 0.18)",
                    "--surface-hero-grad-b": "rgba(34, 197, 94, 0.14)",
                    "--surface-hero-dot": "rgba(255, 255, 255, 0.10)",
                    "--surface-blur": "8px",
                    "--border-hairline": "rgba(255, 255, 255, 0.22)",
                    "--border-strong": "rgba(34, 197, 94, 0.62)",
                    "--text-primary": "#ffffff",
                    "--text-secondary": "#e5e0d8",
                    "--text-muted": "#a8a095",
                    "--accent": "#22c55e",
                    "--accent-blue": "#f59e0b",
                    "--accent-sky": "#fbbf24",
                    "--ok": "#22c55e",
                    "--warn": "#f59e0b",
                    "--danger": "#ef4444",
                    "--violet": "#f59e0b",
                    "--hud-accent-2": "#f59e0b",
                    "--hud-accent-3": "#ffffff",
                    "--panel-radius": "2px",
                },
                "dark": {
                    "--bg-canvas": "#0e0c0a",
                    "--bg-surface": "rgba(14, 14, 14, 0.78)",
                    "--bg-surface-solid": "#111111",
                    "--bg-subtle": "rgba(24, 22, 20, 0.74)",
                    "--bg-hover": "rgba(34, 197, 94, 0.18)",
                    "--surface-topbar": "rgba(10, 10, 10, 0.86)",
                    "--surface-bento": "rgba(14, 14, 14, 0.78)",
                    "--surface-subtile": "rgba(24, 22, 20, 0.74)",
                    "--surface-segmented": "rgba(14, 14, 14, 0.84)",
                    "--surface-dock": "rgba(10, 10, 10, 0.90)",
                    "--surface-hero-bg": "rgba(14, 13, 12, 0.80)",
                    "--surface-hero-grad-a": "rgba(245, 158, 11, 0.18)",
                    "--surface-hero-grad-b": "rgba(34, 197, 94, 0.14)",
                    "--surface-hero-dot": "rgba(255, 255, 255, 0.10)",
                    "--surface-blur": "8px",
                    "--border-hairline": "rgba(255, 255, 255, 0.22)",
                    "--border-strong": "rgba(34, 197, 94, 0.62)",
                    "--text-primary": "#ffffff",
                    "--text-secondary": "#e5e0d8",
                    "--text-muted": "#a8a095",
                    "--accent": "#22c55e",
                    "--accent-blue": "#f59e0b",
                    "--accent-sky": "#fbbf24",
                    "--ok": "#22c55e",
                    "--warn": "#f59e0b",
                    "--danger": "#ef4444",
                    "--violet": "#f59e0b",
                    "--hud-accent-2": "#f59e0b",
                    "--hud-accent-3": "#ffffff",
                    "--panel-radius": "2px",
                },
            },
        },
        # 7. GTA IV · LIBERTY CITY 2008 (Barra superior minimalista + paneles pizarra ahumados)
        {
            "schema_version": 2,
            "id": "gta-iv",
            "version": "1.0.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "locked-dark",
            "name": {
                "es": "GTA IV · Liberty City 2008",
                "en": "GTA IV · Liberty City 2008",
                "fr": "GTA IV · Liberty City 2008",
                "de": "GTA IV · Liberty City 2008",
                "it": "GTA IV · Liberty City 2008",
                "pt": "GTA IV · Liberty City 2008",
            },
            "description": {
                "es": "Diseño sobrio y cinematográfico de GTA IV: pestañas horizontales minimalistas en cabecera, paneles pizarra ahumados, acero blanco, ámbar taxi y llovizna metropolitana.",
                "en": "Gritty 2008 Liberty City cinematic UI: minimalist horizontal top bar, smoked slate panels, crisp steel white, yellow-cab amber accents, and overcast drizzle.",
                "fr": "Interface sobre GTA IV avec onglets supérieurs minimalistes, ardoise fumée, blanc acier et ambre taxi.",
                "de": "Schlichtes GTA-IV-Design mit minimalistischer oberer Leiste, Rauchgrau-Panels und Taxi-Bernstein.",
                "it": "Stile cinematografico GTA IV con barra superiore minimalista, pannelli ardesia fumé e accenti ambra.",
                "pt": "Estilo sóbrio cinematográfico de GTA IV com barra superior minimalista, painéis ardósia e âmbar táxi.",
            },
            "tags": ["gta", "gta-iv", "gritty", "top-bar", "minimal"],
            "layout": {
                "navPosition": "top-bar",
                "surfaceShape": "sharp",
                "headerStyle": "minimal",
            },
            "typography": {
                "displayFont": "'Barlow Condensed', sans-serif",
                "bodyFont": "'IBM Plex Sans', system-ui, sans-serif",
                "monoFont": "'IBM Plex Mono', ui-monospace, monospace",
                "googleFontsFamily": "Barlow+Condensed:wght@600;700&family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500;600",
            },
            "backdrop": {
                "assetId": "bg-gta-iv",
                "scrimLight": "rgba(11, 13, 17, 0.60)",
                "scrimDark": "rgba(11, 13, 17, 0.60)",
                "blurPx": 2,
            },
            "chartPalette": {
                "light": {
                    "primary": "#e2e8f0",
                    "secondary": "#f59e0b",
                    "tertiary": "#94a3b8",
                    "quaternary": "#ef4444",
                    "grid": "rgba(226, 232, 240, 0.14)",
                    "averageLine": "rgba(245, 158, 11, 0.48)",
                    "glow": False,
                    "lineStyle": "crisp",
                },
                "dark": {
                    "primary": "#e2e8f0",
                    "secondary": "#f59e0b",
                    "tertiary": "#94a3b8",
                    "quaternary": "#ef4444",
                    "grid": "rgba(226, 232, 240, 0.14)",
                    "averageLine": "rgba(245, 158, 11, 0.48)",
                    "glow": False,
                    "lineStyle": "crisp",
                },
            },
            "backgroundEffect": {
                "type": "urban-rain",
                "fps": 26,
                "dark": {
                    "headColor": "rgba(203, 213, 225, 0.24)",
                    "midColor": "rgba(148, 163, 184, 0.14)",
                    "speedMultiplier": 0.9,
                    "opacity": 0.56,
                },
                "light": {
                    "headColor": "rgba(203, 213, 225, 0.24)",
                    "midColor": "rgba(148, 163, 184, 0.14)",
                    "speedMultiplier": 0.9,
                    "opacity": 0.56,
                },
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#0d0f13",
                    "--bg-surface": "rgba(20, 23, 28, 0.78)",
                    "--bg-surface-solid": "#14171c",
                    "--bg-subtle": "rgba(30, 34, 41, 0.72)",
                    "--bg-hover": "rgba(245, 158, 11, 0.14)",
                    "--surface-topbar": "rgba(14, 16, 20, 0.86)",
                    "--surface-bento": "rgba(20, 23, 28, 0.78)",
                    "--surface-subtile": "rgba(30, 34, 41, 0.72)",
                    "--surface-segmented": "rgba(16, 19, 24, 0.84)",
                    "--surface-dock": "rgba(14, 16, 20, 0.88)",
                    "--surface-hero-bg": "rgba(18, 21, 26, 0.80)",
                    "--surface-hero-grad-a": "rgba(226, 232, 240, 0.10)",
                    "--surface-hero-grad-b": "rgba(245, 158, 11, 0.12)",
                    "--surface-hero-dot": "rgba(226, 232, 240, 0.08)",
                    "--surface-blur": "10px",
                    "--border-hairline": "rgba(203, 213, 225, 0.20)",
                    "--border-strong": "rgba(245, 158, 11, 0.52)",
                    "--text-primary": "#f1f5f9",
                    "--text-secondary": "#cbd5e1",
                    "--text-muted": "#94a3b8",
                    "--accent": "#f59e0b",
                    "--accent-blue": "#e2e8f0",
                    "--accent-sky": "#cbd5e1",
                    "--ok": "#86efac",
                    "--warn": "#f59e0b",
                    "--danger": "#ef4444",
                    "--violet": "#94a3b8",
                    "--hud-accent-2": "#e2e8f0",
                    "--hud-accent-3": "#ef4444",
                    "--panel-radius": "2px",
                },
                "dark": {
                    "--bg-canvas": "#0d0f13",
                    "--bg-surface": "rgba(20, 23, 28, 0.78)",
                    "--bg-surface-solid": "#14171c",
                    "--bg-subtle": "rgba(30, 34, 41, 0.72)",
                    "--bg-hover": "rgba(245, 158, 11, 0.14)",
                    "--surface-topbar": "rgba(14, 16, 20, 0.86)",
                    "--surface-bento": "rgba(20, 23, 28, 0.78)",
                    "--surface-subtile": "rgba(30, 34, 41, 0.72)",
                    "--surface-segmented": "rgba(16, 19, 24, 0.84)",
                    "--surface-dock": "rgba(14, 16, 20, 0.88)",
                    "--surface-hero-bg": "rgba(18, 21, 26, 0.80)",
                    "--surface-hero-grad-a": "rgba(226, 232, 240, 0.10)",
                    "--surface-hero-grad-b": "rgba(245, 158, 11, 0.12)",
                    "--surface-hero-dot": "rgba(226, 232, 240, 0.08)",
                    "--surface-blur": "10px",
                    "--border-hairline": "rgba(203, 213, 225, 0.20)",
                    "--border-strong": "rgba(245, 158, 11, 0.52)",
                    "--text-primary": "#f1f5f9",
                    "--text-secondary": "#cbd5e1",
                    "--text-muted": "#94a3b8",
                    "--accent": "#f59e0b",
                    "--accent-blue": "#e2e8f0",
                    "--accent-sky": "#cbd5e1",
                    "--ok": "#86efac",
                    "--warn": "#f59e0b",
                    "--danger": "#ef4444",
                    "--violet": "#94a3b8",
                    "--hud-accent-2": "#e2e8f0",
                    "--hud-accent-3": "#ef4444",
                    "--panel-radius": "2px",
                },
            },
        },
        # 8. GTA V · LOS SANTOS TACTICAL (Franja superior ancha estilo menú pausa GTA V)
        {
            "schema_version": 2,
            "id": "gta-v",
            "version": "1.0.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "locked-dark",
            "name": {
                "es": "GTA V · Los Santos Tactical",
                "en": "GTA V · Los Santos Tactical",
                "fr": "GTA V · Los Santos Tactical",
                "de": "GTA V · Los Santos Tactical",
                "it": "GTA V · Los Santos Tactical",
                "pt": "GTA V · Los Santos Tactical",
            },
            "description": {
                "es": "Menú de pausa táctico de GTA V: franja superior ancha con indicador azul cielo #38BDF8, paneles oscuros rectos de cristal limpio y tríada azul/verde/naranja en gráficas.",
                "en": "GTA V modern pause UI: full-width top tactical tab strip with sky-blue #38BDF8 active rule, crisp dark glass panels, and Los Santos blue-green-orange chart triad.",
                "fr": "Menu pause tactique GTA V avec bandeau supérieur large bleu ciel #38BDF8 et triade bleu/vert/orange.",
                "de": "Taktisches GTA-V-Pausenmenü mit breiter oberer Tab-Leiste, Himmelblau #38BDF8 und Los-Santos-Farbtrias.",
                "it": "Menu pausa tattico GTA V con fascia superiore blu cielo #38BDF8 e triade blu/verde/arancione nei grafici.",
                "pt": "Menu tático de GTA V com faixa superior larga azul celeste #38BDF8 e tríade azul/verde/laranja.",
            },
            "tags": ["gta", "gta-v", "tactical", "top-tabs", "sharp"],
            "layout": {
                "navPosition": "top-tabs",
                "surfaceShape": "sharp",
                "headerStyle": "minimal",
            },
            "typography": {
                "displayFont": "'Oswald', sans-serif",
                "bodyFont": "'Plus Jakarta Sans', system-ui, sans-serif",
                "monoFont": "'JetBrains Mono', ui-monospace, monospace",
                "googleFontsFamily": "Oswald:wght@500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700",
            },
            "backdrop": {
                "assetId": "bg-gta-v",
                "scrimLight": "rgba(8, 13, 21, 0.50)",
                "scrimDark": "rgba(8, 13, 21, 0.50)",
                "blurPx": 1,
            },
            "chartPalette": {
                "light": {
                    "primary": "#38bdf8",
                    "secondary": "#4ade80",
                    "tertiary": "#fb923c",
                    "quaternary": "#facc15",
                    "grid": "rgba(56, 189, 248, 0.15)",
                    "averageLine": "rgba(74, 222, 128, 0.46)",
                    "glow": False,
                    "lineStyle": "smooth",
                },
                "dark": {
                    "primary": "#38bdf8",
                    "secondary": "#4ade80",
                    "tertiary": "#fb923c",
                    "quaternary": "#facc15",
                    "grid": "rgba(56, 189, 248, 0.15)",
                    "averageLine": "rgba(74, 222, 128, 0.46)",
                    "glow": False,
                    "lineStyle": "smooth",
                },
            },
            "backgroundEffect": {
                "type": "none",
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#090f18",
                    "--bg-surface": "rgba(11, 17, 26, 0.74)",
                    "--bg-surface-solid": "#0b111a",
                    "--bg-subtle": "rgba(18, 27, 40, 0.68)",
                    "--bg-hover": "rgba(56, 189, 248, 0.16)",
                    "--surface-topbar": "rgba(8, 12, 20, 0.84)",
                    "--surface-bento": "rgba(11, 17, 26, 0.74)",
                    "--surface-subtile": "rgba(18, 27, 40, 0.68)",
                    "--surface-segmented": "rgba(10, 15, 24, 0.82)",
                    "--surface-dock": "rgba(8, 12, 20, 0.88)",
                    "--surface-hero-bg": "rgba(10, 16, 25, 0.76)",
                    "--surface-hero-grad-a": "rgba(56, 189, 248, 0.20)",
                    "--surface-hero-grad-b": "rgba(74, 222, 128, 0.14)",
                    "--surface-hero-dot": "rgba(56, 189, 248, 0.14)",
                    "--surface-blur": "12px",
                    "--border-hairline": "rgba(148, 197, 238, 0.22)",
                    "--border-strong": "rgba(56, 189, 248, 0.64)",
                    "--text-primary": "#f8fbff",
                    "--text-secondary": "#d1e2f2",
                    "--text-muted": "#8da9c4",
                    "--accent": "#38bdf8",
                    "--accent-blue": "#38bdf8",
                    "--accent-sky": "#4ade80",
                    "--ok": "#4ade80",
                    "--warn": "#fb923c",
                    "--danger": "#f43f5e",
                    "--violet": "#38bdf8",
                    "--hud-accent-2": "#4ade80",
                    "--hud-accent-3": "#fb923c",
                    "--panel-radius": "2px",
                },
                "dark": {
                    "--bg-canvas": "#090f18",
                    "--bg-surface": "rgba(11, 17, 26, 0.74)",
                    "--bg-surface-solid": "#0b111a",
                    "--bg-subtle": "rgba(18, 27, 40, 0.68)",
                    "--bg-hover": "rgba(56, 189, 248, 0.16)",
                    "--surface-topbar": "rgba(8, 12, 20, 0.84)",
                    "--surface-bento": "rgba(11, 17, 26, 0.74)",
                    "--surface-subtile": "rgba(18, 27, 40, 0.68)",
                    "--surface-segmented": "rgba(10, 15, 24, 0.82)",
                    "--surface-dock": "rgba(8, 12, 20, 0.88)",
                    "--surface-hero-bg": "rgba(10, 16, 25, 0.76)",
                    "--surface-hero-grad-a": "rgba(56, 189, 248, 0.20)",
                    "--surface-hero-grad-b": "rgba(74, 222, 128, 0.14)",
                    "--surface-hero-dot": "rgba(56, 189, 248, 0.14)",
                    "--surface-blur": "12px",
                    "--border-hairline": "rgba(148, 197, 238, 0.22)",
                    "--border-strong": "rgba(56, 189, 248, 0.64)",
                    "--text-primary": "#f8fbff",
                    "--text-secondary": "#d1e2f2",
                    "--text-muted": "#8da9c4",
                    "--accent": "#38bdf8",
                    "--accent-blue": "#38bdf8",
                    "--accent-sky": "#4ade80",
                    "--ok": "#4ade80",
                    "--warn": "#fb923c",
                    "--danger": "#f43f5e",
                    "--violet": "#38bdf8",
                    "--hud-accent-2": "#4ade80",
                    "--hud-accent-3": "#fb923c",
                    "--panel-radius": "2px",
                },
            },
        },
        # 9. GTA VI · LEONIDA VICE (Dock compacto anclado en esquina inferior izquierda)
        {
            "schema_version": 2,
            "id": "gta-vi",
            "version": "1.0.0",
            "author": "Recursos Cockpit",
            "colorModePolicy": "locked-dark",
            "name": {
                "es": "GTA VI · Leonida Vice",
                "en": "GTA VI · Leonida Vice",
                "fr": "GTA VI · Leonida Vice",
                "de": "GTA VI · Leonida Vice",
                "it": "GTA VI · Leonida Vice",
                "pt": "GTA VI · Leonida Vice",
            },
            "description": {
                "es": "Atardecer contemporáneo de Leonida: dock táctico anclado en la esquina inferior izquierda, paneles de cristal moderno y paleta coral-magenta #FF4D8D, turquesa #22D3EE y ultravioleta.",
                "en": "Modern Leonida sunset interface: compact bottom-left corner dock, contemporary frosted dark glass panels, and coral-magenta #FF4D8D, turquoise #22D3EE, and ultraviolet charts.",
                "fr": "Interface Leonida contemporaine avec dock en coin inférieur gauche, verre sombre moderne, corail #FF4D8D et turquoise.",
                "de": "Moderne Leonida-Oberfläche mit kompaktem Eck-Dock unten links, Korall-Magenta #FF4D8D und Türkis.",
                "it": "Interfaccia Leonida contemporanea con dock nell'angolo inferiore sinistro, corallo-magenta #FF4D8D e turchese.",
                "pt": "Interface contemporânea de Leonida com dock compacto no canto inferior esquerdo, coral #FF4D8D e turquesa.",
            },
            "tags": ["gta", "gta-vi", "leonida", "corner-dock", "modern"],
            "layout": {
                "navPosition": "corner-dock",
                "surfaceShape": "rounded",
                "headerStyle": "editorial",
            },
            "typography": {
                "displayFont": "'Syne', sans-serif",
                "bodyFont": "'Plus Jakarta Sans', system-ui, sans-serif",
                "monoFont": "'JetBrains Mono', ui-monospace, monospace",
                "googleFontsFamily": "Syne:wght@600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700",
            },
            "backdrop": {
                "assetId": "bg-gta-vi",
                "scrimLight": "rgba(15, 7, 26, 0.46)",
                "scrimDark": "rgba(15, 7, 26, 0.46)",
                "blurPx": 1,
            },
            "chartPalette": {
                "light": {
                    "primary": "#ff4d8d",
                    "secondary": "#22d3ee",
                    "tertiary": "#a855f7",
                    "quaternary": "#facc15",
                    "grid": "rgba(255, 77, 141, 0.16)",
                    "averageLine": "rgba(34, 211, 238, 0.50)",
                    "glow": True,
                    "lineStyle": "neon",
                },
                "dark": {
                    "primary": "#ff4d8d",
                    "secondary": "#22d3ee",
                    "tertiary": "#a855f7",
                    "quaternary": "#facc15",
                    "grid": "rgba(255, 77, 141, 0.16)",
                    "averageLine": "rgba(34, 211, 238, 0.50)",
                    "glow": True,
                    "lineStyle": "neon",
                },
            },
            "backgroundEffect": {
                "type": "none",
            },
            "tokens": {
                "light": {
                    "--bg-canvas": "#120821",
                    "--bg-surface": "rgba(22, 11, 38, 0.68)",
                    "--bg-surface-solid": "#160b26",
                    "--bg-subtle": "rgba(34, 17, 58, 0.62)",
                    "--bg-hover": "rgba(255, 77, 141, 0.18)",
                    "--surface-topbar": "rgba(18, 9, 32, 0.76)",
                    "--surface-bento": "rgba(22, 11, 38, 0.68)",
                    "--surface-subtile": "rgba(34, 17, 58, 0.62)",
                    "--surface-segmented": "rgba(20, 10, 36, 0.74)",
                    "--surface-dock": "rgba(18, 9, 32, 0.84)",
                    "--surface-hero-bg": "rgba(24, 11, 42, 0.70)",
                    "--surface-hero-grad-a": "rgba(255, 77, 141, 0.24)",
                    "--surface-hero-grad-b": "rgba(34, 211, 238, 0.20)",
                    "--surface-hero-dot": "rgba(168, 85, 247, 0.16)",
                    "--surface-blur": "16px",
                    "--border-hairline": "rgba(255, 110, 166, 0.26)",
                    "--border-strong": "rgba(34, 211, 238, 0.56)",
                    "--text-primary": "#fdf4ff",
                    "--text-secondary": "#ebd7f7",
                    "--text-muted": "#b896cc",
                    "--accent": "#ff4d8d",
                    "--accent-blue": "#22d3ee",
                    "--accent-sky": "#22d3ee",
                    "--ok": "#22d3ee",
                    "--warn": "#facc15",
                    "--danger": "#fb7185",
                    "--violet": "#a855f7",
                    "--hud-accent-2": "#22d3ee",
                    "--hud-accent-3": "#a855f7",
                    "--panel-radius": "20px",
                },
                "dark": {
                    "--bg-canvas": "#120821",
                    "--bg-surface": "rgba(22, 11, 38, 0.68)",
                    "--bg-surface-solid": "#160b26",
                    "--bg-subtle": "rgba(34, 17, 58, 0.62)",
                    "--bg-hover": "rgba(255, 77, 141, 0.18)",
                    "--surface-topbar": "rgba(18, 9, 32, 0.76)",
                    "--surface-bento": "rgba(22, 11, 38, 0.68)",
                    "--surface-subtile": "rgba(34, 17, 58, 0.62)",
                    "--surface-segmented": "rgba(20, 10, 36, 0.74)",
                    "--surface-dock": "rgba(18, 9, 32, 0.84)",
                    "--surface-hero-bg": "rgba(24, 11, 42, 0.70)",
                    "--surface-hero-grad-a": "rgba(255, 77, 141, 0.24)",
                    "--surface-hero-grad-b": "rgba(34, 211, 238, 0.20)",
                    "--surface-hero-dot": "rgba(168, 85, 247, 0.16)",
                    "--surface-blur": "16px",
                    "--border-hairline": "rgba(255, 110, 166, 0.26)",
                    "--border-strong": "rgba(34, 211, 238, 0.56)",
                    "--text-primary": "#fdf4ff",
                    "--text-secondary": "#ebd7f7",
                    "--text-muted": "#b896cc",
                    "--accent": "#ff4d8d",
                    "--accent-blue": "#22d3ee",
                    "--accent-sky": "#22d3ee",
                    "--ok": "#22d3ee",
                    "--warn": "#facc15",
                    "--danger": "#fb7185",
                    "--violet": "#a855f7",
                    "--hud-accent-2": "#22d3ee",
                    "--hud-accent-3": "#a855f7",
                    "--panel-radius": "20px",
                },
            },
        },
    ]


def main() -> None:
    os.makedirs(THEMES_DIR, exist_ok=True)
    print("Compilando paquete único de temas OTA (themes-pack.rcpack.gz)...")
    assets = collect_assets()
    themes = build_theme_definitions()

    # Incluir tema independiente Google Material Design 3 (Material You) justo tras Alethia Matrix
    m3_path = os.path.join(THEMES_DIR, "material-you.json")
    if os.path.isfile(m3_path):
        with open(m3_path, "r", encoding="utf-8") as fp:
            m3_theme = json.load(fp)
        themes = [t for t in themes if t.get("id") != "material-you"]
        themes.insert(1, m3_theme)

    body = {
        "schema_version": 2,
        "pack_version": PACK_VERSION,
        "default_theme": "alethia-matrix",
        "generated_at": int(time.time()),
        "assets": assets,
        "themes": themes,
    }

    canonical_json = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    pack_sha256 = hashlib.sha256(canonical_json).hexdigest()
    body["pack_sha256"] = pack_sha256
    final_json = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    pack_path = os.path.join(THEMES_DIR, PACK_FILENAME)
    tmp_pack = f"{pack_path}.tmp"
    with gzip.open(tmp_pack, "wb", compresslevel=9) as gz:
        gz.write(final_json)
    os.replace(tmp_pack, pack_path)

    gz_size = os.path.getsize(pack_path)
    print(f"OK -> {pack_path} ({gz_size // 1024} KB gzip, {len(final_json) // 1024} KB JSON, {len(themes)} temas, {len(assets)} fondos)")
    print(f"SHA-256: {pack_sha256}")

    # Actualizar alethia-matrix.json local (usado como fallback de arranque en el bundle Vite)
    matrix_theme = themes[0]
    matrix_path = os.path.join(THEMES_DIR, "alethia-matrix.json")
    with open(f"{matrix_path}.tmp", "w", encoding="utf-8") as fp:
        json.dump(matrix_theme, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
    os.replace(f"{matrix_path}.tmp", matrix_path)

    # Actualizar manifiesto ligero themes.json apuntando al paquete único
    manifest = {
        "schema_version": 2,
        "pack_version": PACK_VERSION,
        "pack_file": PACK_FILENAME,
        "pack_sha256": pack_sha256,
        "default_theme": "alethia-matrix",
        "themes": [
            {
                "id": t["id"],
                "version": t["version"],
                "colorModePolicy": t.get("colorModePolicy", "dual"),
                "layout": t.get("layout", {}),
                "name": t["name"],
                "description": t["description"],
                "tags": t.get("tags", []),
                "has_animation": (t.get("backgroundEffect") or {}).get("type", "none") != "none",
                "file": (
                    "alethia-matrix.json"
                    if t["id"] == "alethia-matrix"
                    else ("material-you.json" if t["id"] == "material-you" else "")
                ),
            }
            for t in themes
        ],
    }
    manifest_path = os.path.join(THEMES_DIR, "themes.json")
    with open(f"{manifest_path}.tmp", "w", encoding="utf-8") as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
    os.replace(f"{manifest_path}.tmp", manifest_path)
    print("OK -> themes/alethia-matrix.json y themes/themes.json actualizados.")


if __name__ == "__main__":
    main()
