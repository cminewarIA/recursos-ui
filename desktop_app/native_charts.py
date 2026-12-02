#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Gráficas Vectoriales y Mapa GeoIP 100 % Nativos (GTK 4 + Cairo)
- RadialGaugeWidget: Arco segmentado con cifra tabular central y estado semántico.
- AreaChartWidget: Serie temporal suavizada con media discontinua, pico y resumen.
- HorizontalBarListWidget: Ranking proporcional con cifras tabulares a la derecha.
- NativeGeoMapWidget: Mapa vectorial mundial interactivo (zoom, arrastre y selección de pines) sin WebView.
"""

import math

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk

# Contornos vectoriales simplificados de continentes (lat, lon) para renderizado offline ultrarrápido
_WORLD_POLYGONS = [
    # América del Norte
    [
        (70, -165), (72, -130), (62, -92), (55, -58), (44, -64), (30, -81),
        (25, -80), (29, -95), (18, -96), (14, -84), (9, -78), (15, -92),
        (23, -106), (32, -117), (49, -125), (60, -148), (65, -166),
    ],
    # Groenlandia
    [(82, -35), (75, -18), (60, -44), (66, -54), (78, -68)],
    # América del Sur
    [
        (11, -74), (10, -61), (1, -50), (-6, -35), (-23, -43), (-35, -54),
        (-54, -68), (-53, -74), (-38, -73), (-18, -71), (-5, -81), (5, -78),
    ],
    # Europa
    [
        (36, -9), (43, -9), (48, -4), (51, 2), (54, 8), (58, 5), (70, 20),
        (70, 31), (60, 30), (55, 21), (46, 30), (41, 29), (37, 23), (40, 18),
        (45, 13), (43, 5), (36, -5),
    ],
    # Reino Unido / Irlanda
    [(50, -5), (58, -5), (58, -1), (51, 1)],
    # África
    [
        (35, -6), (37, 10), (31, 32), (12, 44), (11, 51), (-2, 41), (-15, 40),
        (-26, 33), (-34, 20), (-34, 18), (-18, 12), (-5, 12), (4, 9), (5, -8),
        (15, -17), (28, -13),
    ],
    # Madagascar
    [(-12, 49), (-16, 50), (-25, 47), (-25, 44), (-16, 44)],
    # Asia
    [
        (70, 31), (73, 75), (75, 110), (68, 175), (60, 165), (52, 141),
        (40, 129), (35, 129), (31, 122), (22, 114), (10, 106), (1, 104),
        (16, 97), (22, 88), (8, 77), (23, 68), (25, 56), (13, 45),
        (29, 34), (36, 36), (41, 29), (47, 39), (55, 42),
    ],
    # Japón
    [(31, 130), (35, 140), (43, 145), (41, 140), (34, 131)],
    # Indonesia / Filipinas (simplificado)
    [(5, 95), (-6, 106), (-8, 115), (-5, 120), (1, 109)],
    [(18, 120), (14, 123), (7, 126), (9, 122)],
    # Australia
    [
        (-12, 130), (-11, 142), (-25, 153), (-38, 149), (-38, 140),
        (-34, 115), (-21, 114),
    ],
    # Nueva Zelanda
    [(-35, 173), (-41, 175), (-46, 167), (-41, 171)],
]


def _is_dark_mode():
    try:
        return Adw.StyleManager.get_default().get_dark()
    except Exception:
        return False


def _semantic_rgb(level="nominal", dark=False):
    """Colores semánticos de telemetría compatibles con GNOME claro/oscuro."""
    if level == "critical":
        return (0.98, 0.44, 0.48) if dark else (0.78, 0.14, 0.18)
    if level == "warning":
        return (0.98, 0.75, 0.24) if dark else (0.76, 0.47, 0.04)
    if level == "info":
        return (0.45, 0.72, 0.99) if dark else (0.14, 0.44, 0.80)
    if level == "secondary":
        return (0.68, 0.56, 0.98) if dark else (0.44, 0.28, 0.78)
    # nominal
    return (0.46, 0.88, 0.56) if dark else (0.11, 0.50, 0.26)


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


class RadialGaugeWidget(Gtk.DrawingArea):
    """Anillo radial segmentado nativo en Cairo con cifra central y etiqueta de estado."""

    def __init__(self, title="", size=144):
        super().__init__()
        self._title = title
        self._percent = 0.0
        self._value_text = "0%"
        self._subtitle = ""
        self._status_text = ""
        self._level = "nominal"
        self.set_content_width(size)
        self.set_content_height(size + 26)
        self.set_draw_func(self._on_draw)

    def update_value(self, percent, value_text=None, subtitle="", status_text="", level=None):
        try:
            self._percent = max(0.0, min(100.0, float(percent or 0.0)))
        except Exception:
            self._percent = 0.0
        self._value_text = value_text if value_text is not None else f"{self._percent:.0f}%"
        self._subtitle = str(subtitle or "")
        self._status_text = str(status_text or "")
        self._level = level or _level_for_pct(self._percent)
        self.queue_draw()

    def _on_draw(self, _area, cr, width, height):
        dark = _is_dark_mode()
        cx = width / 2.0
        gauge_h = height - 24.0
        cy = gauge_h / 2.0 + 4.0
        radius = max(24.0, min(cx, gauge_h / 2.0) - 12.0)
        line_w = max(7.0, radius * 0.16)

        start_ang = math.radians(135.0)
        sweep_total = math.radians(270.0)
        end_ang = start_ang + sweep_total

        # Pista de fondo
        if dark:
            cr.set_source_rgba(1.0, 1.0, 1.0, 0.12)
        else:
            cr.set_source_rgba(0.0, 0.0, 0.0, 0.10)
        cr.set_line_width(line_w)
        cr.set_line_cap(1)  # CAIRO_LINE_CAP_ROUND
        cr.arc(cx, cy, radius, start_ang, end_ang)
        cr.stroke()

        # Arco activo
        r, g, b = _semantic_rgb(self._level, dark)
        if self._percent > 0.5:
            active_end = start_ang + sweep_total * (self._percent / 100.0)
            cr.set_source_rgb(r, g, b)
            cr.set_line_width(line_w)
            cr.arc(cx, cy, radius, start_ang, active_end)
            cr.stroke()

        # Cifra central tabular
        fg = (0.95, 0.96, 0.95) if dark else (0.11, 0.13, 0.12)
        muted = (0.68, 0.72, 0.70) if dark else (0.40, 0.44, 0.42)

        cr.select_font_face("monospace", 0, 1)
        cr.set_font_size(max(13.0, radius * 0.38))
        ext = cr.text_extents(self._value_text)
        cr.set_source_rgb(*fg)
        cr.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy + ext.height / 2.0 - 4.0)
        cr.show_text(self._value_text)

        # Subtítulo dentro del arco
        if self._subtitle:
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(10.5)
            sub = self._subtitle[:18]
            sext = cr.text_extents(sub)
            cr.set_source_rgb(*muted)
            cr.move_to(cx - sext.width / 2.0 - sext.x_bearing, cy + radius * 0.52)
            cr.show_text(sub)

        # Título inferior + estado textual
        label = self._title
        if self._status_text:
            label = f"{self._title} · {self._status_text}"
        cr.select_font_face("sans-serif", 0, 1)
        cr.set_font_size(11.5)
        lext = cr.text_extents(label)
        cr.set_source_rgb(*fg)
        cr.move_to(cx - lext.width / 2.0 - lext.x_bearing, height - 6.0)
        cr.show_text(label)


class AreaChartWidget(Gtk.DrawingArea):
    """Gráfica temporal de área suavizada con media discontinua, pico anotado y resumen."""

    def __init__(self, title="", unit="%", height=168, primary_level="nominal", secondary_level="info"):
        super().__init__()
        self._title = title
        self._unit = unit
        self._primary_level = primary_level
        self._secondary_level = secondary_level
        self._series_a = []
        self._series_b = []
        self._label_a = ""
        self._label_b = ""
        self._fixed_max = None
        self._hover_idx = -1
        self.set_content_height(height)
        self.set_hexpand(True)
        self.set_draw_func(self._on_draw)

        motion = Gtk.EventControllerMotion.new()
        motion.connect("motion", self._on_motion)
        motion.connect("leave", self._on_leave)
        self.add_controller(motion)

    def set_data(self, series_a, series_b=None, label_a="", label_b="", unit=None, fixed_max=None):
        self._series_a = [float(v) for v in (series_a or []) if v is not None]
        self._series_b = [float(v) for v in (series_b or []) if v is not None]
        self._label_a = str(label_a or "")
        self._label_b = str(label_b or "")
        if unit is not None:
            self._unit = unit
        self._fixed_max = fixed_max
        self.queue_draw()

    def _on_motion(self, _ctrl, x, _y):
        n = len(self._series_a)
        w = self.get_width()
        if n < 2 or w <= 40:
            self._hover_idx = -1
            return
        pad_l, pad_r = 12.0, 12.0
        rel = max(0.0, min(1.0, (x - pad_l) / max(1.0, w - pad_l - pad_r)))
        self._hover_idx = int(round(rel * (n - 1)))
        self.queue_draw()

    def _on_leave(self, _ctrl):
        self._hover_idx = -1
        self.queue_draw()

    def _fmt_val(self, v):
        if self._unit == "%":
            return f"{v:.1f}%"
        if self._unit == "B/s":
            if v >= 1024 * 1024:
                return f"{v / (1024 * 1024):.2f} MB/s"
            if v >= 1024:
                return f"{v / 1024:.1f} KB/s"
            return f"{v:.0f} B/s"
        if self._unit:
            return f"{v:.1f} {self._unit}"
        return f"{v:.1f}"

    def _on_draw(self, _area, cr, width, height):
        dark = _is_dark_mode()
        fg = (0.94, 0.95, 0.94) if dark else (0.12, 0.14, 0.13)
        muted = (0.64, 0.68, 0.66) if dark else (0.42, 0.46, 0.44)
        grid_rgba = (1.0, 1.0, 1.0, 0.08) if dark else (0.0, 0.0, 0.0, 0.07)

        pad_l, pad_r, pad_t, pad_b = 12.0, 12.0, 30.0, 22.0
        plot_w = max(20.0, width - pad_l - pad_r)
        plot_h = max(20.0, height - pad_t - pad_b)

        # Cabecera (título + Media · Pico · Actual)
        cr.select_font_face("sans-serif", 0, 1)
        cr.set_font_size(12.0)
        cr.set_source_rgb(*fg)
        cr.move_to(pad_l, 17.0)
        cr.show_text(self._title)

        vals = self._series_a
        vals_b = self._series_b
        if len(vals) < 2:
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(11.5)
            cr.set_source_rgb(*muted)
            msg = "Esperando muestras..."
            ext = cr.text_extents(msg)
            cr.move_to(width / 2.0 - ext.width / 2.0, height / 2.0)
            cr.show_text(msg)
            return

        avg_v = sum(vals) / len(vals)
        peak_v = max(vals)
        cur_v = vals[-1]
        summary = f"Media {self._fmt_val(avg_v)} · Pico {self._fmt_val(peak_v)} · Actual {self._fmt_val(cur_v)}"
        cr.select_font_face("monospace", 0, 0)
        cr.set_font_size(10.5)
        sext = cr.text_extents(summary)
        cr.set_source_rgb(*muted)
        cr.move_to(max(pad_l + 120.0, width - pad_r - sext.width), 17.0)
        cr.show_text(summary)

        all_vals = vals + vals_b
        max_v = self._fixed_max if self._fixed_max is not None else max(max(all_vals) * 1.15, 1.0)
        min_v = 0.0

        # Rejilla horizontal discreta
        cr.set_line_width(1.0)
        cr.set_source_rgba(*grid_rgba)
        for frac in (0.0, 0.33, 0.66, 1.0):
            yy = pad_t + plot_h * frac
            cr.move_to(pad_l, yy)
            cr.line_to(pad_l + plot_w, yy)
        cr.stroke()

        def _xy(series, idx):
            n = max(1, len(series) - 1)
            px = pad_l + (idx / n) * plot_w
            norm = (series[idx] - min_v) / max(1e-6, (max_v - min_v))
            py = pad_t + plot_h * (1.0 - max(0.0, min(1.0, norm)))
            return px, py

        def _draw_series(series, level, fill_alpha):
            if len(series) < 2:
                return
            r, g, b = _semantic_rgb(level, dark)
            pts = [_xy(series, i) for i in range(len(series))]
            # Área suavizada
            cr.move_to(pts[0][0], pad_t + plot_h)
            cr.line_to(pts[0][0], pts[0][1])
            for i in range(1, len(pts)):
                mx = (pts[i - 1][0] + pts[i][0]) / 2.0
                cr.curve_to(mx, pts[i - 1][1], mx, pts[i][1], pts[i][0], pts[i][1])
            cr.line_to(pts[-1][0], pad_t + plot_h)
            cr.close_path()
            cr.set_source_rgba(r, g, b, fill_alpha)
            cr.fill()

            # Trazo superior
            cr.move_to(pts[0][0], pts[0][1])
            for i in range(1, len(pts)):
                mx = (pts[i - 1][0] + pts[i][0]) / 2.0
                cr.curve_to(mx, pts[i - 1][1], mx, pts[i][1], pts[i][0], pts[i][1])
            cr.set_source_rgb(r, g, b)
            cr.set_line_width(2.0)
            cr.stroke()

        if len(vals_b) >= 2:
            _draw_series(vals_b, self._secondary_level, 0.14 if dark else 0.12)
        _draw_series(vals, self._primary_level, 0.22 if dark else 0.17)

        # Línea discontinua de media
        avg_norm = (avg_v - min_v) / max(1e-6, (max_v - min_v))
        avg_y = pad_t + plot_h * (1.0 - max(0.0, min(1.0, avg_norm)))
        r_a, g_a, b_a = _semantic_rgb(self._primary_level, dark)
        cr.save()
        cr.set_dash([5.0, 4.0])
        cr.set_line_width(1.2)
        cr.set_source_rgba(r_a, g_a, b_a, 0.65)
        cr.move_to(pad_l, avg_y)
        cr.line_to(pad_l + plot_w, avg_y)
        cr.stroke()
        cr.restore()

        # Marcador de pico
        peak_idx = vals.index(peak_v)
        pkx, pky = _xy(vals, peak_idx)
        cr.set_source_rgb(r_a, g_a, b_a)
        cr.arc(pkx, pky, 3.5, 0, math.tau)
        cr.fill()

        # Cursor interactivo al pasar el ratón
        if 0 <= self._hover_idx < len(vals):
            hx, hy = _xy(vals, self._hover_idx)
            cr.set_source_rgba(*fg, 0.35)
            cr.set_line_width(1.0)
            cr.move_to(hx, pad_t)
            cr.line_to(hx, pad_t + plot_h)
            cr.stroke()
            cr.set_source_rgb(r_a, g_a, b_a)
            cr.arc(hx, hy, 4.5, 0, math.tau)
            cr.fill()
            tip = self._fmt_val(vals[self._hover_idx])
            if 0 <= self._hover_idx < len(vals_b):
                tip += f" / {self._fmt_val(vals_b[self._hover_idx])}"
            cr.select_font_face("monospace", 0, 1)
            cr.set_font_size(10.5)
            text_w = cr.text_extents(tip).width
            tx = min(max(pad_l + 4.0, hx - text_w / 2.0), width - pad_r - text_w - 4.0)
            cr.set_source_rgb(*fg)
            cr.move_to(tx, height - 5.0)
            cr.show_text(tip)
        elif self._label_a or self._label_b:
            legend = self._label_a + (f"  ·  {self._label_b}" if self._label_b else "")
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(10.0)
            cr.set_source_rgb(*muted)
            cr.move_to(pad_l, height - 5.0)
            cr.show_text(legend)


class HorizontalBarListWidget(Gtk.DrawingArea):
    """Barras horizontales proporcionales con cifras tabulares alineadas a la derecha."""

    def __init__(self, row_height=28):
        super().__init__()
        self._items = []  # list of (label, pct_0_100, right_text, level)
        self._row_h = row_height
        self.set_hexpand(True)
        self.set_content_height(120)
        self.set_draw_func(self._on_draw)

    def set_items(self, items):
        self._items = list(items or [])
        target_h = max(48, len(self._items) * self._row_h + 10)
        self.set_content_height(target_h)
        self.queue_draw()

    def _on_draw(self, _area, cr, width, height):
        dark = _is_dark_mode()
        fg = (0.94, 0.95, 0.94) if dark else (0.12, 0.14, 0.13)
        muted = (0.64, 0.68, 0.66) if dark else (0.42, 0.46, 0.44)
        track = (1.0, 1.0, 1.0, 0.09) if dark else (0.0, 0.0, 0.0, 0.08)

        if not self._items:
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(11.5)
            cr.set_source_rgb(*muted)
            cr.move_to(12.0, height / 2.0 + 4.0)
            cr.show_text("Sin elementos activos")
            return

        y = 6.0
        for label, pct, right_text, level in self._items:
            p = max(0.0, min(100.0, float(pct or 0.0)))
            cr.select_font_face("sans-serif", 0, 0)
            cr.set_font_size(11.5)
            cr.set_source_rgb(*fg)
            cr.move_to(8.0, y + 12.0)
            cr.show_text(str(label or "")[:36])

            cr.select_font_face("monospace", 0, 1)
            cr.set_font_size(11.0)
            rtxt = str(right_text or "")
            rext = cr.text_extents(rtxt)
            cr.set_source_rgb(*fg)
            cr.move_to(width - 8.0 - rext.width, y + 12.0)
            cr.show_text(rtxt)

            # Barra proporcional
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
    """Mapa GeoIP vectorial 100 % nativo en Cairo con zoom, pan y selección de conexiones."""

    def __init__(self, on_select_connection=None):
        super().__init__()
        self._connections = []
        self._server_node = None
        self._selected_id = None
        self._on_select = on_select_connection
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._drag_origin = (0.0, 0.0)
        self._screen_pins = []  # (sx, sy, conn_dict)

        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_content_height(300)
        self.set_draw_func(self._on_draw)

        # Zoom con rueda
        scroll = Gtk.EventControllerScroll.new(Gtk.EventControllerScrollFlags.VERTICAL)
        scroll.connect("scroll", self._on_scroll)
        self.add_controller(scroll)

        # Arrastre (pan)
        drag = Gtk.GestureDrag.new()
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-update", self._on_drag_update)
        self.add_controller(drag)

        # Clic en pin
        click = Gtk.GestureClick.new()
        click.connect("pressed", self._on_click)
        self.add_controller(click)

    def reset_view(self):
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.queue_draw()

    def adjust_zoom(self, factor):
        self._zoom = max(1.0, min(6.0, self._zoom * factor))
        self.queue_draw()

    def set_geo_data(self, connections, server_node=None):
        self._connections = [
            c for c in (connections or [])
            if isinstance(c, dict) and c.get("lat") is not None and c.get("lng") is not None
        ]
        self._server_node = server_node if isinstance(server_node, dict) else None
        self.queue_draw()

    def _project(self, lat, lon, width, height):
        x_norm = (float(lon) + 180.0) / 360.0
        y_norm = (90.0 - float(lat)) / 180.0
        cx = width / 2.0
        cy = height / 2.0
        sx = (x_norm * width - cx) * self._zoom + cx + self._pan_x
        sy = (y_norm * height - cy) * self._zoom + cy + self._pan_y
        return sx, sy

    def _on_scroll(self, _ctrl, _dx, dy):
        self.adjust_zoom(1.18 if dy < 0 else (1.0 / 1.18))
        return True

    def _on_drag_begin(self, _gesture, _x, _y):
        self._drag_origin = (self._pan_x, self._pan_y)

    def _on_drag_update(self, _gesture, ox, oy):
        self._pan_x = self._drag_origin[0] + ox
        self._pan_y = self._drag_origin[1] + oy
        self.queue_draw()

    def _on_click(self, _gesture, _n, x, y):
        best = None
        best_d = 18.0
        for sx, sy, conn in self._screen_pins:
            d = math.hypot(sx - x, sy - y)
            if d < best_d:
                best_d = d
                best = conn
        if best is not None:
            self._selected_id = best.get("id") or best.get("ip") or best.get("remote_ip")
            self.queue_draw()
            if callable(self._on_select):
                self._on_select(best)

    def _on_draw(self, _area, cr, width, height):
        dark = _is_dark_mode()
        # Fondo oceánico limpio
        if dark:
            cr.set_source_rgb(0.08, 0.11, 0.14)
        else:
            cr.set_source_rgb(0.91, 0.94, 0.96)
        cr.rectangle(0, 0, width, height)
        cr.fill()

        # Rejilla lat/lon sutil
        cr.set_line_width(0.8)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.06) if dark else cr.set_source_rgba(0.0, 0.0, 0.0, 0.06)
        for lon in range(-150, 180, 30):
            x0, y0 = self._project(85, lon, width, height)
            x1, y1 = self._project(-85, lon, width, height)
            cr.move_to(x0, y0)
            cr.line_to(x1, y1)
        for lat in range(-60, 90, 30):
            x0, y0 = self._project(lat, -180, width, height)
            x1, y1 = self._project(lat, 180, width, height)
            cr.move_to(x0, y0)
            cr.line_to(x1, y1)
        cr.stroke()

        # Continentes vectoriales
        for poly in _WORLD_POLYGONS:
            if not poly:
                continue
            pts = [self._project(lat, lon, width, height) for lat, lon in poly]
            cr.move_to(pts[0][0], pts[0][1])
            for px, py in pts[1:]:
                cr.line_to(px, py)
            cr.close_path()
            if dark:
                cr.set_source_rgb(0.16, 0.21, 0.24)
            else:
                cr.set_source_rgb(0.80, 0.85, 0.82)
            cr.fill_preserve()
            if dark:
                cr.set_source_rgba(1.0, 1.0, 1.0, 0.12)
            else:
                cr.set_source_rgba(0.0, 0.0, 0.0, 0.12)
            cr.set_line_width(0.9)
            cr.stroke()

        # Nodo servidor
        srv_xy = None
        if self._server_node and self._server_node.get("lat") is not None and self._server_node.get("lng") is not None:
            srv_xy = self._project(self._server_node["lat"], self._server_node["lng"], width, height)

        self._screen_pins = []
        for conn in self._connections[:160]:
            try:
                sx, sy = self._project(conn["lat"], conn["lng"], width, height)
            except Exception:
                continue
            direction = str(conn.get("direction") or "outgoing").lower()
            if direction == "blocked":
                level = "critical"
            elif direction == "incoming":
                level = "warning"
            else:
                level = "info"
            r, g, b = _semantic_rgb(level, dark)

            # Arco desde servidor
            if srv_xy is not None:
                mx = (srv_xy[0] + sx) / 2.0
                my = (srv_xy[1] + sy) / 2.0 - min(45.0, math.hypot(sx - srv_xy[0], sy - srv_xy[1]) * 0.18)
                cr.set_source_rgba(r, g, b, 0.42)
                cr.set_line_width(1.3)
                cr.move_to(srv_xy[0], srv_xy[1])
                cr.curve_to(mx, my, mx, my, sx, sy)
                cr.stroke()

            cid = conn.get("id") or conn.get("ip") or conn.get("remote_ip")
            is_sel = cid is not None and cid == self._selected_id
            cr.set_source_rgba(r, g, b, 0.26)
            cr.arc(sx, sy, 9.0 if is_sel else 6.0, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(r, g, b)
            cr.arc(sx, sy, 4.6 if is_sel else 3.2, 0, math.tau)
            cr.fill()
            self._screen_pins.append((sx, sy, conn))

        if srv_xy is not None:
            r, g, b = _semantic_rgb("nominal", dark)
            cr.set_source_rgba(r, g, b, 0.25)
            cr.arc(srv_xy[0], srv_xy[1], 11.0, 0, math.tau)
            cr.fill()
            cr.set_source_rgb(r, g, b)
            cr.arc(srv_xy[0], srv_xy[1], 5.5, 0, math.tau)
            cr.fill()
