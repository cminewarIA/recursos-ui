#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Gráficas Vectoriales y Mapa GeoIP 100 % Nativos (GTK 4 + Cairo)
- RadialGaugeWidget: Arco segmentado con cifra tabular central y soporte clic.
- AreaChartWidget: Serie temporal dual-axis o multi-serie con ejes X/Y, media, pico, hover y ampliación.
- StackedAreaChartWidget: Gráfica de áreas apiladas 24h (Top 6 procesos + Otros) con tooltip.
- HorizontalBarListWidget: Ranking proporcional con truncado adaptativo al ancho real y max_value.
- NativeGeoMapWidget: Mapa vectorial mundial con Ctrl+rueda zoom, pan acotado y clustering dinámico.
"""

import collections
import concurrent.futures
import math
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Adw, Gdk, GLib, Gtk
try:
    from gi.repository import GdkPixbuf
except Exception:
    GdkPixbuf = None

from native_core import i18n_t

try:
    from native_theme import get_active_cairo_palette as _get_theme_cairo_palette
except Exception:
    _get_theme_cairo_palette = None

# Contornos vectoriales simplificados de continentes (lat, lon) para renderizado offline ultrarrápido
_WORLD_POLYGONS = [
    [
        (70, -165), (72, -130), (62, -92), (55, -58), (44, -64), (30, -81),
        (25, -80), (29, -95), (18, -96), (14, -84), (9, -78), (15, -92),
        (23, -106), (32, -117), (49, -125), (60, -148), (65, -166),
    ],
    [(82, -35), (75, -18), (60, -44), (66, -54), (78, -68)],
    [
        (11, -74), (10, -61), (1, -50), (-6, -35), (-23, -43), (-35, -54),
        (-54, -68), (-53, -74), (-38, -73), (-18, -71), (-5, -81), (5, -78),
    ],
    [
        (36, -9), (43, -9), (48, -4), (51, 2), (54, 8), (58, 5), (70, 20),
        (70, 31), (60, 30), (55, 21), (46, 30), (41, 29), (37, 23), (40, 18),
        (45, 13), (43, 5), (36, -5),
    ],
    [(50, -5), (58, -5), (58, -1), (51, 1)],
    [
        (35, -6), (37, 10), (31, 32), (12, 44), (11, 51), (-2, 41), (-15, 40),
        (-26, 33), (-34, 20), (-34, 18), (-18, 12), (-5, 12), (4, 9), (5, -8),
        (15, -17), (28, -13),
    ],
    [(-12, 49), (-16, 50), (-25, 47), (-25, 44), (-16, 44)],
    [
        (70, 31), (73, 75), (75, 110), (68, 175), (60, 165), (52, 141),
        (40, 129), (35, 129), (31, 122), (22, 114), (10, 106), (1, 104),
        (16, 97), (22, 88), (8, 77), (23, 68), (25, 56), (13, 45),
        (29, 34), (36, 36), (41, 29), (47, 39), (55, 42),
    ],
    [(31, 130), (35, 140), (43, 145), (41, 140), (34, 131)],
    [(5, 95), (-6, 106), (-8, 115), (-5, 120), (1, 109)],
    [(18, 120), (14, 123), (7, 126), (9, 122)],
    [
        (-12, 130), (-11, 142), (-25, 153), (-38, 149), (-38, 140),
        (-34, 115), (-21, 114),
    ],
    [(-35, 173), (-41, 175), (-46, 167), (-41, 171)],
]

_STACK_PALETTE_LIGHT = [
    (0.12, 0.42, 0.22),
    (0.05, 0.45, 0.56),
    (0.31, 0.27, 0.90),
    (0.85, 0.47, 0.02),
    (0.86, 0.15, 0.15),
    (0.49, 0.23, 0.93),
    (0.39, 0.45, 0.55),
]
_STACK_PALETTE_DARK = [
    (0.78, 0.95, 0.62),
    (0.37, 0.92, 0.83),
    (0.65, 0.71, 0.99),
    (0.98, 0.75, 0.14),
    (0.98, 0.44, 0.52),
    (0.75, 0.52, 0.99),
    (0.58, 0.64, 0.72),
]


def _is_dark_mode():
    try:
        return Adw.StyleManager.get_default().get_dark()
    except Exception:
        return False


def _as_rgb_tuple(val, fallback):
    if isinstance(val, (tuple, list)) and len(val) >= 3:
        try:
            return (float(val[0]), float(val[1]), float(val[2]))
        except (TypeError, ValueError):
            return fallback
    if isinstance(val, str):
        s = val.strip().lstrip("#")
        if len(s) == 6:
            try:
                return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)
            except ValueError:
                pass
    return fallback


def _semantic_rgb(level="nominal", dark=False):
    if callable(_get_theme_cairo_palette):
        try:
            pal = _get_theme_cairo_palette(dark)
            if level in pal:
                return _as_rgb_tuple(pal[level], (0.46, 0.88, 0.56) if dark else (0.11, 0.50, 0.26))
        except Exception:
            pass
    if level == "critical":
        return (0.98, 0.44, 0.48) if dark else (0.78, 0.14, 0.18)
    if level == "warning":
        return (0.98, 0.75, 0.24) if dark else (0.76, 0.47, 0.04)
    if level == "thermal":
        return (0.98, 0.57, 0.24) if dark else (0.92, 0.35, 0.05)
    if level == "info":
        return (0.45, 0.72, 0.99) if dark else (0.14, 0.44, 0.80)
    if level == "secondary":
        return (0.68, 0.56, 0.98) if dark else (0.44, 0.28, 0.78)
    if level == "surface":
        return (0.16, 0.16, 0.16) if dark else (1.0, 1.0, 1.0)
    return (0.46, 0.88, 0.56) if dark else (0.11, 0.50, 0.26)


def _safe_finite_float(val, default=0.0):
    try:
        fv = float(val)
        return fv if math.isfinite(fv) else default
    except Exception:
        return default


def _fg_muted_rgb(dark=False):
    def_fg = (0.95, 0.96, 0.95) if dark else (0.11, 0.13, 0.12)
    def_mu = (0.68, 0.72, 0.70) if dark else (0.40, 0.44, 0.42)
    if callable(_get_theme_cairo_palette):
        try:
            pal = _get_theme_cairo_palette(dark)
            return _as_rgb_tuple(pal.get("fg"), def_fg), _as_rgb_tuple(pal.get("muted"), def_mu)
        except Exception:
            pass
    return def_fg, def_mu


def _level_for_pct(pct):
    try:
        v = float(pct or 0)
    except Exception:
        return "nominal"
    if v >= 85.0:
        return "critical"
    if v >= 68.0:
        return "warning"
    return "nominal"


def _fmt_metric_val(v, unit="%"):
    if v is None:
        return "—"
    try:
        v = float(v)
        if not math.isfinite(v):
            return "—"
    except Exception:
        return "—"
    if abs(v) < 1e-9:
        v = 0.0
    if unit == "%":
        return f"{v:.1f}%"
    if unit == "°C":
        return f"{v:.1f} °C"
    if unit == "B/s":
        if v >= 1024 * 1024 * 1024:
            return f"{v / (1024 * 1024 * 1024):.2f} GB/s"
        if v >= 1024 * 1024:
            return f"{v / (1024 * 1024):.2f} MB/s"
        if v >= 1024:
            return f"{v / 1024:.1f} KB/s"
        return f"{v:.0f} B/s"
    if unit == "MB/s":
        return f"{v:.2f} MB/s"
    if unit == "Mbps":
        return f"{v:.1f} Mbps"
    if unit == "ms":
        return f"{v:.1f} ms"
    if unit in ("MHz", "RPM"):
        return f"{v:.0f} {unit}"
    if unit:
        return f"{v:.1f} {unit}"
    return f"{v:.1f}"


class RadialGaugeWidget(Gtk.DrawingArea):
    """Anillo radial segmentado nativo en Cairo con cifra central y soporte de clic."""

    def __init__(self, title="", size=144, on_click=None):
        super().__init__()
        self._title = title
        self._percent = 0.0
        self._value_text = "0%"
        self._subtitle = ""
        self._status_text = ""
        self._level = "nominal"
        self._on_click = on_click
        self.set_content_width(size)
        self.set_content_height(size + 26)
        self.set_draw_func(self._on_draw)
        if callable(on_click):
            self.set_cursor_from_name("pointer")
            click = Gtk.GestureClick.new()
            click.connect("pressed", lambda *_: self._on_click())
            self.add_controller(click)

    def set_title(self, title):
        self._title = str(title or "")
        self.queue_draw()

    def update_value(self, percent, value_text=None, subtitle="", status_text="", level=None):
        safe_pct = _safe_finite_float(percent, 0.0)
        self._percent = max(0.0, min(100.0, safe_pct))
        self._value_text = value_text if value_text is not None else f"{self._percent:.0f}%"
        self._subtitle = str(subtitle or "")
        self._status_text = str(status_text or "")
        self._level = level or _level_for_pct(self._percent)
        self.queue_draw()

    def _on_draw(self, _area, cr, width, height):
        if width < 24 or height < 24:
            return
        dark = _is_dark_mode()
        cx = width / 2.0
        gauge_h = height - 24.0
        cy = gauge_h / 2.0 + 4.0
        radius = max(24.0, min(cx, gauge_h / 2.0) - 12.0)
        line_w = max(7.0, radius * 0.16)

        start_ang = math.radians(135.0)
        sweep_total = math.radians(270.0)
        end_ang = start_ang + sweep_total

        cr.set_source_rgba(1.0, 1.0, 1.0, 0.12) if dark else cr.set_source_rgba(0.0, 0.0, 0.0, 0.10)
        cr.set_line_width(line_w)
        cr.set_line_cap(1)
        cr.arc(cx, cy, radius, start_ang, end_ang)
        cr.stroke()

        r, g, b = _semantic_rgb(self._level, dark)
        if self._percent > 0.5:
            active_end = start_ang + sweep_total * (self._percent / 100.0)
            cr.set_source_rgb(r, g, b)
            cr.set_line_width(line_w)
            cr.arc(cx, cy, radius, start_ang, active_end)
            cr.stroke()

        fg, muted = _fg_muted_rgb(dark)

        cr.select_font_face("monospace", 0, 1)
        cr.set_font_size(max(13.0, radius * 0.38))
        ext = cr.text_extents(self._value_text)
        cr.set_source_rgb(*fg)
        cr.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy + ext.height / 2.0 - 4.0)
        cr.show_text(self._value_text)

        if self._subtitle:
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(10.5)
            sub = self._subtitle[:20]
            sext = cr.text_extents(sub)
            cr.set_source_rgb(*muted)
            cr.move_to(cx - sext.width / 2.0 - sext.x_bearing, cy + radius * 0.52)
            cr.show_text(sub)

        label = f"{self._title} · {self._status_text}" if self._status_text else self._title
        cr.select_font_face("sans-serif", 0, 1)
        cr.set_font_size(11.5)
        lext = cr.text_extents(label)
        cr.set_source_rgb(*fg)
        cr.move_to(cx - lext.width / 2.0 - lext.x_bearing, height - 6.0)
        cr.show_text(label)


class AreaChartWidget(Gtk.DrawingArea):
    """Gráfica temporal dual-axis o multi-serie con ejes numéricos, media, pico, hover y clic para ampliar."""

    def __init__(self, title="", unit="%", height=176, primary_level="nominal", secondary_level="info", on_expand=None):
        super().__init__()
        self._title = title
        self._unit = unit
        self._primary_level = primary_level
        self._secondary_level = secondary_level
        self._series_list = []  # [{"label": str, "data": [float|None], "level": str, "unit": str, "axis": "left"|"right", "dashed": bool, "fill_alpha": float}]
        self._timestamps = []
        self._fixed_max = None
        self._dual_right = False
        self._right_unit = "°C"
        self._right_max = 100.0
        self._hover_idx = -1
        self._on_expand = on_expand
        self.set_content_height(height)
        self.set_hexpand(True)
        self.set_draw_func(self._on_draw)

        motion = Gtk.EventControllerMotion.new()
        motion.connect("motion", self._on_motion)
        motion.connect("leave", self._on_leave)
        self.add_controller(motion)

        self._expand_click_ctrl = None
        if callable(on_expand):
            self.set_cursor_from_name("pointer")
            click = Gtk.GestureClick.new()
            click.connect("pressed", lambda *_: self._on_expand() if callable(self._on_expand) else None)
            self.add_controller(click)
            self._expand_click_ctrl = click

    def set_title(self, title):
        self._title = str(title or "")
        self.queue_draw()

    def set_on_expand(self, cb):
        self._on_expand = cb
        if self._expand_click_ctrl is not None:
            try:
                self.remove_controller(self._expand_click_ctrl)
            except Exception:
                pass
            self._expand_click_ctrl = None
        if callable(cb):
            self.set_cursor_from_name("pointer")
            click = Gtk.GestureClick.new()
            click.connect("pressed", lambda *_: self._on_expand() if callable(self._on_expand) else None)
            self.add_controller(click)
            self._expand_click_ctrl = click
        else:
            self.set_cursor(None)

    @staticmethod
    def _clean_series(arr):
        out = []
        for v in (arr or []):
            if v is None:
                out.append(None)
            else:
                try:
                    fv = float(v)
                    out.append(fv if math.isfinite(fv) else None)
                except Exception:
                    out.append(None)
        return out

    def set_dual_axis(self, enabled, right_unit="°C", right_max=100.0):
        self._dual_right = bool(enabled)
        self._right_unit = str(right_unit or "°C")
        self._right_max = float(right_max or 100.0)
        self.queue_draw()

    def set_data(
        self,
        series_a,
        series_b=None,
        label_a="",
        label_b="",
        unit=None,
        fixed_max=None,
        timestamps=None,
        b_right_axis=False,
        b_unit=None,
        b_dashed=False,
        right_max=100.0,
    ):
        if unit is not None:
            self._unit = unit
        self._fixed_max = fixed_max
        self._timestamps = list(timestamps or [])
        s_list = [
            {
                "label": str(label_a or ""),
                "data": self._clean_series(series_a),
                "level": self._primary_level,
                "unit": self._unit,
                "axis": "left",
                "dashed": False,
                "fill_alpha": None,
            }
        ]
        cb = self._clean_series(series_b)
        if any(v is not None for v in cb) and len(cb) >= 2:
            axis_b = "right" if b_right_axis else "left"
            self._dual_right = bool(b_right_axis)
            if b_right_axis:
                self._right_unit = str(b_unit or "°C")
                self._right_max = float(right_max or 100.0)
            s_list.append(
                {
                    "label": str(label_b or ""),
                    "data": cb,
                    "level": "thermal" if (b_right_axis and self._right_unit == "°C") else self._secondary_level,
                    "unit": str(b_unit or (self._right_unit if b_right_axis else self._unit)),
                    "axis": axis_b,
                    "dashed": bool(b_dashed or b_right_axis),
                    "fill_alpha": 0.0 if (b_dashed or b_right_axis) else None,
                }
            )
        else:
            self._dual_right = False
        self._series_list = s_list
        self.queue_draw()

    def set_multi_series(self, series_items, unit=None, fixed_max=None, timestamps=None, right_unit="°C", right_max=100.0):
        if unit is not None:
            self._unit = unit
        self._fixed_max = fixed_max
        self._timestamps = list(timestamps or [])
        cleaned = []
        has_right = False
        for idx, s in enumerate((series_items or [])[:8]):
            arr = self._clean_series(s.get("data"))
            ax = str(s.get("axis") or "left")
            if ax == "right":
                has_right = True
            cleaned.append(
                {
                    "label": str(s.get("label") or ""),
                    "data": arr,
                    "level": str(s.get("level") or (self._primary_level if idx == 0 else "info")),
                    "unit": str(s.get("unit") or (right_unit if ax == "right" else self._unit)),
                    "axis": ax,
                    "dashed": bool(s.get("dashed", False)),
                    "fill_alpha": s.get("fill_alpha"),
                }
            )
        self._dual_right = has_right
        self._right_unit = str(right_unit or "°C")
        self._right_max = float(right_max or 100.0)
        self._series_list = cleaned
        self.queue_draw()

    def _sample_count(self):
        return max((len(s["data"]) for s in self._series_list), default=0)

    def _on_motion(self, _ctrl, x, _y):
        n = self._sample_count()
        w = self.get_width()
        if n < 2 or w <= 60:
            self._hover_idx = -1
            return
        pad_l = 42.0
        pad_r = 42.0 if self._dual_right else 12.0
        rel = max(0.0, min(1.0, (x - pad_l) / max(1.0, w - pad_l - pad_r)))
        self._hover_idx = int(round(rel * (n - 1)))
        self.queue_draw()

    def _on_leave(self, _ctrl):
        self._hover_idx = -1
        self.queue_draw()

    def _on_draw(self, _area, cr, width, height):
        if width < 32 or height < 32:
            return
        dark = _is_dark_mode()
        fg, muted = _fg_muted_rgb(dark)
        grid_rgba = (1.0, 1.0, 1.0, 0.08) if dark else (0.0, 0.0, 0.0, 0.07)
        surf_rgb = _semantic_rgb("surface", dark)
        card_bg = (surf_rgb[0], surf_rgb[1], surf_rgb[2], 0.95)

        has_right = self._dual_right and any(s["axis"] == "right" for s in self._series_list)
        pad_l = 42.0
        pad_r = 42.0 if has_right else 12.0
        pad_t = 32.0
        pad_b = 24.0
        plot_w = max(20.0, width - pad_l - pad_r)
        plot_h = max(20.0, height - pad_t - pad_b)

        primary = self._series_list[0] if self._series_list else None
        vals_num = [
            float(v) for v in (primary["data"] if primary else [])
            if v is not None and isinstance(v, (int, float)) and math.isfinite(float(v))
        ]

        # Cabecera adaptativa sin colisión
        cr.select_font_face("sans-serif", 0, 1)
        cr.set_font_size(12.0)
        summary = ""
        if len(vals_num) >= 2:
            avg_v = sum(vals_num) / len(vals_num)
            peak_v = max(vals_num)
            cur_v = vals_num[-1]
            if width >= 500:
                summary = (
                    f"{i18n_t('charts.stat_avg', fallback='Media')} {_fmt_metric_val(avg_v, self._unit)} · "
                    f"{i18n_t('charts.stat_peak', fallback='Pico')} {_fmt_metric_val(peak_v, self._unit)} · "
                    f"{i18n_t('charts.stat_now', fallback='Actual')} {_fmt_metric_val(cur_v, self._unit)}"
                )
            else:
                summary = f"{_fmt_metric_val(cur_v, self._unit)} (max {_fmt_metric_val(peak_v, self._unit)})"
            right_s = next((s for s in self._series_list if s["axis"] == "right"), None)
            if right_s:
                r_nums = [
                    float(v) for v in right_s["data"]
                    if v is not None and isinstance(v, (int, float)) and math.isfinite(float(v))
                ]
                if r_nums:
                    summary += f" · {_fmt_metric_val(r_nums[-1], right_s['unit'])}"

        cr.select_font_face("monospace", 0, 0)
        cr.set_font_size(10.0)
        sext = cr.text_extents(summary) if summary else None
        max_title_w = max(70.0, width - pad_r - 14.0 - ((sext.width + 12.0) if sext else 0.0))

        cr.select_font_face("sans-serif", 0, 1)
        cr.set_font_size(12.0)
        title_txt = str(self._title or "")
        while len(title_txt) > 6 and cr.text_extents(title_txt).width > max_title_w:
            title_txt = title_txt[:-2] + "…"
        cr.set_source_rgb(*fg)
        cr.move_to(10.0, 18.0)
        cr.show_text(title_txt)

        if summary and sext:
            cr.select_font_face("monospace", 0, 0)
            cr.set_font_size(10.0)
            cr.set_source_rgb(*muted)
            cr.move_to(width - 10.0 - sext.width, 18.0)
            cr.show_text(summary)

        if len(vals_num) < 2 and not any(
            sum(1 for v in s["data"] if v is not None) >= 2 for s in self._series_list
        ):
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(11.5)
            cr.set_source_rgb(*muted)
            msg = i18n_t("hardware.net.recording_traffic", fallback="Esperando muestras...")
            ext = cr.text_extents(msg)
            cr.move_to(max(12.0, width / 2.0 - ext.width / 2.0), height / 2.0)
            cr.show_text(msg)
            return

        left_vals = [
            v
            for s in self._series_list
            if s["axis"] != "right"
            for v in s["data"]
            if v is not None
        ]
        max_left = (
            float(self._fixed_max)
            if self._fixed_max is not None
            else max((max(left_vals) * 1.15 if left_vals else 1.0), 1.0)
        )
        right_vals = [
            v
            for s in self._series_list
            if s["axis"] == "right"
            for v in s["data"]
            if v is not None
        ]
        max_right = max(float(self._right_max or 100.0), (max(right_vals) * 1.08 if right_vals else 100.0))

        # Rejilla horizontal + etiquetas eje Y izquierdo y derecho
        cr.set_line_width(1.0)
        for frac in (0.0, 0.5, 1.0):
            yy = pad_t + plot_h * frac
            cr.set_source_rgba(*grid_rgba)
            cr.move_to(pad_l, yy)
            cr.line_to(pad_l + plot_w, yy)
            cr.stroke()

            val_y = max_left * (1.0 - frac)
            lbl_y = _fmt_metric_val(val_y, self._unit).replace(" MB/s", "M").replace(" KB/s", "K").replace(" B/s", "B")
            cr.select_font_face("monospace", 0, 0)
            cr.set_font_size(9.0)
            cr.set_source_rgb(*muted)
            lyext = cr.text_extents(lbl_y)
            cr.move_to(max(2.0, pad_l - 5.0 - lyext.width), yy + 3.0)
            cr.show_text(lbl_y)

            if has_right:
                r_val = max_right * (1.0 - frac)
                r_lbl = f"{r_val:.0f}{self._right_unit}"
                rc = _semantic_rgb("thermal", dark)
                cr.set_source_rgba(rc[0], rc[1], rc[2], 0.85)
                cr.move_to(pad_l + plot_w + 5.0, yy + 3.0)
                cr.show_text(r_lbl)

        n_samples = self._sample_count()

        def _draw_one(s, idx_order):
            arr = s["data"]
            n = len(arr)
            if n < 2:
                return
            is_r = s["axis"] == "right"
            scale_max = max_right if is_r else max_left
            r, g, b = _semantic_rgb(s["level"], dark)

            segments = []
            cur_seg = []
            for i, val in enumerate(arr):
                if val is None:
                    if cur_seg:
                        segments.append(cur_seg)
                        cur_seg = []
                else:
                    px = pad_l + (i / max(1, n_samples - 1)) * plot_w
                    norm = val / max(1e-6, scale_max)
                    py = pad_t + plot_h * (1.0 - max(0.0, min(1.0, norm)))
                    cur_seg.append((px, py))
            if cur_seg:
                segments.append(cur_seg)

            fill_alpha = s["fill_alpha"]
            if fill_alpha is None:
                fill_alpha = (0.20 if idx_order == 0 else 0.11) if dark else (0.16 if idx_order == 0 else 0.09)

            for pts in segments:
                if len(pts) < 2:
                    continue
                if fill_alpha > 0.0:
                    cr.move_to(pts[0][0], pad_t + plot_h)
                    cr.line_to(pts[0][0], pts[0][1])
                    for i in range(1, len(pts)):
                        mx = (pts[i - 1][0] + pts[i][0]) / 2.0
                        cr.curve_to(mx, pts[i - 1][1], mx, pts[i][1], pts[i][0], pts[i][1])
                    cr.line_to(pts[-1][0], pad_t + plot_h)
                    cr.close_path()
                    cr.set_source_rgba(r, g, b, fill_alpha)
                    cr.fill()

                cr.save()
                if s["dashed"]:
                    cr.set_dash([5.0, 4.0])
                cr.move_to(pts[0][0], pts[0][1])
                for i in range(1, len(pts)):
                    mx = (pts[i - 1][0] + pts[i][0]) / 2.0
                    cr.curve_to(mx, pts[i - 1][1], mx, pts[i][1], pts[i][0], pts[i][1])
                cr.set_source_rgb(r, g, b)
                cr.set_line_width(1.9 if idx_order == 0 else 1.7)
                cr.stroke()
                cr.restore()

        # Dibujar secundarias detrás, luego derecha, luego primaria delante
        for i in range(len(self._series_list) - 1, -1, -1):
            _draw_one(self._series_list[i], i)

        # Línea media discontinua + punto de pico de la serie principal
        if len(vals_num) >= 2 and primary:
            avg_v = sum(vals_num) / len(vals_num)
            peak_v = max(vals_num)
            avg_y = pad_t + plot_h * (1.0 - max(0.0, min(1.0, avg_v / max(1e-6, max_left))))
            r_a, g_a, b_a = _semantic_rgb(primary["level"], dark)
            cr.save()
            cr.set_dash([4.0, 4.0])
            cr.set_line_width(1.1)
            cr.set_source_rgba(r_a, g_a, b_a, 0.55)
            cr.move_to(pad_l, avg_y)
            cr.line_to(pad_l + plot_w, avg_y)
            cr.stroke()
            cr.restore()

            p_idx = next((i for i, v in enumerate(primary["data"]) if v == peak_v), 0)
            pkx = pad_l + (p_idx / max(1, n_samples - 1)) * plot_w
            pky = pad_t + plot_h * (1.0 - max(0.0, min(1.0, peak_v / max(1e-6, max_left))))
            cr.set_source_rgb(r_a, g_a, b_a)
            cr.arc(pkx, pky, 3.3, 0, math.tau)
            cr.fill()

        # Marcas X inferiores (timestamps o leyenda)
        ts = self._timestamps
        if ts and len(ts) >= 2 and not (0 <= self._hover_idx < n_samples):
            idxs = [0, len(ts) // 2, len(ts) - 1] if width >= 360 else [0, len(ts) - 1]
            cr.select_font_face("monospace", 0, 0)
            cr.set_font_size(9.0)
            cr.set_source_rgb(*muted)
            for idx_t in idxs:
                lbl_t = str(ts[idx_t])[:16]
                tx_pos = pad_l + (idx_t / max(1, len(ts) - 1)) * plot_w
                w_t = cr.text_extents(lbl_t).width
                cr.move_to(min(max(pad_l, tx_pos - w_t / 2.0), pad_l + plot_w - w_t), height - 6.0)
                cr.show_text(lbl_t)
        elif not (0 <= self._hover_idx < n_samples):
            legends = [s["label"] for s in self._series_list if s["label"]]
            if legends:
                cr.select_font_face("sans-serif", 0, 0)
                cr.set_font_size(10.0)
                cr.set_source_rgb(*muted)
                cr.move_to(pad_l, height - 6.0)
                cr.show_text("  ·  ".join(legends[:4]))

        # Tooltip interactivo al pasar el cursor
        if 0 <= self._hover_idx < n_samples:
            hx = pad_l + (self._hover_idx / max(1, n_samples - 1)) * plot_w
            cr.set_source_rgba(*fg, 0.35)
            cr.set_line_width(1.0)
            cr.move_to(hx, pad_t)
            cr.line_to(hx, pad_t + plot_h)
            cr.stroke()

            parts = []
            if 0 <= self._hover_idx < len(ts):
                parts.append(str(ts[self._hover_idx]))
            for s in self._series_list:
                if 0 <= self._hover_idx < len(s["data"]) and s["data"][self._hover_idx] is not None:
                    val = s["data"][self._hover_idx]
                    sc_max = max_right if s["axis"] == "right" else max_left
                    hy = pad_t + plot_h * (1.0 - max(0.0, min(1.0, val / max(1e-6, sc_max))))
                    r, g, b = _semantic_rgb(s["level"], dark)
                    cr.set_source_rgb(r, g, b)
                    cr.arc(hx, hy, 4.0, 0, math.tau)
                    cr.fill()
                    lbl_s = f"{s['label']}: " if s["label"] else ""
                    parts.append(lbl_s + _fmt_metric_val(val, s["unit"]))
            tip = "  |  ".join(parts)
            if tip:
                cr.select_font_face("monospace", 0, 1)
                cr.set_font_size(10.0)
                text_w = cr.text_extents(tip).width
                box_w = min(width - 16.0, text_w + 14.0)
                tx = min(max(8.0, hx - box_w / 2.0), width - box_w - 8.0)
                cr.set_source_rgba(*card_bg)
                cr.rectangle(tx, height - 20.0, box_w, 17.0)
                cr.fill()
                cr.set_source_rgb(*fg)
                cr.move_to(tx + 7.0, height - 8.0)
                cr.show_text(tip)


class StackedAreaChartWidget(Gtk.DrawingArea):
    """Gráfica de áreas apiladas 24h para /api/metrics/process-history."""

    def __init__(self, height=220):
        super().__init__()
        self._timestamps = []
        self._series = []  # [{"name": str, "data": [float]}]
        self._unit = "%"
        self._hover_idx = -1
        self.set_content_height(height)
        self.set_hexpand(True)
        self.set_draw_func(self._on_draw)

        motion = Gtk.EventControllerMotion.new()
        motion.connect("motion", self._on_motion)
        motion.connect("leave", self._on_leave)
        self.add_controller(motion)

    def set_history_data(self, payload):
        data = payload if isinstance(payload, dict) else {}
        self._timestamps = list(data.get("timestamps") or [])
        metric = str(data.get("metric") or "cpu").lower()
        self._unit = "%" if metric == "cpu" else ("MB/s" if metric == "io" else "MB")
        raw_series = data.get("series") or []
        self._series = [
            {
                "name": str(s.get("name") or s.get("label") or "?"),
                "data": [_safe_finite_float(v, 0.0) for v in (s.get("data") or [])],
            }
            for s in raw_series[:7]
            if isinstance(s, dict)
        ]
        self.queue_draw()

    def _sample_count(self):
        return max((len(s["data"]) for s in self._series), default=0)

    def _on_motion(self, _ctrl, x, _y):
        n = self._sample_count()
        w = self.get_width()
        if n < 2 or w <= 60:
            self._hover_idx = -1
            return
        rel = max(0.0, min(1.0, (x - 44.0) / max(1.0, w - 56.0)))
        self._hover_idx = int(round(rel * (n - 1)))
        self.queue_draw()

    def _on_leave(self, _ctrl):
        self._hover_idx = -1
        self.queue_draw()

    def _on_draw(self, _area, cr, width, height):
        if width < 32 or height < 32:
            return
        dark = _is_dark_mode()
        fg, muted = _fg_muted_rgb(dark)
        grid_rgba = (1.0, 1.0, 1.0, 0.08) if dark else (0.0, 0.0, 0.0, 0.07)
        base_pal = list(_STACK_PALETTE_DARK if dark else _STACK_PALETTE_LIGHT)
        base_pal[0] = _semantic_rgb("nominal", dark)
        base_pal[1] = _semantic_rgb("info", dark)
        base_pal[2] = _semantic_rgb("secondary", dark)
        pal = base_pal

        n = self._sample_count()
        if n < 2 or not self._series:
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(11.5)
            cr.set_source_rgb(*muted)
            msg = i18n_t("apps.process_history_empty", fallback="Sin suficiente historial apilado aún...")
            ext = cr.text_extents(msg)
            cr.move_to(max(12.0, width / 2.0 - ext.width / 2.0), height / 2.0)
            cr.show_text(msg)
            return

        pad_l, pad_r, pad_t, pad_b = 44.0, 12.0, 26.0, 34.0
        plot_w = max(20.0, width - pad_l - pad_r)
        plot_h = max(20.0, height - pad_t - pad_b)

        # Calcular pilas acumuladas
        stacks = []
        acc = [0.0] * n
        for s in self._series:
            base = list(acc)
            top = []
            for i in range(n):
                val = _safe_finite_float(s["data"][i], 0.0) if i < len(s["data"]) else 0.0
                top.append(base[i] + max(0.0, val))
            acc = top
            stacks.append((s["name"], base, top, s["data"]))
        max_total = max(max(acc) * 1.1, 1.0)

        cr.set_line_width(1.0)
        for frac in (0.0, 0.5, 1.0):
            yy = pad_t + plot_h * frac
            cr.set_source_rgba(*grid_rgba)
            cr.move_to(pad_l, yy)
            cr.line_to(pad_l + plot_w, yy)
            cr.stroke()
            cr.select_font_face("monospace", 0, 0)
            cr.set_font_size(9.0)
            cr.set_source_rgb(*muted)
            lbl = _fmt_metric_val(max_total * (1.0 - frac), self._unit)
            w_l = cr.text_extents(lbl).width
            cr.move_to(max(2.0, pad_l - 5.0 - w_l), yy + 3.0)
            cr.show_text(lbl)

        for idx, (nm, base, top, _raw) in enumerate(stacks):
            r, g, b = pal[idx % len(pal)]
            cr.move_to(pad_l, pad_t + plot_h * (1.0 - min(1.0, base[0] / max_total)))
            for i in range(n):
                px = pad_l + (i / max(1, n - 1)) * plot_w
                py = pad_t + plot_h * (1.0 - min(1.0, top[i] / max_total))
                cr.line_to(px, py)
            for i in range(n - 1, -1, -1):
                px = pad_l + (i / max(1, n - 1)) * plot_w
                py = pad_t + plot_h * (1.0 - min(1.0, base[i] / max_total))
                cr.line_to(px, py)
            cr.close_path()
            cr.set_source_rgba(r, g, b, 0.65)
            cr.fill()

        # Leyenda superior compacta
        lx = pad_l
        cr.select_font_face("sans-serif", 0, 1)
        cr.set_font_size(9.5)
        for idx, (nm, _b, _t, _r) in enumerate(stacks):
            r, g, b = pal[idx % len(pal)]
            lbl = nm[:14]
            lw = cr.text_extents(lbl).width
            if lx + lw + 18.0 > width - 8.0:
                break
            cr.set_source_rgb(r, g, b)
            cr.rectangle(lx, 7.0, 8.0, 8.0)
            cr.fill()
            cr.set_source_rgb(*fg)
            cr.move_to(lx + 11.0, 14.5)
            cr.show_text(lbl)
            lx += lw + 22.0

        # Marcas temporales
        if self._timestamps and len(self._timestamps) >= 2:
            cr.select_font_face("monospace", 0, 0)
            cr.set_font_size(9.0)
            cr.set_source_rgb(*muted)
            for idx_t in (0, len(self._timestamps) // 2, len(self._timestamps) - 1):
                lt = str(self._timestamps[idx_t])[:16]
                px = pad_l + (idx_t / max(1, len(self._timestamps) - 1)) * plot_w
                wt = cr.text_extents(lt).width
                cr.move_to(min(max(pad_l, px - wt / 2.0), pad_l + plot_w - wt), height - 18.0)
                cr.show_text(lt)

        if 0 <= self._hover_idx < n:
            hx = pad_l + (self._hover_idx / max(1, n - 1)) * plot_w
            cr.set_source_rgba(*fg, 0.4)
            cr.set_line_width(1.0)
            cr.move_to(hx, pad_t)
            cr.line_to(hx, pad_t + plot_h)
            cr.stroke()
            parts = []
            if 0 <= self._hover_idx < len(self._timestamps):
                parts.append(str(self._timestamps[self._hover_idx]))
            for nm, _b, _t, raw in stacks[:3]:
                if self._hover_idx < len(raw):
                    parts.append(f"{nm[:12]} {_fmt_metric_val(raw[self._hover_idx], self._unit)}")
            tip = " · ".join(parts)
            cr.select_font_face("monospace", 0, 1)
            cr.set_font_size(9.5)
            cr.set_source_rgb(*fg)
            cr.move_to(pad_l, height - 4.0)
            cr.show_text(tip[:90])


class HorizontalBarListWidget(Gtk.DrawingArea):
    """Barras horizontales proporcionales con cifras tabulares y truncado adaptativo."""

    def __init__(self, row_height=28):
        super().__init__()
        self._items = []
        self._max_value = 100.0
        self._row_h = row_height
        self.set_hexpand(True)
        self.set_content_height(120)
        self.set_draw_func(self._on_draw)

    def set_items(self, items, max_value=None):
        self._items = list(items or [])
        if max_value is not None and max_value > 0:
            self._max_value = float(max_value)
        else:
            self._max_value = 100.0
        target_h = max(48, len(self._items) * self._row_h + 10)
        self.set_content_height(target_h)
        self.queue_draw()

    def _on_draw(self, _area, cr, width, height):
        if width < 32 or height < 16:
            return
        dark = _is_dark_mode()
        fg, muted = _fg_muted_rgb(dark)
        track = (1.0, 1.0, 1.0, 0.09) if dark else (0.0, 0.0, 0.0, 0.08)

        if not self._items:
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(11.5)
            cr.set_source_rgb(*muted)
            cr.move_to(12.0, height / 2.0 + 4.0)
            cr.show_text(i18n_t("apps.no_results", fallback="Sin elementos activos"))
            return

        y = 6.0
        scale = max(1e-6, _safe_finite_float(self._max_value, 100.0))
        for label, val, right_text, level in self._items:
            p = max(0.0, min(100.0, (_safe_finite_float(val, 0.0) / scale) * 100.0))

            cr.select_font_face("monospace", 0, 1)
            cr.set_font_size(11.0)
            rtxt = str(right_text or "")
            rext = cr.text_extents(rtxt)
            cr.set_source_rgb(*fg)
            cr.move_to(width - 8.0 - rext.width, y + 12.0)
            cr.show_text(rtxt)

            max_lbl_w = max(40.0, width - rext.width - 26.0)
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(11.5)
            ltxt = str(label or "")
            while len(ltxt) > 3 and cr.text_extents(ltxt).width > max_lbl_w:
                ltxt = ltxt[:-2] + "…"
            cr.set_source_rgb(*fg)
            cr.move_to(8.0, y + 12.0)
            cr.show_text(ltxt)

            bar_y = y + 17.0
            bar_w = max(20.0, width - 16.0)
            bar_h = 5.5
            cr.set_source_rgba(*track)
            cr.rectangle(8.0, bar_y, bar_w, bar_h)
            cr.fill()

            r, g, b = _semantic_rgb(level or _level_for_pct(p), dark)
            cr.set_source_rgb(r, g, b)
            cr.rectangle(8.0, bar_y, bar_w * (p / 100.0), bar_h)
            cr.fill()
            y += self._row_h


class NativeGeoMapWidget(Gtk.DrawingArea):
    """Mapa GeoIP nativo en Cairo con teselas cartográficas reales Web Mercator, caché LRU, Ctrl+zoom y clustering."""

    def __init__(self, on_select_connection=None, tile_fetcher=None):
        super().__init__()
        self._connections = []
        self._server_node = None
        self._selected_id = None
        self._on_select = on_select_connection
        self._tile_fetcher = tile_fetcher
        self._tile_zoom = 2.2
        self._center_lat = 25.0
        self._center_lon = 5.0
        self._drag_origin_latlon = (25.0, 5.0)
        self._drag_origin_world = (0.0, 0.0)
        self._dragging_active = False
        self._screen_clusters = []  # (sx, sy, members_list)
        self._tile_cache = collections.OrderedDict()  # key -> GdkPixbuf or None
        self._tile_cache_max = 180
        self._tile_inflight = set()
        self._tile_lock = threading.Lock()
        self._tile_pool = concurrent.futures.ThreadPoolExecutor(max_workers=4)

        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_content_height(340)
        self.set_draw_func(self._on_draw)

        # Zoom solo con Ctrl+rueda para no secuestrar el scroll vertical de la página
        scroll = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        scroll.connect("scroll", self._on_scroll)
        self.add_controller(scroll)

        drag = Gtk.GestureDrag.new()
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-update", self._on_drag_update)
        drag.connect("drag-end", self._on_drag_end)
        self.add_controller(drag)

        click = Gtk.GestureClick.new()
        click.connect("pressed", self._on_click)
        self.add_controller(click)

    def reset_view(self):
        self._tile_zoom = 2.2
        self._center_lat = 25.0
        self._center_lon = 5.0
        self.queue_draw()

    def adjust_zoom(self, factor):
        step = math.log2(max(0.25, float(factor)))
        self._tile_zoom = max(1.5, min(14.0, self._tile_zoom + step))
        self.queue_draw()

    def set_geo_data(self, connections, server_node=None):
        self._connections = [
            c for c in (connections or [])
            if isinstance(c, dict) and c.get("lat") is not None and c.get("lng") is not None
        ]
        self._server_node = server_node if isinstance(server_node, dict) else None
        self.queue_draw()

    @staticmethod
    def _latlon_to_world(lat, lon, z):
        lat_c = max(-85.0511, min(85.0511, float(lat)))
        lon_c = ((float(lon) + 180.0) % 360.0) - 180.0
        world = 256.0 * (2.0 ** float(z))
        x = (lon_c + 180.0) / 360.0 * world
        rad = math.radians(lat_c)
        y = (1.0 - math.log(math.tan(rad) + (1.0 / math.cos(rad))) / math.pi) / 2.0 * world
        return x, y

    @staticmethod
    def _world_to_latlon(wx, wy, z):
        world = 256.0 * (2.0 ** float(z))
        lon = (wx / world) * 360.0 - 180.0
        lon = max(-180.0, min(180.0, lon))
        n = math.pi - 2.0 * math.pi * (wy / world)
        lat = math.degrees(math.atan(0.5 * (math.exp(n) - math.exp(-n))))
        lat = max(-80.0, min(80.0, lat))
        return lat, lon

    def _project(self, lat, lon, width, height):
        cx, cy = self._latlon_to_world(self._center_lat, self._center_lon, self._tile_zoom)
        wx, wy = self._latlon_to_world(lat, lon, self._tile_zoom)
        world = 256.0 * (2.0 ** self._tile_zoom)
        dx = wx - cx
        if dx > world / 2.0:
            dx -= world
        elif dx < -world / 2.0:
            dx += world
        return (width / 2.0) + dx, (height / 2.0) + (wy - cy)

    def _request_tile_async(self, style, tz, tx_wrap, ty):
        if not callable(self._tile_fetcher) or GdkPixbuf is None:
            return
        key = (style, tz, tx_wrap, ty)
        with self._tile_lock:
            if key in self._tile_cache or key in self._tile_inflight:
                return
            self._tile_inflight.add(key)

        def _worker():
            pb = None
            try:
                raw = self._tile_fetcher(f"/api/maps/tile/{style}/{tz}/{tx_wrap}/{ty}.png?v=3")
                if raw and len(raw) > 100:
                    loader = GdkPixbuf.PixbufLoader.new()
                    loader.write(raw)
                    loader.close()
                    pb = loader.get_pixbuf()
            except Exception:
                pb = None
            finally:
                with self._tile_lock:
                    self._tile_inflight.discard(key)
                    if pb is not None:
                        self._tile_cache[key] = pb
                        self._tile_cache.move_to_end(key)
                        while len(self._tile_cache) > self._tile_cache_max:
                            self._tile_cache.popitem(last=False)
                if pb is not None:
                    GLib.idle_add(self.queue_draw)

        try:
            self._tile_pool.submit(_worker)
        except Exception:
            with self._tile_lock:
                self._tile_inflight.discard(key)

    def _on_scroll(self, ctrl, _dx, dy):
        state = ctrl.get_current_event_state()
        if not (state & Gdk.ModifierType.CONTROL_MASK):
            return False  # dejar que Gtk.ScrolledWindow haga scroll normal
        self.adjust_zoom(1.35 if dy < 0 else (1.0 / 1.35))
        return True

    def _on_drag_begin(self, _gesture, _x, _y):
        self._drag_origin_latlon = (self._center_lat, self._center_lon)
        self._drag_origin_world = self._latlon_to_world(self._center_lat, self._center_lon, self._tile_zoom)
        self._dragging_active = False

    def _on_drag_update(self, _gesture, ox, oy):
        # Ignorar micro-arrastres (< 5 px) para evitar parpadeo en clics
        if not self._dragging_active and math.hypot(ox, oy) < 5.0:
            return
        self._dragging_active = True
        new_wx = self._drag_origin_world[0] - ox
        new_wy = self._drag_origin_world[1] - oy
        world = 256.0 * (2.0 ** self._tile_zoom)
        new_wy = max(0.0, min(world, new_wy))
        new_lat, new_lon = self._world_to_latlon(new_wx, new_wy, self._tile_zoom)
        self._center_lat = new_lat
        self._center_lon = new_lon
        self.queue_draw()

    def _on_drag_end(self, _gesture, _ox, _oy):
        self._dragging_active = False

    def _on_click(self, _gesture, _n, x, y):
        best_members = None
        best_d = 22.0
        for sx, sy, members in self._screen_clusters:
            d = math.hypot(sx - x, sy - y)
            if d < best_d:
                best_d = d
                best_members = members
        if best_members:
            lead = best_members[0]
            self._selected_id = lead.get("id") or lead.get("ip") or lead.get("remote_ip")
            self.queue_draw()
            if callable(self._on_select):
                self._on_select(lead)

    def _on_draw(self, _area, cr, width, height):
        if width < 32 or height < 32:
            return
        dark = _is_dark_mode()
        if dark:
            cr.set_source_rgb(0.07, 0.09, 0.11)
        else:
            cr.set_source_rgb(0.89, 0.92, 0.95)
        cr.rectangle(0, 0, width, height)
        cr.fill()

        # Polígonos vectoriales de respaldo (solo visibles mientras cargan las teselas o sin red)
        for poly in _WORLD_POLYGONS:
            if not poly:
                continue
            pts = [self._project(lat, lon, width, height) for lat, lon in poly]
            cr.move_to(pts[0][0], pts[0][1])
            for px, py in pts[1:]:
                cr.line_to(px, py)
            cr.close_path()
            cr.set_source_rgb(0.14, 0.18, 0.21) if dark else cr.set_source_rgb(0.80, 0.85, 0.82)
            cr.fill()

        # Teselas cartográficas reales Web Mercator (/api/maps/tile/)
        if callable(self._tile_fetcher) and GdkPixbuf is not None:
            style = "dark" if dark else "light"
            tz = max(1, min(14, int(round(self._tile_zoom))))
            scale_factor = 2.0 ** (self._tile_zoom - tz)
            tile_px = 256.0 * scale_factor
            cx_tz, cy_tz = self._latlon_to_world(self._center_lat, self._center_lon, tz)
            half_w = (width / 2.0) / scale_factor
            half_h = (height / 2.0) / scale_factor
            n_tiles = 1 << tz
            x0 = int(math.floor((cx_tz - half_w) / 256.0))
            x1 = int(math.floor((cx_tz + half_w) / 256.0))
            y0 = max(0, int(math.floor((cy_tz - half_h) / 256.0)))
            y1 = min(n_tiles - 1, int(math.floor((cy_tz + half_h) / 256.0)))
            for ty in range(y0, y1 + 1):
                for tx in range(x0, x1 + 1):
                    tx_wrap = tx % n_tiles
                    key = (style, tz, tx_wrap, ty)
                    with self._tile_lock:
                        pb = self._tile_cache.get(key)
                        if pb is not None:
                            self._tile_cache.move_to_end(key)
                    dx = (width / 2.0) + (tx * 256.0 - cx_tz) * scale_factor
                    dy = (height / 2.0) + (ty * 256.0 - cy_tz) * scale_factor
                    if pb is not None:
                        cr.save()
                        cr.translate(dx, dy)
                        if abs(scale_factor - 1.0) > 0.005:
                            cr.scale(scale_factor, scale_factor)
                        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
                        cr.rectangle(0, 0, tile_px / scale_factor + 1.0, tile_px / scale_factor + 1.0)
                        cr.fill()
                        cr.restore()
                    else:
                        self._request_tile_async(style, tz, tx_wrap, ty)

        srv_xy = None
        if self._server_node and self._server_node.get("lat") is not None and self._server_node.get("lng") is not None:
            srv_xy = self._project(self._server_node["lat"], self._server_node["lng"], width, height)

        # Clustering dinámico por distancia en pantalla (< 24 px)
        clusters = []  # [{"sx": float, "sy": float, "members": [conn]}]
        for conn in self._connections[:320]:
            try:
                sx, sy = self._project(conn["lat"], conn["lng"], width, height)
            except Exception:
                continue
            if sx < -20 or sx > width + 20 or sy < -20 or sy > height + 20:
                continue
            placed = False
            for cl in clusters:
                if math.hypot(cl["sx"] - sx, cl["sy"] - sy) < 24.0:
                    cl["members"].append(conn)
                    placed = True
                    break
            if not placed:
                clusters.append({"sx": sx, "sy": sy, "members": [conn]})

        self._screen_clusters = []
        for cl in clusters:
            sx, sy, members = cl["sx"], cl["sy"], cl["members"]
            dirs = {str(m.get("direction") or "outgoing").lower() for m in members}
            if "blocked" in dirs:
                level = "critical"
            elif "incoming" in dirs or "in" in dirs:
                level = "warning"
            else:
                level = "info"
            r, g, b = _semantic_rgb(level, dark)

            if srv_xy is not None:
                mx = (srv_xy[0] + sx) / 2.0
                my = (srv_xy[1] + sy) / 2.0 - min(45.0, math.hypot(sx - srv_xy[0], sy - srv_xy[1]) * 0.18)
                cr.set_source_rgba(r, g, b, 0.40)
                cr.set_line_width(1.2)
                cr.move_to(srv_xy[0], srv_xy[1])
                cr.curve_to(mx, my, mx, my, sx, sy)
                cr.stroke()

            count = len(members)
            is_sel = any(
                (m.get("id") or m.get("ip") or m.get("remote_ip")) == self._selected_id
                for m in members
                if self._selected_id is not None
            )
            if count > 1:
                rad = 11.0 if count >= 10 else 9.0
                cr.set_source_rgba(r, g, b, 0.30)
                cr.arc(sx, sy, rad + (3.0 if is_sel else 1.5), 0, math.tau)
                cr.fill()
                cr.set_source_rgb(r, g, b)
                cr.arc(sx, sy, rad, 0, math.tau)
                cr.fill()
                cr.select_font_face("monospace", 0, 1)
                cr.set_font_size(9.5)
                cnt_txt = str(count)
                ext = cr.text_extents(cnt_txt)
                cr.set_source_rgb(0.05, 0.08, 0.06) if dark else cr.set_source_rgb(1.0, 1.0, 1.0)
                cr.move_to(sx - ext.width / 2.0 - ext.x_bearing, sy + ext.height / 2.0)
                cr.show_text(cnt_txt)
            else:
                cr.set_source_rgba(r, g, b, 0.26)
                cr.arc(sx, sy, 9.0 if is_sel else 6.0, 0, math.tau)
                cr.fill()
                cr.set_source_rgb(r, g, b)
                cr.arc(sx, sy, 4.8 if is_sel else 3.3, 0, math.tau)
                cr.fill()
            self._screen_clusters.append((sx, sy, members))

        if srv_xy is not None:
            r, g, b = _semantic_rgb("nominal", dark)
            cr.set_source_rgba(r, g, b, 0.25)
            cr.arc(srv_xy[0], srv_xy[1], 11.0, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(r, g, b)
            cr.arc(srv_xy[0], srv_xy[1], 5.5, 0, math.tau)
            cr.fill()

        # Hint discreto de zoom
        cr.select_font_face("sans-serif", 0, 0)
        cr.set_font_size(9.5)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.45) if dark else cr.set_source_rgba(0.0, 0.0, 0.0, 0.45)
        cr.move_to(10.0, height - 8.0)
        cr.show_text(i18n_t("network.map_zoom_hint", fallback="Ctrl + rueda para zoom · Arrastrar para mover"))
