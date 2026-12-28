#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Vistas 100 % Nativas en GTK 4 + Libadwaita
Paridad funcional completa con la interfaz web:
- Modales transversales: ChartInspectorDialog (Live/20m/1h/6h/24h/Todo + pan) y NetworkDevicesDialog.
- Confirmaciones Adw.AlertDialog para toda acción destructiva.
- Inicio, Equipo, Red, Programas, Sistema y DeX USB alineados con server.py.
"""

import concurrent.futures
import math
import os
import re
import shutil
import subprocess
import threading
import unicodedata
import urllib.parse
import webbrowser


_GTK_GOOGLE_SECRET_PATTERNS = (
    re.compile(r"(?i)\bauthorization\s*[:=]\s*(?:bearer|basic|digest|token)\s+[^\s,;\"']+"),
    re.compile(r"(?i)\b(?:authorization|x-api-key|x-goog-api-key|x-device-token|x-session-token)\s*[:=]\s*[^\s,;\"']+"),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-~+/=]{8,}"),
    re.compile(r"(?i)\b(?:set-cookie|cookie)\s*[:=]\s*[^;\r\n]+"),
    re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^\s/@\"']+:[^\s/@\"']*@[^\s\"']+"),
    re.compile(r"(?i)\bhttps?://(?:localhost|127(?:\.\d{1,3}){3}|10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|\[::1\]|[a-z0-9.-]+\.(?:local|lan|home\.arpa|internal|intranet))(?::\d+)?(?:/[^\s\"']*)?"),
    re.compile(r"\b(?:127(?:\.\d{1,3}){3}|10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b"),
    re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{20,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_\-]{16,}|xox[baprs]-[A-Za-z0-9\-]{12,})\b"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}(?:\.[A-Za-z0-9_\-]{6,})?\b"),
    re.compile(r"(?i)(?:[?&]|\b)(?:password|passwd|pwd|secret|token|access_token|refresh_token|session|session_id|sid|api_key|apikey|client_secret|auth|cookie|key)\s*[:=]\s*[^\s&,;\"']+"),
    re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    re.compile(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b"),
)


def _sanitize_google_error_query(raw_text, max_len=120):
    s = str(raw_text or "").replace("\r", " ").replace("\n", " ")
    for rx in _GTK_GOOGLE_SECRET_PATTERNS:
        s = rx.sub(" ", s)
    s = re.sub(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?\b", " ", s)
    s = re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b", " ", s)
    s = re.sub(r"0x[0-9a-fA-F]+", " ", s)
    s = re.sub(r"\[\d+\]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:max_len]


def _build_google_error_url(item):
    if not isinstance(item, dict):
        return "https://www.google.com/search?q=linux+error"
    q = _sanitize_google_error_query(item.get("google_query") or "", max_len=120)
    if not q:
        u = _sanitize_google_error_query(item.get("unit") or item.get("category") or "", max_len=36)
        if u.lower() in ("system", "sys", "linux", "unknown"):
            u = ""
        code_s = _sanitize_google_error_query(item.get("code") or "", max_len=40)
        msg = _sanitize_google_error_query(
            item.get("sample_message") or item.get("error") or item.get("message") or item.get("title") or item.get("summary") or "",
            max_len=95,
        )
        parts = []
        if u and u.lower() not in msg.lower():
            parts.append(u)
        if code_s and code_s.lower() not in msg.lower():
            parts.append(code_s)
        if msg:
            parts.append(msg)
        q = " ".join(parts).strip() or "linux error"
    return f"https://www.google.com/search?q={urllib.parse.quote_plus(q[:120])}"


def _open_external_url(url):
    u = str(url or "").strip()
    if not u:
        return
    try:
        Gio.AppInfo.launch_default_for_uri(u, None)
        return
    except Exception:
        pass
    try:
        webbrowser.open(u)
    except Exception:
        pass

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

_GST_DECODERS_FIXED = False

def _ensure_gstreamer_safe_decoders():
    """Desprioriza decodificadores CUDA nvcodec sin soporte en GStreamer para que Gtk.MediaFile use CPU/VA-API."""
    global _GST_DECODERS_FIXED
    if _GST_DECODERS_FIXED:
        return
    try:
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)
        reg = Gst.Registry.get()
        if reg is not None:
            for feat in reg.get_feature_list_by_plugin("nvcodec"):
                if feat.get_name().endswith("dec"):
                    feat.set_rank(Gst.Rank.NONE)
        _GST_DECODERS_FIXED = True
    except Exception:
        pass

HAS_VTE = False
Vte = None
try:
    gi.require_version("Vte", "3.91")
    from gi.repository import Vte as _Vte

    Vte = _Vte
    HAS_VTE = True
except Exception:
    pass

from native_charts import (
    AreaChartWidget,
    HorizontalBarListWidget,
    NativeGeoMapWidget,
    RadialGaugeWidget,
    StackedAreaChartWidget,
)
from native_core import (
    fmt_bytes,
    fmt_pct,
    fmt_speed,
    fmt_temp,
    get_active_locale,
    get_android_client_version,
    get_app_version,
    get_server_bundled_version,
    i18n_t,
)


def _safe_finite_float(val, default=0.0):
    try:
        fv = float(val)
        return fv if math.isfinite(fv) else default
    except Exception:
        return default


def _fmt_vf_elapsed(sec_raw):
    try:
        sec = float(sec_raw or 0)
    except Exception:
        return "0s"
    if not math.isfinite(sec) or sec <= 0:
        return "0s"
    total = int(sec)
    d = total // 86400
    h = (total % 86400) // 3600
    m = (total % 3600) // 60
    s = total % 60
    if d > 0:
        return f"{d}d {h}h"
    if h > 0:
        return f"{h}h {m}m {s}s"
    if m > 0:
        return f"{m}m {s}s"
    return f"{s}s"


def _fmt_vf_mem_mb(mb_raw):
    try:
        mb = float(mb_raw or 0)
    except Exception:
        return "0 MB"
    if not math.isfinite(mb) or mb <= 0:
        return "0 MB"
    if mb >= 1024:
        return f"{mb / 1024.0:.1f} GB"
    return f"{int(round(mb))} MB"


def _run_bg(fn, on_done=None):
    def _worker():
        try:
            res = fn()
        except Exception as exc:
            res = {"_error": str(exc)}
        if callable(on_done):
            GLib.idle_add(lambda: (on_done(res), False)[1])

    threading.Thread(target=_worker, daemon=True).start()


def _is_http_ok(res):
    if isinstance(res, tuple) and len(res) >= 2:
        body, code = res[0], res[1]
        if not (200 <= int(code or 0) < 300):
            return False
        if isinstance(body, dict) and body.get("_error"):
            return False
        return True
    return False


def _resp_body(res):
    return res[0] if isinstance(res, tuple) and res else res


def _resp_msg(res, default=""):
    body = _resp_body(res)
    if isinstance(body, dict):
        return str(body.get("message") or body.get("error") or body.get("_error") or default)
    return default


def _clear_list_box(lb):
    child = lb.get_first_child()
    while child is not None:
        nxt = child.get_next_sibling()
        lb.remove(child)
        child = nxt


def _clear_container(box):
    child = box.get_first_child()
    while child is not None:
        nxt = child.get_next_sibling()
        box.remove(child)
        child = nxt


def _confirm_action(widget, heading, body, confirm_label, on_confirm, destructive=True):
    root = widget.get_root()
    parent = root if isinstance(root, Gtk.Window) else None
    if hasattr(Adw, "AlertDialog"):
        dlg = Adw.AlertDialog(heading=heading, body=body)
        dlg.add_response("cancel", i18n_t("status.power_confirm_cancel", fallback="Cancelar"))
        dlg.add_response("confirm", confirm_label)
        if destructive:
            dlg.set_response_appearance("confirm", Adw.ResponseAppearance.DESTRUCTIVE)
        else:
            dlg.set_response_appearance("confirm", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")

        def _on_chosen(d, result):
            try:
                resp = d.choose_finish(result)
            except Exception:
                resp = "cancel"
            if resp == "confirm":
                on_confirm()

        dlg.choose(parent, None, _on_chosen)
        return
    on_confirm()


def _get_conn_ai_signature(c):
    direction = str(c.get("direction") or "outgoing").strip().lower()
    proto = str(c.get("protocol") or "TCP").strip().upper()
    l_port = int(c.get("local_port") or 0)
    r_ip = str(c.get("remote_ip") or c.get("ip") or "").strip()
    r_port = int(c.get("remote_port") or c.get("port") or 0)
    dom = str(c.get("domain") or "").strip().lower()
    svc = str(c.get("service") or "").strip()
    proc = str(c.get("process") or "").strip()
    isp = str(c.get("isp") or c.get("org") or "").strip()
    return f"{direction}|{proto}|{l_port}|{r_ip}|{r_port}|{dom}|{svc}|{proc}|{isp}"


def _make_scrolled_clamp(max_width=1180):
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.set_vexpand(True)
    sc.set_hexpand(True)
    clamp = Adw.Clamp()
    clamp.set_maximum_size(max_width)
    clamp.set_tightening_threshold(720)
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
    content.set_margin_top(18)
    content.set_margin_bottom(24)
    content.set_margin_start(18)
    content.set_margin_end(18)
    clamp.set_child(content)
    sc.set_child(clamp)
    return sc, content


def _make_mono_label(text="", css_classes=None):
    lbl = Gtk.Label(label=str(text))
    lbl.set_xalign(1.0)
    lbl.add_css_class("monospace")
    lbl.add_css_class("numeric")
    for c in (css_classes or []):
        lbl.add_css_class(c)
    return lbl


def _make_card_frame(widget):
    frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    frame.add_css_class("card")
    frame.set_margin_top(2)
    frame.set_margin_bottom(2)
    widget.set_margin_top(10)
    widget.set_margin_bottom(10)
    widget.set_margin_start(12)
    widget.set_margin_end(12)
    frame.append(widget)
    return frame


def _make_subtab_bar(tabs, on_select, active_id=None):
    """Barra segmentada horizontal con scroll automático si supera el ancho de la ventana."""
    sc = Gtk.ScrolledWindow()
    sc.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
    sc.set_propagate_natural_height(True)
    sc.set_hexpand(True)

    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
    box.add_css_class("linked")
    box.set_halign(Gtk.Align.START)
    first_btn = None
    btns = {}
    target_active = active_id if (active_id is not None and any(tid == active_id for tid, _l in tabs)) else (tabs[0][0] if tabs else None)
    for tab_id, label in tabs:
        btn = Gtk.ToggleButton(label=label)
        if first_btn is None:
            first_btn = btn
        else:
            btn.set_group(first_btn)
        if tab_id == target_active:
            btn.set_active(True)
        btn.connect("toggled", lambda b, tid=tab_id: on_select(tid) if b.get_active() else None)
        box.append(btn)
        btns[tab_id] = btn
    sc.set_child(box)
    return sc, btns


def _select_subtab_safe(btns, stack, tid, on_load=None):
    btn = btns.get(tid)
    if btn is not None and not btn.get_active():
        btn.set_active(True)
    else:
        stack.set_visible_child_name(tid)
        if callable(on_load):
            on_load(tid)


def _apply_adaptive_dialog_size(win, parent, pref_w, pref_h, min_w=340, min_h=380):
    """Ajusta el tamaño inicial de una ventana modal GTK4 al tamaño real de la ventana padre."""
    tw, th = int(pref_w), int(pref_h)
    try:
        if parent is not None and hasattr(parent, "get_width") and hasattr(parent, "get_height"):
            pw = int(parent.get_width() or 0)
            ph = int(parent.get_height() or 0)
            if pw >= min_w:
                tw = max(min_w, min(tw, pw - 28))
            if ph >= min_h:
                th = max(min_h, min(th, ph - 28))
    except Exception:
        pass
    win.set_default_size(tw, th)
    win.set_size_request(min(min_w, tw), min(min_h, th))


class ChartInspectorDialog(Adw.Window):
    """Modal interactivo de inspección histórica SQLite (En vivo/20m/1h/6h/24h/Todo + retroceso/avance)."""

    def __init__(
        self,
        parent,
        conn,
        title,
        subtitle="",
        kind="metrics",
        series_specs=None,
        entity_kind=None,
        entity_id=None,
        unit="%",
        fixed_max=None,
        right_unit="°C",
        right_max=100.0,
    ):
        super().__init__(
            transient_for=parent if isinstance(parent, Gtk.Window) else None,
            modal=True,
            title=title,
        )
        _apply_adaptive_dialog_size(self, parent, 860, 560)
        self.conn = conn
        self.kind = kind
        self.series_specs = list(series_specs or [])
        self.entity_kind = entity_kind
        self.entity_id = entity_id
        self.unit = unit
        self.fixed_max = fixed_max
        self.right_unit = right_unit
        self.right_max = right_max
        self._preset = "1200"
        self._before_ts = None
        self._after_ts = None
        self._meta = {}
        self._closed = False
        self._load_seq = 0
        self.connect("close-request", lambda *_a: (setattr(self, "_closed", True), False)[1])

        tb = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        hb.set_title_widget(Adw.WindowTitle(title=title, subtitle=subtitle or "recursos_history.db"))
        tb.add_top_bar(hb)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.set_margin_top(12)
        body.set_margin_bottom(14)
        body.set_margin_start(14)
        body.set_margin_end(14)

        preset_bar, _ = _make_subtab_bar(
            [
                ("live", i18n_t("charts.presets.live", fallback="5m")),
                ("1200", i18n_t("charts.presets.1200", fallback="20m")),
                ("3600", i18n_t("charts.presets.3600", fallback="1h")),
                ("21600", i18n_t("charts.presets.21600", fallback="6h")),
                ("86400", i18n_t("charts.presets.86400", fallback="24h")),
                ("all", i18n_t("charts.presets.all", fallback="Todo")),
            ],
            self._on_preset,
            active_id="1200",
        )
        # Por defecto marcamos 20m si queremos mostrar BD ya o 5m
        body.append(preset_bar)

        self.chart = AreaChartWidget(title=title, unit=unit, height=280)
        body.append(_make_card_frame(self.chart))

        nav_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.btn_oldest = Gtk.Button(label=i18n_t("charts.oldest", fallback="Más antiguo"))
        self.btn_back = Gtk.Button(label=f"◀ {i18n_t('charts.step_back', fallback='Retroceder')}")
        self.btn_fwd = Gtk.Button(label=f"{i18n_t('charts.step_forward', fallback='Avanzar')} ▶")
        self.btn_live = Gtk.Button(label=i18n_t("charts.back_to_live", fallback="En vivo"))
        self.btn_live.add_css_class("suggested-action")
        self.btn_oldest.connect("clicked", lambda _b: self._step_oldest())
        self.btn_back.connect("clicked", lambda _b: self._step_back())
        self.btn_fwd.connect("clicked", lambda _b: self._step_forward())
        self.btn_live.connect("clicked", lambda _b: self._reset_live())
        for b in (self.btn_oldest, self.btn_back, self.btn_fwd, self.btn_live):
            nav_box.append(b)
        self.lbl_range = _make_mono_label("—", ["dim-label"])
        self.lbl_range.set_hexpand(True)
        nav_box.append(self.lbl_range)
        body.append(nav_box)

        self.stats_label = Gtk.Label(label="", xalign=0.0, wrap=True)
        self.stats_label.add_css_class("monospace")
        body.append(self.stats_label)

        tb.set_content(body)
        self.set_content(tb)

        kctrl = Gtk.EventControllerKey.new()
        kctrl.connect("key-pressed", lambda _c, kv, _kc, _st: (self.close(), True)[1] if kv == Gdk.KEY_Escape else False)
        self.add_controller(kctrl)

        self._load()

    def _on_preset(self, p):
        self._preset = p
        self._before_ts = None
        self._after_ts = None
        self._load()

    def _win_seconds(self):
        return 300 if self._preset == "live" else (None if self._preset == "all" else int(self._preset))

    def _step_oldest(self):
        oldest = self._meta.get("oldest_ts")
        if oldest is None:
            return
        span = self._win_seconds() or 3600
        self._after_ts = oldest
        self._before_ts = oldest + span
        self._load()

    def _step_back(self):
        ws = self._meta.get("window_start_ts")
        if ws is None:
            return
        span = self._win_seconds() or 3600
        self._before_ts = ws
        self._after_ts = ws - span
        self._load()

    def _step_forward(self):
        we = self._meta.get("window_end_ts")
        if we is None:
            return
        span = self._win_seconds() or 3600
        self._after_ts = we
        self._before_ts = we + span
        self._load()

    def _reset_live(self):
        self._before_ts = None
        self._after_ts = None
        self._load()

    def _load(self):
        self._load_seq += 1
        seq = self._load_seq
        win_arg = "all" if self._preset == "all" else str(300 if self._preset == "live" else int(self._preset))

        def _req():
            if self.kind == "ping":
                d, c = self.conn.api_get_ping_history(win_arg, self._before_ts, self._after_ts, limit=180)
                return d if c == 200 else None
            if self.kind == "entity":
                d, c = self.conn.api_get_entity_history(
                    self.entity_kind, self.entity_id, win_arg, self._before_ts, self._after_ts, limit=240
                )
                if c == 200 and isinstance(d, dict) and int(d.get("returned_samples") or 0) > 0:
                    return d
                if self.entity_kind == "router":
                    d2, c2 = self.conn.api_get_metrics_history(win_arg, self._before_ts, self._after_ts, limit=240)
                    return d2 if c2 == 200 else d
                return d if c == 200 else None
            d, c = self.conn.api_get_metrics_history(win_arg, self._before_ts, self._after_ts, limit=240)
            return d if c == 200 else None

        def _done(res):
            if self._closed or seq != self._load_seq:
                return
            if not isinstance(res, dict):
                return
            self._meta = res
            self.btn_back.set_sensitive(bool(res.get("has_older")))
            self.btn_oldest.set_sensitive(bool(res.get("has_older")))
            self.btn_fwd.set_sensitive(bool(res.get("has_newer")))

            ser = res.get("series") or {}
            ts = ser.get("date_timestamps") or ser.get("timestamps") or []
            total_s = int(res.get("total_samples") or 0)
            ret_s = int(res.get("returned_samples") or len(ts))
            t_start = ts[0] if ts else "—"
            t_end = ts[-1] if ts else "—"
            self.lbl_range.set_text(f"{t_start} → {t_end} ({ret_s}/{total_s})")

            items = []
            if self.kind == "ping":
                lvl_cycle = ["info", "nominal", "warning", "secondary"]
                for idx, tgt in enumerate((ser.get("targets") or [])[:4]):
                    items.append(
                        {
                            "label": str(tgt.get("label") or tgt.get("ip") or f"Ping {idx+1}"),
                            "data": tgt.get("data") or [],
                            "level": lvl_cycle[idx % len(lvl_cycle)],
                            "unit": "ms",
                            "axis": "left",
                        }
                    )
            elif self.entity_kind == "cpu_sensor" and self.entity_id == "*" and isinstance(ser.get("probes"), dict):
                lvl_cycle = ["thermal", "critical", "warning", "info", "secondary", "nominal"]
                for idx, (lbl, arr) in enumerate(list(ser["probes"].items())[:6]):
                    items.append(
                        {
                            "label": str(lbl),
                            "data": arr or [],
                            "level": lvl_cycle[idx % len(lvl_cycle)],
                            "unit": "°C",
                            "axis": "left",
                        }
                    )
            elif self.entity_kind == "cpu_sensor" and isinstance(ser.get("temp_c"), list):
                items.append(
                    {
                        "label": str(self.entity_id or "°C"),
                        "data": ser.get("temp_c") or [],
                        "level": "thermal",
                        "unit": "°C",
                        "axis": "left",
                    }
                )
            else:
                for sp in self.series_specs:
                    key = sp.get("key")
                    arr = ser.get(key) or []
                    if not arr and key == "disk_temp":
                        continue
                    if key == "disk_temp" and not any(v and float(v) > 0 for v in arr):
                        continue
                    items.append(
                        {
                            "label": sp.get("label") or key,
                            "data": arr,
                            "level": sp.get("level") or "nominal",
                            "unit": sp.get("unit") or self.unit,
                            "axis": sp.get("axis") or "left",
                            "dashed": bool(sp.get("dashed", False)),
                            "fill_alpha": sp.get("fill_alpha"),
                        }
                    )

            self.chart.set_multi_series(
                items,
                unit=self.unit,
                fixed_max=self.fixed_max,
                timestamps=ts,
                right_unit=self.right_unit,
                right_max=self.right_max,
            )

            stat_lines = []
            for it in items[:4]:
                nums = [float(v) for v in (it.get("data") or []) if v is not None]
                if nums:
                    u = it.get("unit") or ""
                    stat_lines.append(
                        f"{it['label']}: {i18n_t('charts.min_val', fallback='Mín')} {min(nums):.1f} {u} · "
                        f"{i18n_t('charts.avg_val', fallback='Med')} {sum(nums)/len(nums):.1f} {u} · "
                        f"{i18n_t('charts.max_val', fallback='Máx')} {max(nums):.1f} {u}"
                    )
            self.stats_label.set_text("   |   ".join(stat_lines))

        _run_bg(_req, _done)


class NetworkDevicesDialog(Adw.Window):
    """Modal de inventario completo de dispositivos y velocidad WAN/LAN en tiempo real."""

    def __init__(self, parent, conn, on_toast, initial_tab="devices"):
        super().__init__(
            transient_for=parent if isinstance(parent, Gtk.Window) else None,
            modal=True,
            title=i18n_t("overview.devices_modal_title", fallback="Dispositivos y Tráfico de Red"),
        )
        _apply_adaptive_dialog_size(self, parent, 820, 620)
        self.conn = conn
        self.on_toast = on_toast
        self._devices = []
        self._summary = {}
        self._filter_src = "online"

        tb = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        btn_ref = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        btn_ref.connect("clicked", lambda _b: self._load(force=True))
        hb.pack_end(btn_ref)
        tb.add_top_bar(hb)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_margin_top(10)
        body.set_margin_bottom(12)
        body.set_margin_start(14)
        body.set_margin_end(14)

        self.stack = Gtk.Stack()
        tab_bar, self._tab_btns = _make_subtab_bar(
            [
                ("devices", i18n_t("network.subtabs.devices", fallback="Dispositivos")),
                ("bandwidth", i18n_t("overview.tab_bandwidth_live", fallback="Velocidad en vivo")),
            ],
            lambda tid: self.stack.set_visible_child_name(tid),
        )
        body.append(tab_bar)

        # Tab Dispositivos
        dev_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        filt_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        fbar, _ = _make_subtab_bar(
            [("online", "Conectados"), ("all", "Todos"), ("asus", "Router"), ("pihole", "Pi-hole")],
            self._on_filter_src,
        )
        self.entry_q = Gtk.SearchEntry()
        self.entry_q.set_placeholder_text(i18n_t("network.search_devices", fallback="Buscar dispositivo, IP o MAC..."))
        self.entry_q.set_hexpand(True)
        self.entry_q.connect("search-changed", lambda _e: self._render())
        filt_row.append(fbar)
        filt_row.append(self.entry_q)
        dev_box.append(filt_row)

        sc1 = Gtk.ScrolledWindow()
        sc1.set_vexpand(True)
        self.dev_list = Gtk.ListBox()
        self.dev_list.add_css_class("boxed-list")
        self.dev_list.set_selection_mode(Gtk.SelectionMode.NONE)
        sc1.set_child(self.dev_list)
        dev_box.append(sc1)
        self.stack.add_named(dev_box, "devices")

        # Tab Velocidad
        bw_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.lbl_bw_kpi = Gtk.Label(label="—", xalign=0.0, wrap=True)
        self.lbl_bw_kpi.add_css_class("monospace")
        bw_box.append(_make_card_frame(self.lbl_bw_kpi))

        sc2 = Gtk.ScrolledWindow()
        sc2.set_vexpand(True)
        self.bw_list = Gtk.ListBox()
        self.bw_list.add_css_class("boxed-list")
        self.bw_list.set_selection_mode(Gtk.SelectionMode.NONE)
        sc2.set_child(self.bw_list)
        bw_box.append(sc2)
        self.stack.add_named(bw_box, "bandwidth")

        self.stack.set_vexpand(True)
        body.append(self.stack)
        tb.set_content(body)
        self.set_content(tb)

        _select_subtab_safe(self._tab_btns, self.stack, initial_tab)

        kctrl = Gtk.EventControllerKey.new()
        kctrl.connect("key-pressed", lambda _c, kv, _kc, _st: (self.close(), True)[1] if kv == Gdk.KEY_Escape else False)
        self.add_controller(kctrl)
        self._load_seq = 0
        self._closed = False
        self.connect("close-request", lambda *_a: (setattr(self, "_closed", True), False)[1])
        self._load(force=False)

    def _on_filter_src(self, src):
        self._filter_src = src
        self._render()

    def _load(self, force=False):
        self._load_seq += 1
        seq = self._load_seq
        path = "/api/network/devices-db?refresh=1" if force else "/api/network/devices-db"
        _run_bg(lambda: self.conn.api_get(path, timeout=8.0), lambda res, s=seq: self._on_loaded(res, s))

    def _on_loaded(self, res, seq=None):
        if self._closed or (seq is not None and seq != self._load_seq):
            return
        if not _is_http_ok(res):
            return
        data = _resp_body(res) or {}
        self._devices = data.get("devices") or []
        self._summary = data.get("summary") or {}
        self._render()

    def _render(self):
        q = self.entry_q.get_text().strip().lower()
        _clear_list_box(self.dev_list)
        _clear_list_box(self.bw_list)

        s = self._summary
        wan_d = fmt_speed(s.get("router_wan_rx_bytes_sec") or 0)
        wan_u = fmt_speed(s.get("router_wan_tx_bytes_sec") or 0)
        lan_t = fmt_speed((s.get("router_lan_rx_bytes_sec") or 0) + (s.get("router_lan_tx_bytes_sec") or 0))
        src_lbl = s.get("router_traffic_source") or s.get("router_model") or "LAN"
        self.lbl_bw_kpi.set_text(
            f"WAN ↓ {wan_d}   ↑ {wan_u}   |   LAN {lan_t}   |   {src_lbl}   |   "
            f"{s.get('online_clients', 0)}/{len(self._devices)} online"
        )

        items = []
        for d in self._devices:
            online = bool(d.get("online") or d.get("is_online"))
            sources = [str(x).lower() for x in (d.get("sources") or [])]
            if self._filter_src == "online" and not online:
                continue
            if self._filter_src == "asus" and not (d.get("asus_node") or "asus" in sources or "router" in sources):
                continue
            if self._filter_src == "pihole" and not (int(d.get("pihole_queries") or 0) > 0 or "pihole" in sources):
                continue
            hay = f"{d.get('name', '')} {d.get('ip', '')} {d.get('mac', '')} {d.get('vendor', '')}".lower()
            if q and q not in hay:
                continue
            items.append(d)

        for d in items[:120]:
            nm = str(d.get("name") or d.get("ip") or "Equipo")
            ip = str(d.get("ip") or "")
            mac = str(d.get("mac") or "")
            online = bool(d.get("online") or d.get("is_online"))
            band = d.get("band") or d.get("conn_type") or ""
            sub = f"{ip or '—'} · {mac or '—'} · {band} · {'Online' if online else d.get('last_seen') or 'Offline'}".strip(" ·")
            row = Adw.ActionRow(title=nm, subtitle=sub)
            row.add_suffix(_make_mono_label(f"↓ {fmt_speed(d.get('wan_speed_down') or d.get('speed_down') or 0)}"))
            if mac and not d.get("is_server") and not d.get("is_gateway"):
                b_wol = Gtk.Button(label="WoL")
                b_wol.set_valign(Gtk.Align.CENTER)
                b_wol.connect(
                    "clicked",
                    lambda _b, m=mac, i=ip, n=nm: _run_bg(
                        lambda: self.conn.api_post("/api/wol/wake", {"mac": m, "ip": i, "name": n}),
                        lambda r: self.on_toast(_resp_msg(r, f"WoL → {n}")),
                    ),
                )
                row.add_suffix(b_wol)
            if online and ip and not d.get("is_server") and not d.get("is_gateway"):
                b_off = Gtk.Button(label=i18n_t("overview.sleep_btn", fallback="Apagar"))
                b_off.add_css_class("destructive-action")
                b_off.set_valign(Gtk.Align.CENTER)
                b_off.connect(
                    "clicked",
                    lambda _b, m=mac, i=ip, n=nm: _confirm_action(
                        self,
                        i18n_t("status.power_confirm_title", fallback="¿Apagar dispositivo?"),
                        f"{n} ({i})",
                        i18n_t("overview.sleep_btn", fallback="Apagar"),
                        lambda: _run_bg(
                            lambda: self.conn.api_post("/api/wol/shutdown", {"mac": m, "ip": i, "name": n}),
                            lambda r: self.on_toast(_resp_msg(r, f"Apagado enviado a {n}")),
                        ),
                    ),
                )
                row.add_suffix(b_off)
            self.dev_list.append(row)

        by_bw = sorted(
            self._devices,
            key=lambda x: float(x.get("wan_speed_down") or x.get("speed_down") or 0)
            + float(x.get("wan_speed_up") or x.get("speed_up") or 0)
            + float(x.get("lan_speed_down") or 0),
            reverse=True,
        )
        for d in by_bw[:80]:
            nm = str(d.get("name") or d.get("ip") or "Equipo")
            wd = float(d.get("wan_speed_down") or d.get("speed_down") or 0)
            wu = float(d.get("wan_speed_up") or d.get("speed_up") or 0)
            lan = float(d.get("lan_speed_down") or 0) + float(d.get("lan_speed_up") or 0)
            row = Adw.ActionRow(title=nm, subtitle=f"{d.get('ip') or ''} · {d.get('band') or ''}".strip(" ·"))
            row.add_suffix(_make_mono_label(f"↓ {fmt_speed(wd)}  ↑ {fmt_speed(wu)}  · LAN {fmt_speed(lan)}"))
            self.bw_list.append(row)


def _vf_norm_search(text):
    s = unicodedata.normalize("NFD", str(text or ""))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower().strip()


def _vf_resolve_immich_name(raw_text, people):
    clean = str(raw_text or "").strip()
    q = _vf_norm_search(clean)
    if not q or not people:
        return clean
    for p in people:
        pname = str(p.get("name") or "").strip()
        if pname and _vf_norm_search(pname) == q:
            return pname
    return clean


def _vf_fmt_duration(duration_ms):
    try:
        ms = int(duration_ms or 0)
    except Exception:
        ms = 0
    if ms <= 0:
        return ""
    total_sec = max(1, int(round(ms / 1000.0)))
    hrs = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def _vf_texture_from_bytes(raw_bytes):
    if not raw_bytes:
        return None
    try:
        return Gdk.Texture.new_from_bytes(GLib.Bytes.new(raw_bytes))
    except Exception:
        return None


_VF_IMG_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=6)


def _vf_make_async_picture(conn, path, width, height, cache_dict=None):
    pic = Gtk.Picture()
    pic.set_size_request(width, height)
    pic.set_can_shrink(True)
    pic.set_content_fit(Gtk.ContentFit.COVER)
    if not path:
        return pic
    if isinstance(cache_dict, dict) and path in cache_dict:
        pic.set_paintable(cache_dict[path])
        return pic

    def _job():
        try:
            raw, code, _ct = conn.api_get_bytes(path, timeout=10.0)
            data = raw if code == 200 and raw else None
        except Exception:
            data = None

        def _apply():
            tex = _vf_texture_from_bytes(data)
            if tex is not None:
                if isinstance(cache_dict, dict):
                    if len(cache_dict) > 1000:
                        for old_k in list(cache_dict.keys())[:200]:
                            cache_dict.pop(old_k, None)
                    cache_dict[path] = tex
                pic.set_paintable(tex)
            return False

        GLib.idle_add(_apply)

    _VF_IMG_POOL.submit(_job)
    return pic


class ImmichPersonAutocompleteBox(Gtk.Box):
    """Selector GTK 4 con autocompletado inline y sugerencias con avatares reales de Immich."""

    def __init__(self, conn, people, tex_cache, initial_value="", on_change=None, on_submit=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.set_hexpand(True)
        self.conn = conn
        self.people = people or []
        self.tex_cache = tex_cache if isinstance(tex_cache, dict) else {}
        self.on_change = on_change
        self.on_submit = on_submit
        self._internal_update = False
        self._last_typed = str(initial_value or "")
        self._active_suggestion = None

        self.entry = Gtk.Entry()
        self.entry.set_hexpand(True)
        self.entry.set_placeholder_text(
            i18n_t("apps.videoface.person_placeholder", fallback="Nombre de persona en Immich...")
        )
        if initial_value:
            self._internal_update = True
            self.entry.set_text(str(initial_value))
            self._internal_update = False
        self.append(self.entry)

        self.lbl_status = Gtk.Label(xalign=0)
        self.lbl_status.add_css_class("caption")
        self.lbl_status.set_visible(False)
        self.append(self.lbl_status)

        self.sug_list = Gtk.ListBox()
        self.sug_list.add_css_class("boxed-list")
        self.sug_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.sug_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.sug_frame.append(self.sug_list)
        self.sug_frame.set_visible(False)
        self.append(self.sug_frame)

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.entry.add_controller(key_ctrl)

        focus_ctrl = Gtk.EventControllerFocus()
        focus_ctrl.connect("enter", lambda _c: self._refresh_ui(show_dropdown=True))
        self.entry.add_controller(focus_ctrl)

        self.entry.connect("changed", self._on_changed)
        self.entry.connect("activate", self._on_activate)
        self._refresh_ui(show_dropdown=False)

    def get_text(self):
        return self.entry.get_text()

    def get_resolved_text(self):
        return _vf_resolve_immich_name(self.entry.get_text(), self.people)

    def set_value(self, text):
        val = str(text or "")
        self._last_typed = val
        self._internal_update = True
        try:
            self.entry.set_text(val)
            self.entry.set_position(-1)
        finally:
            self._internal_update = False
        self._refresh_ui(show_dropdown=False)
        if callable(self.on_change):
            self.on_change(val)

    def _set_text_with_selection(self, full_text, sel_start, sel_end):
        self._internal_update = True
        try:
            self.entry.set_text(full_text)
        finally:
            self._internal_update = False
        GLib.idle_add(lambda: (self.entry.select_region(sel_start, sel_end), False)[1])

    def _accept_name(self, full_name):
        clean_name = str(full_name or "").strip()
        if not clean_name:
            return
        self._internal_update = True
        try:
            self.entry.set_text(clean_name)
            self.entry.set_position(-1)
        finally:
            self._internal_update = False
        self._last_typed = clean_name
        if callable(self.on_change):
            self.on_change(clean_name)
        self._refresh_ui(show_dropdown=False)

    def _compute_matches(self, query_norm):
        if not self.people:
            return [], None
        if not query_norm:
            return self.people[:6], None
        pref = []
        cont = []
        exact = None
        for p in self.people:
            pname = str(p.get("name") or "")
            np = _vf_norm_search(pname)
            if not np:
                continue
            if np == query_norm and exact is None:
                exact = p
            if np.startswith(query_norm):
                pref.append(p)
            elif query_norm in np:
                cont.append(p)
        return (pref + cont)[:6], exact

    def _on_changed(self, _entry):
        if self._internal_update:
            return
        raw = self.entry.get_text()
        prev = self._last_typed
        is_forward = len(raw) > len(prev)
        at_end = self.entry.get_position() == len(raw)
        q = _vf_norm_search(raw)

        if is_forward and at_end and q and self.people:
            matches, exact = self._compute_matches(q)
            prefix_match = next(
                (p for p in matches if _vf_norm_search(p.get("name", "")).startswith(q)),
                None,
            )
            if prefix_match and len(str(prefix_match.get("name") or "")) > len(raw):
                full_name = str(prefix_match["name"])
                self._last_typed = raw
                self._set_text_with_selection(full_name, len(raw), len(full_name))
                if callable(self.on_change):
                    self.on_change(full_name)
                self._refresh_ui(show_dropdown=True, query_override=raw)
                return
            if exact:
                exact_name = str(exact["name"])
                self._last_typed = exact_name
                if exact_name != raw:
                    self._accept_name(exact_name)
                    return

        self._last_typed = raw
        if callable(self.on_change):
            self.on_change(raw)
        self._refresh_ui(show_dropdown=True)

    def _on_key_pressed(self, _ctrl, keyval, _keycode, _state):
        cur_txt = self.entry.get_text()
        sel_bounds = self.entry.get_selection_bounds()
        has_inline_sel = bool(sel_bounds and len(sel_bounds) == 2 and sel_bounds[1] == len(cur_txt) and sel_bounds[0] > 0)
        if keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            if has_inline_sel:
                self._accept_name(cur_txt)
                return True
            if self._active_suggestion:
                sug_name = str(self._active_suggestion.get("name") or "")
                if sug_name and _vf_norm_search(sug_name) != _vf_norm_search(cur_txt):
                    self._accept_name(sug_name)
                    return True
        elif keyval == Gdk.KEY_Right and has_inline_sel:
            self._accept_name(cur_txt)
            return True
        elif keyval == Gdk.KEY_Escape:
            self.sug_frame.set_visible(False)
            return True
        return False

    def _on_activate(self, _entry):
        cur_txt = self.entry.get_text()
        sel_bounds = self.entry.get_selection_bounds()
        has_inline_sel = bool(sel_bounds and len(sel_bounds) == 2 and sel_bounds[1] == len(cur_txt) and sel_bounds[0] > 0)
        if has_inline_sel:
            self._accept_name(cur_txt)
            return
        if self.sug_frame.get_visible() and self._active_suggestion:
            sug_name = str(self._active_suggestion.get("name") or "")
            if sug_name and _vf_norm_search(sug_name) != _vf_norm_search(cur_txt):
                self._accept_name(sug_name)
                return
        resolved = self.get_resolved_text()
        if resolved and resolved != cur_txt:
            self._accept_name(resolved)
        self.sug_frame.set_visible(False)
        if callable(self.on_submit):
            self.on_submit(resolved)

    def _refresh_ui(self, show_dropdown=False, query_override=None):
        raw_val = query_override if query_override is not None else self.entry.get_text()
        q = _vf_norm_search(raw_val)
        matches, exact = self._compute_matches(q)
        if not exact:
            # Comprobar también coincidencia exacta sobre el texto completo ya autocompletado
            full_q = _vf_norm_search(self.entry.get_text())
            if full_q:
                _, exact = self._compute_matches(full_q)
        self._active_suggestion = matches[0] if matches else None

        if not self.entry.get_text().strip():
            self.lbl_status.set_visible(False)
        elif exact:
            ename = str(exact.get("name") or "")
            self.lbl_status.set_text(
                f"✓ {i18n_t('apps.videoface.autocomplete_match', params={'name': ename}, fallback=f'Immich: {ename}')}"
            )
            self.lbl_status.remove_css_class("warning")
            self.lbl_status.add_css_class("success")
            self.lbl_status.set_visible(True)
        elif self._active_suggestion:
            sname = str(self._active_suggestion.get("name") or "")
            self.lbl_status.set_text(
                f"{sname} · {i18n_t('apps.videoface.autocomplete_hint', fallback='Tab o Enter para completar')}"
            )
            self.lbl_status.remove_css_class("success")
            self.lbl_status.remove_css_class("warning")
            self.lbl_status.set_visible(True)
        else:
            self.lbl_status.set_text(
                i18n_t("apps.videoface.autocomplete_no_match", fallback="Sin coincidencia exacta en Immich")
            )
            self.lbl_status.remove_css_class("success")
            self.lbl_status.add_css_class("warning")
            self.lbl_status.set_visible(True)

        _clear_list_box(self.sug_list)
        if show_dropdown and matches:
            for p in matches:
                pid = str(p.get("id") or "")
                pname = str(p.get("name") or "")
                row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                row_box.set_margin_top(3)
                row_box.set_margin_bottom(3)
                row_box.set_margin_start(6)
                row_box.set_margin_end(6)
                if p.get("has_thumb") and pid:
                    row_box.append(
                        _vf_make_async_picture(
                            self.conn,
                            f"/api/videoface/person-thumb?person_id={urllib.parse.quote(pid)}",
                            26,
                            26,
                            self.tex_cache,
                        )
                    )
                else:
                    ico = Gtk.Image.new_from_icon_name("avatar-default-symbolic")
                    ico.set_pixel_size(22)
                    row_box.append(ico)
                lbl = Gtk.Label(label=pname, xalign=0)
                lbl.set_hexpand(True)
                lbl.set_ellipsize(3)
                row_box.append(lbl)

                btn_row = Gtk.Button()
                btn_row.add_css_class("flat")
                btn_row.set_child(row_box)
                btn_row.connect("clicked", lambda _b, nm=pname: self._accept_name(nm))
                self.sug_list.append(btn_row)
            self.sug_frame.set_visible(True)
        else:
            self.sug_frame.set_visible(False)


class VideoFaceGroupDialog(Adw.Dialog):
    """Inspector nativo GTK 4 de todas las caras agrupadas y vídeos detectados por grupo."""

    def __init__(self, parent_widget, conn, group_no, initial_group, people, tex_cache, assign_value, create_new, on_assigned, on_toast):
        super().__init__(
            title=i18n_t("apps.videoface.group_label", params={"n": group_no}, fallback=f"Grupo #{group_no}"),
            content_width=880,
            content_height=680,
        )
        self.parent_widget = parent_widget
        self.conn = conn
        self.group_no = int(group_no)
        self.initial_group = initial_group or {}
        self.people = people or []
        self.tex_cache = tex_cache if isinstance(tex_cache, dict) else {}
        self.on_assigned = on_assigned
        self.on_toast = on_toast
        self._video_cards = {}
        self._highlighted_aid = None
        self._selected_cids = set()
        self._selection_mode = False
        self._clusters_data = []
        self._face_checks = {}
        self._strip_checks = {}
        self._video_sel_btns = {}
        self._lbl_sel_count = None
        self._btn_sel_all = None
        self._btn_sel_none = None
        self._vf_closed = False
        self._vf_video_tmps = set()
        self._vf_child_dialogs = set()
        self.connect("closed", self._on_dialog_closed)
        self._btn_del_sel = None
        self._btn_sel_toggle = None
        self._syncing_checks = False

        tb = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        self._title_widget = Adw.WindowTitle(
            title=i18n_t("apps.videoface.group_label", params={"n": self.group_no}, fallback=f"Grupo #{self.group_no}"),
            subtitle=i18n_t(
                "apps.videoface.modal_subtitle",
                params={
                    "videos": self.initial_group.get("videos_count", 0),
                    "clusters": self.initial_group.get("clusters_count", 0),
                    "obs": self.initial_group.get("observations", 0),
                },
                fallback=f"{self.initial_group.get('videos_count', 0)} vídeos · {self.initial_group.get('observations', 0)} apariciones",
            ),
        )
        hb.set_title_widget(self._title_widget)
        tb.add_top_bar(hb)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)

        sc = Gtk.ScrolledWindow()
        sc.set_vexpand(True)
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.content_box.set_margin_top(12)
        self.content_box.set_margin_bottom(14)
        self.content_box.set_margin_start(14)
        self.content_box.set_margin_end(14)
        sc.set_child(self.content_box)
        outer.append(sc)

        # Pie fijo con autocompletado Immich + asignar
        foot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        foot.add_css_class("toolbar")
        foot.set_margin_top(8)
        foot.set_margin_bottom(10)
        foot.set_margin_start(14)
        foot.set_margin_end(14)

        foot_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.person_autocomplete = ImmichPersonAutocompleteBox(
            conn=self.conn,
            people=self.people,
            tex_cache=self.tex_cache,
            initial_value=str(assign_value or ""),
            on_submit=lambda _nm: self._submit_assign(),
        )
        self.chk_new = Gtk.CheckButton(label=i18n_t("apps.videoface.create_new_person", fallback="Crear nueva si no existe"))
        self.chk_new.set_active(bool(create_new))
        self.chk_new.set_valign(Gtk.Align.START)
        self.btn_assign = Gtk.Button(label=i18n_t("apps.videoface.btn_assign", fallback="Asignar"))
        self.btn_assign.add_css_class("suggested-action")
        self.btn_assign.set_valign(Gtk.Align.START)
        self.btn_assign.connect("clicked", lambda _b: self._submit_assign())
        foot_row.append(self.person_autocomplete)
        foot_row.append(self.chk_new)
        foot_row.append(self.btn_assign)
        foot.append(foot_row)

        outer.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
        outer.append(foot)

        tb.set_content(outer)
        self.set_child(tb)
        self._load_detail()

    def _submit_assign(self):
        name = self.person_autocomplete.get_resolved_text()
        create_new = self.chk_new.get_active()
        if not name and not create_new:
            return
        self.btn_assign.set_sensitive(False)

        def _req():
            return self.conn.api_post(
                "/api/videoface/action",
                {"action": "promote", "group_no": self.group_no, "person_name": name, "create_new": create_new},
                timeout=20.0,
            )

        def _done(res):
            self.btn_assign.set_sensitive(True)
            if _is_http_ok(res):
                self.on_toast(_resp_msg(res, i18n_t("apps.videoface.action_ok", fallback="Acción completada")))
                if callable(self.on_assigned):
                    self.on_assigned()
                self.close()
            else:
                self.on_toast(_resp_msg(res, i18n_t("apps.videoface.action_error", fallback="Error")))

        _run_bg(_req, _done)

    def _on_dialog_closed(self, _d):
        self._vf_closed = True
        for child_dlg in list(self._vf_child_dialogs):
            try:
                child_dlg.close()
            except Exception:
                pass
        self._vf_child_dialogs.clear()
        for p in list(self._vf_video_tmps):
            if os.path.exists(p):
                try:
                    os.unlink(p)
                except OSError:
                    pass
        self._vf_video_tmps.clear()

    def _play_video(self, asset_id, filename, btn_trigger=None):
        if btn_trigger is not None:
            btn_trigger.set_sensitive(False)
        self.on_toast(i18n_t("apps.videoface.modal_loading", fallback="Cargando vídeo..."))

        def _req():
            return self.conn.api_download_to_temp(f"/api/videoface/asset-video?asset_id={urllib.parse.quote(asset_id)}", suffix=".mp4", timeout=45.0)

        def _done(res):
            if btn_trigger is not None and not self._vf_closed:
                btn_trigger.set_sensitive(True)
            tmp_path, code = res if isinstance(res, tuple) else ("", 0)
            if self._vf_closed:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
                return
            if not tmp_path or not os.path.isfile(tmp_path):
                self.on_toast(
                    i18n_t("apps.videoface.video_err_http", {"code": code}, fallback=f"No se pudo cargar el vídeo (HTTP {code}).")
                )
                return
            _ensure_gstreamer_safe_decoders()
            self._vf_video_tmps.add(tmp_path)
            keep_tmp_for_external = {"value": False}
            dlg = Adw.Dialog(title=str(filename or asset_id), content_width=760, content_height=520)
            self._vf_child_dialogs.add(dlg)
            tb = Adw.ToolbarView()
            hb = Adw.HeaderBar()
            btn_ext = Gtk.Button(label=i18n_t("apps.videoface.video_open_external", fallback="Abrir externo"))
            btn_ext.set_tooltip_text(
                i18n_t("apps.videoface.video_open_external_tip", fallback="Abrir vídeo en el reproductor externo del sistema")
            )

            def _open_ext(_b):
                keep_tmp_for_external["value"] = True
                try:
                    Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(tmp_path).get_uri(), None)
                except Exception as exc:
                    self.on_toast(
                        i18n_t("apps.videoface.video_play_error", {"error": str(exc)}, fallback=f"Error reproduciendo vídeo: {exc}")
                    )

            btn_ext.connect("clicked", _open_ext)
            hb.pack_end(btn_ext)
            tb.add_top_bar(hb)

            mf = Gtk.MediaFile.new_for_filename(tmp_path)
            mf.set_loop(True)

            def _on_err(stream_obj, _pspec):
                err = stream_obj.get_error()
                if err is not None:
                    self.on_toast(
                        i18n_t("apps.videoface.video_play_error", {"error": err.message}, fallback=f"Error reproduciendo vídeo: {err.message}")
                    )

            mf.connect("notify::error", _on_err)

            pic = Gtk.Picture.new_for_paintable(mf)
            pic.set_content_fit(Gtk.ContentFit.CONTAIN)
            pic.set_can_shrink(True)
            pic.set_hexpand(True)
            pic.set_vexpand(True)

            click_toggle = Gtk.GestureClick()

            def _toggle_play(_gesture, _n_press, _x, _y):
                try:
                    if mf.get_playing():
                        mf.pause()
                    else:
                        mf.play()
                except Exception:
                    pass

            click_toggle.connect("released", _toggle_play)
            pic.add_controller(click_toggle)

            controls = Gtk.MediaControls.new(mf)
            controls.set_hexpand(True)

            player_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            player_box.append(pic)
            player_box.append(controls)

            dlg._media_file = mf
            try:
                mf.play()
            except Exception:
                pass

            tb.set_content(player_box)
            dlg.set_child(tb)

            def _cleanup(_d):
                self._vf_child_dialogs.discard(dlg)
                for _fn in (mf.pause, mf.clear):
                    try:
                        _fn()
                    except Exception:
                        pass
                try:
                    pic.set_paintable(None)
                except Exception:
                    pass
                try:
                    controls.set_media_stream(None)
                except Exception:
                    pass
                dlg._media_file = None
                if not keep_tmp_for_external["value"]:
                    self._vf_video_tmps.discard(tmp_path)
                    if os.path.exists(tmp_path):
                        try:
                            os.unlink(tmp_path)
                        except OSError:
                            pass

            dlg.connect("closed", _cleanup)
            dlg.present(self.get_root() or self.parent_widget or self)

        _run_bg(_req, _done)

    def _highlight_video(self, asset_id):
        if self._highlighted_aid and self._highlighted_aid in self._video_cards:
            self._video_cards[self._highlighted_aid].remove_css_class("suggested-action")
        self._highlighted_aid = asset_id
        card = self._video_cards.get(asset_id)
        if card:
            card.add_css_class("suggested-action")
            card.grab_focus()

    def _sync_selection_ui(self):
        self._syncing_checks = True
        try:
            cnt = len(self._selected_cids)
            if self._btn_sel_toggle is not None:
                self._btn_sel_toggle.set_label(
                    i18n_t("apps.videoface.select_mode_done", fallback="Cancelar selección")
                    if self._selection_mode
                    else i18n_t("apps.videoface.select_mode_btn", fallback="Seleccionar erróneas")
                )
            if self._lbl_sel_count is not None:
                self._lbl_sel_count.set_text(
                    i18n_t("apps.videoface.selected_count", params={"count": cnt}, fallback=f"{cnt} seleccionadas")
                )
                self._lbl_sel_count.set_visible(self._selection_mode or cnt > 0)
            if self._btn_sel_all is not None:
                self._btn_sel_all.set_visible(self._selection_mode or cnt > 0)
            if self._btn_sel_none is not None:
                self._btn_sel_none.set_visible(self._selection_mode or cnt > 0)
                self._btn_sel_none.set_sensitive(cnt > 0)
            if self._btn_del_sel is not None:
                self._btn_del_sel.set_visible(self._selection_mode or cnt > 0)
                self._btn_del_sel.set_sensitive(cnt > 0)
                self._btn_del_sel.set_label(
                    i18n_t("apps.videoface.delete_selected_btn", params={"count": cnt}, fallback=f"Borrar ({cnt})")
                )
            for cid, chk in self._face_checks.items():
                chk.set_active(cid in self._selected_cids)
            for cid, chk in self._strip_checks.items():
                chk.set_active(cid in self._selected_cids)
            for aid, (btn, vcids) in self._video_sel_btns.items():
                all_in = bool(vcids) and all(c in self._selected_cids for c in vcids)
                btn.set_label(
                    i18n_t("apps.videoface.unselect_video_faces", fallback="Desmarcar vídeo")
                    if all_in
                    else i18n_t("apps.videoface.select_video_faces", fallback="Marcar caras del vídeo")
                )
        finally:
            self._syncing_checks = False

    def _toggle_cluster_cid(self, cid, force_state=None):
        if self._syncing_checks or not cid:
            return
        if force_state is None:
            if cid in self._selected_cids:
                self._selected_cids.discard(cid)
            else:
                self._selected_cids.add(cid)
                self._selection_mode = True
        elif force_state:
            self._selected_cids.add(cid)
            self._selection_mode = True
        else:
            self._selected_cids.discard(cid)
        self._sync_selection_ui()

    def _toggle_video_cids(self, vcids):
        if not vcids:
            return
        all_in = all(c in self._selected_cids for c in vcids)
        if all_in:
            for c in vcids:
                self._selected_cids.discard(c)
        else:
            self._selection_mode = True
            for c in vcids:
                self._selected_cids.add(c)
        self._sync_selection_ui()

    def _confirm_delete_selected(self):
        cids = sorted(self._selected_cids)
        if not cids:
            return
        body = i18n_t(
            "apps.videoface.delete_confirm_body",
            params={"count": len(cids), "group": self.group_no},
            fallback=f"Se eliminarán {len(cids)} cara(s) del grupo #{self.group_no}.",
        )
        if self._clusters_data and len(cids) >= len(self._clusters_data):
            body += "\n\n" + i18n_t(
                "apps.videoface.delete_confirm_all_warn",
                params={"group": self.group_no},
                fallback=f"Has seleccionado todas las caras del grupo #{self.group_no}; el grupo completo se eliminará.",
            )

        def _do_delete():
            if self._btn_del_sel is not None:
                self._btn_del_sel.set_sensitive(False)

            def _req():
                return self.conn.api_post(
                    "/api/videoface/action",
                    {"action": "delete_clusters", "group_no": self.group_no, "cluster_ids": cids},
                    timeout=20.0,
                )

            def _done(res):
                if _is_http_ok(res):
                    b = _resp_body(res) or {}
                    self.on_toast(_resp_msg(res, i18n_t("apps.videoface.action_ok", fallback="Caras eliminadas")))
                    self._selected_cids.clear()
                    if callable(self.on_assigned):
                        self.on_assigned()
                    if b.get("group_empty"):
                        self.close()
                    else:
                        self._load_detail()
                else:
                    self.on_toast(_resp_msg(res, i18n_t("apps.videoface.action_error", fallback="Error eliminando caras")))
                    self._sync_selection_ui()

            _run_bg(_req, _done)

        _confirm_action(
            self,
            i18n_t("apps.videoface.delete_confirm_title", fallback="¿Borrar caras erróneas?"),
            body,
            i18n_t("apps.videoface.delete_selected_btn", params={"count": len(cids)}, fallback=f"Borrar ({len(cids)})"),
            _do_delete,
            destructive=True,
        )

    def _load_detail(self):
        while c := self.content_box.get_first_child():
            self.content_box.remove(c)
        self._selected_cids = set()
        self._face_checks = {}
        self._strip_checks = {}
        self._video_sel_btns = {}
        lbl = Gtk.Label(label=i18n_t("apps.videoface.modal_loading", fallback="Cargando vídeos y caras agrupadas..."))
        lbl.add_css_class("dim-label")
        self.content_box.append(lbl)

        def _req():
            d, code = self.conn.api_get(f"/api/videoface/group-detail?group_no={self.group_no}", timeout=12.0)
            return d if code == 200 and isinstance(d, dict) and d.get("ok") else None

        def _done(data):
            while c := self.content_box.get_first_child():
                self.content_box.remove(c)
            if not data:
                self.content_box.append(Gtk.Label(label=i18n_t("apps.videoface.modal_error", fallback="No se pudo cargar el detalle del grupo.")))
                return

            gmeta = data.get("group") or {}
            clusters = data.get("clusters") or []
            videos = data.get("videos") or []
            self._clusters_data = clusters
            self._title_widget.set_subtitle(
                i18n_t(
                    "apps.videoface.modal_subtitle",
                    params={
                        "videos": gmeta.get("videos_count", len(videos)),
                        "clusters": gmeta.get("clusters_count", len(clusters)),
                        "obs": gmeta.get("observations", 0),
                    },
                    fallback=f"{len(videos)} vídeos · {len(clusters)} caras agrupadas",
                )
            )

            # Barra de herramientas de selección y borrado en grupo
            sel_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            self._btn_sel_toggle = Gtk.Button(label=i18n_t("apps.videoface.select_mode_btn", fallback="Seleccionar erróneas"))

            def _toggle_mode(_b):
                self._selection_mode = not self._selection_mode
                if not self._selection_mode:
                    self._selected_cids.clear()
                self._sync_selection_ui()

            self._btn_sel_toggle.connect("clicked", _toggle_mode)
            self._lbl_sel_count = _make_mono_label("0 seleccionadas")
            self._btn_sel_all = Gtk.Button(label=i18n_t("apps.videoface.select_all", fallback="Todas"))
            self._btn_sel_all.connect("clicked", lambda _b: (self._selected_cids.update(int(c.get("cluster_id")) for c in clusters if c.get("cluster_id")), self._sync_selection_ui()))
            self._btn_sel_none = Gtk.Button(label=i18n_t("apps.videoface.clear_selection", fallback="Ninguna"))
            self._btn_sel_none.connect("clicked", lambda _b: (self._selected_cids.clear(), self._sync_selection_ui()))
            self._btn_del_sel = Gtk.Button(label=i18n_t("apps.videoface.delete_selected_btn", params={"count": 0}, fallback="Borrar (0)"))
            self._btn_del_sel.add_css_class("destructive-action")
            self._btn_del_sel.connect("clicked", lambda _b: self._confirm_delete_selected())

            for w in (self._btn_sel_toggle, self._lbl_sel_count, self._btn_sel_all, self._btn_sel_none, self._btn_del_sel):
                sel_bar.append(w)
            self.content_box.append(sel_bar)

            sugg_cands = gmeta.get("suggested_candidates") or (self.initial_group or {}).get("suggested_candidates") or []
            if sugg_cands:
                sugg_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                lbl_sugg_hdr = Gtk.Label(
                    label=f"{i18n_t('apps.videoface.suggested_other', fallback='Otras coincidencias')}:",
                    xalign=0,
                )
                lbl_sugg_hdr.add_css_class("caption")
                lbl_sugg_hdr.add_css_class("dim-label")
                sugg_bar.append(lbl_sugg_hdr)
                for cand in sugg_cands:
                    cname = str(cand.get("person_name") or "").strip()
                    cpct = int(cand.get("similarity_pct") or 0)
                    conf = str(cand.get("confidence") or "low")
                    if not cname:
                        continue
                    btn_s = Gtk.Button(label=f"{cname} · {cpct}%")
                    btn_s.set_tooltip_text(i18n_t("apps.videoface.suggested_hint", fallback="Pulsa para rellenar este nombre"))
                    if conf == "high":
                        btn_s.add_css_class("suggested-action")
                    elif conf == "medium":
                        btn_s.add_css_class("accent")
                    btn_s.connect(
                        "clicked",
                        lambda _b, n=cname: (self.person_autocomplete.set_value(n), self.chk_new.set_active(False)),
                    )
                    sugg_bar.append(btn_s)
                self.content_box.append(sugg_bar)

            # Bloque 1: Todas las caras agrupadas
            faces_grp = Adw.PreferencesGroup(
                title=i18n_t("apps.videoface.modal_faces_title", params={"count": len(clusters)}, fallback=f"Todas las caras agrupadas ({len(clusters)})"),
                description=i18n_t("apps.videoface.modal_faces_select_hint", fallback="Marca una o varias caras erróneas para borrarlas juntas."),
            )
            flow = Gtk.FlowBox()
            flow.set_selection_mode(Gtk.SelectionMode.NONE)
            flow.set_max_children_per_line(8)
            flow.set_min_children_per_line(4)
            flow.set_column_spacing(8)
            flow.set_row_spacing(8)
            for cl in clusters:
                cid = int(cl.get("cluster_id") or 0)
                aid = str(cl.get("asset_id") or "")
                tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
                top_f = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
                chk = Gtk.CheckButton()
                chk.connect("toggled", lambda ch, c_id=cid: self._toggle_cluster_cid(c_id, ch.get_active()))
                self._face_checks[cid] = chk
                dist_txt = f" · {float(cl['best_distance']):.2f}" if cl.get("best_distance") is not None else ""
                top_f.append(chk)
                top_f.append(_make_mono_label(f"{cl.get('observations', 0)}×{dist_txt}"))
                tile.append(top_f)

                pic = _vf_make_async_picture(
                    self.conn,
                    f"/api/videoface/crop?cluster_id={cid}" if cl.get("has_crop") else "",
                    68,
                    68,
                    self.tex_cache,
                )
                btn_face = Gtk.Button()
                btn_face.set_child(pic)
                btn_face.set_tooltip_text(str(cl.get("filename") or aid))
                btn_face.connect(
                    "clicked",
                    lambda _b, a=aid, c_id=cid: self._toggle_cluster_cid(c_id) if self._selection_mode else self._highlight_video(a),
                )
                tile.append(btn_face)
                flow.append(tile)
            faces_grp.add(flow)
            self.content_box.append(faces_grp)

            # Bloque 2: Vídeos donde se detectó
            videos_grp = Adw.PreferencesGroup(
                title=i18n_t("apps.videoface.modal_videos_title", params={"count": len(videos)}, fallback=f"Vídeos donde se detectó ({len(videos)})"),
            )
            self._video_cards = {}
            for v in videos:
                aid = str(v.get("asset_id") or "")
                fname = str(v.get("filename") or i18n_t("apps.videoface.video_unknown_name", fallback="Vídeo sin nombre"))
                dur = _vf_fmt_duration(v.get("duration_ms"))
                taken = str(v.get("taken_at") or "")[:16].replace("T", " ")
                loc = str(v.get("location") or "").strip()
                dist_s = f" · dist {float(v['min_distance']):.3f}" if v.get("min_distance") is not None else ""
                sub_parts = [p for p in (dur, taken, loc) if p]
                sub_parts.append(f"{v.get('total_observations', 0)} apariciones · {v.get('clusters_count', 0)} caras{dist_s}")

                card_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
                card_box.set_margin_top(6)
                card_box.set_margin_bottom(6)
                card_box.set_margin_start(8)
                card_box.set_margin_end(8)

                top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                thumb_pic = _vf_make_async_picture(
                    self.conn,
                    f"/api/videoface/asset-thumb?asset_id={urllib.parse.quote(aid)}&size=preview",
                    136,
                    80,
                    self.tex_cache,
                )
                top_row.append(thumb_pic)

                meta_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                meta_col.set_hexpand(True)
                lbl_name = Gtk.Label(label=fname, xalign=0)
                lbl_name.add_css_class("heading")
                lbl_name.set_ellipsize(3)
                lbl_sub = Gtk.Label(label=" · ".join(sub_parts), xalign=0)
                lbl_sub.add_css_class("caption")
                lbl_sub.add_css_class("dim-label")
                lbl_sub.set_wrap(True)
                meta_col.append(lbl_name)
                meta_col.append(lbl_sub)

                vclusters = v.get("clusters") or []
                vcids = [int(vc.get("cluster_id")) for vc in vclusters if vc.get("cluster_id")]
                if vclusters:
                    strip = Gtk.FlowBox()
                    strip.set_selection_mode(Gtk.SelectionMode.NONE)
                    strip.set_min_children_per_line(2)
                    strip.set_max_children_per_line(8)
                    strip.set_row_spacing(6)
                    strip.set_column_spacing(6)
                    for vc in vclusters:
                        vcid = int(vc.get("cluster_id") or 0)
                        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                        vpic = _vf_make_async_picture(
                            self.conn,
                            f"/api/videoface/crop?cluster_id={vcid}" if vc.get("has_crop") else "",
                            40,
                            40,
                            self.tex_cache,
                        )
                        vbtn = Gtk.Button()
                        vbtn.set_child(vpic)
                        vbtn.connect("clicked", lambda _b, c_id=vcid: self._toggle_cluster_cid(c_id))
                        vchk = Gtk.CheckButton()
                        vchk.connect("toggled", lambda ch, c_id=vcid: self._toggle_cluster_cid(c_id, ch.get_active()))
                        self._strip_checks[vcid] = vchk
                        vbox.append(vbtn)
                        vbox.append(vchk)
                        strip.append(vbox)
                    meta_col.append(strip)
                top_row.append(meta_col)

                actions_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                actions_col.set_valign(Gtk.Align.CENTER)
                btn_play = Gtk.Button(label=i18n_t("apps.videoface.video_play", fallback="Reproducir vídeo"))
                btn_play.add_css_class("suggested-action")
                btn_play.connect("clicked", lambda b, a=aid, fn=fname: self._play_video(a, fn, btn_trigger=b))
                actions_col.append(btn_play)
                if vcids:
                    btn_mark_vid = Gtk.Button(label=i18n_t("apps.videoface.select_video_faces", fallback="Marcar caras del vídeo"))
                    btn_mark_vid.add_css_class("destructive-action")
                    btn_mark_vid.connect("clicked", lambda _b, ids=vcids: self._toggle_video_cids(ids))
                    self._video_sel_btns[aid] = (btn_mark_vid, vcids)
                    actions_col.append(btn_mark_vid)
                top_row.append(actions_col)

                card_box.append(top_row)
                frame = _make_card_frame(card_box)
                frame.set_focusable(True)
                self._video_cards[aid] = frame
                videos_grp.add(frame)

            self.content_box.append(videos_grp)
            self._sync_selection_ui()

        _run_bg(_req, _done)


class VideoDubbingDialog(Adw.Dialog):
    """Inspector nativo GTK 4 de ImmichDubbing: reproductor multi-pista, subtítulos y editor de frases."""

    def __init__(self, parent_widget, conn, video_item, tex_cache, on_updated, on_toast):
        vname = str(video_item.get("filename") or "Vídeo")
        super().__init__(
            title=i18n_t("apps.dubbing.modal_title", fallback="Reproductor y Editor de Traducción"),
            content_width=900,
            content_height=760,
        )
        self.parent_widget = parent_widget
        self.conn = conn
        self.video_item = dict(video_item)
        self.video_id = int(video_item.get("video_id") or 0)
        self.tex_cache = tex_cache if isinstance(tex_cache, dict) else {}
        self.on_updated = on_updated
        self.on_toast = on_toast

        self._segments = []
        self._detail = {}
        self._closed = False
        self._track = "dubbed"
        self._busy = False
        self._media_file = None
        self._media_pic = None
        self._media_ctrl = None
        self._lbl_sub = None
        self._sub_timer_id = None
        self._tmp_files = []
        self._pending_seek_sec = 0.0
        self._seg_rows_box = None
        self._btn_save_subs = None
        self._btn_save_redub = None
        self._btn_restore = None
        self._btn_trk_orig = None
        self._btn_trk_dub = None

        tb = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        tb.add_top_bar(hb)

        sc = Gtk.ScrolledWindow()
        sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        clamp = Adw.Clamp(maximum_size=920)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.body.set_margin_top(12)
        self.body.set_margin_bottom(16)
        self.body.set_margin_start(14)
        self.body.set_margin_end(14)
        clamp.set_child(self.body)
        sc.set_child(clamp)
        tb.set_content(sc)
        self.set_child(tb)

        self.connect("closed", self._on_closed)
        self._load_detail()

    def _on_closed(self, _dlg):
        self._closed = True
        if self._sub_timer_id:
            try:
                GLib.source_remove(self._sub_timer_id)
            except Exception:
                pass
            self._sub_timer_id = None
        if self._media_file is not None:
            try:
                self._media_file.set_playing(False)
                self._media_file.clear()
            except Exception:
                pass
            self._media_file = None
        for p in self._tmp_files:
            try:
                if p and os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass
        self._tmp_files.clear()

    def _load_video_track(self, track):
        self._track = track
        if self._btn_trk_dub is not None:
            self._btn_trk_dub.set_sensitive(track != "dubbed")
        if self._btn_trk_orig is not None:
            self._btn_trk_orig.set_sensitive(track != "original")

        def _dl():
            suffix = os.path.splitext(str(self.video_item.get("filename") or ".mp4"))[1] or ".mp4"
            return self.conn.api_download_to_temp(
                f"/api/dubbing/video?video_id={self.video_id}&track={urllib.parse.quote(track)}",
                suffix=suffix,
                timeout=60.0,
            )

        def _done(res):
            tmp_path, code = res if (isinstance(res, tuple) and len(res) >= 2) else (None, 0)
            if self._closed:
                if tmp_path and os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                return
            if tmp_path:
                self._tmp_files.append(tmp_path)
            if int(code or 0) < 200 or int(code or 0) >= 300 or not tmp_path:
                self.on_toast(i18n_t("apps.videoface.video_err_http", params={"code": code}, fallback=f"Error cargando vídeo ({code})"))
                return
            try:
                _ensure_gstreamer_safe_decoders()
                if self._media_file is None:
                    mf = Gtk.MediaFile.new_for_filename(tmp_path)
                    self._media_file = mf
                    if self._media_pic is not None:
                        self._media_pic.set_paintable(mf)
                    if self._media_ctrl is not None:
                        self._media_ctrl.set_media_stream(mf)
                else:
                    was_playing = False
                    try:
                        self._pending_seek_sec = max(0.0, float(self._media_file.get_timestamp() or 0) / 1_000_000.0)
                        was_playing = bool(self._media_file.get_playing())
                        self._media_file.set_playing(False)
                    except Exception:
                        pass
                    self._media_file.set_filename(tmp_path)
                    if self._pending_seek_sec > 0.1:
                        sec_to = self._pending_seek_sec
                        GLib.timeout_add(350, lambda: (self._seek_media(sec_to), False)[1])
                    if was_playing:
                        self._media_file.play()
                if not self._sub_timer_id and not self._closed:
                    self._sub_timer_id = GLib.timeout_add(250, self._tick_subtitle)
            except Exception as exc:
                self.on_toast(str(exc))

        _run_bg(_dl, _done)

    def _seek_media(self, sec):
        if self._media_file is None:
            return
        try:
            self._media_file.seek(int(max(0.0, float(sec)) * 1_000_000))
        except Exception:
            pass

    def _tick_subtitle(self):
        if self._media_file is None or self._lbl_sub is None:
            return False
        try:
            cur_s = max(0.0, float(self._media_file.get_timestamp() or 0) / 1_000_000.0)
        except Exception:
            cur_s = 0.0
        active_txt = "—"
        for seg in self._segments:
            st = float(seg.get("start_sec") or 0.0)
            en = float(seg.get("end_sec") or 0.0)
            if st <= cur_s <= en:
                active_txt = str(seg.get("text_es") or "").strip() or "—"
                break
        self._lbl_sub.set_text(active_txt)
        return True

    def _rebuild_segments_ui(self):
        if self._seg_rows_box is None:
            return
        while True:
            ch = self._seg_rows_box.get_first_child()
            if ch is None:
                break
            self._seg_rows_box.remove(ch)
        if not self._segments:
            lbl_empty = Gtk.Label(
                label=i18n_t("apps.dubbing.segments_empty", fallback="Sin líneas de subtítulos guardadas. Puedes añadir una manualmente."),
                xalign=0,
            )
            lbl_empty.add_css_class("dim-label")
            lbl_empty.set_wrap(True)
            self._seg_rows_box.append(lbl_empty)
            return

        for idx, seg in enumerate(self._segments):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.set_margin_top(6)
            card.set_margin_bottom(6)
            card.set_margin_start(8)
            card.set_margin_end(8)

            top_r = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            lbl_idx = _make_mono_label(f"#{idx + 1}", ["dim-label"])
            top_r.append(lbl_idx)

            ent_st = Gtk.Entry()
            ent_st.set_width_chars(7)
            ent_st.set_text(f"{float(seg.get('start_sec') or 0.0):.2f}")
            ent_st.connect("changed", lambda e, i=idx: self._on_seg_num(i, "start_sec", e.get_text()))
            top_r.append(Gtk.Label(label=i18n_t("apps.dubbing.seg_start", fallback="Inicio (s)")))
            top_r.append(ent_st)

            ent_en = Gtk.Entry()
            ent_en.set_width_chars(7)
            ent_en.set_text(f"{float(seg.get('end_sec') or 0.0):.2f}")
            ent_en.connect("changed", lambda e, i=idx: self._on_seg_num(i, "end_sec", e.get_text()))
            top_r.append(Gtk.Label(label=i18n_t("apps.dubbing.seg_end", fallback="Fin (s)")))
            top_r.append(ent_en)

            spacer = Gtk.Box()
            spacer.set_hexpand(True)
            top_r.append(spacer)

            btn_jump = Gtk.Button(icon_name="media-playback-start-symbolic")
            btn_jump.set_tooltip_text(i18n_t("apps.dubbing.seg_jump", fallback="Ir a este segundo"))
            btn_jump.connect("clicked", lambda _b, i=idx: (self._seek_media(self._segments[i]["start_sec"]), self._media_file.play() if self._media_file else None))
            top_r.append(btn_jump)

            btn_del = Gtk.Button(icon_name="user-trash-symbolic")
            btn_del.add_css_class("destructive-action")
            btn_del.set_tooltip_text(i18n_t("apps.dubbing.seg_delete", fallback="Eliminar línea"))
            btn_del.connect("clicked", lambda _b, i=idx: self._delete_seg(i))
            top_r.append(btn_del)
            card.append(top_r)

            orig_t = str(seg.get("text_orig") or "").strip()
            if orig_t:
                lbl_orig = Gtk.Label(label=f"{i18n_t('apps.dubbing.seg_orig', fallback='Original')}: {orig_t}", xalign=0)
                lbl_orig.add_css_class("caption")
                lbl_orig.add_css_class("dim-label")
                lbl_orig.set_wrap(True)
                card.append(lbl_orig)

            ent_es = Gtk.Entry()
            ent_es.set_hexpand(True)
            ent_es.set_placeholder_text(i18n_t("apps.dubbing.seg_es", fallback="Traducción / voz en español"))
            ent_es.set_text(str(seg.get("text_es") or ""))
            ent_es.connect("changed", lambda e, i=idx: self._segments[i].__setitem__("text_es", e.get_text()))
            card.append(ent_es)

            self._seg_rows_box.append(_make_card_frame(card))

    def _on_seg_num(self, idx, key, raw_txt):
        if idx < 0 or idx >= len(self._segments):
            return
        try:
            self._segments[idx][key] = max(0.0, float(str(raw_txt).replace(",", ".")))
        except Exception:
            pass

    def _delete_seg(self, idx):
        if 0 <= idx < len(self._segments):
            self._segments.pop(idx)
            self._rebuild_segments_ui()

    def _add_seg(self):
        cur_s = 0.0
        if self._media_file is not None:
            try:
                cur_s = max(0.0, float(self._media_file.get_timestamp() or 0) / 1_000_000.0)
            except Exception:
                cur_s = 0.0
        self._segments.append({
            "seq": len(self._segments) + 1,
            "start_sec": round(cur_s, 2),
            "end_sec": round(cur_s + 2.5, 2),
            "text_orig": "",
            "text_es": "",
        })
        self._rebuild_segments_ui()

    def _save(self, redub_audio):
        if self._busy:
            return
        clean = []
        for idx, s in enumerate(self._segments):
            txt = str(s.get("text_es") or "").strip()
            if not txt:
                continue
            st = max(0.0, float(s.get("start_sec") or 0.0))
            en = max(st + 0.1, float(s.get("end_sec") or st + 1.0))
            clean.append({
                "seq": idx + 1,
                "start_sec": round(st, 2),
                "end_sec": round(en, 2),
                "text_orig": str(s.get("text_orig") or "").strip(),
                "text_es": txt,
            })
        if redub_audio and not clean:
            self.on_toast(i18n_t("apps.dubbing.segments_empty", fallback="Añade al menos una frase."))
            return

        self._busy = True
        if self._btn_save_subs:
            self._btn_save_subs.set_sensitive(False)
        if self._btn_save_redub:
            self._btn_save_redub.set_sensitive(False)

        def _req():
            return self.conn.api_post(
                "/api/dubbing/action",
                {
                    "action": "save_translation",
                    "video_id": self.video_id,
                    "segments": clean,
                    "redub_audio": bool(redub_audio),
                },
                timeout=180.0,
            )

        def _done(res):
            self._busy = False
            if self._btn_save_subs:
                self._btn_save_subs.set_sensitive(True)
            if self._btn_save_redub:
                self._btn_save_redub.set_sensitive(True)
            if _is_http_ok(res):
                self._segments = clean
                self._rebuild_segments_ui()
                self.on_toast(
                    _resp_msg(
                        res,
                        i18n_t(
                            "apps.dubbing.redub_started" if redub_audio else "apps.dubbing.save_subs_ok",
                            fallback="Cambios aplicados",
                        ),
                    )
                )
                if callable(self.on_updated):
                    self.on_updated()
            else:
                self.on_toast(_resp_msg(res, i18n_t("apps.videoface.action_error", fallback="Error")))

        _run_bg(_req, _done)

    def _restore_original(self):
        if self._busy:
            return

        def _do():
            self._busy = True
            _run_bg(
                lambda: self.conn.api_post("/api/dubbing/action", {"action": "restore_original", "video_id": self.video_id}, timeout=60.0),
                lambda res: (
                    setattr(self, "_busy", False),
                    self.on_toast(_resp_msg(res, i18n_t("apps.videoface.action_ok", fallback="Original restaurado"))),
                    self.on_updated() if (_is_http_ok(res) and callable(self.on_updated)) else None,
                    self.close() if _is_http_ok(res) else None,
                ),
            )

        _confirm_action(
            self,
            i18n_t("apps.dubbing.restore_confirm_title", fallback="¿Restaurar el vídeo original sin doblar?"),
            i18n_t("apps.dubbing.restore_confirm_body", fallback="Se restaurará la copia original del NAS."),
            i18n_t("apps.dubbing.btn_restore_orig", fallback="Restaurar original"),
            _do,
        )

    def _load_detail(self):
        def _req():
            d, code = self.conn.api_get(f"/api/dubbing/detail?video_id={self.video_id}", timeout=15.0)
            return d if code == 200 and isinstance(d, dict) and d.get("ok") else None

        def _done(res):
            if not res:
                self.body.append(Gtk.Label(label=i18n_t("apps.dubbing.modal_error", fallback="No se pudo cargar el detalle del vídeo.")))
                return
            self._detail = res.get("video") or self.video_item
            self._segments = list(res.get("segments") or [])

            hdr = Gtk.Label(label=str(self._detail.get("filename") or ""), xalign=0)
            hdr.add_css_class("title-3")
            hdr.set_ellipsize(3)
            self.body.append(hdr)

            # Conmutador pista doblada vs original
            trk_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self._btn_trk_dub = Gtk.Button(label=i18n_t("apps.dubbing.track_dubbed", fallback="Audio doblado (ES)"))
            self._btn_trk_dub.connect("clicked", lambda _b: self._load_video_track("dubbed"))
            trk_box.append(self._btn_trk_dub)
            if self._detail.get("has_original_audio"):
                self._btn_trk_orig = Gtk.Button(label=i18n_t("apps.dubbing.track_original", fallback="Audio original"))
                self._btn_trk_orig.connect("clicked", lambda _b: self._load_video_track("original"))
                trk_box.append(self._btn_trk_orig)
            btn_ext = Gtk.Button(label=i18n_t("apps.videoface.video_open_external", fallback="Abrir externo"))
            btn_ext.connect("clicked", lambda _b: self._open_external())
            trk_box.append(btn_ext)
            self.body.append(trk_box)

            # Reproductor nativo GTK 4
            player_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            self._media_pic = Gtk.Picture()
            self._media_pic.set_size_request(-1, 300)
            self._media_pic.set_can_shrink(True)
            self._media_pic.set_content_fit(Gtk.ContentFit.CONTAIN)
            self._media_ctrl = Gtk.MediaControls()
            player_box.append(self._media_pic)
            player_box.append(self._media_ctrl)

            self._lbl_sub = Gtk.Label(label="—", xalign=0)
            self._lbl_sub.set_wrap(True)
            self._lbl_sub.add_css_class("heading")
            self._lbl_sub.set_margin_top(4)
            self._lbl_sub.set_margin_bottom(4)
            player_box.append(self._lbl_sub)
            self.body.append(_make_card_frame(player_box))

            # Cabecera editor + botón añadir frase
            ed_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            lbl_ed = Gtk.Label(
                label=i18n_t("apps.dubbing.segments_title", params={"count": len(self._segments)}, fallback=f"Líneas de traducción ({len(self._segments)})"),
                xalign=0,
            )
            lbl_ed.add_css_class("heading")
            lbl_ed.set_hexpand(True)
            ed_hdr.append(lbl_ed)
            btn_add = Gtk.Button(label=i18n_t("apps.dubbing.seg_add", fallback="Añadir frase"))
            btn_add.connect("clicked", lambda _b: self._add_seg())
            ed_hdr.append(btn_add)
            self.body.append(ed_hdr)

            self._seg_rows_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            self.body.append(self._seg_rows_box)
            self._rebuild_segments_ui()

            # Botones finales Guardar / Re-doblar / Restaurar original
            act_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            if self._detail.get("has_backup"):
                self._btn_restore = Gtk.Button(label=i18n_t("apps.dubbing.btn_restore_orig", fallback="Restaurar original"))
                self._btn_restore.add_css_class("destructive-action")
                self._btn_restore.connect("clicked", lambda _b: self._restore_original())
                act_box.append(self._btn_restore)
            sp = Gtk.Box()
            sp.set_hexpand(True)
            act_box.append(sp)
            self._btn_save_subs = Gtk.Button(label=i18n_t("apps.dubbing.btn_save_subs", fallback="Guardar subtítulos"))
            self._btn_save_subs.connect("clicked", lambda _b: self._save(False))
            act_box.append(self._btn_save_subs)
            self._btn_save_redub = Gtk.Button(label=i18n_t("apps.dubbing.btn_save_redub", fallback="Guardar y re-doblar audio IA"))
            self._btn_save_redub.add_css_class("suggested-action")
            self._btn_save_redub.connect("clicked", lambda _b: self._save(True))
            act_box.append(self._btn_save_redub)
            self.body.append(act_box)

            self._load_video_track("dubbed")

        _run_bg(_req, _done)

    def _open_external(self):
        if self._tmp_files and os.path.exists(self._tmp_files[-1]):
            Gio.AppInfo.launch_default_for_uri(f"file://{self._tmp_files[-1]}", None)


class OverviewView(Gtk.Box):
    """Vista Inicio: Hero ejecutivo, anillos clicables, 4 gráficas dual-axis expandibles, discos y aparatos."""

    def __init__(self, conn, on_toast, on_navigate):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self.on_navigate = on_navigate
        self._cpu_hist = []
        self._cpu_temp_hist = []
        self._gpu_hist = []
        self._gpu_temp_hist = []
        self._wan_rx_hist = []
        self._wan_tx_hist = []
        self._lan_rx_hist = []
        self._lan_tx_hist = []
        self._last_data = {}

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        # Banner de alertas + botón Simplificar fallos con IA
        self.alerts_group = Adw.PreferencesGroup(title=i18n_t("more.system_health_title", fallback="Alertas del Sistema"))
        self.alerts_group.set_visible(False)
        self.row_alerts = Adw.ActionRow(title="", subtitle="")
        btn_ai = Gtk.Button(label=i18n_t("more.ai_fault_simplify_btn", fallback="Simplificar con IA"))
        btn_ai.add_css_class("suggested-action")
        btn_ai.set_valign(Gtk.Align.CENTER)
        btn_ai.connect("clicked", lambda _b: self._simplify_overview_faults())
        btn_open_alerts = Gtk.Button(label=i18n_t("console.title", fallback="Abrir consola"))
        btn_open_alerts.add_css_class("warning")
        btn_open_alerts.set_valign(Gtk.Align.CENTER)
        btn_open_alerts.connect("clicked", lambda _b: self.on_navigate("sistema", "console"))
        self.row_alerts.add_suffix(btn_ai)
        self.row_alerts.add_suffix(btn_open_alerts)
        self.alerts_group.add(self.row_alerts)
        self.alerts_ai_list = Gtk.ListBox()
        self.alerts_ai_list.add_css_class("boxed-list")
        self.alerts_ai_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.alerts_ai_list.set_visible(False)
        self.alerts_group.add(self.alerts_ai_list)
        self.row_alerts_ai = Adw.ActionRow(title="IA", subtitle="")
        self.row_alerts_ai.set_visible(False)
        self.alerts_group.add(self.row_alerts_ai)
        body.append(self.alerts_group)

        # Hero estado del servidor + chips interactivos de dispositivos y velocidad
        self.hero_group = Adw.PreferencesGroup(title=i18n_t("nav.inicio", fallback="Resumen del Servidor"))
        self.row_host = Adw.ActionRow(title="Servidor", subtitle="Conectando...")
        self.btn_hero_devs = Gtk.Button(label="0 equipos")
        self.btn_hero_devs.set_valign(Gtk.Align.CENTER)
        self.btn_hero_devs.connect("clicked", lambda _b: self._open_devices_modal("devices"))
        self.btn_hero_bw = Gtk.Button(label="↓ 0 / ↑ 0")
        self.btn_hero_bw.set_valign(Gtk.Align.CENTER)
        self.btn_hero_bw.connect("clicked", lambda _b: self._open_devices_modal("bandwidth"))
        self.lbl_uptime = _make_mono_label("—", ["dim-label"])
        self.row_host.add_suffix(self.btn_hero_devs)
        self.row_host.add_suffix(self.btn_hero_bw)
        self.row_host.add_suffix(self.lbl_uptime)
        self.hero_group.add(self.row_host)
        body.append(self.hero_group)

        # 4 Anillos KPI clicables
        kpi_flow = Gtk.FlowBox()
        kpi_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        kpi_flow.set_homogeneous(True)
        kpi_flow.set_max_children_per_line(4)
        kpi_flow.set_min_children_per_line(2)
        kpi_flow.set_row_spacing(12)
        kpi_flow.set_column_spacing(12)

        self.gauge_cpu = RadialGaugeWidget(title="CPU", on_click=lambda: self.on_navigate("equipo", "cpu"))
        self.gauge_ram = RadialGaugeWidget(title="RAM", on_click=lambda: self.on_navigate("equipo", "ram"))
        self.gauge_gpu = RadialGaugeWidget(title="GPU", on_click=lambda: self.on_navigate("equipo", "gpu"))
        self.gauge_disk = RadialGaugeWidget(
            title=i18n_t("hardware.storage.title", fallback="Disco"),
            on_click=lambda: self.on_navigate("equipo", "storage"),
        )
        for g in (self.gauge_cpu, self.gauge_ram, self.gauge_gpu, self.gauge_disk):
            kpi_flow.append(_make_card_frame(g))
        body.append(kpi_flow)

        # 4 Gráficas en vivo (CPU+°C, GPU+°C, WAN Router/Host, LAN) en FlowBox responsive
        charts_flow = Gtk.FlowBox()
        charts_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        charts_flow.set_homogeneous(True)
        charts_flow.set_max_children_per_line(2)
        charts_flow.set_min_children_per_line(1)
        charts_flow.set_row_spacing(12)
        charts_flow.set_column_spacing(12)

        self.chart_cpu = AreaChartWidget(
            title=i18n_t("hardware.cpu.title", fallback="Procesador (CPU)"),
            unit="%",
            height=172,
            primary_level="nominal",
            on_expand=lambda: self._expand_chart(
                i18n_t("hardware.cpu.title", fallback="Procesador (CPU)"),
                "metrics",
                [
                    {"key": "cpu", "label": "CPU %", "unit": "%", "axis": "left", "level": "nominal"},
                    {"key": "cpu_temp", "label": i18n_t("hardware.cpu.series_temp", fallback="Temperatura"), "unit": "°C", "axis": "right", "dashed": True, "level": "thermal"},
                ],
                unit="%",
                fixed_max=100.0,
            ),
        )
        self.chart_gpu = AreaChartWidget(
            title=i18n_t("hardware.gpu.title", fallback="Tarjeta Gráfica (GPU)"),
            unit="%",
            height=172,
            primary_level="secondary",
            on_expand=lambda: self._expand_chart(
                i18n_t("hardware.gpu.title", fallback="Tarjeta Gráfica (GPU)"),
                "metrics",
                [
                    {"key": "gpu", "label": "GPU %", "unit": "%", "axis": "left", "level": "secondary"},
                    {"key": "gpu_temp", "label": i18n_t("hardware.gpu.series_temp", fallback="Temp GPU"), "unit": "°C", "axis": "right", "dashed": True, "level": "thermal"},
                ],
                unit="%",
                fixed_max=100.0,
            ),
        )
        self.chart_wan = AreaChartWidget(
            title=i18n_t("hardware.net.router_wan_title", fallback="Router al Exterior (WAN)"),
            unit="MB/s",
            height=172,
            primary_level="nominal",
            secondary_level="info",
            on_expand=lambda: self._expand_wan(),
        )
        self.chart_lan = AreaChartWidget(
            title=i18n_t("hardware.net.local_net", fallback="Comunicación Local (LAN)"),
            unit="MB/s",
            height=172,
            primary_level="secondary",
            secondary_level="warning",
            on_expand=lambda: self._expand_chart(
                i18n_t("hardware.net.local_net", fallback="Comunicación Local (LAN)"),
                "metrics",
                [
                    {"key": "net_lan_rx", "label": i18n_t("hardware.net.lan_download", fallback="Descarga LAN"), "unit": "MB/s", "axis": "left", "level": "secondary"},
                    {"key": "net_lan_tx", "label": i18n_t("hardware.net.lan_upload", fallback="Subida LAN"), "unit": "MB/s", "axis": "left", "level": "warning"},
                ],
                unit="MB/s",
            ),
        )
        for ch in (self.chart_cpu, self.chart_gpu, self.chart_wan, self.chart_lan):
            charts_flow.append(_make_card_frame(ch))
        body.append(charts_flow)

        # Almacenamiento principal por pool (con botón de historial individual)
        self.disks_list = Gtk.ListBox()
        self.disks_list.add_css_class("boxed-list")
        self.disks_list.set_selection_mode(Gtk.SelectionMode.NONE)
        disks_grp = Adw.PreferencesGroup(title=i18n_t("hardware.storage.title", fallback="Almacenamiento"))
        disks_grp.add(self.disks_list)
        body.append(disks_grp)

        # Control rápido de aparatos en casa (WoL / Apagar)
        self.home_dev_list = Gtk.ListBox()
        self.home_dev_list.add_css_class("boxed-list")
        self.home_dev_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.home_grp = Adw.PreferencesGroup(
            title=i18n_t("overview.home_devices_title", fallback="Control rápido de aparatos en casa")
        )
        self.home_grp.add(self.home_dev_list)
        body.append(self.home_grp)

        # Accesos rápidos corregidos
        quick_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for label, target, sub in (
            (i18n_t("nav.equipo", fallback="Equipo"), "equipo", "cpu"),
            (i18n_t("network.subtabs.map", fallback="Mapa GeoIP"), "red", "map"),
            (i18n_t("network.subtabs.speedtest", fallback="Speedtest"), "red", "speedtest"),
            (i18n_t("nav.programas", fallback="Programas"), "programas", "processes"),
            (i18n_t("nav.mas", fallback="Sistema"), "sistema", "updates"),
        ):
            btn = Gtk.Button(label=label)
            btn.connect("clicked", lambda _b, t=target, s=sub: self.on_navigate(t, s))
            quick_box.append(btn)
        body.append(quick_box)

    def _open_devices_modal(self, tab):
        parent = self.get_root()
        NetworkDevicesDialog(parent, self.conn, self.on_toast, initial_tab=tab).present()

    def _expand_chart(self, title, kind, specs, unit="%", fixed_max=None, entity_kind=None, entity_id=None):
        parent = self.get_root()
        ChartInspectorDialog(
            parent,
            self.conn,
            title=title,
            kind=kind,
            series_specs=specs,
            entity_kind=entity_kind,
            entity_id=entity_id,
            unit=unit,
            fixed_max=fixed_max,
        ).present()

    def _expand_wan(self):
        wifi_sum = self._last_data.get("wifi_summary") or {}
        if wifi_sum.get("router_wan_available"):
            self._expand_chart(
                i18n_t("hardware.net.router_wan_title", fallback="Router al Exterior (WAN)"),
                "entity",
                [
                    {"key": "net_wan_rx", "label": i18n_t("hardware.net.wan_download", fallback="Descarga WAN"), "unit": "MB/s", "axis": "left", "level": "nominal"},
                    {"key": "net_wan_tx", "label": i18n_t("hardware.net.wan_upload", fallback="Subida WAN"), "unit": "MB/s", "axis": "left", "level": "info"},
                ],
                unit="MB/s",
                entity_kind="router",
                entity_id="main",
            )
        else:
            self._expand_chart(
                i18n_t("hardware.net.router_wan_title", fallback="Router al Exterior (WAN)"),
                "metrics",
                [
                    {"key": "net_wan_rx", "label": i18n_t("hardware.net.wan_download", fallback="Descarga WAN"), "unit": "MB/s", "axis": "left", "level": "nominal"},
                    {"key": "net_wan_tx", "label": i18n_t("hardware.net.wan_upload", fallback="Subida WAN"), "unit": "MB/s", "axis": "left", "level": "info"},
                ],
                unit="MB/s",
            )

    def _simplify_overview_faults(self):
        sys_errs = self._last_data.get("system_errors_summary") or {}
        failed = sys_errs.get("failed_units") or []
        payload_faults = [
            {
                "unit": u.get("unit") if isinstance(u, dict) else str(u),
                "category": "service",
                "level": "CRIT",
                "message": (u.get("description") or str(u)) if isinstance(u, dict) else str(u),
            }
            for u in failed
        ]
        self.on_toast(i18n_t("more.ai_fault_simplifying", fallback="Analizando avisos con IA..."))

        def _req():
            return self.conn.api_post("/api/system/logs/ai-simplify", {"faults": payload_faults, "lang": self.conn.ui_locale}, timeout=18.0)

        def _done(res):
            body = _resp_body(res) or {}
            insights = body.get("insights") if isinstance(body.get("insights"), dict) else {}
            if not insights and isinstance(body.get("history"), list):
                items = body["history"][:3]
            else:
                items = list(insights.values())[:3]
            if items:
                _clear_list_box(self.alerts_ai_list)
                self.alerts_ai_list.set_visible(True)
                self.row_alerts_ai.set_visible(False)
                for it in items:
                    if not isinstance(it, dict):
                        continue
                    lvl = str(it.get("danger_level") or "medium").upper()
                    t_str = f"[{lvl}] {it.get('title') or it.get('unit') or 'Diagnóstico'}"
                    s_str = f"{it.get('summary') or ''} → {it.get('solution') or ''}".strip(" →")
                    row = Adw.ActionRow(title=t_str, subtitle=s_str)
                    btn_g = Gtk.Button(label=i18n_t("more.ai_fault_search_google", fallback="Buscar en Google"))
                    btn_g.set_icon_name("system-search-symbolic")
                    btn_g.set_valign(Gtk.Align.CENTER)
                    g_url = _build_google_error_url(it)
                    btn_g.connect("clicked", lambda _b, u=g_url: _open_external_url(u))
                    row.add_suffix(btn_g)
                    self.alerts_ai_list.append(row)
            elif not _is_http_ok(res) or body.get("ok") is False:
                err_txt = str(body.get("error") or _resp_msg(res, "Error al simplificar con IA"))
                err_code = str(body.get("code") or "")
                _clear_list_box(self.alerts_ai_list)
                self.alerts_ai_list.set_visible(True)
                self.row_alerts_ai.set_visible(False)
                row = Adw.ActionRow(
                    title=i18n_t("more.ai_fault_error_title", fallback="Error al simplificar con IA") + (f" · {err_code}" if err_code else ""),
                    subtitle=err_txt,
                )
                btn_g = Gtk.Button(label=i18n_t("more.ai_fault_error_google_btn", fallback="Buscar error en Google"))
                btn_g.set_icon_name("system-search-symbolic")
                btn_g.add_css_class("destructive-action")
                btn_g.set_valign(Gtk.Align.CENTER)
                g_url = _build_google_error_url({"unit": "ai simplify", "code": err_code, "error": err_txt, "google_query": body.get("google_query")})
                btn_g.connect("clicked", lambda _b, u=g_url: _open_external_url(u))
                row.add_suffix(btn_g)
                self.alerts_ai_list.append(row)
            else:
                self.alerts_ai_list.set_visible(False)
                self.row_alerts_ai.set_subtitle(str(body.get("error") or "Sin incidencias nuevas"))
                self.row_alerts_ai.set_visible(True)

        _run_bg(_req, _done)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        self._last_data = data
        sys_d = data.get("system") or {}
        cpu = data.get("cpu") or {}
        ram = data.get("ram") or {}
        gpu = data.get("gpu") or {}
        disks = data.get("disks") or []
        net = data.get("net") or {}
        hist = data.get("history") or {}
        wifi_sum = data.get("wifi_summary") or {}
        sys_errs = data.get("system_errors_summary") or data.get("system_errors") or {}

        err_total = int(sys_errs.get("total_errors") or sys_errs.get("total") or 0)
        failed_units = sys_errs.get("failed_units") or []
        if err_total > 0 or failed_units:
            self.alerts_group.set_visible(True)
            self.row_alerts.set_title(i18n_t("overview.errors_banner", {"count": err_total}, fallback=f"{err_total} aviso(s) reciente(s)"))
            u_names = [str(u.get("unit") or u.get("description") or u) if isinstance(u, dict) else str(u) for u in failed_units[:4]]
            self.row_alerts.set_subtitle(", ".join(u_names) if u_names else i18n_t("more.system_health_issues", fallback="Revisa la consola o analiza con IA"))
        else:
            self.alerts_group.set_visible(False)

        host = sys_d.get("hostname") or "Servidor"
        os_str = sys_d.get("os") or "Linux"
        kernel = sys_d.get("kernel") or ""
        ip_loc = sys_d.get("local_ip") or net.get("local_ip") or ""
        self.row_host.set_title(f"{host}  ({ip_loc})" if ip_loc else host)
        self.row_host.set_subtitle(f"{os_str} · {kernel}".strip(" ·"))
        self.lbl_uptime.set_text(str(sys_d.get("uptime_str") or "—"))

        online_dev = wifi_sum.get("online_clients") or 0
        self.btn_hero_devs.set_label(f"{online_dev} equipos")

        wan_rx = float(wifi_sum.get("router_wan_rx_bytes_sec") or 0.0) if wifi_sum.get("router_wan_available") else 0.0
        wan_tx = float(wifi_sum.get("router_wan_tx_bytes_sec") or 0.0) if wifi_sum.get("router_wan_available") else 0.0
        self.btn_hero_bw.set_label(f"↓ {fmt_speed(wan_rx)} · ↑ {fmt_speed(wan_tx)}")

        cpu_pct = float(cpu.get("usage_percent") or 0.0)
        cpu_temp = cpu.get("temp_c")
        self.gauge_cpu.update_value(cpu_pct, f"{cpu_pct:.0f}%", subtitle=fmt_temp(cpu_temp) if cpu_temp is not None else f"{cpu.get('logical_cores', 1)} hilos", status_text="Alto" if cpu_pct >= 80 else "Óptimo")

        ram_pct = float(ram.get("percent") or 0.0)
        self.gauge_ram.update_value(ram_pct, f"{ram_pct:.0f}%", subtitle=f"{fmt_bytes(ram.get('used_bytes'))}/{fmt_bytes(ram.get('total_bytes'))}", status_text="Alto" if ram_pct >= 85 else "Óptimo")

        gpu_avail = bool(gpu.get("available") or gpu.get("active"))
        gpu_pct = float(gpu.get("gpu_util_percent") or gpu.get("usage_percent") or 0.0) if gpu_avail else 0.0
        gpu_temp = gpu.get("temp_c") or gpu.get("temperature")
        self.gauge_gpu.update_value(gpu_pct, f"{gpu_pct:.0f}%" if gpu_avail else "N/A", subtitle=fmt_temp(gpu_temp) if gpu_avail else "Sin GPU", status_text="Activa" if gpu_avail else "Inactiva", level="info" if gpu_avail else "nominal")

        primary_disk = next((d for d in disks if d.get("mountpoint") == "/"), disks[0] if disks else None)
        disk_pct = float((primary_disk or {}).get("percent") or 0.0)
        self.gauge_disk.update_value(disk_pct, f"{disk_pct:.0f}%", subtitle=f"{fmt_bytes((primary_disk or {}).get('free_bytes'))} libre" if primary_disk else "—", status_text="Lleno" if disk_pct >= 88 else "Óptimo")

        # Gráficas dual-axis alineadas con Web (histórico de 5 min si viene en metrics.history)
        ts_arr = (hist.get("timestamps") or [])[-60:]
        cpu_h = (hist.get("cpu") or [])[-60:]
        cpu_th = (hist.get("cpu_temp") or [])[-60:]
        if len(cpu_h) < 2:
            self._cpu_hist.append(cpu_pct)
            self._cpu_temp_hist.append(_safe_finite_float(cpu_temp, None) if cpu_temp is not None else None)
            self._cpu_hist = self._cpu_hist[-60:]
            self._cpu_temp_hist = self._cpu_temp_hist[-60:]
            cpu_h = self._cpu_hist
            cpu_th = self._cpu_temp_hist
        self.chart_cpu.set_data(
            cpu_h,
            cpu_th if (cpu_temp is not None or any(v is not None and v > 0 for v in cpu_th)) else None,
            label_a="CPU",
            label_b=i18n_t("hardware.cpu.series_temp", fallback="Temp"),
            unit="%",
            fixed_max=100.0,
            timestamps=ts_arr,
            b_right_axis=True,
            b_unit="°C",
            b_dashed=True,
            right_max=100.0,
        )

        gpu_h = (hist.get("gpu") or [])[-60:]
        gpu_th = (hist.get("gpu_temp") or [])[-60:]
        if len(gpu_h) < 2:
            self._gpu_hist.append(gpu_pct)
            self._gpu_temp_hist.append(_safe_finite_float(gpu_temp, None) if gpu_temp is not None else None)
            self._gpu_hist = self._gpu_hist[-60:]
            self._gpu_temp_hist = self._gpu_temp_hist[-60:]
            gpu_h = self._gpu_hist
            gpu_th = self._gpu_temp_hist
        self.chart_gpu.set_data(
            gpu_h,
            gpu_th if (gpu_avail and (gpu_temp is not None or any(v is not None and v > 0 for v in gpu_th))) else None,
            label_a="GPU",
            label_b=i18n_t("hardware.gpu.series_temp", fallback="Temp GPU"),
            unit="%",
            fixed_max=100.0,
            timestamps=ts_arr,
            b_right_axis=True,
            b_unit="°C",
            b_dashed=True,
            right_max=100.0,
        )

        r_hist = (wifi_sum.get("router_history_20m") or net.get("router_history_20m") or [])[-60:]
        if wifi_sum.get("router_wan_available") and len(r_hist) >= 2:
            wan_r_arr = [round(float(b.get("wan_rx", b.get("rx", 0))) / (1024 * 1024), 2) for b in r_hist]
            wan_t_arr = [round(float(b.get("wan_tx", b.get("tx", 0))) / (1024 * 1024), 2) for b in r_hist]
        else:
            wan_r_arr = (hist.get("net_wan_rx") or [])[-60:]
            wan_t_arr = (hist.get("net_wan_tx") or [])[-60:]
            if len(wan_r_arr) < 2:
                self._wan_rx_hist = (self._wan_rx_hist + [round(wan_rx / (1024 * 1024), 2)])[-60:]
                self._wan_tx_hist = (self._wan_tx_hist + [round(wan_tx / (1024 * 1024), 2)])[-60:]
                wan_r_arr, wan_t_arr = self._wan_rx_hist, self._wan_tx_hist
        self.chart_wan.set_data(wan_r_arr, wan_t_arr, label_a="↓ WAN", label_b="↑ WAN", unit="MB/s", timestamps=ts_arr)

        lan_rx = float(net.get("lan_rx_bytes_sec") or 0.0)
        lan_tx = float(net.get("lan_tx_bytes_sec") or 0.0)
        lan_r_arr = (hist.get("net_lan_rx") or [])[-60:]
        lan_t_arr = (hist.get("net_lan_tx") or [])[-60:]
        if len(lan_r_arr) < 2:
            self._lan_rx_hist = (self._lan_rx_hist + [round(lan_rx / (1024 * 1024), 2)])[-60:]
            self._lan_tx_hist = (self._lan_tx_hist + [round(lan_tx / (1024 * 1024), 2)])[-60:]
            lan_r_arr, lan_t_arr = self._lan_rx_hist, self._lan_tx_hist
        self.chart_lan.set_data(lan_r_arr, lan_t_arr, label_a="↓ LAN", label_b="↑ LAN", unit="MB/s", timestamps=ts_arr)

        # Discos principales (deduplicados por pool_key como en Web)
        _clear_list_box(self.disks_list)
        seen_pools = set()
        for d in disks:
            pkey = d.get("pool_key") or d.get("mountpoint") or d.get("device")
            if pkey in seen_pools and d.get("pool_primary") is False:
                continue
            seen_pools.add(pkey)
            nm = str(d.get("label") or d.get("mountpoint") or "Disco")
            temp_s = f" · {fmt_temp(d.get('temp_c'))}" if d.get("temp_c") is not None else ""
            sub = f"{d.get('mountpoint') or ''} · {d.get('transport') or d.get('fstype') or ''} · R {fmt_speed(d.get('read_bytes_sec'))} / W {fmt_speed(d.get('write_bytes_sec'))}{temp_s}".strip(" ·")
            row = Adw.ActionRow(title=nm, subtitle=sub)
            row.add_suffix(_make_mono_label(f"{fmt_pct(d.get('percent'))} ({fmt_bytes(d.get('used_bytes'))}/{fmt_bytes(d.get('total_bytes'))})"))
            btn_h = Gtk.Button.new_from_icon_name("document-open-recent-symbolic")
            btn_h.set_tooltip_text(i18n_t("charts.history_inspect", fallback="Historial SQLite"))
            btn_h.set_valign(Gtk.Align.CENTER)
            specs = [
                {"key": "disk_r", "label": i18n_t("hardware.storage.read", fallback="Lectura"), "unit": "MB/s", "axis": "left", "level": "nominal"},
                {"key": "disk_w", "label": i18n_t("hardware.storage.write", fallback="Escritura"), "unit": "MB/s", "axis": "left", "level": "warning"},
                {"key": "disk_temp", "label": i18n_t("hardware.cpu.series_temp", fallback="Temp"), "unit": "°C", "axis": "right", "dashed": True, "level": "thermal"},
            ]
            dev_id = d.get("device") or d.get("mountpoint") or "/"
            btn_h.connect("clicked", lambda _b, n=nm, eid=dev_id, sp=specs: self._expand_chart(n, "entity", sp, unit="MB/s", entity_kind="disk", entity_id=eid))
            row.add_suffix(btn_h)
            self.disks_list.append(row)

        # Control rápido de aparatos en casa
        _clear_list_box(self.home_dev_list)
        clients = [
            w for w in (data.get("wifi_clients") or [])
            if not w.get("is_server") and not w.get("is_gateway") and (w.get("mac") or w.get("ip"))
        ]
        clients.sort(key=lambda c: (not bool(c.get("online") or c.get("is_online")), str(c.get("name") or c.get("ip") or "")))
        if not clients:
            self.home_dev_list.append(Adw.ActionRow(title=i18n_t("overview.home_devices_empty", fallback="Sin aparatos LAN registrados")))
        else:
            for c in clients[:6]:
                nm = str(c.get("name") or c.get("hostname") or c.get("ip") or "Equipo")
                ip = str(c.get("ip") or "")
                mac = str(c.get("mac") or "")
                onl = bool(c.get("online") or c.get("is_online"))
                r = Adw.ActionRow(title=nm, subtitle=f"{ip} · {'Online' if onl else 'Offline'} · {c.get('band') or ''}".strip(" ·"))
                if mac:
                    bw = Gtk.Button(label="WoL")
                    bw.set_valign(Gtk.Align.CENTER)
                    bw.connect("clicked", lambda _b, m=mac, i=ip, n=nm: _run_bg(lambda: self.conn.api_post("/api/wol/wake", {"mac": m, "ip": i, "name": n}), lambda res: self.on_toast(_resp_msg(res, f"WoL → {n}"))))
                    r.add_suffix(bw)
                if onl and ip:
                    bo = Gtk.Button(label=i18n_t("overview.sleep_btn", fallback="Apagar"))
                    bo.add_css_class("destructive-action")
                    bo.set_valign(Gtk.Align.CENTER)
                    bo.connect(
                        "clicked",
                        lambda _b, m=mac, i=ip, n=nm: _confirm_action(
                            self,
                            i18n_t("status.power_confirm_title", fallback="¿Apagar dispositivo?"),
                            f"{n} ({i})",
                            i18n_t("overview.sleep_btn", fallback="Apagar"),
                            lambda: _run_bg(lambda: self.conn.api_post("/api/wol/shutdown", {"mac": m, "ip": i, "name": n}), lambda res: self.on_toast(_resp_msg(res, f"Apagado → {n}"))),
                        ),
                    )
                    r.add_suffix(bo)
                self.home_dev_list.append(r)


class EquipmentView(Gtk.Box):
    """Vista Equipo: CPU (+ subgráficas + temp_sensors clicables), RAM dual, GPU dinámica y Almacenamiento MB/s."""

    def __init__(self, conn, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self._history_loaded = False
        self._history_window = "3600"
        self._last_data = {}
        self._cpu_submode = "usage_temp"

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        tab_bar, self._tab_btns = _make_subtab_bar(
            [
                ("cpu", "CPU"),
                ("ram", "RAM"),
                ("gpu", "GPU"),
                ("storage", i18n_t("hardware.storage.title", fallback="Almacenamiento")),
            ],
            lambda tid: self.stack.set_visible_child_name(tid),
        )
        tab_bar.set_hexpand(True)
        top_bar.append(tab_bar)

        win_bar, _ = _make_subtab_bar(
            [("1200", "20m"), ("3600", "1h"), ("21600", "6h"), ("86400", "24h"), ("all", "Todo")],
            self._on_history_window,
            active_id=self._history_window,
        )
        win_bar.set_hexpand(False)
        top_bar.append(win_bar)
        body.append(top_bar)
        body.append(self.stack)

        # --- CPU ---
        cpu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.cpu_info_group = Adw.PreferencesGroup(title=i18n_t("hardware.cpu.title", fallback="Procesador"))
        self.row_cpu_model = Adw.ActionRow(title="Modelo", subtitle="—")
        self.lbl_cpu_stats = _make_mono_label("—")
        self.row_cpu_model.add_suffix(self.lbl_cpu_stats)
        self.cpu_info_group.add(self.row_cpu_model)
        cpu_box.append(self.cpu_info_group)

        cpu_sub_bar, _ = _make_subtab_bar(
            [
                ("usage_temp", "Uso y °C"),
                ("power_temp", "Consumo W / °C"),
                ("freq", "Frecuencia MHz"),
                ("times", "User/Sys/IO"),
                ("load", "Carga 1m/5m"),
            ],
            self._on_cpu_submode,
        )
        cpu_box.append(cpu_sub_bar)

        self.chart_cpu_hist = AreaChartWidget(
            title="CPU (% + °C)",
            unit="%",
            height=190,
            primary_level="nominal",
            on_expand=lambda: self._open_inspector(
                "CPU (% + °C)",
                "metrics",
                [
                    {"key": "cpu", "label": "CPU %", "unit": "%", "axis": "left", "level": "nominal"},
                    {"key": "cpu_temp", "label": "Temp °C", "unit": "°C", "axis": "right", "dashed": True, "level": "thermal"},
                ],
                unit="%",
                fixed_max=100.0,
            ),
        )
        cpu_box.append(_make_card_frame(self.chart_cpu_hist))

        self.cores_bars = HorizontalBarListWidget(row_height=24)
        cores_group = Adw.PreferencesGroup(title="Uso por núcleo lógico")
        cores_group.add(_make_card_frame(self.cores_bars))
        cpu_box.append(cores_group)

        self.thermal_list = Gtk.ListBox()
        self.thermal_list.add_css_class("boxed-list")
        self.thermal_list.set_selection_mode(Gtk.SelectionMode.NONE)
        thermal_grp = Adw.PreferencesGroup(title=i18n_t("hardware.cpu.graph_probes_title", fallback="Sondas Térmicas (clic para historial)"))
        btn_all_probes = Gtk.Button(label=i18n_t("charts.history_inspect", fallback="Comparar sondas"))
        btn_all_probes.connect("clicked", lambda _b: self._open_inspector("Sondas Térmicas CPU", "entity", [], unit="°C", entity_kind="cpu_sensor", entity_id="*"))
        thermal_grp.set_header_suffix(btn_all_probes)
        thermal_grp.add(self.thermal_list)
        cpu_box.append(thermal_grp)

        self.top_cpu_list = Gtk.ListBox()
        self.top_cpu_list.add_css_class("boxed-list")
        self.top_cpu_list.set_selection_mode(Gtk.SelectionMode.NONE)
        top_cpu_grp = Adw.PreferencesGroup(title="Top Procesos por CPU")
        top_cpu_grp.add(self.top_cpu_list)
        cpu_box.append(top_cpu_grp)
        self.stack.add_named(cpu_box, "cpu")

        # --- RAM ---
        ram_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.ram_group = Adw.PreferencesGroup(title="Memoria RAM y Swap")
        self.row_ram_used = Adw.ActionRow(title="RAM Activa")
        self.lbl_ram_used = _make_mono_label("—")
        self.row_ram_used.add_suffix(self.lbl_ram_used)
        self.ram_group.add(self.row_ram_used)
        self.row_ram_cache = Adw.ActionRow(title="Caché / Buffers")
        self.lbl_ram_cache = _make_mono_label("—")
        self.row_ram_cache.add_suffix(self.lbl_ram_cache)
        self.ram_group.add(self.row_ram_cache)
        self.row_ram_swap = Adw.ActionRow(title="Swap / ZRAM")
        self.lbl_ram_swap = _make_mono_label("—")
        self.row_ram_swap.add_suffix(self.lbl_ram_swap)
        self.ram_group.add(self.row_ram_swap)
        ram_box.append(self.ram_group)

        self.chart_ram_hist = AreaChartWidget(
            title="Historial Memoria RAM (%)",
            unit="%",
            height=190,
            primary_level="info",
            on_expand=lambda: self._open_inspector(
                "Historial Memoria RAM (%)",
                "metrics",
                [
                    {"key": "ram", "label": i18n_t("hardware.ram.active_series", fallback="RAM activa"), "unit": "%", "axis": "left", "level": "info"},
                    {"key": "ram_total", "label": i18n_t("hardware.ram.total_cached_series", fallback="RAM + caché"), "unit": "%", "axis": "left", "dashed": True, "fill_alpha": 0.0, "level": "secondary"},
                ],
                unit="%",
                fixed_max=100.0,
            ),
        )
        ram_box.append(_make_card_frame(self.chart_ram_hist))

        self.top_ram_list = Gtk.ListBox()
        self.top_ram_list.add_css_class("boxed-list")
        self.top_ram_list.set_selection_mode(Gtk.SelectionMode.NONE)
        top_ram_grp = Adw.PreferencesGroup(title="Top Procesos por RAM")
        top_ram_grp.add(self.top_ram_list)
        ram_box.append(top_ram_grp)
        self.stack.add_named(ram_box, "ram")

        # --- GPU ---
        gpu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.gpu_group = Adw.PreferencesGroup(title=i18n_t("hardware.gpu.title", fallback="Acelerador Gráfico (GPU)"))
        self.row_gpu_name = Adw.ActionRow(title="GPU", subtitle="—")
        self.lbl_gpu_meta = _make_mono_label("—")
        self.row_gpu_name.add_suffix(self.lbl_gpu_meta)
        self.gpu_group.add(self.row_gpu_name)
        self.row_gpu_vram = Adw.ActionRow(title="Memoria VRAM")
        self.lbl_gpu_vram = _make_mono_label("—")
        self.row_gpu_vram.add_suffix(self.lbl_gpu_vram)
        self.gpu_group.add(self.row_gpu_vram)
        self.row_gpu_power = Adw.ActionRow(title="Potencia / Relojes / Ventilador / PCIe")
        self.lbl_gpu_power = _make_mono_label("—")
        self.row_gpu_power.add_suffix(self.lbl_gpu_power)
        self.gpu_group.add(self.row_gpu_power)
        gpu_box.append(self.gpu_group)

        self._gpu_submode = "compute"
        gpu_sub_bar, _ = _make_subtab_bar(
            [
                ("compute", "3D y °C"),
                ("vram", "VRAM / Ctrl"),
                ("video", "Enc / Dec"),
                ("power_temp", "Potencia / °C"),
                ("clocks", "Relojes MHz"),
                ("pcie", "PCIe RX/TX"),
            ],
            self._on_gpu_submode,
        )
        gpu_box.append(gpu_sub_bar)

        self.chart_gpu_hist = AreaChartWidget(
            title="GPU (% + °C)",
            unit="%",
            height=190,
            primary_level="secondary",
            on_expand=lambda: self._open_inspector(
                "GPU — Historial",
                "metrics",
                self._gpu_specs_for_mode(self._gpu_submode),
                unit=self._gpu_unit_for_mode(self._gpu_submode),
                fixed_max=100.0 if self._gpu_submode in ("compute", "vram", "video") else None,
            ),
        )
        gpu_box.append(_make_card_frame(self.chart_gpu_hist))

        self.gpu_procs_list = Gtk.ListBox()
        self.gpu_procs_list.add_css_class("boxed-list")
        self.gpu_procs_list.set_selection_mode(Gtk.SelectionMode.NONE)
        gpu_proc_group = Adw.PreferencesGroup(title="Procesos en GPU")
        gpu_proc_group.add(self.gpu_procs_list)
        gpu_box.append(gpu_proc_group)
        self.stack.add_named(gpu_box, "gpu")

        # --- Almacenamiento ---
        st_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.chart_disk_io = AreaChartWidget(
            title="Actividad E/S Global (MB/s + % ocupado)",
            unit="MB/s",
            height=180,
            primary_level="nominal",
            secondary_level="warning",
            on_expand=lambda: self._open_inspector(
                "E/S Global de Discos",
                "metrics",
                [
                    {"key": "disk_r", "label": "Lectura", "unit": "MB/s", "axis": "left", "level": "nominal"},
                    {"key": "disk_w", "label": "Escritura", "unit": "MB/s", "axis": "left", "level": "warning"},
                    {"key": "disk_pct", "label": "Uso %", "unit": "%", "axis": "right", "dashed": True, "level": "info"},
                ],
                unit="MB/s",
                right_unit="%",
            ),
        )
        st_box.append(_make_card_frame(self.chart_disk_io))

        self.disks_list = Gtk.ListBox()
        self.disks_list.add_css_class("boxed-list")
        self.disks_list.set_selection_mode(Gtk.SelectionMode.NONE)
        disks_group = Adw.PreferencesGroup(title="Unidades y Volúmenes")
        disks_group.add(self.disks_list)
        st_box.append(disks_group)

        self.top_io_list = Gtk.ListBox()
        self.top_io_list.add_css_class("boxed-list")
        self.top_io_list.set_selection_mode(Gtk.SelectionMode.NONE)
        io_grp = Adw.PreferencesGroup(title="Top Procesos por E/S Disco")
        io_grp.add(self.top_io_list)
        st_box.append(io_grp)
        self.stack.add_named(st_box, "storage")

        self._last_history_series = {}

    def select_subtab(self, tid):
        _select_subtab_safe(self._tab_btns, self.stack, tid)

    def _open_inspector(self, title, kind, specs, unit="%", fixed_max=None, entity_kind=None, entity_id=None, right_unit="°C"):
        ChartInspectorDialog(
            self.get_root(),
            self.conn,
            title=title,
            kind=kind,
            series_specs=specs,
            entity_kind=entity_kind,
            entity_id=entity_id,
            unit=unit,
            fixed_max=fixed_max,
            right_unit=right_unit,
        ).present()

    def _on_cpu_submode(self, mode):
        self._cpu_submode = mode
        self._render_history_charts()

    def _on_gpu_submode(self, mode):
        self._gpu_submode = mode
        self._render_history_charts()

    def _on_history_window(self, sec_str):
        self._history_window = sec_str
        self.load_history()

    def on_shown(self):
        self.load_history()

    def load_history(self):
        self._history_loaded = True
        w = self._history_window

        def _fetch():
            data, code = self.conn.api_get_metrics_history(window_sec=w, limit=180)
            return data if code == 200 else None

        def _apply(res):
            if isinstance(res, dict):
                self._last_history_series = res.get("series") or {}
                self._render_history_charts()

        _run_bg(_fetch, _apply)

    @staticmethod
    def _gpu_unit_for_mode(mode):
        return {"power_temp": "W", "clocks": "MHz", "pcie": "MB/s"}.get(mode, "%")

    @staticmethod
    def _gpu_specs_for_mode(mode):
        if mode == "vram":
            return [
                {"key": "gpu_vram_pct", "label": "VRAM %", "unit": "%", "axis": "left", "level": "nominal"},
                {"key": "gpu_mem_ctrl", "label": "Controlador %", "unit": "%", "axis": "left", "dashed": True, "level": "info"},
            ]
        if mode == "video":
            return [
                {"key": "gpu_enc", "label": "Encoder %", "unit": "%", "axis": "left", "level": "nominal"},
                {"key": "gpu_dec", "label": "Decoder %", "unit": "%", "axis": "left", "level": "warning"},
            ]
        if mode == "power_temp":
            return [
                {"key": "gpu_power", "label": "Consumo W", "unit": "W", "axis": "left", "level": "warning"},
                {"key": "gpu_temp", "label": "Temp GPU", "unit": "°C", "axis": "right", "dashed": True, "level": "thermal"},
            ]
        if mode == "clocks":
            return [
                {"key": "gpu_clk_gfx", "label": "Gráficos MHz", "unit": "MHz", "axis": "left", "level": "nominal"},
                {"key": "gpu_clk_mem", "label": "Memoria MHz", "unit": "MHz", "axis": "left", "dashed": True, "level": "secondary"},
            ]
        if mode == "pcie":
            return [
                {"key": "gpu_pcie_rx", "label": "PCIe RX", "unit": "MB/s", "axis": "left", "level": "nominal"},
                {"key": "gpu_pcie_tx", "label": "PCIe TX", "unit": "MB/s", "axis": "left", "level": "info"},
            ]
        return [
            {"key": "gpu", "label": "GPU 3D %", "unit": "%", "axis": "left", "level": "secondary"},
            {"key": "gpu_temp", "label": "Temp GPU", "unit": "°C", "axis": "right", "dashed": True, "level": "thermal"},
        ]

    def _render_history_charts(self):
        ser = self._last_history_series or {}
        if not ser:
            return
        ts = ser.get("timestamps") or []

        # CPU submodo
        cm = self._cpu_submode
        if cm == "power_temp":
            c_items = [
                {"label": "Consumo W", "data": ser.get("cpu_power") or [], "level": "warning", "unit": "W", "axis": "left"},
                {"label": "Temp °C", "data": ser.get("cpu_temp") or [], "level": "thermal", "unit": "°C", "axis": "right", "dashed": True, "fill_alpha": 0.0},
            ]
            self.chart_cpu_hist.set_title("Consumo RAPL / Temperatura CPU")
            self.chart_cpu_hist.set_multi_series(c_items, unit="W", fixed_max=None, timestamps=ts)
        elif cm == "freq":
            self.chart_cpu_hist.set_title("Frecuencia CPU (MHz)")
            self.chart_cpu_hist.set_data(ser.get("cpu_freq") or [], label_a="MHz", unit="MHz", timestamps=ts)
        elif cm == "times":
            self.chart_cpu_hist.set_title("Ejecución (Usuario / Sistema / E/S)")
            self.chart_cpu_hist.set_multi_series(
                [
                    {"label": "Usuario %", "data": ser.get("cpu_user") or [], "level": "nominal", "unit": "%"},
                    {"label": "Sistema %", "data": ser.get("cpu_system") or [], "level": "info", "unit": "%"},
                    {"label": "E/S %", "data": ser.get("cpu_iowait") or [], "level": "warning", "unit": "%"},
                ],
                unit="%",
                fixed_max=100.0,
                timestamps=ts,
            )
        elif cm == "load":
            self.chart_cpu_hist.set_title("Cola de Carga (Load 1m / 5m)")
            self.chart_cpu_hist.set_data(ser.get("cpu_load_1m") or [], ser.get("cpu_load_5m") or [], label_a="1m", label_b="5m", unit="", timestamps=ts)
        else:
            self.chart_cpu_hist.set_title("Uso CPU (%) y Temperatura (°C)")
            self.chart_cpu_hist.set_data(ser.get("cpu") or [], ser.get("cpu_temp") or [], label_a="CPU", label_b="Temp", unit="%", fixed_max=100.0, timestamps=ts, b_right_axis=True, b_unit="°C", b_dashed=True)

        # RAM doble serie
        self.chart_ram_hist.set_data(ser.get("ram") or [], ser.get("ram_total") or [], label_a="RAM activa", label_b="RAM + caché", unit="%", fixed_max=100.0, timestamps=ts, b_dashed=True)

        # GPU submodo
        gm = self._gpu_submode
        specs = self._gpu_specs_for_mode(gm)
        u_gpu = self._gpu_unit_for_mode(gm)
        self.chart_gpu_hist.set_title(f"GPU ({gm})")
        self.chart_gpu_hist.set_multi_series(
            [
                {
                    "label": sp["label"],
                    "data": ser.get(sp["key"]) or [],
                    "level": sp["level"],
                    "unit": sp["unit"],
                    "axis": sp.get("axis", "left"),
                    "dashed": bool(sp.get("dashed", False)),
                    "fill_alpha": 0.0 if sp.get("dashed") else None,
                }
                for sp in specs
            ],
            unit=u_gpu,
            fixed_max=100.0 if gm in ("compute", "vram", "video") else None,
            timestamps=ts,
        )

        # Disco global en MB/s + disk_pct
        self.chart_disk_io.set_multi_series(
            [
                {"label": "Lectura", "data": ser.get("disk_r") or [], "level": "nominal", "unit": "MB/s", "axis": "left"},
                {"label": "Escritura", "data": ser.get("disk_w") or [], "level": "warning", "unit": "MB/s", "axis": "left"},
                {"label": "Uso %", "data": ser.get("disk_pct") or [], "level": "info", "unit": "%", "axis": "right", "dashed": True, "fill_alpha": 0.0},
            ],
            unit="MB/s",
            timestamps=ts,
            right_unit="%",
            right_max=100.0,
        )

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        self._last_data = data
        if not self._last_history_series and isinstance(data.get("history"), dict):
            self._last_history_series = data.get("history") or {}
            self._render_history_charts()

        cpu = data.get("cpu") or {}
        self.row_cpu_model.set_title(str(cpu.get("model") or "CPU"))
        parts = [f"{cpu.get('physical_cores', '?')}C / {cpu.get('logical_cores', '?')}T"]
        if cpu.get("freq_mhz"):
            parts.append(f"{float(cpu['freq_mhz']):.0f} MHz")
        if cpu.get("power_watts") is not None:
            parts.append(f"{float(cpu['power_watts']):.1f} W")
        if cpu.get("load_1m") is not None:
            parts.append(f"Load {float(cpu['load_1m']):.2f} / {float(cpu.get('load_5m') or 0):.2f} / {float(cpu.get('load_15m') or 0):.2f}")
        self.row_cpu_model.set_subtitle(" · ".join(parts))
        self.lbl_cpu_stats.set_text(f"{fmt_pct(cpu.get('usage_percent'))}  ·  {fmt_temp(cpu.get('temp_c'))}")

        cores = cpu.get("per_core_percent") or []
        self.cores_bars.set_items([(f"Núcleo {i}", float(v or 0), f"{float(v or 0):.0f}%", None) for i, v in enumerate(cores[:32])])

        # Corregido: temp_sensors (no thermal_sensors)
        _clear_list_box(self.thermal_list)
        sensors = cpu.get("temp_sensors") or cpu.get("thermal_sensors") or []
        if not sensors:
            self.thermal_list.append(Adw.ActionRow(title="Temperatura principal", subtitle=fmt_temp(cpu.get("temp_c"))))
        else:
            for s in sensors[:14]:
                lbl = str(s.get("label") or s.get("name") or "Sonda")
                val = s.get("temp_c") if s.get("temp_c") is not None else s.get("current")
                r = Adw.ActionRow(title=lbl, subtitle=str(s.get("chip") or s.get("source") or ""))
                r.add_suffix(_make_mono_label(fmt_temp(val)))
                btn_p = Gtk.Button.new_from_icon_name("document-open-recent-symbolic")
                btn_p.set_valign(Gtk.Align.CENTER)
                btn_p.connect("clicked", lambda _b, probe_lbl=lbl: self._open_inspector(f"Sonda · {probe_lbl}", "entity", [], unit="°C", entity_kind="cpu_sensor", entity_id=probe_lbl))
                r.add_suffix(btn_p)
                self.thermal_list.append(r)

        procs = data.get("system_processes") or []
        _clear_list_box(self.top_cpu_list)
        for p in sorted(procs, key=lambda x: float(x.get("cpu_norm_percent") or x.get("cpu_percent") or 0), reverse=True)[:8]:
            r = Adw.ActionRow(title=str(p.get("name") or "Proceso"), subtitle=f"PID {p.get('pid')} · {p.get('user') or '—'}")
            r.add_suffix(_make_mono_label(f"{float(p.get('cpu_norm_percent') or p.get('cpu_percent') or 0):.1f}%"))
            self.top_cpu_list.append(r)

        _clear_list_box(self.top_ram_list)
        for p in sorted(procs, key=lambda x: float(x.get("mem_mb") or 0), reverse=True)[:8]:
            r = Adw.ActionRow(title=str(p.get("name") or "Proceso"), subtitle=f"PID {p.get('pid')} · {p.get('user') or '—'}")
            r.add_suffix(_make_mono_label(f"{float(p.get('mem_mb') or 0):.0f} MB"))
            self.top_ram_list.append(r)

        _clear_list_box(self.top_io_list)
        def _proc_io_bps(p):
            if p.get("io_total_bps") is not None:
                return float(p.get("io_total_bps") or 0)
            if p.get("io_read_bps") is not None or p.get("io_write_bps") is not None:
                return float(p.get("io_read_bps") or 0) + float(p.get("io_write_bps") or 0)
            return float(p.get("io_read_bytes") or 0) + float(p.get("io_write_bytes") or 0)

        for p in sorted(procs, key=_proc_io_bps, reverse=True)[:8]:
            tot_io = _proc_io_bps(p)
            if tot_io <= 0:
                continue
            r = Adw.ActionRow(title=str(p.get("name") or "Proceso"), subtitle=f"PID {p.get('pid')} · {p.get('user') or '—'}")
            r.add_suffix(_make_mono_label(fmt_speed(tot_io)))
            self.top_io_list.append(r)

        ram = data.get("ram") or {}
        self.lbl_ram_used.set_text(f"{fmt_bytes(ram.get('used_bytes'))} / {fmt_bytes(ram.get('total_bytes'))} ({fmt_pct(ram.get('percent'))})")
        self.lbl_ram_cache.set_text(f"{fmt_bytes(ram.get('cached_bytes'))} / {fmt_bytes(ram.get('buffers_bytes'))}")
        zram = " · ZRAM" if ram.get("zram_active") else ""
        self.lbl_ram_swap.set_text(f"{fmt_bytes(ram.get('swap_used_bytes'))} / {fmt_bytes(ram.get('swap_total_bytes'))} ({fmt_pct(ram.get('swap_percent'))}){zram}")

        gpu = data.get("gpu") or {}
        gpu_avail = bool(gpu.get("available") or gpu.get("active"))
        if gpu_avail:
            cuda = f" · CUDA {gpu.get('cuda')}" if gpu.get("cuda") else ""
            self.row_gpu_name.set_title(str(gpu.get("name") or "GPU"))
            self.row_gpu_name.set_subtitle(f"Driver {gpu.get('driver') or '—'}{cuda}")
            self.lbl_gpu_meta.set_text(f"{fmt_pct(gpu.get('gpu_util_percent') or gpu.get('usage_percent'))} · {fmt_temp(gpu.get('temp_c') or gpu.get('temperature'))}")
            self.lbl_gpu_vram.set_text(f"{gpu.get('vram_used_mb') or 0} / {gpu.get('vram_total_mb') or 0} MB ({fmt_pct(gpu.get('vram_percent'))})")
            pw = gpu.get("power_watts")
            clk = gpu.get("clock_graphics_mhz")
            fan = gpu.get("fan_percent")
            pcie_rx = gpu.get("pcie_rx_kbps")
            self.lbl_gpu_power.set_text(
                f"{f'{float(pw):.1f} W' if pw is not None else '—'} · "
                f"{f'{int(clk)} MHz' if clk else '—'} · "
                f"{f'Fan {fan}%' if fan is not None else 'Auto'} · "
                f"{f'PCIe {float(pcie_rx)/1024:.1f} MB/s' if pcie_rx is not None else ''}".strip(" ·")
            )
            _clear_list_box(self.gpu_procs_list)
            g_procs = gpu.get("processes") or []
            if not g_procs:
                self.gpu_procs_list.append(Adw.ActionRow(title="Sin procesos activos en GPU"))
            else:
                for gp in g_procs[:12]:
                    r = Adw.ActionRow(title=str(gp.get("name") or "Proceso"), subtitle=f"PID {gp.get('pid') or '—'} · {gp.get('type') or ''}".strip(" ·"))
                    r.add_suffix(_make_mono_label(f"{gp.get('vram_mb', 0)} MB"))
                    self.gpu_procs_list.append(r)
        else:
            self.row_gpu_name.set_title("GPU no detectada")
            self.row_gpu_name.set_subtitle("Este servidor no expone telemetría GPU activa")
            self.lbl_gpu_meta.set_text("—")

        _clear_list_box(self.disks_list)
        for d in (data.get("disks") or []):
            title = str(d.get("label") or d.get("mountpoint") or "Disco")
            sub = f"{d.get('device') or ''} · {d.get('mountpoint') or ''} · {d.get('transport') or d.get('fstype') or ''}".strip(" ·")
            row = Adw.ActionRow(title=title, subtitle=sub)
            rw = f"R {fmt_speed(d.get('read_bytes_sec'))} / W {fmt_speed(d.get('write_bytes_sec'))}"
            temp_s = f" · {fmt_temp(d.get('temp_c'))}" if d.get("temp_c") is not None else ""
            row.add_suffix(_make_mono_label(f"{fmt_pct(d.get('percent'))} ({fmt_bytes(d.get('used_bytes'))}/{fmt_bytes(d.get('total_bytes'))}) · {rw}{temp_s}"))
            btn_dh = Gtk.Button.new_from_icon_name("document-open-recent-symbolic")
            btn_dh.set_valign(Gtk.Align.CENTER)
            dev_id = d.get("device") or d.get("mountpoint") or "/"
            specs = [
                {"key": "disk_r", "label": "Lectura", "unit": "MB/s", "axis": "left", "level": "nominal"},
                {"key": "disk_w", "label": "Escritura", "unit": "MB/s", "axis": "left", "level": "warning"},
                {"key": "disk_temp", "label": "Temp °C", "unit": "°C", "axis": "right", "dashed": True, "level": "thermal"},
            ]
            btn_dh.connect("clicked", lambda _b, nm=title, eid=dev_id, sp=specs: self._open_inspector(nm, "entity", sp, unit="MB/s", entity_kind="disk", entity_id=eid))
            row.add_suffix(btn_dh)
            self.disks_list.append(row)


class NetworkView(Gtk.Box):
    """Vista Red: Tráfico + Router 20m + Analítica 24h, Speedtest WAN/Local real, GeoIP clustering+IA, Fail2ban, DNS y LAN."""

    def __init__(self, conn, on_toast, on_navigate=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self.on_navigate = on_navigate
        self._selected_geo = None
        self._geo_mode = "history"  # "live" | "history"
        self._geo_hours = "24"
        self._geo_direction = ""  # "", "incoming", "outgoing", "blocked"
        self._geo_service = ""
        self._geo_device = ""
        self._geo_live_conns = []
        self._geo_live_srv = None
        self._all_lan_devices = []
        self._lan_filter = "online"
        self._lan_sort = "down"
        self._f2b_jails = ["sshd", "caddy-scan", "recidive"]
        self._wan_rx = []
        self._wan_tx = []
        self._lan_rx = []
        self._lan_tx = []
        self._ping_hist_loaded = False
        self._dns_only_blocked = False
        self._last_dns_traf = {}
        self._speedtest_poll_id = None
        self._network_active = False

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, self._tab_btns = _make_subtab_bar(
            [
                ("traffic", i18n_t("network.subtabs.traffic", fallback="Tráfico y Analítica")),
                ("speedtest", i18n_t("network.subtabs.speedtest", fallback="Velocidad")),
                ("map", i18n_t("network.subtabs.map", fallback="Mapa GeoIP")),
                ("security", i18n_t("network.subtabs.security", fallback="Seguridad")),
                ("dns", i18n_t("network.subtabs.dns", fallback="DNS")),
                ("lan", i18n_t("network.subtabs.devices", fallback="Dispositivos LAN")),
            ],
            self._on_subtab,
        )
        body.append(tab_bar)
        body.append(self.stack)

        # --- 1. Tráfico + Router + Ping + Analítica 24h ---
        tr_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.chart_wan = AreaChartWidget(
            title="Router WAN (Internet)",
            unit="MB/s",
            height=168,
            primary_level="nominal",
            secondary_level="info",
            on_expand=lambda: ChartInspectorDialog(
                self.get_root(),
                self.conn,
                "Historial Tráfico WAN",
                kind="entity",
                entity_kind="router",
                entity_id="main",
                series_specs=[
                    {"key": "net_wan_rx", "label": "Descarga WAN", "unit": "MB/s", "axis": "left", "level": "nominal"},
                    {"key": "net_wan_tx", "label": "Subida WAN", "unit": "MB/s", "axis": "left", "level": "info"},
                ],
                unit="MB/s",
            ).present(),
        )
        self.chart_lan = AreaChartWidget(
            title="Tráfico LAN (Local)",
            unit="MB/s",
            height=168,
            primary_level="secondary",
            secondary_level="warning",
            on_expand=lambda: ChartInspectorDialog(
                self.get_root(),
                self.conn,
                "Historial Tráfico LAN",
                kind="metrics",
                series_specs=[
                    {"key": "net_lan_rx", "label": "Descarga LAN", "unit": "MB/s", "axis": "left", "level": "secondary"},
                    {"key": "net_lan_tx", "label": "Subida LAN", "unit": "MB/s", "axis": "left", "level": "warning"},
                ],
                unit="MB/s",
            ).present(),
        )
        self.chart_ping_hist = AreaChartWidget(
            title="Latencia Ping Multi-Destino (1h)",
            unit="ms",
            height=160,
            primary_level="info",
            on_expand=lambda: ChartInspectorDialog(
                self.get_root(),
                self.conn,
                "Historial Latencia Ping",
                kind="ping",
                unit="ms",
            ).present(),
        )
        tr_box.append(_make_card_frame(self.chart_wan))
        tr_box.append(_make_card_frame(self.chart_lan))
        tr_box.append(_make_card_frame(self.chart_ping_hist))

        self.ifaces_list = Gtk.ListBox()
        self.ifaces_list.add_css_class("boxed-list")
        self.ifaces_list.set_selection_mode(Gtk.SelectionMode.NONE)
        if_group = Adw.PreferencesGroup(title="Interfaces de Red (clic historial) y Ping")
        if_group.add(self.ifaces_list)
        tr_box.append(if_group)

        self.analytics_list = Gtk.ListBox()
        self.analytics_list.add_css_class("boxed-list")
        self.analytics_list.set_selection_mode(Gtk.SelectionMode.NONE)
        an_group = Adw.PreferencesGroup(title="Analítica de Red 24h (Dominios, Servicios y Países)")
        btn_an_ref = Gtk.Button(label="Actualizar")
        btn_an_ref.connect("clicked", lambda _b: self.refresh_analytics_24h())
        an_group.set_header_suffix(btn_an_ref)
        an_group.add(self.analytics_list)
        tr_box.append(an_group)
        self.stack.add_named(tr_box, "traffic")

        # --- 2. Test de Velocidad (WAN + Local real + evolución) ---
        sp_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        sp_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.btn_run_wan_sp = Gtk.Button(label="Speedtest WAN")
        self.btn_run_wan_sp.add_css_class("suggested-action")
        self.btn_run_wan_sp.connect("clicked", lambda _b: self._start_wan_speedtest())
        self.btn_run_lan_sp = Gtk.Button(label="Probar Red Local (Cliente↔Servidor)")
        self.btn_run_lan_sp.connect("clicked", lambda _b: self._start_local_speedtest())
        btn_sp_clear = Gtk.Button(label="Vaciar historial")
        btn_sp_clear.add_css_class("destructive-action")
        btn_sp_clear.connect("clicked", lambda _b: self._clear_speedtest_history())
        for b in (self.btn_run_wan_sp, self.btn_run_lan_sp, btn_sp_clear):
            sp_actions.append(b)
        sp_box.append(sp_actions)

        self.sp_progress = Gtk.ProgressBar()
        self.sp_progress.set_show_text(True)
        self.sp_progress.set_text("Listo para medir velocidad")
        sp_box.append(self.sp_progress)

        self.chart_sp_hist = AreaChartWidget(title="Evolución Speedtest (Mbps)", unit="Mbps", height=150, primary_level="nominal", secondary_level="info")
        sp_box.append(_make_card_frame(self.chart_sp_hist))

        sp_sum_grp = Adw.PreferencesGroup(title="Resumen de Rendimiento")
        self.row_sp_summary = Adw.ActionRow(title="Mejor / Media histórica", subtitle="Sin mediciones registradas aún")
        sp_sum_grp.add(self.row_sp_summary)
        sp_box.append(sp_sum_grp)

        self.sp_history_list = Gtk.ListBox()
        self.sp_history_list.add_css_class("boxed-list")
        self.sp_history_list.set_selection_mode(Gtk.SelectionMode.NONE)
        sp_group = Adw.PreferencesGroup(title="Historial de Mediciones")
        sp_group.add(self.sp_history_list)
        sp_box.append(sp_group)
        self.stack.add_named(sp_box, "speedtest")

        # --- 3. Mapa GeoIP Nativo (Cairo + clustering + IA signature) ---
        map_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        map_toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        mode_bar, _ = _make_subtab_bar([("history", "Historial"), ("live", "En vivo")], self._on_geo_mode)
        btn_zin = Gtk.Button(label="+")
        btn_zin.connect("clicked", lambda _b: self.geo_map.adjust_zoom(1.3))
        btn_zout = Gtk.Button(label="−")
        btn_zout.connect("clicked", lambda _b: self.geo_map.adjust_zoom(1.0 / 1.3))
        btn_zrst = Gtk.Button(label="Encuadrar")
        btn_zrst.connect("clicked", lambda _b: self.geo_map.reset_view())
        btn_geo_res = Gtk.Button(label="Forzar GeoIP")
        btn_geo_res.connect("clicked", lambda _b: self._force_geoip_resolve())
        btn_geo_clr = Gtk.Button(label="Limpiar historial")
        btn_geo_clr.add_css_class("destructive-action")
        btn_geo_clr.connect("clicked", lambda _b: self._clear_geo_history())
        map_toolbar.append(mode_bar)
        for b in (btn_zin, btn_zout, btn_zrst, btn_geo_res, btn_geo_clr):
            map_toolbar.append(b)
        map_box.append(map_toolbar)

        geo_filter_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        dir_bar, _ = _make_subtab_bar(
            [("", "Todas"), ("incoming", "Entrantes"), ("outgoing", "Salientes"), ("blocked", "Bloqueadas")],
            self._on_geo_dir_change,
        )
        rng_bar, _ = _make_subtab_bar(
            [("1", "1h"), ("6", "6h"), ("24", "24h"), ("168", "7d"), ("all", "Todo")],
            self._on_geo_hours_change,
            active_id=self._geo_hours,
        )
        self.entry_geo_search = Gtk.SearchEntry()
        self.entry_geo_search.set_placeholder_text("Filtrar IP, servicio, dominio o país...")
        self.entry_geo_search.set_hexpand(True)
        self.entry_geo_search.connect("activate", lambda _e: self.refresh_geoip())
        btn_geo_find = Gtk.Button(label="Buscar")
        btn_geo_find.connect("clicked", lambda _b: self.refresh_geoip())
        geo_filter_bar.append(dir_bar)
        geo_filter_bar.append(rng_bar)
        geo_filter_bar.append(self.entry_geo_search)
        geo_filter_bar.append(btn_geo_find)
        map_box.append(geo_filter_bar)

        self._geo_last_sig = None
        self.geo_map = NativeGeoMapWidget(
            on_select_connection=self._on_geo_selected,
            tile_fetcher=lambda path: self.conn.api_get_bytes(path, timeout=8.0)[0],
        )
        map_box.append(_make_card_frame(self.geo_map))

        self.geo_inspector = Adw.PreferencesGroup(title="Inspector de Conexión")
        self.row_geo_sel = Adw.ActionRow(title="Pulsa cualquier nodo o cluster del mapa", subtitle="Verás IP, país, ISP, puerto, identificación IA y bloqueo")
        self.btn_geo_ai = Gtk.Button(label="Identificar con IA")
        self.btn_geo_ai.set_valign(Gtk.Align.CENTER)
        self.btn_geo_ai.set_sensitive(False)
        self.btn_geo_ai.connect("clicked", lambda _b: self._identify_selected_geo_ai())
        self.btn_geo_ban = Gtk.Button(label="Bloquear IP")
        self.btn_geo_ban.add_css_class("destructive-action")
        self.btn_geo_ban.set_valign(Gtk.Align.CENTER)
        self.btn_geo_ban.set_sensitive(False)
        self.btn_geo_ban.connect("clicked", lambda _b: self._ban_selected_geo())
        self.row_geo_sel.add_suffix(self.btn_geo_ai)
        self.row_geo_sel.add_suffix(self.btn_geo_ban)
        self.geo_inspector.add(self.row_geo_sel)
        self.row_geo_ai_res = Adw.ActionRow(title="Diagnóstico IA", subtitle="")
        self.row_geo_ai_res.set_visible(False)
        self.geo_inspector.add(self.row_geo_ai_res)
        map_box.append(self.geo_inspector)

        geo_sum_grp = Adw.PreferencesGroup(title="Resumen GeoIP")
        self.row_geo_services = Adw.ActionRow(title="Top Servicios", subtitle="—")
        self.row_geo_countries = Adw.ActionRow(title="Top Países", subtitle="—")
        geo_sum_grp.add(self.row_geo_services)
        geo_sum_grp.add(self.row_geo_countries)
        map_box.append(geo_sum_grp)

        self.geo_list = Gtk.ListBox()
        self.geo_list.add_css_class("boxed-list")
        self.geo_list.set_selection_mode(Gtk.SelectionMode.NONE)
        geo_list_grp = Adw.PreferencesGroup(title="Conexiones Externas")
        geo_list_grp.add(self.geo_list)
        map_box.append(geo_list_grp)
        self.stack.add_named(map_box, "map")

        # --- 4. Seguridad (Fail2ban) ---
        sec_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.row_f2b_stats = Adw.ActionRow(title="Estado Fail2ban", subtitle="—")
        f2b_sum_grp = Adw.PreferencesGroup(title="Ciberseguridad y Cortafuegos")
        f2b_sum_grp.add(self.row_f2b_stats)
        sec_box.append(f2b_sum_grp)

        ban_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_ban_ip = Gtk.Entry()
        self.entry_ban_ip.set_placeholder_text("IP a bloquear...")
        self.entry_ban_ip.set_hexpand(True)
        self.dd_f2b_jail = Gtk.DropDown.new_from_strings(self._f2b_jails)
        btn_ban_now = Gtk.Button(label="Bloquear IP")
        btn_ban_now.add_css_class("destructive-action")
        btn_ban_now.connect("clicked", lambda _b: self._ban_manual_ip())
        ban_bar.append(self.entry_ban_ip)
        ban_bar.append(self.dd_f2b_jail)
        ban_bar.append(btn_ban_now)
        sec_box.append(ban_bar)

        self.f2b_list = Gtk.ListBox()
        self.f2b_list.add_css_class("boxed-list")
        self.f2b_list.set_selection_mode(Gtk.SelectionMode.NONE)
        f2b_grp = Adw.PreferencesGroup(title="IPs Bloqueadas Activas")
        f2b_grp.add(self.f2b_list)
        sec_box.append(f2b_grp)

        self.f2b_hist_list = Gtk.ListBox()
        self.f2b_hist_list.add_css_class("boxed-list")
        self.f2b_hist_list.set_selection_mode(Gtk.SelectionMode.NONE)
        f2b_h_grp = Adw.PreferencesGroup(title="Historial Completo de Bloqueos")
        f2b_h_grp.add(self.f2b_hist_list)
        sec_box.append(f2b_h_grp)
        self.stack.add_named(sec_box, "security")

        # --- 5. DNS / DuckDNS / Pi-hole ---
        dns_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.dns_duck_group = Adw.PreferencesGroup(title="DuckDNS y Pi-hole")
        self.row_duck = Adw.ActionRow(title="DuckDNS", subtitle="—")
        btn_duck_upd = Gtk.Button(label="Actualizar ahora")
        btn_duck_upd.set_valign(Gtk.Align.CENTER)
        btn_duck_upd.connect("clicked", lambda _b: self._force_duckdns())
        self.row_duck.add_suffix(btn_duck_upd)
        self.dns_duck_group.add(self.row_duck)
        self.row_pihole = Adw.ActionRow(title="Pi-hole 24h", subtitle="—")
        self.lbl_pihole = _make_mono_label("—")
        self.row_pihole.add_suffix(self.lbl_pihole)
        self.dns_duck_group.add(self.row_pihole)
        dns_box.append(self.dns_duck_group)

        dom_filter_bar, _ = _make_subtab_bar([("all", "Todos"), ("blocked", "Solo bloqueados")], self._on_dns_dom_filter)
        self.dns_domains_list = Gtk.ListBox()
        self.dns_domains_list.add_css_class("boxed-list")
        self.dns_domains_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dns_dom_grp = Adw.PreferencesGroup(title="Top Dominios DNS (24h)")
        dns_dom_grp.set_header_suffix(dom_filter_bar)
        dns_dom_grp.add(self.dns_domains_list)
        dns_box.append(dns_dom_grp)

        self.dns_clients_list = Gtk.ListBox()
        self.dns_clients_list.add_css_class("boxed-list")
        self.dns_clients_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dns_cli_grp = Adw.PreferencesGroup(title="Top Clientes DNS")
        dns_cli_grp.add(self.dns_clients_list)
        dns_box.append(dns_cli_grp)

        self.dns_recent_list = Gtk.ListBox()
        self.dns_recent_list.add_css_class("boxed-list")
        self.dns_recent_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dns_rec_grp = Adw.PreferencesGroup(title="Consultas Recientes en Vivo")
        dns_rec_grp.add(self.dns_recent_list)
        dns_box.append(dns_rec_grp)

        self.dns_logs_list = Gtk.ListBox()
        self.dns_logs_list.add_css_class("boxed-list")
        self.dns_logs_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dns_log_grp = Adw.PreferencesGroup(title="Registros DuckDNS")
        dns_log_grp.add(self.dns_logs_list)
        dns_box.append(dns_log_grp)
        self.stack.add_named(dns_box, "dns")

        # --- 6. Dispositivos LAN / WoL / Shutdown / Bóveda SSH ---
        lan_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        lan_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lan_fbar, _ = _make_subtab_bar([("online", "Conectados"), ("all", "Todos"), ("asus", "Router Asus"), ("pihole", "Pi-hole")], self._on_lan_filter)
        lan_sbar, _ = _make_subtab_bar([("down", "↓ WAN"), ("up", "↑ WAN"), ("lan", "LAN"), ("name", "Nombre")], self._on_lan_sort)
        self.entry_lan_search = Gtk.SearchEntry()
        self.entry_lan_search.set_placeholder_text("Filtrar equipo, IP o MAC...")
        self.entry_lan_search.set_hexpand(True)
        self.entry_lan_search.connect("search-changed", lambda _e: self._render_lan_devices())
        btn_lan_ref = Gtk.Button(label="Refrescar")
        btn_lan_ref.connect("clicked", lambda _b: self.refresh_lan_devices(force=True))
        for w in (lan_fbar, lan_sbar, self.entry_lan_search, btn_lan_ref):
            lan_top.append(w)
        lan_box.append(lan_top)

        self.lan_list = Gtk.ListBox()
        self.lan_list.add_css_class("boxed-list")
        self.lan_list.set_selection_mode(Gtk.SelectionMode.NONE)
        lan_grp = Adw.PreferencesGroup(title="Dispositivos en Red Local")
        lan_grp.add(self.lan_list)
        lan_box.append(lan_grp)

        router_grp = Adw.PreferencesGroup(title=i18n_t("creds.sources_exclusive_notice", fallback="Datos centralizados exclusivamente en Router Asus y Pi-hole"))
        self.row_sources_summary = Adw.ActionRow(
            title="Router Asus (SSH) + Pi-hole",
            subtitle="Pulsa para gestionar credenciales y bloqueo de edición en Ajustes",
        )
        btn_open_creds = Gtk.Button(label=i18n_t("creds.open_in_settings_btn", fallback="Abrir Credenciales"))
        btn_open_creds.add_css_class("suggested-action")
        btn_open_creds.set_valign(Gtk.Align.CENTER)
        btn_open_creds.connect("clicked", lambda _b: self.on_navigate("sistema", "credentials") if callable(self.on_navigate) else None)
        self.row_sources_summary.add_suffix(btn_open_creds)
        router_grp.add(self.row_sources_summary)
        lan_box.append(router_grp)
        self.stack.add_named(lan_box, "lan")

    def select_subtab(self, tid, search_query=None):
        if search_query and tid == "lan":
            self.entry_lan_search.set_text(str(search_query))
        _select_subtab_safe(self._tab_btns, self.stack, tid, self._on_subtab)

    def on_shown(self):
        cur = self.stack.get_visible_child_name()
        self._on_subtab(cur)

    def _on_subtab(self, tid):
        self.stack.set_visible_child_name(tid)
        if tid == "traffic":
            self.refresh_ping_history()
            self.refresh_analytics_24h()
        elif tid == "speedtest":
            self.refresh_speedtest()
        elif tid == "map":
            self.refresh_geoip()
        elif tid == "security":
            self.refresh_fail2ban_history()
        elif tid == "dns":
            self.refresh_dns()
        elif tid == "lan":
            self.refresh_lan_devices(force=False)
            self.refresh_router_creds()

    def record_live_sample(self, data):
        net = data.get("net") or {}
        wifi_sum = data.get("wifi_summary") or {}
        wan_rx = float(wifi_sum.get("router_wan_rx_bytes_sec") or 0.0) if wifi_sum.get("router_wan_available") else 0.0
        wan_tx = float(wifi_sum.get("router_wan_tx_bytes_sec") or 0.0) if wifi_sum.get("router_wan_available") else 0.0
        lan_rx = float(wifi_sum.get("router_lan_rx_bytes_sec") or 0.0) if wifi_sum.get("router_wan_available") else 0.0
        lan_tx = float(net.get("lan_tx_bytes_sec") or 0.0)
        for arr, val in (
            (self._wan_rx, round(wan_rx / (1024 * 1024), 2)),
            (self._wan_tx, round(wan_tx / (1024 * 1024), 2)),
            (self._lan_rx, round(lan_rx / (1024 * 1024), 2)),
            (self._lan_tx, round(lan_tx / (1024 * 1024), 2)),
        ):
            arr.append(val)
            if len(arr) > 60:
                del arr[0]
        cm = net.get("connections_map") or {}
        if isinstance(cm, dict):
            conns = [c for c in (cm.get("connections") or []) if isinstance(c, dict)]
            srv = next((c for c in conns if c.get("is_server_node")), cm.get("server_node"))
            self._geo_live_conns = [c for c in conns if not c.get("is_server_node")]
            self._geo_live_srv = srv

    def refresh_ping_history(self):
        def _req():
            d, c = self.conn.api_get_ping_history(3600, limit=120)
            return d if c == 200 else None

        def _done(res):
            if not isinstance(res, dict):
                return
            ser = res.get("series") or {}
            ts = ser.get("timestamps") or []
            targets = ser.get("targets") or []
            lvl_cycle = ["info", "nominal", "warning", "secondary"]
            self.chart_ping_hist.set_multi_series(
                [
                    {"label": str(t.get("label") or t.get("ip") or "Ping"), "data": t.get("data") or [], "level": lvl_cycle[i % len(lvl_cycle)], "unit": "ms"}
                    for i, t in enumerate(targets[:4])
                ],
                unit="ms",
                timestamps=ts,
            )

        _run_bg(_req, _done)

    def refresh_analytics_24h(self):
        def _req():
            nh, _ = self.conn.api_get(f"/api/net/history?limit=400&lang={self.conn.ui_locale}", timeout=7.0)
            dt, _ = self.conn.api_get("/api/dns/traffic?limit=80", timeout=6.0)
            return {"nh": nh if isinstance(nh, dict) else {}, "dt": dt if isinstance(dt, dict) else {}}

        def _done(res):
            _clear_list_box(self.analytics_list)
            nh = res.get("nh") or {}
            dt = res.get("dt") or {}
            svcs = nh.get("services_catalog") or []
            ctrs = nh.get("countries_catalog") or []
            doms = dt.get("top_domains") or []
            ai_ins = nh.get("ai_insights") or {}

            if svcs:
                top_s = "  ·  ".join(f"{s.get('service')} ({s.get('total_hits', s.get('connections_count', 0))} hits)" for s in svcs[:5] if isinstance(s, dict))
                self.analytics_list.append(Adw.ActionRow(title="Top Servicios 24h", subtitle=top_s))
            if ctrs:
                top_c = "  ·  ".join(f"{c.get('country')} ({c.get('total_hits', c.get('connections_count', 0))} hits)" for c in ctrs[:5] if isinstance(c, dict))
                self.analytics_list.append(Adw.ActionRow(title="Top Países 24h", subtitle=top_c))
            if doms:
                top_d = "  ·  ".join(f"{d.get('domain')} ({d.get('count', 0)})" for d in doms[:5] if isinstance(d, dict))
                self.analytics_list.append(Adw.ActionRow(title="Top Dominios DNS 24h", subtitle=top_d))
            if ai_ins:
                self.analytics_list.append(Adw.ActionRow(title="Identificaciones IA en Caché", subtitle=f"{len(ai_ins)} firmas analizadas persistidas en SQLite"))
            if not (svcs or ctrs or doms):
                self.analytics_list.append(Adw.ActionRow(title="Sin analíticas registradas todavía"))

        _run_bg(_req, _done)

    def set_page_active(self, active):
        self._network_active = bool(active)
        if not active and self._speedtest_poll_id is not None:
            try:
                GLib.source_remove(self._speedtest_poll_id)
            except Exception:
                pass
            self._speedtest_poll_id = None

    def _start_wan_speedtest(self):
        self.sp_progress.set_text("Iniciando Speedtest WAN...")
        self.sp_progress.set_fraction(0.08)

        def _req():
            return self.conn.api_post("/api/net/speedtest/run", {}, timeout=6.0)

        def _done(res):
            if not _is_http_ok(res):
                self.sp_progress.set_text("")
                self.sp_progress.set_fraction(0.0)
                self.on_toast(_resp_msg(res, "Error iniciando Speedtest"))
                return
            self.on_toast("Test de velocidad WAN en marcha...")
            if self._speedtest_poll_id is not None:
                try:
                    GLib.source_remove(self._speedtest_poll_id)
                except Exception:
                    pass
            self._speedtest_poll_id = GLib.timeout_add(900, self._poll_speedtest)

        _run_bg(_req, _done)

    def _start_local_speedtest(self):
        self.sp_progress.set_text("Midiendo velocidad cliente↔servidor local...")
        self.sp_progress.set_fraction(0.15)
        self.btn_run_lan_sp.set_sensitive(False)

        def _prog(phase, frac, mbps):
            def _u():
                self.sp_progress.set_fraction(frac)
                self.sp_progress.set_text(f"LOCAL {phase.upper()} · {mbps:.1f} Mbps")
                return False

            GLib.idle_add(_u)

        def _done(res):
            self.btn_run_lan_sp.set_sensitive(True)
            if isinstance(res, dict) and res.get("ok"):
                self.sp_progress.set_fraction(1.0)
                txt = f"LOCAL · ↓ {res['download_mbps']:.1f} Mbps · ↑ {res['upload_mbps']:.1f} Mbps · Ping {res['ping_ms']:.1f} ms"
                self.sp_progress.set_text(txt)
                self.on_toast(txt)
            else:
                self.on_toast(str((res or {}).get("error") or "Error en test local"))

        _run_bg(lambda: self.conn.run_local_speedtest(on_progress=_prog), _done)

    def _poll_speedtest(self):
        self._speedtest_poll_id = None

        def _req():
            d, c = self.conn.api_get("/api/net/speedtest/status", timeout=5.0)
            return d if c == 200 else None

        def _done(st):
            if not isinstance(st, dict):
                return
            pct = max(0.0, min(1.0, float(st.get("progress_pct") or 0) / 100.0))
            phase = str(st.get("phase") or "idle")
            self.sp_progress.set_fraction(pct if st.get("running") else (1.0 if phase == "done" else 0.0))
            self.sp_progress.set_text(f"{phase.upper()} · ↓ {float(st.get('download_mbps') or 0):.1f} Mbps · ↑ {float(st.get('upload_mbps') or 0):.1f} Mbps · Ping {float(st.get('ping_ms') or 0):.1f} ms")
            if st.get("running"):
                if self._network_active:
                    if self._speedtest_poll_id is not None:
                        try:
                            GLib.source_remove(self._speedtest_poll_id)
                        except Exception:
                            pass
                    self._speedtest_poll_id = GLib.timeout_add(900, self._poll_speedtest)
            else:
                self.refresh_speedtest()

        _run_bg(_req, _done)
        return False

    def _delete_speedtest_entry(self, entry_id):
        _run_bg(
            lambda: self.conn.api_delete(f"/api/net/speedtest/history?id={entry_id}", timeout=6.0),
            lambda res: (self.on_toast("Medición eliminada" if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_speedtest()),
        )

    def _clear_speedtest_history(self):
        _confirm_action(
            self,
            "¿Vaciar historial de Speedtest?",
            "Se eliminarán todas las mediciones almacenadas.",
            "Vaciar",
            lambda: _run_bg(
                lambda: self.conn.api_delete("/api/net/speedtest/history", timeout=6.0),
                lambda res: (self.on_toast("Historial vaciado" if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_speedtest()),
            ),
        )

    def refresh_speedtest(self):
        def _req():
            d, c = self.conn.api_get("/api/net/speedtest/history?limit=40", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            _clear_list_box(self.sp_history_list)
            items = (res or {}).get("items") or []
            if not items:
                self.row_sp_summary.set_subtitle("Sin mediciones registradas aún")
                self.chart_sp_hist.set_data([], label_a="Descarga")
                self.sp_history_list.append(Adw.ActionRow(title="Sin mediciones guardadas"))
                return
            dls = [float(it.get("download_mbps") or 0) for it in items]
            uls = [float(it.get("upload_mbps") or 0) for it in items]
            pings = [float(it.get("ping_ms") or 0) for it in items if float(it.get("ping_ms") or 0) > 0]
            self.chart_sp_hist.set_data(list(reversed(dls)), list(reversed(uls)), label_a="↓ Mbps", label_b="↑ Mbps", unit="Mbps")
            avg_dl = sum(dls) / len(dls)
            avg_ul = sum(uls) / len(uls)
            avg_p = (sum(pings) / len(pings)) if pings else 0.0
            self.row_sp_summary.set_subtitle(f"Máx ↓ {max(dls):.1f} / ↑ {max(uls):.1f} Mbps  ·  Media ↓ {avg_dl:.1f} / ↑ {avg_ul:.1f} Mbps  ·  Ping {avg_p:.1f} ms ({len(items)})")
            for it in items:
                eid = it.get("id")
                jit = it.get("jitter_ms")
                loss = it.get("packet_loss_pct") if it.get("packet_loss_pct") is not None else it.get("packet_loss")
                extra = f" · Jitter {float(jit):.1f} ms" if jit is not None else ""
                if loss is not None:
                    extra += f" · Pérdida {float(loss):.1f}%"
                row = Adw.ActionRow(title=f"{it.get('server_name') or it.get('scope') or 'Test'}", subtitle=f"{it.get('created_at') or ''} · {it.get('server_location') or ''}{extra}".strip(" ·"))
                row.add_suffix(_make_mono_label(f"↓ {float(it.get('download_mbps') or 0):.1f}  ↑ {float(it.get('upload_mbps') or 0):.1f} Mbps · {float(it.get('ping_ms') or 0):.0f} ms"))
                if eid is not None:
                    btn_del = Gtk.Button(label="Eliminar")
                    btn_del.set_valign(Gtk.Align.CENTER)
                    btn_del.connect("clicked", lambda _b, i=eid: self._delete_speedtest_entry(i))
                    row.add_suffix(btn_del)
                self.sp_history_list.append(row)

        _run_bg(_req, _done)

    def _on_geo_mode(self, m):
        self._geo_mode = m
        self.refresh_geoip()

    def _on_geo_dir_change(self, direction):
        self._geo_direction = direction
        self.refresh_geoip()

    def _on_geo_hours_change(self, hrs):
        self._geo_hours = hrs
        self.refresh_geoip()

    def _force_geoip_resolve(self):
        _run_bg(
            lambda: self.conn.api_post("/api/net/geoip/resolve", {"ips": [], "force_sync": True}, timeout=12.0),
            lambda res: (self.on_toast("Resolución GeoIP actualizada" if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_geoip()),
        )

    def _clear_geo_history(self):
        _confirm_action(
            self,
            "¿Vaciar historial GeoIP?",
            "Se borrará el registro histórico de conexiones externas.",
            "Vaciar",
            lambda: _run_bg(
                lambda: self.conn.api_post("/api/net/history/clear", {}, timeout=6.0),
                lambda res: (self.on_toast("Historial GeoIP vaciado" if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_geoip()),
            ),
        )

    def refresh_geoip(self):
        q = self.entry_geo_search.get_text().strip()
        if self._geo_mode == "live":
            conns = [c for c in self._geo_live_conns if (not self._geo_direction or str(c.get("direction") or "").lower() == self._geo_direction) and (not q or q.lower() in str(c).lower())]
            self._apply_geo_data(conns, self._geo_live_srv, [], [])
            return

        direction = self._geo_direction
        hours = self._geo_hours

        def _req():
            params = {"limit": "300", "lang": self.conn.ui_locale}
            if direction:
                params["direction"] = direction
            if hours != "all":
                params["hours"] = hours
            if q:
                params["q"] = q
            hist, c1 = self.conn.api_get("/api/net/history?" + urllib.parse.urlencode(params), timeout=8.0)
            geo, _c2 = self.conn.api_get("/api/net/geoip", timeout=6.0)
            return {"hist": hist if c1 == 200 else {}, "geo": geo if isinstance(geo, dict) else {}}

        def _done(res):
            hist = (res or {}).get("hist") or {}
            geo = (res or {}).get("geo") or {}
            conns = hist.get("connections") or []
            srv = geo.get("server_node") or hist.get("server_node")
            self._apply_geo_data(conns, srv, hist.get("services_catalog") or [], hist.get("countries_catalog") or [])

        _run_bg(_req, _done)

    def _apply_geo_data(self, conns, srv, svc_cat, ctry_cat):
        sig_parts = [
            f"{(srv or {}).get('lat')},{(srv or {}).get('lng')}" if isinstance(srv, dict) else "",
            str(len(conns)),
        ]
        for c in conns[:40]:
            sig_parts.append(f"{c.get('remote_ip') or c.get('ip')}:{c.get('direction')}:{c.get('service') or c.get('process') or ''}")
        new_sig = "|".join(sig_parts)
        if new_sig == getattr(self, "_geo_last_sig", None):
            return
        self._geo_last_sig = new_sig
        self.geo_map.set_geo_data(conns, srv)
        self.row_geo_services.set_subtitle(
            "  ·  ".join(f"{s.get('service') or s.get('name') or s} ({s.get('total_hits') or s.get('connections_count') or 0})" if isinstance(s, dict) else str(s) for s in svc_cat[:6]) or "—"
        )
        self.row_geo_countries.set_subtitle(
            "  ·  ".join(f"{c.get('country') or c.get('name') or c} ({c.get('total_hits') or c.get('connections_count') or 0})" if isinstance(c, dict) else str(c) for c in ctry_cat[:6]) or "—"
        )
        _clear_list_box(self.geo_list)
        if not conns:
            self.geo_list.append(Adw.ActionRow(title="Sin conexiones GeoIP para el filtro actual"))
            return
        for c in conns[:40]:
            ip = c.get("remote_ip") or c.get("ip") or "—"
            loc = f"{c.get('city') or ''} {c.get('country') or ''}".strip() or "Ubicación pendiente"
            d_str = str(c.get("direction") or "").lower()
            dir_tag = "←" if d_str in ("in", "incoming") else ("⊘" if d_str == "blocked" else "→")
            hits = c.get("hit_count") or 1
            row = Adw.ActionRow(
                title=f"{dir_tag} {ip}  ·  {c.get('service') or c.get('process') or c.get('domain') or 'Conexión'}",
                subtitle=f"{loc} · {c.get('isp') or c.get('org') or ''} · Puerto {c.get('remote_port') or c.get('port') or '—'} · {hits} hits",
            )
            btn_sel = Gtk.Button(label="Inspeccionar")
            btn_sel.set_valign(Gtk.Align.CENTER)
            btn_sel.connect("clicked", lambda _b, item=c: self._on_geo_selected(item))
            row.add_suffix(btn_sel)
            self.geo_list.append(row)

    def _on_geo_selected(self, conn_dict):
        self._selected_geo = conn_dict
        ip = conn_dict.get("remote_ip") or conn_dict.get("ip") or "—"
        loc = f"{conn_dict.get('city') or ''}, {conn_dict.get('country') or ''}".strip(", ")
        isp = conn_dict.get("isp") or conn_dict.get("org") or "—"
        self.row_geo_sel.set_title(f"{ip} ({conn_dict.get('direction') or 'outgoing'})")
        self.row_geo_sel.set_subtitle(f"{loc} · {isp} · {conn_dict.get('process') or conn_dict.get('service') or '—'}")
        has_ip = bool(ip and ip != "—")
        self.btn_geo_ban.set_sensitive(has_ip)
        self.btn_geo_ai.set_sensitive(has_ip)
        self.row_geo_ai_res.set_visible(False)

    def _identify_selected_geo_ai(self):
        if not self._selected_geo:
            return
        self.on_toast("Analizando conexión con IA...")
        c = dict(self._selected_geo)
        sig = _get_conn_ai_signature(c)
        c["signature"] = sig

        def _req():
            return self.conn.api_post("/api/net/ai-identify", {"connections": [c], "lang": self.conn.ui_locale or "es"}, timeout=18.0)

        def _done(res):
            body = _resp_body(res) or {}
            insights = body.get("insights") if isinstance(body.get("insights"), dict) else {}
            it = insights.get(sig) or (next(iter(insights.values())) if insights else None)
            if isinstance(it, dict):
                self.row_geo_ai_res.set_title(f"{it.get('app_name') or 'IA'} ({it.get('category') or ''})".strip(" ()"))
                self.row_geo_ai_res.set_subtitle(str(it.get("summary") or it.get("role") or ""))
            else:
                self.row_geo_ai_res.set_title("Resultado IA")
                self.row_geo_ai_res.set_subtitle(str(body.get("error") or "Sin diagnóstico disponible"))
            self.row_geo_ai_res.set_visible(True)

        _run_bg(_req, _done)

    def _ban_selected_geo(self):
        if not self._selected_geo:
            return
        ip = self._selected_geo.get("remote_ip") or self._selected_geo.get("ip")
        if ip:
            jail = self._f2b_jails[0] if self._f2b_jails else "sshd"
            _confirm_action(self, f"¿Bloquear IP {ip}?", f"Se añadirá al jail {jail} de Fail2ban.", "Bloquear", lambda: self._ban_ip(ip, jail=jail))

    def _ban_manual_ip(self):
        ip = self.entry_ban_ip.get_text().strip()
        if not ip:
            return
        idx = self.dd_f2b_jail.get_selected()
        jail = self._f2b_jails[idx] if 0 <= idx < len(self._f2b_jails) else "sshd"
        _confirm_action(
            self,
            f"¿Bloquear IP {ip}?",
            f"Se bloqueará en Fail2ban ({jail}).",
            "Bloquear",
            lambda: (self._ban_ip(ip, jail=jail), self.entry_ban_ip.set_text("")),
        )

    def _ban_ip(self, ip, jail="sshd"):
        _run_bg(
            lambda: self.conn.api_post("/api/fail2ban/ban", {"ip": ip, "jail": jail}, timeout=6.0),
            lambda res: (self.on_toast(_resp_msg(res, f"IP {ip} bloqueada ({jail})") if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_fail2ban_history()),
        )

    def _unban_ip(self, ip, jail="sshd"):
        _run_bg(
            lambda: self.conn.api_post("/api/fail2ban/unban", {"ip": ip, "jail": jail}, timeout=6.0),
            lambda res: (self.on_toast(_resp_msg(res, f"IP {ip} desbloqueada") if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_fail2ban_history()),
        )

    def refresh_fail2ban_history(self):
        def _req():
            d, c = self.conn.api_get("/api/fail2ban/history", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            _clear_list_box(self.f2b_hist_list)
            hist = (res or {}).get("history") or []
            if not hist:
                self.f2b_hist_list.append(Adw.ActionRow(title="Sin historial previo de bloqueos"))
                return
            for h in hist[:40]:
                if isinstance(h, dict):
                    ip = h.get("ip") or "—"
                    jail = h.get("jail") or "sshd"
                    dt = h.get("date") or h.get("banned_at_str") or ""
                    cnt = h.get("bancount") or 1
                    st = "Activo" if h.get("is_active") else "Expirado"
                    self.f2b_hist_list.append(Adw.ActionRow(title=str(ip), subtitle=f"Jail: {jail} · {dt} · {cnt}x · {st}".strip(" ·")))
                else:
                    self.f2b_hist_list.append(Adw.ActionRow(title=str(h)))

        _run_bg(_req, _done)

    def _on_dns_dom_filter(self, mode):
        self._dns_only_blocked = (mode == "blocked")
        self._render_dns_domains()

    def _render_dns_domains(self):
        _clear_list_box(self.dns_domains_list)
        top = self._last_dns_traf.get("top_domains") or []
        if self._dns_only_blocked:
            top = [d for d in top if int(d.get("blocked_count") or 0) > 0]
        if not top:
            self.dns_domains_list.append(Adw.ActionRow(title="Sin dominios para mostrar"))
            return
        for d in top[:25]:
            row = Adw.ActionRow(title=str(d.get("domain") or "—"), subtitle=f"{float(d.get('pct_blocked') or 0):.1f}% bloq. · {d.get('clients_count') or 1} cliente(s)")
            row.add_suffix(_make_mono_label(f"{d.get('count', 0)} req · {d.get('blocked_count', 0)} bloq."))
            self.dns_domains_list.append(row)

    def refresh_dns(self):
        def _req():
            duck, _ = self.conn.api_get("/api/dns/duckdns", timeout=5.0)
            traf, _ = self.conn.api_get("/api/dns/traffic?limit=80", timeout=5.0)
            logs, _ = self.conn.api_get("/api/dns/logs", timeout=5.0)
            return {"duck": duck if isinstance(duck, dict) else {}, "traf": traf if isinstance(traf, dict) else {}, "logs": logs if isinstance(logs, dict) else {}}

        def _done(res):
            duck = res.get("duck") or {}
            traf = res.get("traf") or {}
            logs_d = res.get("logs") or {}
            self._last_dns_traf = traf

            dom = duck.get("full_domain") or duck.get("domain") or "No configurado"
            ip_pub = duck.get("last_registered_ip") or duck.get("current_ip") or duck.get("ip") or "—"
            self.row_duck.set_subtitle(f"{dom} · IP pública: {ip_pub} · {duck.get('last_update_time') or ''}".strip(" ·"))

            sm = traf.get("summary") or {}
            self.lbl_pihole.set_text(f"{sm.get('total_queries_24h', 0)} req · {sm.get('blocked_queries_24h', 0)} bloq. ({float(sm.get('pct_blocked_24h') or 0):.1f}%)")
            self._render_dns_domains()

            _clear_list_box(self.dns_clients_list)
            clients = traf.get("clients") or traf.get("top_clients") or []
            if not clients:
                self.dns_clients_list.append(Adw.ActionRow(title="Sin clientes DNS registrados"))
            else:
                for cl in clients[:20]:
                    name = cl.get("name") or cl.get("client") or cl.get("ip") or "Cliente"
                    row = Adw.ActionRow(title=str(name), subtitle=f"{cl.get('ip') or ''} · {float(cl.get('pct_blocked') or 0):.1f}% bloq.")
                    row.add_suffix(_make_mono_label(f"{cl.get('total', cl.get('count', 0))} req ({cl.get('blocked', 0)} bloq.)"))
                    self.dns_clients_list.append(row)

            _clear_list_box(self.dns_recent_list)
            rec = traf.get("recent_queries") or []
            if not rec:
                self.dns_recent_list.append(Adw.ActionRow(title="Sin consultas recientes"))
            else:
                for q_item in rec[:25]:
                    st_lbl = "BLOQ" if q_item.get("is_blocked") else "OK"
                    r = Adw.ActionRow(title=str(q_item.get("domain") or "—"), subtitle=f"{q_item.get('time') or ''} · {q_item.get('client_name') or q_item.get('client_ip') or ''} · {q_item.get('forward') or ''}")
                    r.add_suffix(_make_mono_label(st_lbl, ["error" if q_item.get("is_blocked") else "success"]))
                    self.dns_recent_list.append(r)

            _clear_list_box(self.dns_logs_list)
            dlogs = logs_d.get("logs") or []
            if not dlogs:
                self.dns_logs_list.append(Adw.ActionRow(title="Sin registros DuckDNS disponibles"))
            else:
                for entry in dlogs[:20]:
                    if isinstance(entry, dict):
                        self.dns_logs_list.append(Adw.ActionRow(title=str(entry.get("message") or entry.get("status") or entry), subtitle=str(entry.get("timestamp") or entry.get("time") or "")))
                    else:
                        self.dns_logs_list.append(Adw.ActionRow(title=str(entry)))

        _run_bg(_req, _done)

    def _force_duckdns(self):
        _run_bg(
            lambda: self.conn.api_post("/api/dns/duckdns/update", {}, timeout=8.0),
            lambda res: (self.on_toast(_resp_msg(res, "DuckDNS actualizado") if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_dns()),
        )

    def refresh_router_creds(self):
        def _req():
            d, c = self.conn.api_get("/api/settings/credentials", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            if not isinstance(res, dict):
                return
            r = res.get("router") or {}
            ph = res.get("pihole") or {}
            lk = " · Bloqueado" if res.get("edit_locked") else ""
            r_st = f"Router Asus: {r.get('model') or r.get('router_ip') or '—'} ({'OK' if r.get('online') else 'Off'})"
            p_st = f"Pi-hole: {'OK' if ph.get('online') else 'Off'} ({ph.get('devices_count') or 0})"
            self.row_sources_summary.set_subtitle(f"{r_st} · {p_st}{lk}")

        _run_bg(_req, _done)

    def _on_lan_filter(self, f):
        self._lan_filter = f
        self._render_lan_devices()

    def _on_lan_sort(self, s):
        self._lan_sort = s
        self._render_lan_devices()

    def refresh_lan_devices(self, force=False):
        path = "/api/network/devices-db?refresh=1" if force else "/api/network/devices-db"

        def _done(res):
            if not _is_http_ok(res):
                return
            body = _resp_body(res) or {}
            self._all_lan_devices = body.get("devices") or []
            s_sum = body.get("summary") or {}
            srcs = s_sum.get("sources_status") or {}
            if srcs:
                def _fmt_src(src_d):
                    st = str((src_d or {}).get("state") or ("healthy" if (src_d or {}).get("available") else "offline"))
                    if st == "healthy":
                        return i18n_t("creds.status_online", fallback="Conectado")
                    if st == "stale":
                        return i18n_t("creds.status_stale", {"age": int((src_d or {}).get("stale_age_sec") or 0)}, fallback="Caché")
                    if st == "unconfigured":
                        return i18n_t("creds.status_unconfigured", fallback="Sin configurar")
                    return i18n_t("creds.status_offline", fallback="Sin conexión")

                asus_d = srcs.get("asus") or {}
                ph_d = srcs.get("pihole") or {}
                deg_tag = f" · {i18n_t('creds.status_degraded', fallback='Degradado')}" if s_sum.get("telemetry_health") == "degraded" else ""
                a_lbl = f"Asus ({asus_d.get('model') or asus_d.get('ip') or '—'}): {_fmt_src(asus_d)}"
                p_lbl = f"Pi-hole: {_fmt_src(ph_d)} ({ph_d.get('count') or 0})"
                self.row_sources_summary.set_subtitle(f"{a_lbl} · {p_lbl}{deg_tag}")
            self._render_lan_devices()

        _run_bg(lambda: self.conn.api_get(path, timeout=8.0), _done)

    def _render_lan_devices(self):
        q = self.entry_lan_search.get_text().strip().lower()
        _clear_list_box(self.lan_list)
        filtered = []
        for d in self._all_lan_devices:
            onl = bool(d.get("online") or d.get("is_online"))
            srcs = [str(x).lower() for x in (d.get("sources") or [])]
            if self._lan_filter == "online" and not onl:
                continue
            if self._lan_filter == "asus" and not (d.get("asus_node") or "asus" in srcs or "router" in srcs):
                continue
            if self._lan_filter == "pihole" and not (int(d.get("pihole_queries") or 0) > 0 or "pihole" in srcs):
                continue
            if q and q not in f"{d.get('name', '')} {d.get('hostname', '')} {d.get('ip', '')} {d.get('mac', '')} {d.get('vendor', '')}".lower():
                continue
            filtered.append(d)

        if self._lan_sort == "name":
            filtered.sort(key=lambda d: str(d.get("name") or d.get("ip") or "").lower())
        elif self._lan_sort == "up":
            filtered.sort(key=lambda d: float(d.get("wan_speed_up") or d.get("speed_up") or 0), reverse=True)
        elif self._lan_sort == "lan":
            filtered.sort(key=lambda d: float(d.get("lan_speed_down") or 0) + float(d.get("lan_speed_up") or 0), reverse=True)
        else:
            filtered.sort(key=lambda d: float(d.get("wan_speed_down") or d.get("speed_down") or 0), reverse=True)

        if not filtered:
            self.lan_list.append(Adw.ActionRow(title="Sin dispositivos que coincidan"))
            return
        for dev in filtered[:80]:
            name = dev.get("name") or dev.get("hostname") or dev.get("ip") or "Dispositivo"
            online = bool(dev.get("online") or dev.get("is_online"))
            band = dev.get("band") or dev.get("conn_type") or ""
            status = "En línea" if online else "Inactivo"
            sub = f"{dev.get('ip') or '—'} · {dev.get('mac') or '—'} · {band} · {dev.get('vendor') or ''} · {status}".strip(" ·")
            row = Adw.ActionRow(title=str(name), subtitle=sub)
            wd = float(dev.get("wan_speed_down") or dev.get("speed_down") or 0)
            wu = float(dev.get("wan_speed_up") or dev.get("speed_up") or 0)
            if online or wd > 0 or wu > 0:
                row.add_suffix(_make_mono_label(f"↓ {fmt_speed(wd)} ↑ {fmt_speed(wu)}"))
            mac = str(dev.get("mac") or "").strip()
            ip = str(dev.get("ip") or "").strip()
            if mac and not dev.get("is_server") and not dev.get("is_gateway"):
                btn_wol = Gtk.Button(label="WoL")
                btn_wol.set_valign(Gtk.Align.CENTER)
                btn_wol.connect("clicked", lambda _b, m=mac, i=ip, n=str(name): _run_bg(lambda: self.conn.api_post("/api/wol/wake", {"mac": m, "ip": i, "name": n}), lambda res: self.on_toast(_resp_msg(res, f"WoL → {n}"))))
                row.add_suffix(btn_wol)
            if online and ip and not dev.get("is_server") and not dev.get("is_gateway"):
                btn_off = Gtk.Button(label="Apagar")
                btn_off.add_css_class("destructive-action")
                btn_off.set_valign(Gtk.Align.CENTER)
                btn_off.connect(
                    "clicked",
                    lambda _b, m=mac, i=ip, n=str(name): _confirm_action(
                        self,
                        "¿Apagar dispositivo?",
                        f"{n} ({i})",
                        "Apagar",
                        lambda: _run_bg(lambda: self.conn.api_post("/api/wol/shutdown", {"mac": m, "ip": i, "name": n}), lambda res: self.on_toast(_resp_msg(res, f"Apagado → {n}"))),
                    ),
                )
                row.add_suffix(btn_off)
            self.lan_list.append(row)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        if not self._ping_hist_loaded:
            self._ping_hist_loaded = True
            self.refresh_ping_history()
        net = data.get("net") or {}
        wifi_sum = data.get("wifi_summary") or {}
        r_hist = (wifi_sum.get("router_history_20m") or net.get("router_history_20m") or [])[-60:]
        if wifi_sum.get("router_wan_available") and len(r_hist) >= 2:
            self.chart_wan.set_data(
                [round(float(b.get("wan_rx", b.get("rx", 0))) / (1024 * 1024), 2) for b in r_hist],
                [round(float(b.get("wan_tx", b.get("tx", 0))) / (1024 * 1024), 2) for b in r_hist],
                label_a="↓ WAN",
                label_b="↑ WAN",
                unit="MB/s",
            )
        else:
            self.chart_wan.set_data(self._wan_rx, self._wan_tx, label_a="↓ WAN", label_b="↑ WAN", unit="MB/s")
        self.chart_lan.set_data(self._lan_rx, self._lan_tx, label_a="↓ LAN", label_b="↑ LAN", unit="MB/s")

        _clear_list_box(self.ifaces_list)
        for nic in (net.get("interfaces_list") or [])[:12]:
            n_name = str(nic.get("name") or "nic")
            r = Adw.ActionRow(
                title=f"{n_name}  ({nic.get('ip') or '—'})",
                subtitle=f"MAC {nic.get('mac') or '—'} · {'UP' if nic.get('is_up') else 'DOWN'} · {nic.get('speed_mbps') or 0} Mbps",
            )
            r.add_suffix(_make_mono_label(f"↓ {fmt_speed(nic.get('rx_bytes_sec'))}  ↑ {fmt_speed(nic.get('tx_bytes_sec'))}"))
            b_nh = Gtk.Button.new_from_icon_name("document-open-recent-symbolic")
            b_nh.set_valign(Gtk.Align.CENTER)
            b_nh.connect(
                "clicked",
                lambda _b, nn=n_name: ChartInspectorDialog(
                    self.get_root(),
                    self.conn,
                    f"Interfaz {nn}",
                    kind="entity",
                    entity_kind="nic",
                    entity_id=nn,
                    series_specs=[
                        {"key": "net_wan_rx", "label": "WAN RX", "unit": "MB/s", "axis": "left", "level": "nominal"},
                        {"key": "net_wan_tx", "label": "WAN TX", "unit": "MB/s", "axis": "left", "level": "info"},
                    ],
                    unit="MB/s",
                ).present(),
            )
            r.add_suffix(b_nh)
            self.ifaces_list.append(r)

        ping = (net.get("ping_latency") or {}).get("targets") or []
        for pt in ping:
            last_ms = pt.get("last_ms")
            r = Adw.ActionRow(
                title=f"Ping · {pt.get('label') or pt.get('ip')}",
                subtitle=f"{pt.get('ip') or ''} · Jitter {float(pt.get('jitter_ms') or 0):.1f} ms · Pérdida {float(pt.get('loss_pct') or 0):.1f}%",
            )
            r.add_suffix(_make_mono_label(f"{float(last_ms):.1f} ms" if last_ms is not None else "—"))
            self.ifaces_list.append(r)

        f2b = (data.get("security") or {}).get("fail2ban") or {}
        jails_raw = f2b.get("jails")
        dyn_jails = list(jails_raw.keys()) if isinstance(jails_raw, dict) else [str(j) for j in (jails_raw or []) if j]
        if dyn_jails and set(dyn_jails) != set(self._f2b_jails):
            self._f2b_jails = dyn_jails
            self.dd_f2b_jail.set_model(Gtk.StringList.new(self._f2b_jails))

        self.row_f2b_stats.set_subtitle(
            f"Activo: {'Sí' if f2b.get('active') else 'No'} · Bloqueadas actuales: {f2b.get('currently_banned', 0)} · Acumulado: {f2b.get('total_banned', 0)} · Jails: {', '.join(self._f2b_jails)}"
        )

        details = f2b.get("banned_details") or []
        _clear_list_box(self.f2b_list)
        if not details:
            self.f2b_list.append(Adw.ActionRow(title="Sin IPs bloqueadas actualmente"))
        else:
            for item in details[:40]:
                ip = item.get("ip") or "—"
                jail = item.get("jail") or "sshd"
                r = Adw.ActionRow(title=ip, subtitle=f"Jail: {jail} · {item.get('country') or ''} {item.get('banned_at_str') or ''}".strip(" ·"))
                btn_unban = Gtk.Button(label="Desbloquear")
                btn_unban.set_valign(Gtk.Align.CENTER)
                btn_unban.connect("clicked", lambda _b, i=ip, j=jail: _confirm_action(self, f"¿Desbloquear IP {i}?", f"Se eliminará del jail {j}.", "Desbloquear", lambda: self._unban_ip(i, j), destructive=False))
                r.add_suffix(btn_unban)
                self.f2b_list.append(r)

        if not self._all_lan_devices and isinstance(data.get("wifi_clients"), list):
            self._all_lan_devices = data.get("wifi_clients") or []
            self._render_lan_devices()


class ProgramsView(Gtk.Box):
    """Vista Programas: Gráfica apilada 24h + Procesos (CPU/RAM/VRAM/ES), Docker buscable, Systemd, Emby/Torrents y Telegram."""

    def __init__(self, conn, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self._processes = []
        self._dockers = []
        self._services = []
        self._proc_sort = "cpu"
        self._proc_hist_metric = "cpu"
        self._updating_tg_switches = False
        self._ram_total_mb = 16384.0
        self._vf_status = {}
        self._vf_tex_cache = {}
        self._vf_assign_inputs = {}
        self._vf_create_new = {}
        self._vf_bulk_mode = False
        self._vf_bulk_selected = set()
        self._vf_bulk_fill_name = ""
        self._vf_bulk_fill_create_new = False
        self._vf_group_ready_badges = {}
        self._vf_loading = False
        self._vf_busy = False
        self._vf_groups_rendered = False
        self._vf_last_summary_sig = None
        self._vf_prev_batch_running = False
        self._dub_status = {}
        self._dub_filter = "DUBBED"
        self._dub_search = ""
        self._dub_loading = False
        self._dub_busy = False
        self._dub_last_sig = None
        self._dub_prev_batch_running = False
        self._dub_list_rendered = False

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, self._tab_btns = _make_subtab_bar(
            [
                ("processes", i18n_t("apps.subtabs.processes", fallback="Procesos")),
                ("docker", i18n_t("apps.subtabs.containers", fallback="Contenedores")),
                ("services", i18n_t("apps.subtabs.services", fallback="Servicios")),
                ("media", i18n_t("apps.subtabs.media", fallback="Multimedia")),
                ("videoface", i18n_t("apps.subtabs.videoface", fallback="Reconocimiento facial")),
                ("dubbing", i18n_t("apps.subtabs.dubbing", fallback="Traductor IA")),
                ("bots", i18n_t("apps.subtabs.bots", fallback="Bot Telegram")),
            ],
            self._on_subtab,
        )
        body.append(tab_bar)
        body.append(self.stack)

        # --- Procesos ---
        proc_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        ph_bar, _ = _make_subtab_bar([("cpu", "24h CPU"), ("ram", "24h RAM"), ("vram", "24h VRAM"), ("io", "24h E/S")], self._on_proc_hist_metric)
        proc_box.append(ph_bar)
        self.proc_stacked_chart = StackedAreaChartWidget(height=210)
        proc_box.append(_make_card_frame(self.proc_stacked_chart))

        proc_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_proc_search = Gtk.SearchEntry()
        self.entry_proc_search.set_placeholder_text("Buscar proceso por nombre, PID o usuario...")
        self.entry_proc_search.set_hexpand(True)
        self.entry_proc_search.connect("search-changed", lambda _e: self._render_processes())
        sort_bar, _ = _make_subtab_bar([("cpu", "CPU"), ("ram", "RAM"), ("vram", "VRAM"), ("io", "E/S")], self._on_proc_sort)
        proc_top.append(self.entry_proc_search)
        proc_top.append(sort_bar)
        proc_box.append(proc_top)

        self.proc_bars = HorizontalBarListWidget(row_height=28)
        proc_box.append(_make_card_frame(self.proc_bars))

        self.proc_list = Gtk.ListBox()
        self.proc_list.add_css_class("boxed-list")
        self.proc_list.set_selection_mode(Gtk.SelectionMode.NONE)
        proc_grp = Adw.PreferencesGroup(title="Procesos Activos")
        proc_grp.add(self.proc_list)
        proc_box.append(proc_grp)
        self.stack.add_named(proc_box, "processes")

        # --- Docker ---
        dock_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.entry_dock_search = Gtk.SearchEntry()
        self.entry_dock_search.set_placeholder_text("Filtrar contenedor o imagen...")
        self.entry_dock_search.connect("search-changed", lambda _e: self._render_dockers())
        dock_box.append(self.entry_dock_search)
        self.docker_list = Gtk.ListBox()
        self.docker_list.add_css_class("boxed-list")
        self.docker_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dock_grp = Adw.PreferencesGroup(title="Contenedores Docker")
        dock_grp.add(self.docker_list)
        dock_box.append(dock_grp)
        self.stack.add_named(dock_box, "docker")

        # --- Servicios systemd ---
        svc_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.entry_svc_search = Gtk.SearchEntry()
        self.entry_svc_search.set_placeholder_text("Filtrar servicio systemd...")
        self.entry_svc_search.connect("search-changed", lambda _e: self._render_services())
        svc_box.append(self.entry_svc_search)
        self.svc_list = Gtk.ListBox()
        self.svc_list.add_css_class("boxed-list")
        self.svc_list.set_selection_mode(Gtk.SelectionMode.NONE)
        svc_grp = Adw.PreferencesGroup(title="Servicios del Sistema")
        svc_grp.add(self.svc_list)
        svc_box.append(svc_grp)
        self.stack.add_named(svc_box, "services")

        # --- Multimedia ---
        media_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.emby_list = Gtk.ListBox()
        self.emby_list.add_css_class("boxed-list")
        self.emby_list.set_selection_mode(Gtk.SelectionMode.NONE)
        emby_grp = Adw.PreferencesGroup(title="Emby / Sesiones y Novedades")
        emby_grp.add(self.emby_list)
        media_box.append(emby_grp)

        self.torrents_list = Gtk.ListBox()
        self.torrents_list.add_css_class("boxed-list")
        self.torrents_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.tor_grp = Adw.PreferencesGroup(title="Torrents Activos (qBittorrent)")
        self.tor_grp.add(self.torrents_list)
        media_box.append(self.tor_grp)
        self.stack.add_named(media_box, "media")

        # --- Reconocimiento Facial en Vídeos (ImmichVideoFace) ---
        vf_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.videoface_grp = Adw.PreferencesGroup(title=i18n_t("apps.videoface.title", fallback="Immich VideoFace"))
        self.videoface_list = Gtk.ListBox()
        self.videoface_list.add_css_class("boxed-list")
        self.videoface_list.set_selection_mode(Gtk.SelectionMode.NONE)

        self._vf_row_main = Adw.ActionRow(
            title=i18n_t("apps.videoface.not_installed", fallback="ImmichVideoFace no está instalado"),
            subtitle="—",
        )
        self._vf_row_main.set_title_lines(2)
        self._vf_btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._vf_btn_box.set_valign(Gtk.Align.CENTER)

        self._vf_btn_toggle = Gtk.Button(label=i18n_t("apps.videoface.btn_start", fallback="Iniciar"))
        self._vf_toggle_action = "start"
        self._vf_btn_toggle.connect("clicked", lambda _b: self._on_vf_toggle_clicked())
        self._vf_btn_rst = Gtk.Button(label=i18n_t("apps.videoface.btn_restart", fallback="Reiniciar"))
        self._vf_btn_rst.connect("clicked", lambda _b: self._videoface_action("restart"))
        self._vf_btn_batch = Gtk.Button(label=i18n_t("apps.videoface.btn_scan_batch", fallback="Escanear lote"))
        self._vf_btn_batch.connect("clicked", lambda _b: self._videoface_action("scan_batch", {"limit": 10}))
        self._vf_btn_commit = Gtk.Button(label=i18n_t("apps.videoface.btn_commit", fallback="Aplicar pendientes"))
        self._vf_btn_commit.add_css_class("suggested-action")
        self._vf_btn_commit.connect("clicked", lambda _b: self._videoface_action("commit"))
        self._vf_btn_chk = Gtk.Button(label=i18n_t("apps.videoface.btn_check", fallback="Comprobar"))
        self._vf_btn_chk.connect("clicked", lambda _b: self._videoface_action("check"))
        self._vf_btn_ref = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        self._vf_btn_ref.set_tooltip_text(i18n_t("apps.videoface.btn_refresh", fallback="Actualizar"))
        self._vf_btn_ref.connect("clicked", lambda _b: self.refresh_videoface_status())

        for _b in (
            self._vf_btn_toggle,
            self._vf_btn_rst,
            self._vf_btn_batch,
            self._vf_btn_commit,
            self._vf_btn_chk,
            self._vf_btn_ref,
        ):
            self._vf_btn_box.append(_b)
        self._vf_row_main.add_suffix(self._vf_btn_box)
        self.videoface_list.append(self._vf_row_main)
        self.videoface_grp.add(self.videoface_list)
        vf_box.append(self.videoface_grp)

        # Tarjeta persistente Progreso de escaneo + Consumo de recursos en vivo
        self._vf_prog_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._vf_prog_card.set_margin_top(12)
        self._vf_prog_card.set_margin_bottom(12)
        self._vf_prog_card.set_margin_start(14)
        self._vf_prog_card.set_margin_end(14)

        prog_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl_prog_hdr = Gtk.Label(label=i18n_t("apps.videoface.progress_title", fallback="Progreso del escaneo"), xalign=0.0)
        lbl_prog_hdr.add_css_class("heading")
        self._vf_prog_state_lbl = Gtk.Label(label="—", xalign=0.0)
        self._vf_prog_state_lbl.add_css_class("caption")
        self._vf_prog_state_lbl.add_css_class("dim-label")
        self._vf_prog_mode_lbl = _make_mono_label("")
        self._vf_prog_mode_lbl.set_hexpand(True)
        self._vf_prog_mode_lbl.set_halign(Gtk.Align.END)
        prog_hdr.append(lbl_prog_hdr)
        prog_hdr.append(self._vf_prog_state_lbl)
        prog_hdr.append(self._vf_prog_mode_lbl)
        self._vf_prog_card.append(prog_hdr)

        self._vf_prog_file_lbl = Gtk.Label(label="", xalign=0.0)
        self._vf_prog_file_lbl.add_css_class("caption")
        self._vf_prog_file_lbl.add_css_class("dim-label")
        self._vf_prog_file_lbl.add_css_class("monospace")
        self._vf_prog_file_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self._vf_prog_card.append(self._vf_prog_file_lbl)

        self._vf_prog_bar = Gtk.ProgressBar()
        self._vf_prog_bar.set_show_text(True)
        self._vf_prog_card.append(self._vf_prog_bar)

        def _make_vf_stat_tile(title_text):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.set_margin_top(6)
            box.set_margin_bottom(6)
            box.set_margin_start(8)
            box.set_margin_end(8)
            box.add_css_class("card")
            t_lbl = Gtk.Label(label=title_text, xalign=0.0)
            t_lbl.add_css_class("caption")
            t_lbl.add_css_class("dim-label")
            t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            v_lbl = Gtk.Label(label="—", xalign=0.0)
            v_lbl.add_css_class("heading")
            v_lbl.add_css_class("monospace")
            v_lbl.add_css_class("numeric")
            v_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            s_lbl = Gtk.Label(label="", xalign=0.0)
            s_lbl.add_css_class("caption")
            s_lbl.add_css_class("dim-label")
            s_lbl.set_visible(False)
            box.append(t_lbl)
            box.append(v_lbl)
            box.append(s_lbl)
            return box, v_lbl, s_lbl

        prog_grid = Gtk.FlowBox()
        prog_grid.set_selection_mode(Gtk.SelectionMode.NONE)
        prog_grid.set_min_children_per_line(2)
        prog_grid.set_max_children_per_line(5)
        prog_grid.set_column_spacing(8)
        prog_grid.set_row_spacing(8)
        prog_grid.set_homogeneous(True)

        t_done, self._vf_val_done, self._vf_sub_done = _make_vf_stat_tile(i18n_t("apps.videoface.progress_done", fallback="Vídeos hechos"))
        t_rem, self._vf_val_rem, _ = _make_vf_stat_tile(i18n_t("apps.videoface.progress_remaining", fallback="Faltantes"))
        t_elap, self._vf_val_elap, _ = _make_vf_stat_tile(i18n_t("apps.videoface.progress_elapsed", fallback="Transcurrido"))
        t_eta, self._vf_val_eta, _ = _make_vf_stat_tile(i18n_t("apps.videoface.progress_eta", fallback="Estimado restante"))
        t_spd, self._vf_val_spd, self._vf_sub_spd = _make_vf_stat_tile(i18n_t("apps.videoface.progress_speed", fallback="Velocidad"))
        for _tile in (t_done, t_rem, t_elap, t_eta, t_spd):
            prog_grid.append(_tile)
        self._vf_prog_card.append(prog_grid)

        self._vf_res_sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        self._vf_prog_card.append(self._vf_res_sep)

        self._vf_res_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        res_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl_res_title = Gtk.Label(label=i18n_t("apps.videoface.res_title", fallback="Consumo de recursos"), xalign=0.0)
        lbl_res_title.add_css_class("heading")
        self._vf_res_tasks_lbl = _make_mono_label("")
        self._vf_res_tasks_lbl.set_hexpand(True)
        self._vf_res_tasks_lbl.set_halign(Gtk.Align.END)
        res_hdr.append(lbl_res_title)
        res_hdr.append(self._vf_res_tasks_lbl)
        self._vf_res_box.append(res_hdr)

        def _make_vf_res_tile(title_text):
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            box.set_margin_top(6)
            box.set_margin_bottom(6)
            box.set_margin_start(8)
            box.set_margin_end(8)
            box.add_css_class("card")
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            t_lbl = Gtk.Label(label=title_text, xalign=0.0)
            t_lbl.add_css_class("caption")
            t_lbl.add_css_class("dim-label")
            t_lbl.set_hexpand(True)
            v_lbl = _make_mono_label("0%")
            v_lbl.add_css_class("heading")
            top.append(t_lbl)
            top.append(v_lbl)
            pbar = Gtk.ProgressBar()
            s_lbl = Gtk.Label(label="", xalign=0.0)
            s_lbl.add_css_class("caption")
            s_lbl.add_css_class("dim-label")
            s_lbl.add_css_class("monospace")
            s_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            box.append(top)
            box.append(pbar)
            box.append(s_lbl)
            return box, v_lbl, pbar, s_lbl

        res_grid = Gtk.FlowBox()
        res_grid.set_selection_mode(Gtk.SelectionMode.NONE)
        res_grid.set_min_children_per_line(2)
        res_grid.set_max_children_per_line(4)
        res_grid.set_column_spacing(8)
        res_grid.set_row_spacing(8)
        res_grid.set_homogeneous(True)

        self._vf_tile_cpu, self._vf_res_cpu_val, self._vf_res_cpu_bar, self._vf_res_cpu_sub = _make_vf_res_tile(
            i18n_t("apps.videoface.res_cpu", fallback="CPU")
        )
        self._vf_tile_ram, self._vf_res_ram_val, self._vf_res_ram_bar, self._vf_res_ram_sub = _make_vf_res_tile(
            i18n_t("apps.videoface.res_ram", fallback="RAM")
        )
        self._vf_tile_gpu, self._vf_res_gpu_val, self._vf_res_gpu_bar, self._vf_res_gpu_sub = _make_vf_res_tile(
            i18n_t("apps.videoface.res_gpu", fallback="GPU")
        )
        self._vf_tile_vram, self._vf_res_vram_val, self._vf_res_vram_bar, self._vf_res_vram_sub = _make_vf_res_tile(
            i18n_t("apps.videoface.res_vram", fallback="VRAM")
        )
        for _rt in (self._vf_tile_cpu, self._vf_tile_ram, self._vf_tile_gpu, self._vf_tile_vram):
            res_grid.append(_rt)
        self._vf_res_box.append(res_grid)
        self._vf_prog_card.append(self._vf_res_box)

        self._vf_prog_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._vf_prog_frame.add_css_class("card")
        self._vf_prog_frame.append(self._vf_prog_card)
        self._vf_prog_frame.set_visible(False)
        vf_box.append(self._vf_prog_frame)

        self.videoface_groups_list = Gtk.ListBox()
        self.videoface_groups_list.add_css_class("boxed-list")
        self.videoface_groups_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.videoface_groups_grp = Adw.PreferencesGroup(
            title=i18n_t("apps.videoface.groups_title", fallback="Grupos faciales pendientes de asignar")
        )
        hdr_bulk_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._vf_btn_fill_suggested = Gtk.Button(
            label=i18n_t("apps.videoface.bulk_fill_suggested", params={"count": 0}, fallback="Rellenar sugeridos (0)")
        )
        self._vf_btn_fill_suggested.set_visible(False)
        self._vf_btn_fill_suggested.connect("clicked", lambda _b: self._fill_vf_suggested())
        self._vf_btn_bulk_mode = Gtk.ToggleButton(
            label=i18n_t("apps.videoface.bulk_mode_btn", fallback="Nombrar varias")
        )
        self._vf_btn_bulk_mode.connect("toggled", self._on_vf_bulk_mode_toggled)
        self._vf_btn_bulk_apply = Gtk.Button(
            label=i18n_t("apps.videoface.bulk_apply_btn", params={"count": 0}, fallback="Aplicar nombres (0)")
        )
        self._vf_btn_bulk_apply.add_css_class("suggested-action")
        self._vf_btn_bulk_apply.set_visible(False)
        self._vf_btn_bulk_apply.connect("clicked", lambda _b: self._apply_vf_bulk_assignments())
        self._vf_btn_bulk_clear = Gtk.Button(
            label=i18n_t("apps.videoface.bulk_clear_btn", fallback="Limpiar")
        )
        self._vf_btn_bulk_clear.set_visible(False)
        self._vf_btn_bulk_clear.connect("clicked", lambda _b: self._clear_vf_bulk_drafts())
        hdr_bulk_box.append(self._vf_btn_fill_suggested)
        hdr_bulk_box.append(self._vf_btn_bulk_mode)
        hdr_bulk_box.append(self._vf_btn_bulk_apply)
        hdr_bulk_box.append(self._vf_btn_bulk_clear)
        self.videoface_groups_grp.set_header_suffix(hdr_bulk_box)
        self.videoface_groups_grp.add(self.videoface_groups_list)
        vf_box.append(self.videoface_groups_grp)

        self.videoface_tech_list = Gtk.ListBox()
        self.videoface_tech_list.add_css_class("boxed-list")
        self.videoface_tech_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.videoface_tech_grp = Adw.PreferencesGroup(
            title=i18n_t("apps.videoface.technical_toggle", fallback="Ejecuciones recientes y registro del escáner")
        )
        self.videoface_tech_grp.add(self.videoface_tech_list)
        vf_box.append(self.videoface_tech_grp)
        self.stack.add_named(vf_box, "videoface")

        # --- Traducción y Doblaje IA de Vídeos (ImmichDubbing) ---
        dub_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.dubbing_grp = Adw.PreferencesGroup(
            title=i18n_t("apps.dubbing.title", fallback="Doblaje IA de Vídeos (ImmichDubbing)")
        )
        self._dub_row_main = Adw.ActionRow(title="Cargando estado...", subtitle="")
        self._dub_btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._dub_btn_toggle = Gtk.Button(label=i18n_t("apps.dubbing.btn_start", fallback="Iniciar doblaje"))
        self._dub_btn_toggle.set_valign(Gtk.Align.CENTER)
        self._dub_toggle_act = "start"
        self._dub_btn_toggle.connect("clicked", lambda _b: self._on_dub_toggle_clicked())
        self._dub_btn_rst = Gtk.Button(label=i18n_t("apps.dubbing.btn_restart", fallback="Reiniciar"))
        self._dub_btn_rst.set_valign(Gtk.Align.CENTER)
        self._dub_btn_rst.connect("clicked", lambda _b: self._dubbing_action("restart"))
        self._dub_btn_batch = Gtk.Button(label=i18n_t("apps.dubbing.btn_batch", fallback="Doblar lote (5)"))
        self._dub_btn_batch.set_valign(Gtk.Align.CENTER)
        self._dub_btn_batch.connect("clicked", lambda _b: self._dubbing_action("process_batch", {"limit": 5}))
        self._dub_btn_scan = Gtk.Button(label=i18n_t("apps.dubbing.btn_scan", fallback="Buscar vídeos nuevos"))
        self._dub_btn_scan.set_valign(Gtk.Align.CENTER)
        self._dub_btn_scan.connect("clicked", lambda _b: self._dubbing_action("scan_library"))
        self._dub_btn_ollama = Gtk.Button(label=i18n_t("apps.dubbing.btn_start_ollama", fallback="Iniciar Ollama"))
        self._dub_btn_ollama.set_valign(Gtk.Align.CENTER)
        self._dub_btn_ollama.connect("clicked", lambda _b: self._dubbing_action("start_ollama"))
        self._dub_btn_ref = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        self._dub_btn_ref.set_valign(Gtk.Align.CENTER)
        self._dub_btn_ref.set_tooltip_text(i18n_t("apps.dubbing.btn_refresh", fallback="Actualizar"))
        self._dub_btn_ref.connect("clicked", lambda _b: self.refresh_dubbing_status())
        for _b in (
            self._dub_btn_toggle, self._dub_btn_rst, self._dub_btn_batch,
            self._dub_btn_scan, self._dub_btn_ollama, self._dub_btn_ref,
        ):
            self._dub_btn_box.append(_b)
        self._dub_row_main.add_suffix(self._dub_btn_box)
        self.dubbing_grp.add(self._dub_row_main)
        dub_box.append(self.dubbing_grp)

        # Tarjeta progreso + cgroup v2 ImmichDubbing
        self._dub_prog_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._dub_prog_card.set_margin_top(10)
        self._dub_prog_card.set_margin_bottom(10)
        self._dub_prog_card.set_margin_start(12)
        self._dub_prog_card.set_margin_end(12)
        dub_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._dub_lbl_prog_title = Gtk.Label(
            label=i18n_t("apps.dubbing.progress_title", fallback="Progreso del doblaje"), xalign=0
        )
        self._dub_lbl_prog_title.add_css_class("heading")
        self._dub_lbl_prog_title.set_hexpand(True)
        self._dub_lbl_prog_pct = _make_mono_label("0%", ["heading"])
        dub_top.append(self._dub_lbl_prog_title)
        dub_top.append(self._dub_lbl_prog_pct)
        self._dub_prog_card.append(dub_top)

        self._dub_pbar = Gtk.ProgressBar()
        self._dub_prog_card.append(self._dub_pbar)

        self._dub_lbl_cur_file = Gtk.Label(label="", xalign=0)
        self._dub_lbl_cur_file.add_css_class("monospace")
        self._dub_lbl_cur_file.add_css_class("dim-label")
        self._dub_lbl_cur_file.set_ellipsize(3)
        self._dub_lbl_cur_file.set_visible(False)
        self._dub_prog_card.append(self._dub_lbl_cur_file)

        self._dub_lbl_kpis = _make_mono_label("", ["caption"])
        self._dub_lbl_kpis.set_wrap(True)
        self._dub_prog_card.append(self._dub_lbl_kpis)

        self._dub_res_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._dub_res_lbl_hdr = Gtk.Label(
            label=i18n_t("apps.videoface.res_title", fallback="Consumo de recursos"), xalign=0
        )
        self._dub_res_lbl_hdr.add_css_class("caption")
        self._dub_res_lbl_hdr.add_css_class("dim-label")
        self._dub_res_box.append(self._dub_res_lbl_hdr)
        dub_res_grid = Gtk.FlowBox()
        dub_res_grid.set_selection_mode(Gtk.SelectionMode.NONE)
        dub_res_grid.set_homogeneous(True)
        dub_res_grid.set_min_children_per_line(2)
        dub_res_grid.set_max_children_per_line(4)
        dub_res_grid.set_row_spacing(6)
        dub_res_grid.set_column_spacing(6)
        self._dub_tile_cpu, self._dub_res_cpu_val, self._dub_res_cpu_bar, self._dub_res_cpu_sub = _make_vf_res_tile(
            i18n_t("apps.videoface.res_cpu", fallback="CPU")
        )
        self._dub_tile_ram, self._dub_res_ram_val, self._dub_res_ram_bar, self._dub_res_ram_sub = _make_vf_res_tile(
            i18n_t("apps.videoface.res_ram", fallback="RAM")
        )
        self._dub_tile_gpu, self._dub_res_gpu_val, self._dub_res_gpu_bar, self._dub_res_gpu_sub = _make_vf_res_tile(
            i18n_t("apps.videoface.res_gpu", fallback="GPU")
        )
        self._dub_tile_vram, self._dub_res_vram_val, self._dub_res_vram_bar, self._dub_res_vram_sub = _make_vf_res_tile(
            i18n_t("apps.videoface.res_vram", fallback="VRAM")
        )
        for _rt in (self._dub_tile_cpu, self._dub_tile_ram, self._dub_tile_gpu, self._dub_tile_vram):
            dub_res_grid.append(_rt)
        self._dub_res_box.append(dub_res_grid)
        self._dub_prog_card.append(self._dub_res_box)

        self._dub_prog_frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._dub_prog_frame.add_css_class("card")
        self._dub_prog_frame.append(self._dub_prog_card)
        self._dub_prog_frame.set_visible(False)
        dub_box.append(self._dub_prog_frame)

        # Lista y filtros de vídeos traducidos / cola
        self.dubbing_videos_grp = Adw.PreferencesGroup(
            title=i18n_t("apps.dubbing.videos_title", fallback="Biblioteca de vídeos traducidos y cola")
        )
        dub_ctl_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        dub_flt_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._dub_flt_btns = {}
        for fid, fkey, fdef in (
            ("DUBBED", "apps.dubbing.filter_dubbed", "Doblados"),
            ("PENDING", "apps.dubbing.filter_pending", "Pendientes"),
            ("ERROR", "apps.dubbing.filter_error", "Errores"),
            ("SKIPPED", "apps.dubbing.filter_skipped", "Omitidos"),
            ("ALL", "apps.dubbing.filter_all", "Todos"),
        ):
            fb = Gtk.ToggleButton(label=i18n_t(fkey, fallback=fdef))
            fb.set_active(fid == self._dub_filter)
            fb.connect("toggled", self._on_dub_filter_toggled, fid)
            self._dub_flt_btns[fid] = fb
            dub_flt_row.append(fb)
        dub_ctl_box.append(dub_flt_row)

        self._dub_search_entry = Gtk.SearchEntry()
        self._dub_search_entry.set_placeholder_text(
            i18n_t("apps.dubbing.search_placeholder", fallback="Buscar por nombre, carpeta o idioma...")
        )
        self._dub_search_entry.connect("search-changed", self._on_dub_search_changed)
        dub_ctl_box.append(self._dub_search_entry)

        self.dubbing_videos_list = Gtk.ListBox()
        self.dubbing_videos_list.add_css_class("boxed-list")
        self.dubbing_videos_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dub_ctl_box.append(self.dubbing_videos_list)
        self.dubbing_videos_grp.add(dub_ctl_box)
        dub_box.append(self.dubbing_videos_grp)

        self.dubbing_tech_list = Gtk.ListBox()
        self.dubbing_tech_list.add_css_class("boxed-list")
        self.dubbing_tech_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.dubbing_tech_grp = Adw.PreferencesGroup(
            title=i18n_t("apps.dubbing.technical_toggle", fallback="Registro en vivo y actividad de doblaje")
        )
        self.dubbing_tech_grp.add(self.dubbing_tech_list)
        dub_box.append(self.dubbing_tech_grp)

        self.stack.add_named(dub_box, "dubbing")

        # --- Bot Telegram ---
        bot_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        bot_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_tg_msg = Gtk.Entry()
        self.entry_tg_msg.set_placeholder_text("Enviar mensaje por el bot de Telegram...")
        self.entry_tg_msg.set_hexpand(True)
        self.entry_tg_msg.connect("activate", lambda _e: self._send_tg_message())
        btn_tg_send = Gtk.Button(label="Enviar")
        btn_tg_send.add_css_class("suggested-action")
        btn_tg_send.connect("clicked", lambda _b: self._send_tg_message())
        btn_tg_test = Gtk.Button(label="Probar conexión")
        btn_tg_test.connect(
            "clicked",
            lambda _b: _run_bg(
                lambda: self.conn.api_post("/api/telegram_bot/test", {}),
                lambda res: (self.on_toast(_resp_msg(res, "Prueba enviada") if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_telegram()),
            ),
        )
        btn_tg_clr = Gtk.Button(label="Limpiar historial")
        btn_tg_clr.add_css_class("destructive-action")
        btn_tg_clr.connect(
            "clicked",
            lambda _b: _confirm_action(
                self,
                "¿Vaciar actividad de Telegram?",
                "Se borrará el registro reciente de eventos.",
                "Vaciar",
                lambda: _run_bg(lambda: self.conn.api_post("/api/telegram_bot/activity/clear", {}), lambda res: (self.on_toast("Actividad vaciada" if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_telegram())),
            ),
        )
        for w in (self.entry_tg_msg, btn_tg_send, btn_tg_test, btn_tg_clr):
            bot_bar.append(w)
        bot_box.append(bot_bar)

        tg_cfg_grp = Adw.PreferencesGroup(title="Estado y Notificaciones")
        self.row_tg_status = Adw.ActionRow(title="Bot de Telegram", subtitle="Comprobando...")
        tg_cfg_grp.add(self.row_tg_status)
        self.sw_tg_torrents = Adw.SwitchRow(title="Avisar de descargas completadas")
        self.sw_tg_torrents.connect("notify::active", lambda _sw, _p: self._save_tg_config())
        self.sw_tg_network = Adw.SwitchRow(title="Avisar de cambios de red")
        self.sw_tg_network.connect("notify::active", lambda _sw, _p: self._save_tg_config())
        tg_cfg_grp.add(self.sw_tg_torrents)
        tg_cfg_grp.add(self.sw_tg_network)
        bot_box.append(tg_cfg_grp)

        wl_grp = Adw.PreferencesGroup(title="Lista Blanca de Administradores (Chat ID)")
        wl_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_tg_uid = Gtk.Entry()
        self.entry_tg_uid.set_placeholder_text("Añadir Chat ID numérico...")
        self.entry_tg_uid.set_hexpand(True)
        btn_wl_add = Gtk.Button(label="Autorizar ID")
        btn_wl_add.add_css_class("suggested-action")
        btn_wl_add.connect("clicked", lambda _b: self._add_tg_whitelist())
        wl_bar.append(self.entry_tg_uid)
        wl_bar.append(btn_wl_add)
        wl_grp.add(wl_bar)
        self.tg_wl_list = Gtk.ListBox()
        self.tg_wl_list.add_css_class("boxed-list")
        self.tg_wl_list.set_selection_mode(Gtk.SelectionMode.NONE)
        wl_grp.add(self.tg_wl_list)
        bot_box.append(wl_grp)

        self.tg_list = Gtk.ListBox()
        self.tg_list.add_css_class("boxed-list")
        self.tg_list.set_selection_mode(Gtk.SelectionMode.NONE)
        tg_grp = Adw.PreferencesGroup(title="Actividad del Bot")
        tg_grp.add(self.tg_list)
        bot_box.append(tg_grp)
        self.stack.add_named(bot_box, "bots")

    def set_search_filter(self, q):
        self.entry_proc_search.set_text(str(q or ""))
        self.entry_dock_search.set_text(str(q or ""))
        self.entry_svc_search.set_text(str(q or ""))

    def select_subtab(self, tid, search_query=None):
        if search_query:
            if tid == "processes":
                self.entry_proc_search.set_text(str(search_query))
            elif tid == "docker":
                self.entry_dock_search.set_text(str(search_query))
            elif tid == "services":
                self.entry_svc_search.set_text(str(search_query))
        _select_subtab_safe(self._tab_btns, self.stack, tid, self._on_subtab)

    def on_shown(self):
        self._on_subtab(self.stack.get_visible_child_name())

    def _on_subtab(self, tid):
        self.stack.set_visible_child_name(tid)
        if tid == "processes":
            self.refresh_process_history()
        elif tid == "videoface":
            self.refresh_videoface_status()
        elif tid == "dubbing":
            self.refresh_dubbing_status()
        elif tid == "bots":
            self.refresh_telegram()

    def _on_proc_hist_metric(self, m):
        self._proc_hist_metric = m
        self.refresh_process_history()

    def refresh_process_history(self):
        _run_bg(
            lambda: self.conn.api_get_process_history(hours=24, metric=self._proc_hist_metric),
            lambda res: self.proc_stacked_chart.set_history_data(_resp_body(res)) if _is_http_ok(res) else None,
        )

    def _on_proc_sort(self, mode):
        self._proc_sort = mode
        self._render_processes()

    def _send_tg_message(self):
        txt = self.entry_tg_msg.get_text().strip()
        if not txt:
            return
        self.entry_tg_msg.set_text("")
        _run_bg(
            lambda: self.conn.api_post("/api/telegram_bot/send", {"text": txt}),
            lambda res: (self.on_toast(_resp_msg(res, "Mensaje enviado") if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_telegram()),
        )

    def _save_tg_config(self):
        if self._updating_tg_switches:
            return
        payload = {
            "notify_completed_torrents": bool(self.sw_tg_torrents.get_active()),
            "notify_network_changes": bool(self.sw_tg_network.get_active()),
        }
        _run_bg(
            lambda: self.conn.api_post("/api/telegram_bot/config", payload),
            lambda res: self.on_toast("Preferencias guardadas" if _is_http_ok(res) else _resp_msg(res, "Error")),
        )

    def _add_tg_whitelist(self):
        uid = self.entry_tg_uid.get_text().strip()
        if not uid:
            return
        self.entry_tg_uid.set_text("")
        _run_bg(
            lambda: self.conn.api_post("/api/telegram_bot/whitelist/add", {"user_id": uid}),
            lambda res: (self.on_toast(_resp_msg(res, "Lista blanca actualizada")), self.refresh_telegram()),
        )

    def _remove_tg_whitelist(self, uid):
        _confirm_action(
            self,
            f"¿Revocar Chat ID {uid}?",
            "Dejará de recibir respuestas del bot.",
            "Revocar",
            lambda: _run_bg(
                lambda: self.conn.api_post("/api/telegram_bot/whitelist/remove", {"user_id": uid}),
                lambda res: (self.on_toast(_resp_msg(res, "Usuario revocado")), self.refresh_telegram()),
            ),
        )

    def refresh_telegram(self):
        def _req():
            d, c = self.conn.api_get("/api/telegram_bot", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            _clear_list_box(self.tg_list)
            _clear_list_box(self.tg_wl_list)
            if not isinstance(res, dict):
                self.row_tg_status.set_title("Bot de Telegram no disponible")
                self.tg_list.append(Adw.ActionRow(title="Bot de Telegram no disponible"))
                return
            bs = res.get("bot_status") or {}
            is_on = bool(bs.get("online") or bs.get("running") or res.get("running") or res.get("online"))
            uname = bs.get("bot_username") or res.get("bot_username") or ""
            self.row_tg_status.set_title(f"Estado: {'En línea' if is_on else 'Detenido'}")
            self.row_tg_status.set_subtitle(f"@{uname}" if uname else "Servicio bot Telegram")

            cfg = res.get("config") or {}
            self._updating_tg_switches = True
            self.sw_tg_torrents.set_active(bool(cfg.get("notify_completed_torrents", True)))
            self.sw_tg_network.set_active(bool(cfg.get("notify_network_changes", False)))
            self._updating_tg_switches = False

            wl = res.get("allowed_users") or []
            if not wl:
                self.tg_wl_list.append(Adw.ActionRow(title="Sin usuarios en lista blanca"))
            else:
                for uid in wl:
                    row = Adw.ActionRow(title=f"Chat ID: {uid}")
                    if len(wl) > 1:
                        btn_rm = Gtk.Button(label="Revocar")
                        btn_rm.add_css_class("destructive-action")
                        btn_rm.set_valign(Gtk.Align.CENTER)
                        btn_rm.connect("clicked", lambda _b, u=uid: self._remove_tg_whitelist(u))
                        row.add_suffix(btn_rm)
                    self.tg_wl_list.append(row)

            acts = res.get("activity") or res.get("recent_events") or []
            if not acts:
                self.tg_list.append(Adw.ActionRow(title="Sin actividad reciente"))
            else:
                for ev in acts[:30]:
                    if isinstance(ev, dict):
                        self.tg_list.append(
                            Adw.ActionRow(
                                title=str(ev.get("title") or ev.get("command") or ev.get("action") or "Evento"),
                                subtitle=f"{ev.get('content') or ev.get('message') or ''} · {ev.get('timestamp') or ev.get('time_str') or ev.get('user_name') or ''}".strip(" ·"),
                            )
                        )

        _run_bg(_req, _done)

    def _render_processes(self):
        q = self.entry_proc_search.get_text().strip().lower()
        filtered = [p for p in self._processes if not q or q in f"{p.get('name', '')} {p.get('pid', '')} {p.get('user', '')}".lower()]

        def _val_for_sort(p):
            if self._proc_sort == "ram":
                return float(p.get("mem_mb") or 0)
            if self._proc_sort == "vram":
                return float(p.get("vram_mb") if p.get("vram_mb") is not None else (p.get("gpu_mem_mb") or 0))
            if self._proc_sort == "io":
                io_bps = (
                    float(p.get("io_total_bps") or 0)
                    if p.get("io_total_bps") is not None
                    else (
                        float(p.get("io_read_bps") or 0) + float(p.get("io_write_bps") or 0)
                        if (p.get("io_read_bps") is not None or p.get("io_write_bps") is not None)
                        else (float(p.get("io_read_bytes") or 0) + float(p.get("io_write_bytes") or 0))
                    )
                )
                return io_bps / (1024 * 1024)
            return float(p.get("cpu_norm_percent") or p.get("cpu_percent") or 0)

        filtered.sort(key=_val_for_sort, reverse=True)
        top_max = max([_val_for_sort(p) for p in filtered[:8]], default=100.0)
        scale_max = 100.0 if self._proc_sort == "cpu" else max(top_max, 1.0)
        top_bars = [
            (
                f"{p.get('name', 'proc')} ({p.get('pid', '')})",
                _val_for_sort(p),
                f"{float(p.get('mem_mb') or 0):.0f} MB · CPU {float(p.get('cpu_norm_percent') or p.get('cpu_percent') or 0):.1f}%",
                "info" if self._proc_sort != "cpu" else None,
            )
            for p in filtered[:8]
        ]
        self.proc_bars.set_items(top_bars, max_value=scale_max)

        _clear_list_box(self.proc_list)
        if not filtered:
            self.proc_list.append(Adw.ActionRow(title="Sin procesos que coincidan"))
            return
        for p in filtered[:45]:
            vram_val = p.get("vram_mb") if p.get("vram_mb") is not None else p.get("gpu_mem_mb")
            vram_s = f" · VRAM {float(vram_val):.0f} MB" if vram_val else ""
            r = Adw.ActionRow(title=str(p.get("name") or "Proceso"), subtitle=f"PID {p.get('pid')} · {p.get('user') or '—'} · Hilos {p.get('num_threads') or 1}")
            r.add_suffix(_make_mono_label(f"{float(p.get('cpu_norm_percent') or p.get('cpu_percent') or 0):.1f}% CPU · {float(p.get('mem_mb') or 0):.0f} MB{vram_s}"))
            self.proc_list.append(r)

    def _render_dockers(self):
        q = self.entry_dock_search.get_text().strip().lower()
        _clear_list_box(self.docker_list)
        filtered = [c for c in self._dockers if not q or q in f"{c.get('name', '')} {c.get('image', '')}".lower()]
        if not filtered:
            self.docker_list.append(Adw.ActionRow(title="Sin contenedores Docker encontrados"))
            return
        for c in filtered[:35]:
            cname = str(c.get("name") or c.get("id") or "Contenedor")
            state_str = str(c.get("state") or c.get("status") or "").lower()
            running = "running" in state_str or "up" in state_str
            r = Adw.ActionRow(
                title=cname,
                subtitle=f"{c.get('image') or ''} · {c.get('status') or c.get('state') or ''} · CPU {c.get('cpu_percent', 0)}% · {c.get('mem_usage') or fmt_bytes((c.get('mem_mb') or 0) * 1024 * 1024)}".strip(" ·"),
            )
            btn_rst = Gtk.Button(label="Reiniciar")
            btn_rst.set_valign(Gtk.Align.CENTER)
            btn_rst.connect("clicked", lambda _b, n=cname: self._service_action("docker", n, "restart"))
            btn_tog = Gtk.Button(label="Detener" if running else "Iniciar")
            btn_tog.set_valign(Gtk.Align.CENTER)
            if running:
                btn_tog.add_css_class("destructive-action")
                btn_tog.connect("clicked", lambda _b, n=cname: _confirm_action(self, f"¿Detener contenedor {n}?", "Se detendrá el servicio Docker.", "Detener", lambda: self._service_action("docker", n, "stop")))
            else:
                btn_tog.connect("clicked", lambda _b, n=cname: self._service_action("docker", n, "start"))
            r.add_suffix(btn_rst)
            r.add_suffix(btn_tog)
            self.docker_list.append(r)

    def _render_services(self):
        q = self.entry_svc_search.get_text().strip().lower()
        filtered = [s for s in self._services if not q or q in f"{s.get('name', '')} {s.get('unit', '')} {s.get('description', '')}".lower()]
        _clear_list_box(self.svc_list)
        if not filtered:
            self.svc_list.append(Adw.ActionRow(title="Sin servicios encontrados"))
            return
        for s in filtered[:45]:
            unit = s.get("unit") or s.get("name") or ""
            active = bool(s.get("active"))
            desc = s.get("description") or s.get("role") or ""
            state_txt = s.get("state") or ("active" if active else "inactive")
            r = Adw.ActionRow(title=str(s.get("name") or unit), subtitle=f"{unit} · {state_txt} · {desc}".strip(" ·"))
            btn_rst = Gtk.Button(label="Reiniciar")
            btn_rst.set_valign(Gtk.Align.CENTER)
            btn_rst.connect("clicked", lambda _b, u=unit: self._service_action("systemd", u, "restart"))
            btn_tog = Gtk.Button(label="Detener" if active else "Iniciar")
            btn_tog.set_valign(Gtk.Align.CENTER)
            if active:
                btn_tog.add_css_class("destructive-action")
                btn_tog.connect("clicked", lambda _b, u=unit: _confirm_action(self, f"¿Detener servicio {u}?", "La unidad systemd pasará a estado inactivo.", "Detener", lambda: self._service_action("systemd", u, "stop")))
            else:
                btn_tog.connect("clicked", lambda _b, u=unit: self._service_action("systemd", u, "start"))
            r.add_suffix(btn_rst)
            r.add_suffix(btn_tog)
            self.svc_list.append(r)

    def _service_action(self, svc_type, target, action):
        _run_bg(
            lambda: self.conn.api_post("/api/service/action", {"type": svc_type, "target": target, "action": action}, timeout=12.0),
            lambda res: self.on_toast(_resp_msg(res, f"Acción '{action}' → {target}") if _is_http_ok(res) else _resp_msg(res, f"Error en {target}")),
        )

    def refresh_videoface_status(self):
        if self._vf_loading:
            return
        self._vf_loading = True

        def _req():
            d, code = self.conn.api_get("/api/videoface/status", timeout=12.0)
            return d if code == 200 and isinstance(d, dict) and d.get("ok") else None

        def _done(res):
            self._vf_loading = False
            if isinstance(res, dict):
                self._vf_status = res
                self._render_videoface(force_groups=True)

        _run_bg(_req, _done)

    def _on_vf_toggle_clicked(self):
        act = self._vf_toggle_action
        if act == "stop":
            _confirm_action(
                self,
                i18n_t("apps.videoface.btn_stop", fallback="Detener servicio"),
                i18n_t("apps.videoface.subtitle", fallback="Se detendrá el escáner en segundo plano."),
                i18n_t("apps.videoface.btn_stop", fallback="Detener"),
                lambda: self._videoface_action("stop"),
            )
        else:
            self._videoface_action("start")

    def _get_vf_pending_assignments(self):
        groups = (self._vf_status.get("groups") or []) if isinstance(self._vf_status, dict) else []
        out = []
        for grp in groups:
            gno = int(grp.get("group_no") or 0)
            if gno <= 0:
                continue
            pname = str(self._vf_assign_inputs.get(gno, "") or "").strip()
            cnew = bool(self._vf_create_new.get(gno, False))
            if pname or cnew:
                out.append({"group_no": gno, "person_name": pname, "create_new": cnew})
        return out

    def _update_vf_bulk_controls(self):
        pending = self._get_vf_pending_assignments()
        cnt = len(pending)
        busy = self._vf_busy
        self._vf_btn_bulk_mode.set_sensitive(not busy)
        if self._vf_btn_bulk_mode.get_active():
            self._vf_btn_bulk_mode.set_label(i18n_t("apps.videoface.bulk_mode_exit", fallback="Salir de lote"))
        else:
            self._vf_btn_bulk_mode.set_label(i18n_t("apps.videoface.bulk_mode_btn", fallback="Nombrar varias"))
        apply_lbl = (
            i18n_t("apps.videoface.bulk_applying", params={"count": cnt}, fallback=f"Aplicando {cnt} caras…")
            if busy and cnt > 0
            else i18n_t("apps.videoface.bulk_apply_btn", params={"count": cnt}, fallback=f"Aplicar nombres ({cnt})")
        )
        self._vf_btn_bulk_apply.set_label(apply_lbl)
        self._vf_btn_bulk_apply.set_visible(cnt > 0)
        self._vf_btn_bulk_apply.set_sensitive((not busy) and cnt > 0)
        self._vf_btn_bulk_clear.set_visible(cnt > 0)
        if hasattr(self, "_vf_btn_fill_suggested") and self._vf_btn_fill_suggested is not None:
            fillable = self._get_vf_fillable_suggested()
            fcnt = len(fillable)
            self._vf_btn_fill_suggested.set_label(
                i18n_t(
                    "apps.videoface.bulk_fill_suggested",
                    params={"count": fcnt},
                    fallback=f"Rellenar sugeridos ({fcnt})",
                )
            )
            self._vf_btn_fill_suggested.set_visible(fcnt > 0)
            self._vf_btn_fill_suggested.set_sensitive((not busy) and fcnt > 0)
        self._vf_btn_bulk_clear.set_sensitive((not busy) and cnt > 0)
        for gno, badge in list(self._vf_group_ready_badges.items()):
            ready = bool(str(self._vf_assign_inputs.get(gno, "") or "").strip() or self._vf_create_new.get(gno, False))
            badge.set_visible(ready)
        if hasattr(self, "_vf_bulk_fill_btn") and self._vf_bulk_fill_btn is not None:
            scnt = len(self._vf_bulk_selected)
            self._vf_bulk_fill_btn.set_label(
                i18n_t("apps.videoface.bulk_fill_btn", params={"count": scnt}, fallback=f"Rellenar ({scnt})")
            )
            has_fill = bool(str(self._vf_bulk_fill_name or "").strip() or self._vf_bulk_fill_create_new)
            self._vf_bulk_fill_btn.set_sensitive((not busy) and scnt > 0 and has_fill)
        if hasattr(self, "_vf_bulk_sel_lbl") and self._vf_bulk_sel_lbl is not None:
            scnt = len(self._vf_bulk_selected)
            self._vf_bulk_sel_lbl.set_visible(scnt > 0)
            self._vf_bulk_sel_lbl.set_label(
                i18n_t("apps.videoface.bulk_selected_count", params={"count": scnt}, fallback=f"{scnt} seleccionadas")
            )
        if hasattr(self, "_vf_bulk_ready_lbl") and self._vf_bulk_ready_lbl is not None:
            self._vf_bulk_ready_lbl.set_label(
                i18n_t("apps.videoface.bulk_ready_count", params={"count": cnt}, fallback=f"{cnt} listas para aplicar")
            )
        if hasattr(self, "_vf_bulk_bottom_apply") and self._vf_bulk_bottom_apply is not None:
            self._vf_bulk_bottom_apply.set_label(apply_lbl)
            self._vf_bulk_bottom_apply.set_sensitive((not busy) and cnt > 0)
        if hasattr(self, "_vf_bulk_bottom_row") and self._vf_bulk_bottom_row is not None:
            groups_len = len((self._vf_status.get("groups") or []) if isinstance(self._vf_status, dict) else [])
            self._vf_bulk_bottom_row.set_visible(groups_len > 6 and cnt > 0)
        if hasattr(self, "_vf_bulk_bottom_lbl") and self._vf_bulk_bottom_lbl is not None:
            self._vf_bulk_bottom_lbl.set_label(
                i18n_t("apps.videoface.bulk_ready_count", params={"count": cnt}, fallback=f"{cnt} listas para aplicar")
            )

    def _on_vf_bulk_mode_toggled(self, btn):
        new_mode = bool(btn.get_active())
        if new_mode == self._vf_bulk_mode:
            return
        self._vf_bulk_mode = new_mode
        self._render_videoface(force_groups=True)

    def _get_vf_fillable_suggested(self):
        groups = (self._vf_status.get("groups") or []) if isinstance(self._vf_status, dict) else []
        out = []
        for grp in groups:
            gno = int(grp.get("group_no") or 0)
            if gno <= 0:
                continue
            cands = grp.get("suggested_candidates") or []
            top = cands[0] if cands else grp.get("suggested_person")
            if not isinstance(top, dict):
                continue
            if str(top.get("confidence") or "") not in ("high", "medium"):
                continue
            if str(self._vf_assign_inputs.get(gno, "")).strip() or bool(self._vf_create_new.get(gno, False)):
                continue
            pname = str(top.get("person_name") or "").strip()
            if pname:
                out.append((gno, pname))
        return out

    def _fill_vf_suggested(self):
        fillable = self._get_vf_fillable_suggested()
        if not fillable:
            return
        for gno, pname in fillable:
            self._vf_assign_inputs[gno] = pname
            self._vf_create_new[gno] = False
        self._vf_bulk_mode = True
        if hasattr(self, "_vf_btn_bulk_mode"):
            prev_active = bool(self._vf_btn_bulk_mode.get_active())
            self._vf_btn_bulk_mode.set_active(True)
            if not prev_active:
                self.on_toast(
                    i18n_t(
                        "apps.videoface.suggested_filled_toast",
                        params={"count": len(fillable)},
                        fallback=f"Se rellenaron {len(fillable)} caras con sugerencias de Immich. Revísalas antes de aplicar.",
                    )
                )
                return
        self.on_toast(
            i18n_t(
                "apps.videoface.suggested_filled_toast",
                params={"count": len(fillable)},
                fallback=f"Se rellenaron {len(fillable)} caras con sugerencias de Immich. Revísalas antes de aplicar.",
            )
        )
        self._render_videoface(force_groups=True)

    def _clear_vf_bulk_drafts(self):
        self._vf_assign_inputs = {}
        self._vf_create_new = {}
        self._vf_bulk_selected = set()
        self._render_videoface(force_groups=True)

    def _apply_vf_bulk_fill(self, forced_name=None):
        resolved = str(forced_name if forced_name is not None else self._vf_bulk_fill_name or "").strip()
        if not self._vf_bulk_selected or (not resolved and not self._vf_bulk_fill_create_new):
            return
        for gno in list(self._vf_bulk_selected):
            if resolved:
                self._vf_assign_inputs[gno] = resolved
            if self._vf_bulk_fill_create_new:
                self._vf_create_new[gno] = True
        self._vf_bulk_selected = set()
        self._vf_bulk_fill_name = ""
        self._vf_bulk_fill_create_new = False
        self._render_videoface(force_groups=True)

    def _apply_vf_bulk_assignments(self):
        assignments = self._get_vf_pending_assignments()
        if not assignments or self._vf_busy:
            return
        self._videoface_action("promote_batch", {"assignments": assignments})

    def _set_vf_buttons_sensitive(self, scanning=False, has_pending=False):
        busy = self._vf_busy
        self._vf_btn_toggle.set_sensitive(not busy)
        self._vf_btn_rst.set_sensitive(not busy)
        self._vf_btn_batch.set_sensitive((not busy) and (not scanning))
        self._vf_btn_commit.set_sensitive(not busy)
        self._vf_btn_commit.set_visible(has_pending)
        self._vf_btn_chk.set_sensitive(not busy)
        self._vf_btn_ref.set_sensitive(not self._vf_loading)
        self._update_vf_bulk_controls()

    def _videoface_action(self, action, extra=None):
        if self._vf_busy:
            return
        self._vf_busy = True
        self._set_vf_buttons_sensitive()
        payload = {"action": action}
        if isinstance(extra, dict):
            payload.update(extra)
        req_timeout = 300.0 if action == "promote_batch" else 20.0

        def _done(res):
            self._vf_busy = False
            body = _resp_body(res)
            if action == "promote_batch" and isinstance(body, dict):
                applied = body.get("applied_groups")
                if not isinstance(applied, list) and _is_http_ok(res):
                    applied = [a.get("group_no") for a in (payload.get("assignments") or []) if a.get("group_no")]
                for gno in (applied or []):
                    try:
                        gi = int(gno)
                    except Exception:
                        continue
                    self._vf_assign_inputs.pop(gi, None)
                    self._vf_create_new.pop(gi, None)
                    self._vf_bulk_selected.discard(gi)
                app_cnt = int(body.get("applied_count") or len(applied or []))
                fail_cnt = int(body.get("failed_count") or 0)
                if app_cnt > 0 and fail_cnt > 0:
                    self.on_toast(
                        i18n_t(
                            "apps.videoface.bulk_partial_warn",
                            params={"applied": app_cnt, "failed": fail_cnt},
                            fallback=f"Se aplicaron {app_cnt} grupo(s) y fallaron {fail_cnt}.",
                        )
                    )
                else:
                    self.on_toast(
                        _resp_msg(res, i18n_t("apps.videoface.action_ok", fallback="Acción completada"))
                        if _is_http_ok(res)
                        else _resp_msg(res, i18n_t("apps.videoface.action_error", fallback="Error"))
                    )
            else:
                self.on_toast(
                    _resp_msg(res, i18n_t("apps.videoface.action_ok", fallback="Acción completada"))
                    if _is_http_ok(res)
                    else _resp_msg(res, i18n_t("apps.videoface.action_error", fallback="Error"))
                )
            self.refresh_videoface_status()

        _run_bg(
            lambda: self.conn.api_post("/api/videoface/action", payload, timeout=req_timeout),
            _done,
        )

    def _open_videoface_group_modal(self, grp):
        gno = int(grp.get("group_no") or 0)
        if gno <= 0:
            return
        dlg = VideoFaceGroupDialog(
            parent_widget=self,
            conn=self.conn,
            group_no=gno,
            initial_group=grp,
            people=self._vf_status.get("people") or [],
            tex_cache=self._vf_tex_cache,
            assign_value=self._vf_assign_inputs.get(gno, ""),
            create_new=bool(self._vf_create_new.get(gno, False)),
            on_assigned=self.refresh_videoface_status,
            on_toast=self.on_toast,
        )
        dlg.present(self)

    def _render_videoface(self, metrics_vf=None, force_groups=False):
        st = self._vf_status if isinstance(self._vf_status, dict) and self._vf_status.get("ok") else {}
        st_sum = st.get("summary") or {}
        if isinstance(metrics_vf, dict) and metrics_vf:
            vf = dict(st_sum)
            vf.update(metrics_vf)
            if not vf.get("scan_progress") and st_sum.get("scan_progress"):
                vf["scan_progress"] = st_sum.get("scan_progress")
            if not vf.get("resource_usage") and st_sum.get("resource_usage"):
                vf["resource_usage"] = st_sum.get("resource_usage")
        else:
            vf = st_sum

        batch_now = bool(vf.get("batch_running"))
        if self._vf_prev_batch_running and not batch_now:
            self.refresh_videoface_status()
        self._vf_prev_batch_running = batch_now

        sp = vf.get("scan_progress") if isinstance(vf.get("scan_progress"), dict) else {}
        ru = vf.get("resource_usage") if isinstance(vf.get("resource_usage"), dict) else {}
        snaps_cnt = len(st.get("history_snapshots") or [])
        sig = (
            bool(vf.get("installed")),
            bool(vf.get("service_active")),
            batch_now,
            bool(vf.get("immich_online")),
            str(vf.get("model") or ""),
            int(vf.get("immich_face_jobs_pending") or 0),
            int(vf.get("scanned_videos") or 0),
            int(vf.get("written_faces") or 0),
            int(vf.get("unmatched_groups") or 0),
            int(vf.get("pending_writes") or 0),
            int(vf.get("total_runs") or 0),
            snaps_cnt,
            sp.get("processed_videos"),
            sp.get("remaining_videos"),
            sp.get("eta_sec"),
            sp.get("current_filename"),
            ru.get("cpu_pct"),
            ru.get("ram_mb"),
            ru.get("gpu_util_pct"),
            ru.get("vram_mb"),
            ru.get("tasks_count"),
        )
        if not force_groups and sig == self._vf_last_summary_sig:
            return
        self._vf_last_summary_sig = sig

        if not vf.get("installed"):
            self._vf_row_main.set_title(i18n_t("apps.videoface.not_installed", fallback="ImmichVideoFace no está instalado"))
            self._vf_row_main.set_subtitle("")
            self._vf_btn_box.set_visible(False)
            self._vf_prog_frame.set_visible(False)
            self.videoface_groups_grp.set_visible(False)
            self.videoface_tech_grp.set_visible(False)
            self._vf_groups_rendered = False
            return

        self._vf_btn_box.set_visible(True)
        self.videoface_groups_grp.set_visible(True)
        self.videoface_tech_grp.set_visible(True)

        active = bool(vf.get("service_active"))
        scanning = batch_now
        st_lbl = (
            i18n_t("apps.videoface.status_scanning", fallback="Escaneando lote")
            if scanning
            else (
                i18n_t("apps.videoface.status_active", fallback="Activo")
                if active
                else i18n_t("apps.videoface.status_inactive", fallback="Detenido")
            )
        )
        imm_lbl = (
            i18n_t("apps.videoface.immich_online", fallback="Immich conectado")
            if vf.get("immich_online")
            else i18n_t("apps.videoface.immich_offline", fallback="Immich desconectado")
        )
        model_lbl = str(vf.get("model") or "").strip()
        recalc_cnt = int(vf.get("immich_face_jobs_pending") or 0)
        title_parts = [st_lbl, imm_lbl]
        if model_lbl:
            title_parts.append(
                f"{model_lbl} · {vf.get('max_long_edge', 1920)}px · {vf.get('min_fps', 15)} fps · det {vf.get('det_size', 1280)}"
            )
        if recalc_cnt > 0:
            title_parts.append(
                i18n_t("apps.videoface.immich_recalculating", params={"count": recalc_cnt}, fallback=f"Recalculando fotos ({recalc_cnt})")
            )

        self._vf_row_main.set_title(" · ".join(title_parts))
        self._vf_row_main.set_subtitle(
            f"{i18n_t('apps.videoface.kpi_scanned', fallback='Vídeos')}: {vf.get('scanned_videos', 0)} · "
            f"{i18n_t('apps.videoface.kpi_faces', fallback='Caras')}: {vf.get('written_faces', 0)} · "
            f"{i18n_t('apps.videoface.kpi_groups', fallback='Grupos')}: {vf.get('unmatched_groups', 0)} · "
            f"{i18n_t('apps.videoface.kpi_runs', fallback='Runs')}: {vf.get('total_runs', 0)} · "
            f"SQLite: {snaps_cnt}"
        )

        self._vf_toggle_action = "stop" if active else "start"
        self._vf_btn_toggle.set_label(
            i18n_t("apps.videoface.btn_stop", fallback="Detener") if active else i18n_t("apps.videoface.btn_start", fallback="Iniciar")
        )
        if active:
            self._vf_btn_toggle.remove_css_class("suggested-action")
            self._vf_btn_toggle.add_css_class("destructive-action")
        else:
            self._vf_btn_toggle.remove_css_class("destructive-action")
            self._vf_btn_toggle.add_css_class("suggested-action")
        has_pending = int(vf.get("pending_writes") or 0) > 0
        self._set_vf_buttons_sensitive(scanning=scanning, has_pending=has_pending)

        # Actualizar tarjeta persistente de progreso + consumo de recursos
        if sp or ru:
            self._vf_prog_frame.set_visible(True)
            tot_v = sp.get("total_videos")
            proc_v = sp.get("processed_videos", vf.get("scanned_videos", 0))
            rem_v = sp.get("remaining_videos")
            fail_v = int(sp.get("failed_videos") or vf.get("failed_videos") or 0)
            pct_v = sp.get("progress_pct")

            if rem_v == 0 and tot_v is not None:
                p_state = i18n_t("apps.videoface.progress_state_done", fallback="Biblioteca al día")
            elif sp.get("active"):
                p_state = i18n_t("apps.videoface.progress_state_scanning", fallback="Escaneando vídeos")
            else:
                p_state = i18n_t("apps.videoface.progress_state_paused", fallback="Pendiente de escanear")
            self._vf_prog_state_lbl.set_text(p_state)

            mode_raw = str(sp.get("mode") or "")
            mode_txt = (
                i18n_t("apps.videoface.progress_mode_batch", fallback="Lote manual")
                if mode_raw == "batch"
                else (i18n_t("apps.videoface.progress_mode_daemon", fallback="Servicio automático") if mode_raw == "daemon" else "")
            )
            self._vf_prog_mode_lbl.set_text(mode_txt)

            cur_fn = str(sp.get("current_filename") or "").strip()
            if cur_fn:
                self._vf_prog_file_lbl.set_text(
                    i18n_t("apps.videoface.progress_current_file", params={"name": cur_fn}, fallback=f"Analizando: {cur_fn}")
                )
                self._vf_prog_file_lbl.set_visible(True)
            else:
                self._vf_prog_file_lbl.set_visible(False)

            if pct_v is not None:
                frac = max(0.0, min(1.0, _safe_finite_float(pct_v, 0.0) / 100.0))
                self._vf_prog_bar.set_fraction(frac)
                self._vf_prog_bar.set_text(f"{_safe_finite_float(pct_v, 0.0):.1f}%")
                self._vf_prog_bar.set_visible(True)
            else:
                self._vf_prog_bar.set_visible(False)

            self._vf_val_done.set_text(f"{proc_v} / {tot_v}" if tot_v is not None else str(proc_v))
            if fail_v > 0:
                self._vf_sub_done.set_text(i18n_t("apps.videoface.progress_failed_sub", params={"count": fail_v}, fallback=f"{fail_v} con error"))
                self._vf_sub_done.set_visible(True)
            else:
                self._vf_sub_done.set_visible(False)
            self._vf_val_rem.set_text(str(rem_v) if rem_v is not None else "—")
            elap = _safe_finite_float(sp.get("elapsed_sec"), 0.0)
            self._vf_val_elap.set_text(_fmt_vf_elapsed(elap) if (sp.get("active") or elap > 0) else "—")

            eta_sec = sp.get("eta_sec")
            if rem_v == 0 and tot_v is not None:
                eta_txt = i18n_t("apps.videoface.progress_eta_done", fallback="Completado")
            elif eta_sec is not None and _safe_finite_float(eta_sec, 0.0) > 0:
                eta_txt = _fmt_vf_elapsed(eta_sec)
            else:
                eta_txt = i18n_t("apps.videoface.progress_eta_calculating", fallback="Calculando…")
            self._vf_val_eta.set_text(eta_txt)

            vpm = sp.get("videos_per_min")
            spv = sp.get("sec_per_video")
            fps = sp.get("frames_per_sec")
            if vpm is not None and _safe_finite_float(vpm, 0.0) >= 1.0:
                spd_txt = i18n_t("apps.videoface.progress_speed_vpm", params={"val": f"{_safe_finite_float(vpm):.1f}"}, fallback=f"{_safe_finite_float(vpm):.1f} víd/min")
            elif spv is not None and _safe_finite_float(spv, 0.0) > 0:
                spd_txt = i18n_t("apps.videoface.progress_speed_spv", params={"val": f"{_safe_finite_float(spv):.1f}"}, fallback=f"{_safe_finite_float(spv):.1f} s/vídeo")
            elif vpm is not None and _safe_finite_float(vpm, 0.0) > 0:
                spd_txt = i18n_t("apps.videoface.progress_speed_vpm", params={"val": f"{_safe_finite_float(vpm):.2f}"}, fallback=f"{_safe_finite_float(vpm):.2f} víd/min")
            else:
                spd_txt = "—"
            self._vf_val_spd.set_text(spd_txt)
            if fps is not None and _safe_finite_float(fps, 0.0) > 0:
                self._vf_sub_spd.set_text(f"{_safe_finite_float(fps):.1f} fps")
                self._vf_sub_spd.set_visible(True)
            else:
                self._vf_sub_spd.set_visible(False)

            if ru:
                self._vf_res_sep.set_visible(True)
                self._vf_res_box.set_visible(True)
                res_active = bool(ru.get("active"))
                if res_active:
                    self._vf_res_tasks_lbl.set_text(
                        i18n_t(
                            "apps.videoface.res_tasks",
                            params={"procs": int(ru.get("pids_count") or 0), "tasks": int(ru.get("tasks_count") or 0)},
                            fallback=f"{int(ru.get('pids_count') or 0)} proc · {int(ru.get('tasks_count') or 0)} hilos",
                        )
                    )
                else:
                    self._vf_res_tasks_lbl.set_text(i18n_t("apps.videoface.res_idle", fallback="Sin consumo activo"))

                cpu_raw = _safe_finite_float(ru.get("cpu_pct"), 0.0)
                cpu_norm = _safe_finite_float(ru.get("cpu_norm_pct"), 0.0)
                self._vf_res_cpu_val.set_text(f"{cpu_norm:.1f}%")
                self._vf_res_cpu_bar.set_fraction(max(0.0, min(1.0, cpu_norm / 100.0)))
                self._vf_res_cpu_sub.set_text(
                    i18n_t("apps.videoface.res_of_host", params={"raw": f"{cpu_raw:.0f}"}, fallback=f"{cpu_raw:.0f}% núcleos")
                )

                ram_mb = _safe_finite_float(ru.get("ram_mb"), 0.0)
                ram_lim = ru.get("ram_limit_mb") or ru.get("ram_total_mb")
                ram_pct = _safe_finite_float(ru.get("ram_pct"), 0.0)
                self._vf_res_ram_val.set_text(_fmt_vf_mem_mb(ram_mb))
                self._vf_res_ram_bar.set_fraction(max(0.0, min(1.0, ram_pct / 100.0)))
                self._vf_res_ram_sub.set_text(
                    f"/ {_fmt_vf_mem_mb(ram_lim)} ({ram_pct:.0f}%)" if ram_lim else f"{ram_pct:.0f}%"
                )

                gpu_av = bool(ru.get("gpu_available") or ru.get("gpu_util_pct") is not None)
                self._vf_tile_gpu.set_visible(gpu_av)
                self._vf_tile_vram.set_visible(gpu_av)
                if gpu_av:
                    g_u = _safe_finite_float(ru.get("gpu_util_pct"), 0.0)
                    g_m = ru.get("gpu_mem_util_pct")
                    self._vf_res_gpu_val.set_text(f"{g_u:.0f}%")
                    self._vf_res_gpu_bar.set_fraction(max(0.0, min(1.0, g_u / 100.0)))
                    self._vf_res_gpu_sub.set_text(f"MEM {_safe_finite_float(g_m):.0f}%" if g_m is not None else "CUDA")

                    vr_mb = _safe_finite_float(ru.get("vram_mb"), 0.0)
                    vr_tot = ru.get("vram_total_mb")
                    vr_pct = _safe_finite_float(ru.get("vram_pct"), 0.0)
                    self._vf_res_vram_val.set_text(_fmt_vf_mem_mb(vr_mb))
                    self._vf_res_vram_bar.set_fraction(max(0.0, min(1.0, vr_pct / 100.0)))
                    self._vf_res_vram_sub.set_text(
                        f"/ {_fmt_vf_mem_mb(vr_tot)} ({vr_pct:.0f}%)" if vr_tot else f"{vr_pct:.0f}%"
                    )
            else:
                self._vf_res_sep.set_visible(False)
                self._vf_res_box.set_visible(False)
        else:
            self._vf_prog_frame.set_visible(False)

        if not force_groups and self._vf_groups_rendered:
            return
        self._vf_groups_rendered = bool(st)
        _clear_list_box(self.videoface_groups_list)
        _clear_list_box(self.videoface_tech_list)

        # Grupos faciales pendientes completos con nombrado masivo por lote
        self._vf_group_ready_badges = {}
        self._vf_bulk_fill_btn = None
        self._vf_bulk_sel_lbl = None
        self._vf_bulk_ready_lbl = None
        self._vf_bulk_bottom_apply = None
        self._vf_bulk_bottom_row = None
        self._vf_bulk_bottom_lbl = None

        groups = st.get("groups") or []
        people = st.get("people") or []
        self.videoface_groups_grp.set_title(
            f"{i18n_t('apps.videoface.groups_title', fallback='Grupos faciales pendientes de asignar')} ({len(groups)})"
        )
        if not groups:
            self.videoface_groups_list.append(
                Adw.ActionRow(title=i18n_t("apps.videoface.groups_empty", fallback="No hay grupos desconocidos pendientes de revisión."))
            )
        else:
            if self._vf_bulk_mode:
                bulk_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
                bulk_card.set_margin_top(10)
                bulk_card.set_margin_bottom(10)
                bulk_card.set_margin_start(12)
                bulk_card.set_margin_end(12)

                hint_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                lbl_hint = Gtk.Label(
                    label=i18n_t("apps.videoface.bulk_hint", fallback="Escribe nombres en varias caras o marca varias iguales para rellenarlas juntas y aplícalas de una vez."),
                    xalign=0,
                )
                lbl_hint.add_css_class("caption")
                lbl_hint.set_wrap(True)
                lbl_hint.set_hexpand(True)
                hint_row.append(lbl_hint)

                self._vf_bulk_sel_lbl = Gtk.Label(xalign=1)
                self._vf_bulk_sel_lbl.add_css_class("caption")
                hint_row.append(self._vf_bulk_sel_lbl)

                self._vf_bulk_ready_lbl = Gtk.Label(xalign=1)
                self._vf_bulk_ready_lbl.add_css_class("caption")
                self._vf_bulk_ready_lbl.add_css_class("accent")
                hint_row.append(self._vf_bulk_ready_lbl)
                bulk_card.append(hint_row)

                fill_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                ac_fill = ImmichPersonAutocompleteBox(
                    conn=self.conn,
                    people=people,
                    tex_cache=self._vf_tex_cache,
                    initial_value=str(self._vf_bulk_fill_name or ""),
                    on_change=lambda v: (
                        setattr(self, "_vf_bulk_fill_name", v),
                        self._update_vf_bulk_controls(),
                    ),
                    on_submit=lambda nm: self._apply_vf_bulk_fill(nm),
                )
                ac_fill.entry.set_placeholder_text(
                    i18n_t("apps.videoface.bulk_fill_placeholder", fallback="Nombre para las caras seleccionadas...")
                )
                chk_fill_new = Gtk.CheckButton(
                    label=i18n_t("apps.videoface.create_new_person", fallback="Crear nueva si no existe")
                )
                chk_fill_new.set_active(bool(self._vf_bulk_fill_create_new))
                chk_fill_new.set_valign(Gtk.Align.START)
                chk_fill_new.connect(
                    "toggled",
                    lambda cb: (
                        setattr(self, "_vf_bulk_fill_create_new", cb.get_active()),
                        self._update_vf_bulk_controls(),
                    ),
                )
                self._vf_bulk_fill_btn = Gtk.Button(
                    label=i18n_t("apps.videoface.bulk_fill_btn", params={"count": len(self._vf_bulk_selected)}, fallback=f"Rellenar ({len(self._vf_bulk_selected)})")
                )
                self._vf_bulk_fill_btn.set_valign(Gtk.Align.START)
                self._vf_bulk_fill_btn.connect("clicked", lambda _b, a=ac_fill: self._apply_vf_bulk_fill(a.get_resolved_text()))
                fill_row.append(ac_fill)
                fill_row.append(chk_fill_new)
                fill_row.append(self._vf_bulk_fill_btn)
                bulk_card.append(fill_row)

                row_bulk = Gtk.ListBoxRow()
                row_bulk.set_child(bulk_card)
                self.videoface_groups_list.append(row_bulk)

            for grp in groups:
                gno = int(grp.get("group_no") or 0)
                cid = int(grp.get("cluster_id") or 0)
                dist_txt = f" · dist {float(grp['best_distance']):.3f}" if grp.get("best_distance") is not None else ""

                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
                card.set_margin_top(8)
                card.set_margin_bottom(8)
                card.set_margin_start(10)
                card.set_margin_end(10)

                hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                pic = _vf_make_async_picture(
                    self.conn,
                    f"/api/videoface/crop?cluster_id={cid}" if grp.get("has_crop") and cid > 0 else "",
                    64,
                    64,
                    self._vf_tex_cache,
                )
                btn_pic = Gtk.Button()
                btn_pic.set_child(pic)
                btn_pic.set_tooltip_text(i18n_t("apps.videoface.group_inspect_hint", fallback="Ver vídeos y caras agrupadas"))
                btn_pic.connect("clicked", lambda _b, g=grp: self._open_videoface_group_modal(g))
                hdr_row.append(btn_pic)

                info_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                info_col.set_hexpand(True)

                title_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                lbl_g = Gtk.Label(
                    label=f"{i18n_t('apps.videoface.group_label', params={'n': gno}, fallback=f'Grupo #{gno}')}{dist_txt}",
                    xalign=0,
                )
                lbl_g.add_css_class("heading")
                lbl_g.set_hexpand(True)
                title_row.append(lbl_g)

                lbl_ready = Gtk.Label(label=i18n_t("apps.videoface.bulk_ready_badge", fallback="Lista"))
                lbl_ready.add_css_class("caption")
                lbl_ready.add_css_class("accent")
                title_row.append(lbl_ready)
                self._vf_group_ready_badges[gno] = lbl_ready

                if self._vf_bulk_mode:
                    chk_sel = Gtk.CheckButton()
                    chk_sel.set_active(gno in self._vf_bulk_selected)
                    chk_sel.set_tooltip_text(i18n_t("apps.videoface.bulk_select_card", fallback="Seleccionar cara"))
                    chk_sel.connect(
                        "toggled",
                        lambda cb, n=gno: (
                            self._vf_bulk_selected.add(n) if cb.get_active() else self._vf_bulk_selected.discard(n),
                            self._update_vf_bulk_controls(),
                        ),
                    )
                    title_row.append(chk_sel)

                info_col.append(title_row)

                btn_inspect = Gtk.Button(
                    label=i18n_t(
                        "apps.videoface.group_stats",
                        params={"videos": grp.get("videos_count", 0), "obs": grp.get("observations", 0)},
                        fallback=f"{grp.get('videos_count', 0)} vídeos · {grp.get('observations', 0)} apariciones",
                    )
                )
                btn_inspect.set_halign(Gtk.Align.START)
                btn_inspect.set_tooltip_text(i18n_t("apps.videoface.group_inspect_hint", fallback="Ver vídeos y caras agrupadas"))
                btn_inspect.connect("clicked", lambda _b, g=grp: self._open_videoface_group_modal(g))
                info_col.append(btn_inspect)
                hdr_row.append(info_col)
                card.append(hdr_row)

                assign_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                chk = Gtk.CheckButton(label=i18n_t("apps.videoface.create_new_person", fallback="Crear nueva si no existe"))
                chk.set_active(bool(self._vf_create_new.get(gno, False)))
                chk.set_valign(Gtk.Align.START)
                chk.connect(
                    "toggled",
                    lambda cb, n=gno: (
                        self._vf_create_new.__setitem__(n, cb.get_active()),
                        self._update_vf_bulk_controls(),
                    ),
                )

                ac_box = ImmichPersonAutocompleteBox(
                    conn=self.conn,
                    people=people,
                    tex_cache=self._vf_tex_cache,
                    initial_value=str(self._vf_assign_inputs.get(gno, "")),
                    on_change=lambda val, n=gno: (
                        self._vf_assign_inputs.__setitem__(n, val),
                        self._update_vf_bulk_controls(),
                    ),
                    on_submit=lambda nm, n=gno, c=chk: (
                        (
                            self._vf_assign_inputs.__setitem__(n, nm),
                            self._update_vf_bulk_controls(),
                        )
                        if self._vf_bulk_mode
                        else (
                            self._videoface_action(
                                "promote",
                                {"group_no": n, "person_name": nm, "create_new": c.get_active()},
                            )
                            if (nm or c.get_active())
                            else None
                        )
                    ),
                )

                assign_row.append(ac_box)
                assign_row.append(chk)
                if not self._vf_bulk_mode:
                    btn_asg = Gtk.Button(label=i18n_t("apps.videoface.btn_assign", fallback="Asignar"))
                    btn_asg.add_css_class("suggested-action")
                    btn_asg.set_valign(Gtk.Align.START)
                    btn_asg.connect(
                        "clicked",
                        lambda _b, n=gno, a=ac_box, c=chk: (
                            lambda nm: self._videoface_action(
                                "promote",
                                {"group_no": n, "person_name": nm, "create_new": c.get_active()},
                            ) if (nm or c.get_active()) else None
                        )(a.get_resolved_text()),
                    )
                    assign_row.append(btn_asg)

                sugg_cands = grp.get("suggested_candidates") or []
                if sugg_cands:
                    sugg_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                    for s_idx, cand in enumerate(sugg_cands):
                        cname = str(cand.get("person_name") or "").strip()
                        cpct = int(cand.get("similarity_pct") or 0)
                        conf = str(cand.get("confidence") or "low")
                        if not cname:
                            continue
                        lbl_txt = (
                            i18n_t(
                                "apps.videoface.suggested_label",
                                params={"name": cname, "pct": cpct},
                                fallback=f"Sugerido: {cname} ({cpct}%)",
                            )
                            if s_idx == 0
                            else f"{cname} · {cpct}%"
                        )
                        btn_s = Gtk.Button(label=lbl_txt)
                        btn_s.set_tooltip_text(
                            i18n_t("apps.videoface.suggested_hint", fallback="Pulsa para rellenar este nombre")
                        )
                        if conf == "high":
                            btn_s.add_css_class("suggested-action")
                        elif conf == "medium":
                            btn_s.add_css_class("accent")
                        btn_s.connect(
                            "clicked",
                            lambda _b, n=cname, a=ac_box, c=chk: (
                                a.set_value(n),
                                c.set_active(False),
                            ),
                        )
                        sugg_row.append(btn_s)
                    card.append(sugg_row)

                card.append(assign_row)

                row_g = Gtk.ListBoxRow()
                row_g.set_child(card)
                self.videoface_groups_list.append(row_g)

            if len(groups) > 6:
                bottom_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                bottom_box.set_margin_top(10)
                bottom_box.set_margin_bottom(10)
                bottom_box.set_margin_start(12)
                bottom_box.set_margin_end(12)
                self._vf_bulk_bottom_lbl = Gtk.Label(xalign=0)
                self._vf_bulk_bottom_lbl.add_css_class("caption")
                self._vf_bulk_bottom_lbl.add_css_class("accent")
                self._vf_bulk_bottom_lbl.set_hexpand(True)
                btn_bot_clr = Gtk.Button(label=i18n_t("apps.videoface.bulk_clear_btn", fallback="Limpiar"))
                btn_bot_clr.connect("clicked", lambda _b: self._clear_vf_bulk_drafts())
                self._vf_bulk_bottom_apply = Gtk.Button(
                    label=i18n_t("apps.videoface.bulk_apply_btn", params={"count": 0}, fallback="Aplicar nombres (0)")
                )
                self._vf_bulk_bottom_apply.add_css_class("suggested-action")
                self._vf_bulk_bottom_apply.connect("clicked", lambda _b: self._apply_vf_bulk_assignments())
                bottom_box.append(self._vf_bulk_bottom_lbl)
                bottom_box.append(btn_bot_clr)
                bottom_box.append(self._vf_bulk_bottom_apply)
                self._vf_bulk_bottom_row = Gtk.ListBoxRow()
                self._vf_bulk_bottom_row.set_child(bottom_box)
                self.videoface_groups_list.append(self._vf_bulk_bottom_row)

        self._update_vf_bulk_controls()

        # Desglose técnico: ejecuciones con Deshacer + logs en vivo
        runs = st.get("runs") or []
        exp_runs = Adw.ExpanderRow(
            title=f"{i18n_t('apps.videoface.runs_title', fallback='Últimas ejecuciones')} ({len(runs)})",
            subtitle=i18n_t("apps.videoface.history_saved_sql", params={"count": snaps_cnt}, fallback=f"Historial SQLite: {snaps_cnt}"),
        )
        for r in runs[:8]:
            rid = int(r.get("id") or 0)
            rmode = str(r.get("mode") or "")
            row_r = Adw.ActionRow(title=f"#{rid} · {rmode}", subtitle=str(r.get("notes") or ""))
            if rmode in ("commit", "promote"):
                btn_undo = Gtk.Button(label=i18n_t("apps.videoface.btn_undo", fallback="Deshacer"))
                btn_undo.add_css_class("destructive-action")
                btn_undo.set_valign(Gtk.Align.CENTER)
                btn_undo.connect(
                    "clicked",
                    lambda _b, x=rid: _confirm_action(
                        self,
                        f"{i18n_t('apps.videoface.btn_undo', fallback='Deshacer')} #{x}",
                        i18n_t("apps.videoface.delete_confirm_body", params={"count": 1, "group": x}, fallback="Se revertirán las caras aplicadas de esta ejecución."),
                        i18n_t("apps.videoface.btn_undo", fallback="Deshacer"),
                        lambda r_id=x: self._videoface_action("undo", {"run_id": r_id}),
                    ),
                )
                row_r.add_suffix(btn_undo)
            exp_runs.add_row(row_r)
        self.videoface_tech_list.append(exp_runs)

        logs = st.get("logs") or []
        exp_logs = Adw.ExpanderRow(
            title=i18n_t("apps.videoface.logs_title", fallback="Registro en vivo"),
            subtitle=str(vf.get("last_log_line") or i18n_t("apps.videoface.logs_empty", fallback="Sin líneas disponibles")),
        )
        if logs:
            lbl_log = Gtk.Label(label="\n".join(logs[-25:]), xalign=0)
            lbl_log.set_selectable(True)
            lbl_log.set_wrap(True)
            lbl_log.add_css_class("monospace")
            lbl_log.set_margin_top(6)
            lbl_log.set_margin_bottom(6)
            lbl_log.set_margin_start(10)
            lbl_log.set_margin_end(10)
            row_l = Gtk.ListBoxRow()
            row_l.set_child(lbl_log)
            exp_logs.add_row(row_l)
        self.videoface_tech_list.append(exp_logs)

    def refresh_dubbing_status(self):
        if self._dub_loading:
            return
        self._dub_loading = True
        self._dub_btn_ref.set_sensitive(False)

        def _req():
            qs = urllib.parse.urlencode({
                "status": self._dub_filter,
                "q": self._dub_search,
                "limit": 120,
                "offset": 0,
            })
            d, code = self.conn.api_get(f"/api/dubbing/status?{qs}", timeout=12.0)
            return d if code == 200 and isinstance(d, dict) and d.get("ok") else None

        def _done(res):
            self._dub_loading = False
            self._dub_btn_ref.set_sensitive(True)
            if res:
                self._dub_status = res
                self._render_dubbing(force_list=True)

        _run_bg(_req, _done)

    def _on_dub_filter_toggled(self, btn, fid):
        if not btn.get_active():
            if self._dub_filter == fid:
                btn.set_active(True)
            return
        if self._dub_filter == fid:
            return
        self._dub_filter = fid
        for k, b in self._dub_flt_btns.items():
            if k != fid and b.get_active():
                b.set_active(False)
        self.refresh_dubbing_status()

    def _on_dub_search_changed(self, entry):
        self._dub_search = entry.get_text().strip()
        self.refresh_dubbing_status()

    def _on_dub_toggle_clicked(self):
        act = self._dub_toggle_act
        if act == "stop":
            _confirm_action(
                self,
                i18n_t("apps.dubbing.btn_stop", fallback="Detener doblaje"),
                i18n_t("apps.dubbing.subtitle", fallback="Se detendrá el motor de doblaje IA."),
                i18n_t("apps.dubbing.btn_stop", fallback="Detener"),
                lambda: self._dubbing_action("stop"),
            )
        else:
            self._dubbing_action("start")

    def _dubbing_action(self, action, extra=None):
        if self._dub_busy:
            return
        self._dub_busy = True
        self._set_dub_buttons_sensitive()
        payload = {"action": action}
        if isinstance(extra, dict):
            payload.update(extra)

        def _done(res):
            self._dub_busy = False
            self.on_toast(
                _resp_msg(res, i18n_t("apps.videoface.action_ok", fallback="Acción completada"))
                if _is_http_ok(res)
                else _resp_msg(res, i18n_t("apps.videoface.action_error", fallback="Error"))
            )
            self.refresh_dubbing_status()

        _run_bg(
            lambda: self.conn.api_post("/api/dubbing/action", payload, timeout=30.0),
            _done,
        )

    def _set_dub_buttons_sensitive(self, batch_running=False):
        busy = self._dub_busy
        self._dub_btn_toggle.set_sensitive(not busy)
        self._dub_btn_rst.set_sensitive(not busy)
        self._dub_btn_batch.set_sensitive((not busy) and (not batch_running))
        self._dub_btn_scan.set_sensitive(not busy)
        self._dub_btn_ollama.set_sensitive(not busy)
        self._dub_btn_ref.set_sensitive(not self._dub_loading)

    def _open_dubbing_modal(self, v):
        dlg = VideoDubbingDialog(
            parent_widget=self,
            conn=self.conn,
            video_item=v,
            tex_cache=self._vf_tex_cache,
            on_updated=self.refresh_dubbing_status,
            on_toast=self.on_toast,
        )
        dlg.present(self)

    def _render_dubbing(self, metrics_dub=None, force_list=False):
        st = self._dub_status if isinstance(self._dub_status, dict) and self._dub_status.get("ok") else {}
        st_sum = st.get("summary") or {}
        if isinstance(metrics_dub, dict) and metrics_dub:
            dub = dict(st_sum)
            dub.update(metrics_dub)
            if not dub.get("scan_progress") and st_sum.get("scan_progress"):
                dub["scan_progress"] = st_sum.get("scan_progress")
            if not dub.get("resource_usage") and st_sum.get("resource_usage"):
                dub["resource_usage"] = st_sum.get("resource_usage")
        else:
            dub = st_sum

        batch_now = bool(dub.get("batch_running"))
        if self._dub_prev_batch_running and not batch_now:
            self.refresh_dubbing_status()
        self._dub_prev_batch_running = batch_now

        sp = dub.get("scan_progress") if isinstance(dub.get("scan_progress"), dict) else {}
        ru = dub.get("resource_usage") if isinstance(dub.get("resource_usage"), dict) else {}
        sig = (
            bool(dub.get("installed")),
            bool(dub.get("service_active")),
            batch_now,
            bool(dub.get("ollama_online")),
            dub.get("dubbed_videos"),
            dub.get("pending_videos"),
            dub.get("error_videos"),
            sp.get("current_filename"),
            ru.get("cpu_pct"),
            ru.get("ram_mb"),
            ru.get("gpu_util_pct"),
            ru.get("vram_mb"),
        )
        if not force_list and sig == self._dub_last_sig:
            return
        self._dub_last_sig = sig

        if not dub.get("installed"):
            self._dub_row_main.set_title(i18n_t("apps.dubbing.not_installed", fallback="ImmichDubbing no está instalado"))
            self._dub_row_main.set_subtitle("")
            self._dub_btn_box.set_visible(False)
            self._dub_prog_frame.set_visible(False)
            self.dubbing_videos_grp.set_visible(False)
            self.dubbing_tech_grp.set_visible(False)
            return

        self._dub_btn_box.set_visible(True)
        self.dubbing_videos_grp.set_visible(True)
        self.dubbing_tech_grp.set_visible(True)

        svc_on = bool(dub.get("service_active"))
        oll_on = bool(dub.get("ollama_online"))
        st_lbl = (
            i18n_t("apps.dubbing.status_redubbing", fallback="Re-doblando IA…")
            if (batch_now and dub.get("batch_mode") == "redub")
            else (
                i18n_t("apps.dubbing.status_batch", fallback="Doblado por lote")
                if batch_now
                else (
                    i18n_t("apps.dubbing.status_active", fallback="Activo")
                    if svc_on
                    else i18n_t("apps.dubbing.status_inactive", fallback="Detenido")
                )
            )
        )
        oll_lbl = i18n_t("apps.dubbing.ollama_online" if oll_on else "apps.dubbing.ollama_offline", fallback=("Ollama conectado" if oll_on else "Ollama detenido"))
        self._dub_row_main.set_title(f"{st_lbl} · {oll_lbl}")
        self._dub_row_main.set_subtitle(
            f"Whisper ({dub.get('whisper_model') or 'base'}) + {dub.get('ollama_model') or 'qwen2.5:3b'} + XTTS-v2 · "
            f"Doblados: {dub.get('dubbed_videos', 0)} · Pendientes: {dub.get('pending_videos', 0)}"
        )

        self._dub_toggle_act = "stop" if svc_on else "start"
        self._dub_btn_toggle.set_label(
            i18n_t("apps.dubbing.btn_stop" if svc_on else "apps.dubbing.btn_start", fallback=("Detener doblaje" if svc_on else "Iniciar doblaje"))
        )
        self._dub_btn_ollama.set_visible(not oll_on)
        self._set_dub_buttons_sensitive(batch_running=batch_now)

        if sp or ru:
            self._dub_prog_frame.set_visible(True)
            pct = float(sp.get("progress_pct") or 0.0)
            self._dub_pbar.set_fraction(max(0.0, min(1.0, pct / 100.0)))
            self._dub_lbl_prog_pct.set_label(f"{pct:.1f}%")
            cur_f = str(sp.get("current_filename") or "")
            self._dub_lbl_cur_file.set_visible(bool(cur_f))
            if cur_f:
                self._dub_lbl_cur_file.set_label(f"Procesando: {cur_f}")
            el_s = (
                _fmt_vf_elapsed(_safe_finite_float(sp.get("elapsed_sec"), 0.0))
                if (sp.get("active") or _safe_finite_float(sp.get("elapsed_sec"), 0.0) > 0.0)
                else "—"
            )
            eta_raw = sp.get("eta_sec")
            eta_s = (
                _fmt_vf_elapsed(_safe_finite_float(eta_raw, 0.0))
                if eta_raw is not None and _safe_finite_float(eta_raw, 0.0) > 0.0
                else ("Completado" if int(dub.get("pending_videos") or 0) == 0 else "—")
            )
            spd_s = f"{sp['videos_per_hour']} víd/h" if sp.get("videos_per_hour") else (f"{sp['sec_per_video']} s/v" if sp.get("sec_per_video") else "—")
            self._dub_lbl_kpis.set_label(
                f"Doblados: {dub.get('dubbed_videos', 0)} · Pendientes: {dub.get('pending_videos', 0)} · "
                f"Omitidos: {dub.get('skipped_videos', 0)} · Errores: {dub.get('error_videos', 0)} · "
                f"Tiempo: {el_s} · ETA: {eta_s} · Vel: {spd_s}"
            )
            if ru:
                self._dub_res_box.set_visible(True)
                cpu_norm = _safe_finite_float(ru.get("cpu_norm_pct"), 0.0)
                cpu_raw = _safe_finite_float(ru.get("cpu_pct"), 0.0)
                self._dub_res_cpu_val.set_text(f"{cpu_norm:.1f}%")
                self._dub_res_cpu_bar.set_fraction(max(0.0, min(1.0, cpu_norm / 100.0)))
                self._dub_res_cpu_sub.set_text(f"{cpu_raw:.0f}% núcleos")

                ram_mb = _safe_finite_float(ru.get("ram_mb"), 0.0)
                ram_lim = ru.get("ram_limit_mb") or ru.get("ram_total_mb")
                ram_pct = _safe_finite_float(ru.get("ram_pct"), 0.0)
                self._dub_res_ram_val.set_text(_fmt_vf_mem_mb(ram_mb))
                self._dub_res_ram_bar.set_fraction(max(0.0, min(1.0, ram_pct / 100.0)))
                self._dub_res_ram_sub.set_text(
                    f"/ {_fmt_vf_mem_mb(ram_lim)} ({ram_pct:.0f}%)" if ram_lim else f"{ram_pct:.0f}%"
                )

                g_avail = bool(ru.get("gpu_available") or ru.get("gpu_util_pct") is not None)
                self._dub_tile_gpu.set_visible(g_avail)
                self._dub_tile_vram.set_visible(g_avail)
                if g_avail:
                    gp = _safe_finite_float(ru.get("gpu_util_pct"), 0.0)
                    vp = _safe_finite_float(ru.get("vram_pct"), 0.0)
                    vr_mb = _safe_finite_float(ru.get("vram_mb"), 0.0)
                    vr_tot = ru.get("vram_total_mb")
                    self._dub_res_gpu_val.set_text(f"{gp:.0f}%")
                    self._dub_res_gpu_bar.set_fraction(max(0.0, min(1.0, gp / 100.0)))
                    self._dub_res_gpu_sub.set_text("CUDA" if gp > 0 else "CPU")
                    self._dub_res_vram_val.set_text(_fmt_vf_mem_mb(vr_mb))
                    self._dub_res_vram_bar.set_fraction(max(0.0, min(1.0, vp / 100.0)))
                    self._dub_res_vram_sub.set_text(
                        f"/ {_fmt_vf_mem_mb(vr_tot)} ({vp:.0f}%)" if vr_tot else f"{vp:.0f}%"
                    )
            else:
                self._dub_res_box.set_visible(False)
        else:
            self._dub_prog_frame.set_visible(False)

        if not force_list and self._dub_list_rendered:
            return
        self._dub_list_rendered = bool(st)
        _clear_list_box(self.dubbing_videos_list)
        _clear_list_box(self.dubbing_tech_list)

        videos = st.get("videos") or []
        self.dubbing_videos_grp.set_title(
            f"{i18n_t('apps.dubbing.videos_title', fallback='Biblioteca de vídeos traducidos y cola')} ({st.get('total_filtered', len(videos))})"
        )
        if not videos:
            self.dubbing_videos_list.append(
                Adw.ActionRow(title=i18n_t("apps.dubbing.videos_empty", fallback="No hay vídeos para este filtro."))
            )
        else:
            for v in videos:
                vid = int(v.get("video_id") or 0)
                lang = str(v.get("detected_lang") or "").upper()
                dlg_cnt = int(v.get("dialogue_count") or 0)
                st_str = str(v.get("status") or "")
                row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                row_box.set_margin_top(6)
                row_box.set_margin_bottom(6)
                row_box.set_margin_start(10)
                row_box.set_margin_end(10)

                thumb = _vf_make_async_picture(
                    self.conn,
                    f"/api/dubbing/thumb?video_id={vid}",
                    96,
                    58,
                    self._vf_tex_cache,
                )
                row_box.append(thumb)

                info_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                info_col.set_hexpand(True)
                lbl_fn = Gtk.Label(label=str(v.get("filename") or ""), xalign=0)
                lbl_fn.add_css_class("heading")
                lbl_fn.set_ellipsize(3)
                sub_p = [st_str]
                if lang:
                    sub_p.append(f"{lang} → ES")
                if dlg_cnt > 0:
                    sub_p.append(i18n_t("apps.dubbing.dialogues_badge", params={"count": dlg_cnt}, fallback=f"{dlg_cnt} frases"))
                if v.get("folder") and v.get("folder") != ".":
                    sub_p.append(str(v.get("folder")))
                lbl_sub = Gtk.Label(label=" · ".join(sub_p), xalign=0)
                lbl_sub.add_css_class("caption")
                lbl_sub.add_css_class("dim-label")
                lbl_sub.set_ellipsize(3)
                info_col.append(lbl_fn)
                info_col.append(lbl_sub)
                row_box.append(info_col)

                if st_str != "PENDING":
                    btn_req = Gtk.Button(label=i18n_t("apps.dubbing.btn_requeue", fallback="Re-encolar"))
                    btn_req.set_valign(Gtk.Align.CENTER)
                    btn_req.connect("clicked", lambda _b, x=vid: self._dubbing_action("requeue_video", {"video_id": x}))
                    row_box.append(btn_req)

                btn_ed = Gtk.Button(label=i18n_t("apps.dubbing.btn_watch_edit", fallback="Ver y editar"))
                btn_ed.add_css_class("suggested-action")
                btn_ed.set_valign(Gtk.Align.CENTER)
                btn_ed.connect("clicked", lambda _b, item=v: self._open_dubbing_modal(item))
                row_box.append(btn_ed)

                lr = Gtk.ListBoxRow()
                lr.set_child(row_box)
                self.dubbing_videos_list.append(lr)

        logs = st.get("logs") or []
        exp_logs = Adw.ExpanderRow(
            title=i18n_t("apps.dubbing.logs_title", fallback="Registro del motor de doblaje"),
            subtitle=GLib.markup_escape_text(str(dub.get("last_log_line") or i18n_t("apps.dubbing.logs_empty", fallback="Sin líneas todavía"))),
        )
        if logs:
            lbl_log = Gtk.Label(label="\n".join(logs[-25:]), xalign=0)
            lbl_log.set_selectable(True)
            lbl_log.set_wrap(True)
            lbl_log.add_css_class("monospace")
            lbl_log.set_margin_top(6)
            lbl_log.set_margin_bottom(6)
            lbl_log.set_margin_start(10)
            lbl_log.set_margin_end(10)
            rl = Gtk.ListBoxRow()
            rl.set_child(lbl_log)
            exp_logs.add_row(rl)
        self.dubbing_tech_list.append(exp_logs)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        ram_t = float((data.get("ram") or {}).get("total_bytes") or 0) / (1024 * 1024)
        if ram_t > 0:
            self._ram_total_mb = ram_t
        self._processes = data.get("system_processes") or []
        self._render_processes()
        self._dockers = data.get("docker_activities") or []
        self._render_dockers()
        self._services = data.get("systemd_services") or data.get("services") or []
        self._render_services()

        _clear_list_box(self.emby_list)
        emby = data.get("emby") or {}
        if not emby.get("online") and not emby.get("available"):
            self.emby_list.append(Adw.ActionRow(title="Emby no conectado"))
        else:
            self.emby_list.append(
                Adw.ActionRow(
                    title=str(emby.get("server_name") or "Emby"),
                    subtitle=f"Películas: {emby.get('movies_count', 0)} · Series: {emby.get('series_count', 0)} · Episodios: {emby.get('episodes_count', 0)} · Streams: {emby.get('active_streams', 0)}",
                )
            )
            for sess in (emby.get("sessions") or [])[:12]:
                self.emby_list.append(Adw.ActionRow(title=str(sess.get("item_name") or "Reproducción"), subtitle=f"{sess.get('user') or ''} · {sess.get('device') or sess.get('client') or ''} · {sess.get('progress_percent', 0)}%"))
            for rm in (emby.get("recent_media") or [])[:6]:
                self.emby_list.append(Adw.ActionRow(title=str(rm.get("name") or rm.get("title") or "Añadido reciente"), subtitle=str(rm.get("type") or rm.get("series_name") or "")))

        _clear_list_box(self.torrents_list)
        ts = data.get("torrent_stats") or {}
        if ts:
            dl_spd = ts.get("dl_info_speed") if ts.get("dl_info_speed") is not None else ts.get("total_dl_speed")
            ul_spd = ts.get("up_info_speed") if ts.get("up_info_speed") is not None else ts.get("total_ul_speed")
            self.tor_grp.set_description(f"↓ {fmt_speed(dl_spd)} · ↑ {fmt_speed(ul_spd)} · Activos: {ts.get('active_count', 0)}")
        torrents = data.get("torrents") or []
        if not torrents:
            self.torrents_list.append(Adw.ActionRow(title="Sin torrents activos"))
        else:
            for t in torrents[:25]:
                prog = float(t.get("progress") or 0.0)
                size_s = fmt_bytes(t.get("size")) if t.get("size") else "—"
                ratio_s = f" · Ratio {float(t.get('ratio')):.2f}" if t.get("ratio") is not None else ""
                r = Adw.ActionRow(title=str(t.get("name") or "Torrent"), subtitle=f"{t.get('state') or ''} · {prog:.1f}% · {size_s}{ratio_s}")
                r.add_suffix(_make_mono_label(f"↓ {fmt_speed(t.get('dlspeed'))}  ↑ {fmt_speed(t.get('upspeed'))}"))
                self.torrents_list.append(r)

        self._render_videoface(data.get("videoface") or {})
        if not self._vf_status and self.stack.get_visible_child_name() == "videoface" and not self._vf_loading:
            self.refresh_videoface_status()
        self._render_dubbing(data.get("dubbing") or {})
        if not self._dub_status and self.stack.get_visible_child_name() == "dubbing" and not self._dub_loading:
            self.refresh_dubbing_status()


class SystemView(Gtk.Box):
    """Vista Sistema: Actualizaciones SHA256, Certificados (JSONArray), Consola 24h tail + IA + VTE lazy, Manual buscable, Preferencias."""

    def __init__(
        self,
        conn,
        on_toast,
        on_theme_change,
        on_reconnect_request,
        on_locale_changed=None,
        theme_engine=None,
        on_appearance_change=None,
        on_sync_themes=None,
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self.on_theme_change = on_theme_change
        self.on_reconnect_request = on_reconnect_request
        self.on_locale_changed = on_locale_changed
        self.theme_engine = theme_engine
        self.on_appearance_change = on_appearance_change
        self.on_sync_themes = on_sync_themes
        self._console_window = "live"
        self._console_level = "all"
        self._console_paused = False
        self._last_log_id = 0
        self._console_timer_id = None
        self._logs_seq = 0
        self._nlog_platform = "all"
        self._nlog_window = "24h"
        self._nlog_level = "all"
        self._nlog_paused = False
        self._nlog_last_id = 0
        self._nlog_timer_id = None
        self._nlog_seq = 0
        self._syncing_color_mode = False
        self._sys_faults = []
        self._updating_auto_sw = False
        self._vte_loaded = False

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, self._tab_btns = _make_subtab_bar(
            [
                ("updates", i18n_t("more.subtabs.updates", fallback="Actualizaciones")),
                ("devices", i18n_t("more.subtabs.devices", fallback="Certificados")),
                ("credentials", i18n_t("more.subtabs.credentials", fallback="Credenciales")),
                ("console", i18n_t("more.subtabs.console", fallback="Consola y Logs")),
                ("native-logs", i18n_t("more.subtabs.native_logs", fallback="Logs de Apps")),
                ("manual", i18n_t("more.subtabs.manual", fallback="Manual")),
                ("prefs", i18n_t("more.subtabs.settings", fallback="Preferencias")),
            ],
            self._on_subtab,
        )
        body.append(tab_bar)
        body.append(self.stack)

        # --- 1. Actualizaciones ---
        upd_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        upd_grp = Adw.PreferencesGroup(title="Versiones Desacopladas y OTA")
        self.row_web_local = Adw.ActionRow(title="Servidor Web Local", subtitle=f"v{get_server_bundled_version()}")
        upd_grp.add(self.row_web_local)

        self.row_web_github = Adw.ActionRow(title="GitHub Oficial (Web / Servidor)", subtitle="Comprobando...")
        btn_upd_srv = Gtk.Button(label="Actualizar servidor")
        btn_upd_srv.set_valign(Gtk.Align.CENTER)
        btn_upd_srv.connect("clicked", lambda _b: _confirm_action(self, "¿Actualizar servidor?", "Se descargará e instalará la versión de GitHub y se reiniciará el servicio.", "Actualizar", self._update_remote_server, destructive=False))
        self.row_web_github.add_suffix(btn_upd_srv)
        upd_grp.add(self.row_web_github)

        self.row_app_ver = Adw.ActionRow(title="App Nativa Ubuntu (.deb)", subtitle=f"Instalada v{get_app_version()}")
        btn_upd_app = Gtk.Button(label="Comprobar / Instalar .deb")
        btn_upd_app.add_css_class("suggested-action")
        btn_upd_app.set_valign(Gtk.Align.CENTER)
        btn_upd_app.connect("clicked", lambda _b: self._update_ubuntu_deb())
        self.row_app_ver.add_suffix(btn_upd_app)
        upd_grp.add(self.row_app_ver)

        self.row_android_ver = Adw.ActionRow(title="App Nativa Android (.apk)", subtitle=f"v{get_android_client_version()}")
        upd_grp.add(self.row_android_ver)

        self.sw_auto_update = Adw.SwitchRow(title="Instalación automática del servidor", subtitle="Aplica automáticamente nuevas versiones detectadas en GitHub")
        self.sw_auto_update.connect("notify::active", lambda _sw, _p: self._toggle_auto_update())
        upd_grp.add(self.sw_auto_update)
        upd_box.append(upd_grp)

        self.commits_list = Gtk.ListBox()
        self.commits_list.add_css_class("boxed-list")
        self.commits_list.set_selection_mode(Gtk.SelectionMode.NONE)
        commits_grp = Adw.PreferencesGroup(title="Últimos Cambios (GitHub)")
        commits_grp.add(self.commits_list)
        upd_box.append(commits_grp)
        self.stack.add_named(upd_box, "updates")

        # --- 2. Certificados ---
        dev_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        dev_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_dev_ref = Gtk.Button(label="Refrescar")
        btn_dev_ref.connect("clicked", lambda _b: self.refresh_auth_devices())
        btn_rev_all = Gtk.Button(label="Revocar otros equipos")
        btn_rev_all.add_css_class("destructive-action")
        btn_rev_all.connect("clicked", lambda _b: _confirm_action(self, "¿Revocar todos los demás dispositivos?", "Los demás equipos tendrán que volver a introducir la contraseña maestra.", "Revocar todos", self._revoke_others))
        dev_top.append(btn_dev_ref)
        dev_top.append(btn_rev_all)
        dev_box.append(dev_top)

        self.auth_dev_list = Gtk.ListBox()
        self.auth_dev_list.add_css_class("boxed-list")
        self.auth_dev_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dev_grp = Adw.PreferencesGroup(title="Dispositivos Autorizados (Certificado Único)")
        dev_grp.add(self.auth_dev_list)
        dev_box.append(dev_grp)
        self.stack.add_named(dev_box, "devices")

        # --- 3. Consola 24h + Fallos + IA + VTE lazy ---
        con_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.faults_list = Gtk.ListBox()
        self.faults_list.add_css_class("boxed-list")
        self.faults_list.set_selection_mode(Gtk.SelectionMode.NONE)
        faults_grp = Adw.PreferencesGroup(title="Fallos y Alertas del Sistema")
        faults_grp.add(self.faults_list)
        con_box.append(faults_grp)

        self.ai_faults_list = Gtk.ListBox()
        self.ai_faults_list.add_css_class("boxed-list")
        self.ai_faults_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self.ai_faults_grp = Adw.PreferencesGroup(title="Diagnósticos IA (recursos_history.db)")
        self.ai_faults_grp.add(self.ai_faults_list)
        self.ai_faults_grp.set_visible(False)
        con_box.append(self.ai_faults_grp)

        con_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_log_ref = Gtk.Button(label="Actualizar")
        btn_log_ref.connect("clicked", lambda _b: self.refresh_logs(reset=True))
        self.btn_log_pause = Gtk.Button(label="Pausar")
        self.btn_log_pause.connect("clicked", lambda _b: self._toggle_console_pause())
        btn_log_copy = Gtk.Button(label="Copiar")
        btn_log_copy.connect("clicked", lambda _b: self._copy_console())
        btn_log_ai = Gtk.Button(label="Diagnosticar IA")
        btn_log_ai.add_css_class("suggested-action")
        btn_log_ai.connect("clicked", lambda _b: self._ai_simplify_logs())
        btn_log_clr = Gtk.Button(label="Reconocer alertas")
        btn_log_clr.connect("clicked", lambda _b: _run_bg(lambda: self.conn.api_post("/api/system/logs/ack", {}), lambda res: (self.on_toast("Alertas reconocidas" if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_logs(reset=True))))
        for b in (btn_log_ref, self.btn_log_pause, btn_log_copy, btn_log_ai, btn_log_clr):
            con_bar.append(b)
        con_box.append(con_bar)

        con_filters = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        win_bar, _ = _make_subtab_bar([("live", "En vivo"), ("1h", "1h"), ("6h", "6h"), ("24h", "24h")], self._on_console_win)
        lvl_bar, _ = _make_subtab_bar([("all", "Todos"), ("info", "INFO"), ("cmd", "CMD"), ("http", "HTTP"), ("ota", "OTA"), ("warn", "WARN"), ("error", "ERR")], self._on_console_lvl)
        self.entry_log_search = Gtk.SearchEntry()
        self.entry_log_search.set_placeholder_text("Filtrar logs...")
        self.entry_log_search.set_hexpand(True)
        self.entry_log_search.connect("activate", lambda _e: self.refresh_logs(reset=True))
        con_filters.append(win_bar)
        con_filters.append(lvl_bar)
        con_filters.append(self.entry_log_search)
        con_box.append(con_filters)

        self.logs_buf = Gtk.TextBuffer()
        self.logs_view = Gtk.TextView(buffer=self.logs_buf)
        self.logs_view.set_editable(False)
        self.logs_view.set_monospace(True)
        self.logs_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        logs_sc = Gtk.ScrolledWindow()
        logs_sc.set_min_content_height(240)
        logs_sc.set_child(self.logs_view)
        con_box.append(_make_card_frame(logs_sc))

        self.vte_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        vte_hdr = Adw.PreferencesGroup(title="Terminal Local Nativa (VTE 4)")
        btn_load_vte = Gtk.Button(label="Abrir terminal bash local" if HAS_VTE else "Instalar gir1.2-vte-3.91")
        btn_load_vte.set_sensitive(HAS_VTE)
        btn_load_vte.connect("clicked", lambda _b: self._spawn_vte_terminal())
        vte_hdr.set_header_suffix(btn_load_vte)
        vte_hdr.add(self.vte_container)
        if not HAS_VTE:
            self.vte_container.append(Adw.ActionRow(title="Módulo VTE 4 no disponible", subtitle="Instala el paquete gir1.2-vte-3.91 para usar la terminal embebida."))
        con_box.append(vte_hdr)
        self.stack.add_named(con_box, "console")

        # --- 3b. Logs de Apps Nativas (Ubuntu / Android / Android TV) ---
        nlog_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        nlog_hdr_grp = Adw.PreferencesGroup(
            title=i18n_t("native_logs.title", fallback="Logs de Aplicaciones Nativas"),
            description=i18n_t(
                "native_logs.subtitle",
                fallback="Registros enviados en vivo y bajo demanda desde Ubuntu, Android y Android TV, persistidos en recursos_history.db.",
            ),
        )
        self.nlog_summary_lbl = Gtk.Label(label="—", xalign=0.0, wrap=True)
        self.nlog_summary_lbl.add_css_class("monospace")
        self.nlog_summary_lbl.add_css_class("dim-label")
        nlog_hdr_grp.add(self.nlog_summary_lbl)
        nlog_box.append(nlog_hdr_grp)

        nlog_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.btn_nlog_upload = Gtk.Button(label=i18n_t("native_logs.upload_now_btn", fallback="Subir logs ahora"))
        self.btn_nlog_upload.add_css_class("suggested-action")
        self.btn_nlog_upload.connect("clicked", lambda _b: self._upload_native_logs_now())
        btn_nlog_ref = Gtk.Button(label=i18n_t("console.refresh_btn", fallback="Actualizar"))
        btn_nlog_ref.connect("clicked", lambda _b: self.refresh_native_logs(reset=True))
        self.btn_nlog_pause = Gtk.Button(label=i18n_t("console.pause_btn", fallback="Pausar"))
        self.btn_nlog_pause.connect("clicked", lambda _b: self._toggle_nlog_pause())
        btn_nlog_copy = Gtk.Button(label=i18n_t("console.copy_btn", fallback="Copiar"))
        btn_nlog_copy.connect("clicked", lambda _b: self._copy_native_logs())
        btn_nlog_clear = Gtk.Button(label=i18n_t("native_logs.clear_btn", fallback="Limpiar logs"))
        btn_nlog_clear.add_css_class("destructive-action")
        btn_nlog_clear.connect(
            "clicked",
            lambda _b: _confirm_action(
                self,
                i18n_t("native_logs.clear_confirm_title", fallback="¿Eliminar los logs de apps nativas?"),
                i18n_t("native_logs.clear_confirm_desc", fallback="Se borrarán permanentemente los registros almacenados para el filtro actual en recursos_history.db."),
                i18n_t("native_logs.clear_btn", fallback="Limpiar logs"),
                self._clear_native_logs,
            ),
        )
        for b in (self.btn_nlog_upload, btn_nlog_ref, self.btn_nlog_pause, btn_nlog_copy, btn_nlog_clear):
            nlog_bar.append(b)
        nlog_box.append(nlog_bar)

        nlog_plat_bar, _ = _make_subtab_bar(
            [
                ("all", i18n_t("native_logs.platform_all", fallback="Todas")),
                ("ubuntu", i18n_t("native_logs.platform_ubuntu", fallback="Ubuntu")),
                ("android", i18n_t("native_logs.platform_android", fallback="Android")),
                ("android_tv", i18n_t("native_logs.platform_android_tv", fallback="Android TV")),
            ],
            self._on_nlog_platform,
        )
        nlog_win_bar, _ = _make_subtab_bar([("1h", "1h"), ("6h", "6h"), ("24h", "24h"), ("7d", "7d")], self._on_nlog_win)
        nlog_lvl_bar, _ = _make_subtab_bar([("all", "Todos"), ("debug", "DBG"), ("info", "INFO"), ("warn", "WARN"), ("error", "ERR")], self._on_nlog_lvl)
        nlog_box.append(nlog_plat_bar)

        nlog_filters2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_nlog_search = Gtk.SearchEntry()
        self.entry_nlog_search.set_placeholder_text(i18n_t("native_logs.search_placeholder", fallback="Filtrar logs de apps..."))
        self.entry_nlog_search.set_hexpand(True)
        self.entry_nlog_search.connect("activate", lambda _e: self.refresh_native_logs(reset=True))
        nlog_filters2.append(nlog_win_bar)
        nlog_filters2.append(nlog_lvl_bar)
        nlog_filters2.append(self.entry_nlog_search)
        nlog_box.append(nlog_filters2)

        self.nlog_buf = Gtk.TextBuffer()
        self.nlog_view = Gtk.TextView(buffer=self.nlog_buf)
        self.nlog_view.set_editable(False)
        self.nlog_view.set_monospace(True)
        self.nlog_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        nlog_sc = Gtk.ScrolledWindow()
        nlog_sc.set_min_content_height(300)
        nlog_sc.set_child(self.nlog_view)
        nlog_box.append(_make_card_frame(nlog_sc))
        self.stack.add_named(nlog_box, "native-logs")

        # --- 4. Manual Nativo buscable ---
        man_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.entry_man_search = Gtk.SearchEntry()
        self.entry_man_search.set_placeholder_text("Buscar en el manual nativo...")
        self.entry_man_search.connect("search-changed", lambda _e: self._render_manual())
        man_box.append(self.entry_man_search)
        self.man_list = Gtk.ListBox()
        self.man_list.add_css_class("boxed-list")
        self.man_list.set_selection_mode(Gtk.SelectionMode.NONE)
        man_grp = Adw.PreferencesGroup(title="Manual Completo de Recursos Cockpit")
        man_grp.add(self.man_list)
        man_box.append(man_grp)
        self._manual_sections = [
            ("1. Arquitectura 100 % Nativa y Descubrimiento LAN/WAN", "Cliente nativo Ubuntu en GTK 4 + Libadwaita + Cairo + VTE 4 sin WebKit2 ni navegadores embebidos. Descubrimiento automático Avahi + subred /24 + failover DDNS HTTPS con cifrado TLS en WAN."),
            ("2. Zero-Trust y Certificado Único por Equipo Físico", "Cada máquina recibe un único certificado consolidado que unifica modelo, SO, MAC, IPs y acceso root. Las acciones destructivas requieren confirmación explícita."),
            ("3. Hardware e Historial SQLite (CPU, RAM, GPU, Discos)", "Gráficas vectoriales Cairo con doble eje (uso % + temperatura °C), sondas térmicas individuales, sub-gráficas GPU según hardware y modal ChartInspectorDialog (5m/20m/1h/6h/24h/Todo + desplazamiento atrás/adelante)."),
            ("4. Red, Router SSH, Speedtest Local, GeoIP, Fail2ban y DNS", "Gráficas router 20m, Speedtest WAN + test cliente↔servidor sobre /api/net/speedtest/payload, mapa GeoIP con clustering y Ctrl+rueda, diagnóstico IA, bloqueos Fail2ban, DuckDNS y Pi-hole."),
            ("5. Programas, Historial Apilado 24h y Bot Telegram", "Gráfica apilada de procesos 24h (CPU/RAM/VRAM/E/S), gestión Start/Restart/Stop de Docker y Systemd, Emby/torrents y control completo del Bot Telegram."),
            ("6. Consola 24h, Fallos con IA y Terminal VTE 4", "Stream incremental cada 2.5s desde recursos_history.db (retención 24h), diagnóstico IA de fallos systemd persistido en SQLite y terminal VTE 4 bajo demanda."),
            ("7. Proyección USB Samsung DeX (Exclusivo Ubuntu)", "Detección USB ADB multipantalla, selector de dispositivo/FPS, teclado y ratón físico UHID y modo escritorio scrcpy --new-display sin depender de conexión remota."),
        ]
        self._render_manual()
        self.stack.add_named(man_box, "manual")

        # --- 5. Preferencias (Ubuntu Yaru nativo · idioma automático del sistema · servidor) ---
        pref_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.iface_list = Gtk.ListBox()
        self.themes_list = Gtk.ListBox()

        app_grp = Adw.PreferencesGroup(
            title=i18n_t("more.subtabs.settings", fallback="Preferencias generales"),
            description=f"Ubuntu Yaru / GTK 4 · Idioma automático del sistema ({get_active_locale().upper()})",
        )
        theme_row = Adw.ActionRow(
            title=i18n_t("more.themes.color_mode", fallback="Esquema de color"),
            subtitle=i18n_t("more.themes.color_mode_desc", fallback="Sigue la preferencia del sistema o fija claro/oscuro"),
        )
        theme_bar, self._color_mode_btns = _make_subtab_bar(
            [
                ("system", i18n_t("themes.mode_system", fallback="Sistema")),
                ("light", i18n_t("more.theme_light", fallback="Claro")),
                ("dark", i18n_t("more.theme_dark", fallback="Oscuro")),
            ],
            self._on_theme_pick,
            active_id=self.conn.ui_theme,
        )
        theme_row.add_suffix(theme_bar)
        app_grp.add(theme_row)
        pref_box.append(app_grp)

        conn_grp = Adw.PreferencesGroup(title="Servidor Conectado y Nodos Descubiertos")
        self.entry_manual_host = Gtk.Entry()
        self.entry_manual_host.set_text(self.conn.saved_host or self.conn.wan_domain or "")
        self.entry_manual_host.set_placeholder_text("IP LAN (:8085) o dominio HTTPS")
        self.entry_manual_host.set_hexpand(True)
        host_row = Adw.ActionRow(title="Dirección del servidor")
        btn_connect = Gtk.Button(label="Conectar")
        btn_connect.add_css_class("suggested-action")
        btn_connect.set_valign(Gtk.Align.CENTER)
        btn_connect.connect("clicked", lambda _b: self.on_reconnect_request(self.entry_manual_host.get_text().strip()))
        host_row.add_suffix(self.entry_manual_host)
        host_row.add_suffix(btn_connect)
        conn_grp.add(host_row)
        self.nodes_list = Gtk.ListBox()
        self.nodes_list.add_css_class("boxed-list")
        self.nodes_list.set_selection_mode(Gtk.SelectionMode.NONE)
        conn_grp.add(self.nodes_list)
        pref_box.append(conn_grp)
        self.stack.add_named(pref_box, "prefs")

        # --- 6. Credenciales Unificadas (Router Asus, Pi-hole, Servicios/IA) + Bloqueo de Edición ---
        cred_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self._creds_edit_locked = False
        self._creds_pihole_mode = "local_db"

        lock_grp = Adw.PreferencesGroup(
            title=i18n_t("creds.title", fallback="Credenciales del sistema"),
            description=i18n_t("creds.sources_exclusive_notice", fallback="Datos centralizados exclusivamente en Router Asus y Pi-hole"),
        )
        self.row_creds_lock = Adw.ActionRow(
            title=i18n_t("creds.lock_banner_unlocked_title", fallback="Edición desbloqueada"),
            subtitle=i18n_t("creds.lock_banner_unlocked_desc", fallback="Puedes editar credenciales y guardar en la bóveda cifrada."),
        )
        self.btn_creds_lock = Gtk.Button(label=i18n_t("creds.btn_lock", fallback="Bloquear edición"))
        self.btn_creds_lock.set_valign(Gtk.Align.CENTER)
        self.btn_creds_lock.connect("clicked", lambda _b: self._toggle_credentials_lock())
        btn_creds_ref = Gtk.Button(label=i18n_t("network.refresh", fallback="Refrescar"))
        btn_creds_ref.set_valign(Gtk.Align.CENTER)
        btn_creds_ref.connect("clicked", lambda _b: self.refresh_credentials())
        self.row_creds_lock.add_suffix(btn_creds_ref)
        self.row_creds_lock.add_suffix(self.btn_creds_lock)
        lock_grp.add(self.row_creds_lock)
        cred_box.append(lock_grp)

        # Router Asus SSH
        c_router_grp = Adw.PreferencesGroup(
            title=i18n_t("creds.section_router_title", fallback="Router Asus (SSH)"),
            description=i18n_t("creds.section_router_desc", fallback="Fuente exclusiva para gráficas WAN/LAN y clientes activos."),
        )
        self.cred_r_ip = Adw.EntryRow(title=i18n_t("creds.router_ip", fallback="IP LAN del router"))
        self.cred_r_port = Adw.EntryRow(title=i18n_t("creds.router_port", fallback="Puerto SSH"))
        self.cred_r_port.set_text("22")
        self.cred_r_user = Adw.EntryRow(title=i18n_t("creds.router_user", fallback="Usuario SSH"))
        self.cred_r_pass = Adw.PasswordEntryRow(title=i18n_t("creds.router_pass", fallback="Contraseña SSH"))
        self.row_cred_r_status = Adw.ActionRow(title="Estado", subtitle="—")
        btn_cr_test = Gtk.Button(label=i18n_t("creds.btn_test", fallback="Probar conexión"))
        btn_cr_test.set_valign(Gtk.Align.CENTER)
        btn_cr_test.connect("clicked", lambda _b: self._creds_test("router"))
        self.btn_cr_save = Gtk.Button(label=i18n_t("creds.btn_save", fallback="Guardar"))
        self.btn_cr_save.add_css_class("suggested-action")
        self.btn_cr_save.set_valign(Gtk.Align.CENTER)
        self.btn_cr_save.connect("clicked", lambda _b: self._creds_save("router", False))
        self.btn_cr_save_lock = Gtk.Button(label=i18n_t("creds.btn_save_and_lock", fallback="Guardar y bloquear"))
        self.btn_cr_save_lock.set_valign(Gtk.Align.CENTER)
        self.btn_cr_save_lock.connect("clicked", lambda _b: self._creds_save("router", True))
        self.row_cred_r_status.add_suffix(btn_cr_test)
        self.row_cred_r_status.add_suffix(self.btn_cr_save)
        self.row_cred_r_status.add_suffix(self.btn_cr_save_lock)
        for r_w in (self.cred_r_ip, self.cred_r_port, self.cred_r_user, self.cred_r_pass, self.row_cred_r_status):
            c_router_grp.add(r_w)
        cred_box.append(c_router_grp)

        # Pi-hole
        c_ph_grp = Adw.PreferencesGroup(
            title=i18n_t("creds.section_pihole_title", fallback="Pi-hole (DNS y catálogo)"),
            description=i18n_t("creds.section_pihole_desc", fallback="Fuente exclusiva complementaria para DNS y catálogo de dispositivos."),
        )
        ph_mode_row = Adw.ActionRow(title=i18n_t("creds.pihole_mode", fallback="Modo de acceso"))
        ph_mode_bar, self._ph_mode_btns = _make_subtab_bar(
            [("local_db", "SQLite"), ("remote_api", "API v6"), ("hybrid", "Híbrido")],
            lambda m: setattr(self, "_creds_pihole_mode", m),
            active_id="local_db",
        )
        ph_mode_row.add_suffix(ph_mode_bar)
        self.cred_ph_db = Adw.EntryRow(title=i18n_t("creds.pihole_db_path", fallback="Ruta pihole-FTL.db"))
        self.cred_ph_db.set_text("/etc/pihole/pihole-FTL.db")
        self.cred_ph_url = Adw.EntryRow(title=i18n_t("creds.pihole_url", fallback="URL Pi-hole (API v6)"))
        self.cred_ph_pass = Adw.PasswordEntryRow(title=i18n_t("creds.pihole_password", fallback="Contraseña / App Password"))
        self.row_cred_ph_status = Adw.ActionRow(title="Estado", subtitle="—")
        btn_cph_test = Gtk.Button(label=i18n_t("creds.btn_test", fallback="Probar conexión"))
        btn_cph_test.set_valign(Gtk.Align.CENTER)
        btn_cph_test.connect("clicked", lambda _b: self._creds_test("pihole"))
        self.btn_cph_save = Gtk.Button(label=i18n_t("creds.btn_save", fallback="Guardar"))
        self.btn_cph_save.add_css_class("suggested-action")
        self.btn_cph_save.set_valign(Gtk.Align.CENTER)
        self.btn_cph_save.connect("clicked", lambda _b: self._creds_save("pihole", False))
        self.row_cred_ph_status.add_suffix(btn_cph_test)
        self.row_cred_ph_status.add_suffix(self.btn_cph_save)
        for p_w in (ph_mode_row, self.cred_ph_db, self.cred_ph_url, self.cred_ph_pass, self.row_cred_ph_status):
            c_ph_grp.add(p_w)
        cred_box.append(c_ph_grp)

        # Servicios e IA
        c_svc_grp = Adw.PreferencesGroup(
            title=i18n_t("creds.section_services_title", fallback="Servicios del ecosistema e IA"),
            description=i18n_t("creds.section_services_desc", fallback="Claves cifradas opcionales para IA, Immich, DuckDNS y Telegram."),
        )
        self.cred_gemini_key = Adw.PasswordEntryRow(title=i18n_t("creds.gemini_api_key", fallback="Gemini API Key"))
        self.cred_immich_url = Adw.EntryRow(title=i18n_t("creds.immich_url", fallback="URL de Immich"))
        self.cred_immich_key = Adw.PasswordEntryRow(title=i18n_t("creds.immich_api_key", fallback="Immich API Key"))
        self.cred_duck_dom = Adw.EntryRow(title=i18n_t("creds.duckdns_domain", fallback="Dominio DuckDNS"))
        self.cred_duck_tok = Adw.PasswordEntryRow(title=i18n_t("creds.duckdns_token", fallback="Token DuckDNS"))
        self.cred_tg_tok = Adw.PasswordEntryRow(title=i18n_t("creds.telegram_bot_token", fallback="Token bot Telegram"))
        self.row_cred_svc_act = Adw.ActionRow(title="Guardar claves de servicios", subtitle="Deja vacíos los secretos para conservar los actuales")
        self.btn_csvc_save = Gtk.Button(label=i18n_t("creds.btn_save", fallback="Guardar"))
        self.btn_csvc_save.add_css_class("suggested-action")
        self.btn_csvc_save.set_valign(Gtk.Align.CENTER)
        self.btn_csvc_save.connect("clicked", lambda _b: self._creds_save("services", False))
        self.row_cred_svc_act.add_suffix(self.btn_csvc_save)
        for s_w in (self.cred_gemini_key, self.cred_immich_url, self.cred_immich_key, self.cred_duck_dom, self.cred_duck_tok, self.cred_tg_tok, self.row_cred_svc_act):
            c_svc_grp.add(s_w)
        cred_box.append(c_svc_grp)
        self._cred_editable_widgets = [
            self.cred_r_ip, self.cred_r_port, self.cred_r_user, self.cred_r_pass,
            self.btn_cr_save, self.btn_cr_save_lock,
            self.cred_ph_db, self.cred_ph_url, self.cred_ph_pass, self.btn_cph_save,
            self.cred_gemini_key, self.cred_immich_url, self.cred_immich_key,
            self.cred_duck_dom, self.cred_duck_tok, self.cred_tg_tok, self.btn_csvc_save,
        ] + list((self._ph_mode_btns or {}).values())
        self.stack.add_named(cred_box, "credentials")
        self.refresh_appearance_selectors()

    def refresh_appearance_selectors(self):
        self._syncing_color_mode = True
        try:
            cur_cm = getattr(self.theme_engine, "preferred_color_mode", None) or self.conn.ui_theme or "system"
            if cur_cm not in ("system", "light", "dark"):
                cur_cm = "system"
            for mid, btn_m in (self._color_mode_btns or {}).items():
                btn_m.set_sensitive(True)
                if mid == cur_cm and not btn_m.get_active():
                    btn_m.set_active(True)
        finally:
            self._syncing_color_mode = False

    def cleanup(self):
        if self._console_timer_id is not None:
            try:
                GLib.source_remove(self._console_timer_id)
            except Exception:
                pass
            self._console_timer_id = None
        if self._nlog_timer_id is not None:
            try:
                GLib.source_remove(self._nlog_timer_id)
            except Exception:
                pass
            self._nlog_timer_id = None

    def _on_theme_pick(self, mode):
        if self._syncing_color_mode:
            return
        if callable(self.on_appearance_change):
            self.on_appearance_change(color_mode=mode)
        else:
            self.on_theme_change(mode)

    def _spawn_vte_terminal(self):
        if self._vte_loaded or not (HAS_VTE and Vte is not None):
            return
        self._vte_loaded = True
        term = Vte.Terminal()
        term.set_size_request(-1, 240)
        shell = os.environ.get("SHELL") or "/bin/bash"

        def _launch_shell():
            try:
                term.spawn_async(Vte.PtyFlags.DEFAULT, os.path.expanduser("~"), [shell], None, GLib.SpawnFlags.DEFAULT, None, None, -1, None, None)
            except Exception:
                pass

        def _on_child_exited(t_widget, _status):
            try:
                t_widget.feed(b"\r\n[shell cerrada - reiniciando...]\r\n")
            except Exception:
                pass
            GLib.timeout_add(300, lambda: (_launch_shell(), False)[1])

        term.connect("child-exited", _on_child_exited)
        _launch_shell()
        self.vte_container.append(_make_card_frame(term))

    def _render_manual(self):
        q = self.entry_man_search.get_text().strip().lower()
        _clear_list_box(self.man_list)
        for title, desc in self._manual_sections:
            if q and q not in title.lower() and q not in desc.lower():
                continue
            exp = Adw.ExpanderRow(title=title)
            lbl = Gtk.Label(label=desc, wrap=True, xalign=0.0)
            lbl.set_margin_top(8)
            lbl.set_margin_bottom(10)
            lbl.set_margin_start(14)
            lbl.set_margin_end(14)
            exp.add_row(lbl)
            self.man_list.append(exp)

    def select_subtab(self, tid):
        _select_subtab_safe(self._tab_btns, self.stack, tid, self._on_subtab)

    def set_page_active(self, active):
        if active:
            self.on_shown()
        else:
            if self._console_timer_id is not None:
                try:
                    GLib.source_remove(self._console_timer_id)
                except Exception:
                    pass
                self._console_timer_id = None
            if self._nlog_timer_id is not None:
                try:
                    GLib.source_remove(self._nlog_timer_id)
                except Exception:
                    pass
                self._nlog_timer_id = None

    def on_shown(self):
        self._on_subtab(self.stack.get_visible_child_name())

    def _on_subtab(self, tid):
        self.stack.set_visible_child_name(tid)
        if tid != "console" and self._console_timer_id is not None:
            try:
                GLib.source_remove(self._console_timer_id)
            except Exception:
                pass
            self._console_timer_id = None
        if tid != "native-logs" and self._nlog_timer_id is not None:
            try:
                GLib.source_remove(self._nlog_timer_id)
            except Exception:
                pass
            self._nlog_timer_id = None
        if tid == "updates":
            self.refresh_updates()
        elif tid == "devices":
            self.refresh_auth_devices()
        elif tid == "credentials":
            self.refresh_credentials()
        elif tid == "console":
            self.refresh_logs(reset=True)
            if self._console_timer_id is None:
                self._console_timer_id = GLib.timeout_add(2500, self._on_console_tick)
        elif tid == "native-logs":
            self.refresh_native_logs(reset=True)
            if self._nlog_timer_id is None:
                self._nlog_timer_id = GLib.timeout_add(3000, self._on_nlog_tick)
        elif tid == "prefs":
            self._render_discovered_nodes()

    def _render_discovered_nodes(self):
        _clear_list_box(self.nodes_list)
        for n in (self.conn.discovered_nodes or []):
            url = str(n.get("url") or "")
            r = Adw.ActionRow(title=url, subtitle=f"v{n.get('version') or '?'}")
            b = Gtk.Button(label="Conectar")
            b.set_valign(Gtk.Align.CENTER)
            b.connect("clicked", lambda _b, u=url: self.on_reconnect_request(u))
            r.add_suffix(b)
            self.nodes_list.append(r)

    def _on_console_tick(self):
        if self.stack.get_visible_child_name() != "console":
            self._console_timer_id = None
            return False
        if self._console_window == "live" and not self._console_paused:
            self.refresh_logs(reset=False)
        return True

    def _toggle_auto_update(self):
        if self._updating_auto_sw:
            return
        en = bool(self.sw_auto_update.get_active())
        _run_bg(
            lambda: self.conn.api_post("/api/system/auto-update", {"enabled": en}, timeout=6.0),
            lambda res: self.on_toast(("Auto-actualización activada" if en else "Auto-actualización desactivada") if _is_http_ok(res) else _resp_msg(res, "Error")),
        )

    def refresh_updates(self):
        def _req():
            deb_info = self.conn.check_github_deb_release()
            ver_info, _ = self.conn.api_get("/api/version?refresh=1", timeout=6.0)
            nat_rel, _ = self.conn.api_get("/api/native/github-releases", timeout=6.0)
            return {"deb": deb_info, "ver": ver_info if isinstance(ver_info, dict) else {}, "nat": nat_rel if isinstance(nat_rel, dict) else {}}

        def _done(res):
            deb = (res or {}).get("deb") or {}
            ver = (res or {}).get("ver") or {}
            nat = (res or {}).get("nat") or {}
            cur_web = ver.get("local_version") or ver.get("current_version") or get_server_bundled_version()
            rem_web = ver.get("remote_version") or ver.get("github_version") or cur_web
            self.row_web_local.set_subtitle(f"v{cur_web}")
            self.row_web_github.set_subtitle(f"v{rem_web} · {'Actualización disponible' if ver.get('update_available') else 'Al día'}")

            inst_u = deb.get("installed_version") or get_app_version()
            lat_u = deb.get("latest_version") or (nat.get("deb") or {}).get("version") or ver.get("ubuntu_version") or inst_u
            self.row_app_ver.set_subtitle(f"Instalada v{inst_u} · GitHub v{lat_u} · {'Actualización disponible' if deb.get('update_available') else 'Al día'}")

            and_v = (nat.get("apk") or {}).get("version") or ver.get("android_version") or get_android_client_version()
            self.row_android_ver.set_subtitle(f"GitHub: v{and_v}")

            if "auto_install_enabled" in ver:
                self._updating_auto_sw = True
                self.sw_auto_update.set_active(bool(ver.get("auto_install_enabled")))
                self._updating_auto_sw = False

            _clear_list_box(self.commits_list)
            commits = ver.get("recent_commits") or []
            if not commits:
                self.commits_list.append(Adw.ActionRow(title="Sin commits recientes"))
            else:
                for cm in commits[:10]:
                    if isinstance(cm, dict):
                        self.commits_list.append(Adw.ActionRow(title=str(cm.get("message") or cm.get("title") or "Commit"), subtitle=f"{str(cm.get('sha') or '')[:7]} · {cm.get('date') or cm.get('author') or ''}".strip(" ·")))

        _run_bg(_req, _done)

    def _update_ubuntu_deb(self):
        self.on_toast("Comprobando e instalando paquete .deb...")
        _run_bg(lambda: self.conn.install_deb_update(), lambda res: self.on_toast(res[1] if isinstance(res, tuple) else "Finalizado"))

    def _update_remote_server(self):
        self.on_toast("Solicitando actualización del servidor...")
        _run_bg(
            lambda: self.conn.api_post("/api/system/update", {"force": True}, timeout=30.0),
            lambda res: (self.on_toast(_resp_msg(res, "Actualización enviada") if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_updates()),
        )

    def _open_rename_device_dialog(self, dev_id, current_name):
        parent = self.get_root()
        dlg = Adw.Window(transient_for=parent if isinstance(parent, Gtk.Window) else None, modal=True, title="Renombrar dispositivo")
        dlg.set_default_size(380, 180)
        tb = Adw.ToolbarView()
        tb.add_top_bar(Adw.HeaderBar())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(14)
        box.set_margin_bottom(14)
        box.set_margin_start(16)
        box.set_margin_end(16)

        entry = Gtk.Entry()
        entry.set_text(str(current_name or ""))
        box.append(entry)
        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btns.set_halign(Gtk.Align.END)
        b_can = Gtk.Button(label="Cancelar")
        b_can.connect("clicked", lambda _b: dlg.close())
        b_sav = Gtk.Button(label="Guardar")
        b_sav.add_css_class("suggested-action")

        def _do_save(*_args):
            new_name = entry.get_text().strip()
            if not new_name:
                return
            dlg.close()
            _run_bg(
                lambda: self.conn.api_post("/api/auth/rename-device", {"id": dev_id, "alias": new_name, "name": new_name}),
                lambda res: (self.on_toast("Dispositivo renombrado" if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_auth_devices()),
            )

        entry.connect("activate", _do_save)
        b_sav.connect("clicked", _do_save)
        btns.append(b_can)
        btns.append(b_sav)
        box.append(btns)
        tb.set_content(box)
        dlg.set_content(tb)
        dlg.present()

    def refresh_auth_devices(self):
        def _req():
            d, c = self.conn.api_get("/api/auth/devices", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            _clear_list_box(self.auth_dev_list)
            # server.py devuelve una lista raíz `[...]`
            devices = res if isinstance(res, list) else ((res or {}).get("devices") if isinstance(res, dict) else [])
            if not devices:
                self.auth_dev_list.append(Adw.ActionRow(title="Sin dispositivos certificados"))
                return
            for dev in devices:
                if not isinstance(dev, dict):
                    continue
                did = dev.get("id") or dev.get("token_hash") or ""
                name = dev.get("name") or dev.get("hostname") or "Dispositivo"
                clients = dev.get("clients") or []
                c_labels = ", ".join(str(c.get("client_label") or c.get("client_type") or "") for c in clients if isinstance(c, dict))
                ip_txt = dev.get("local_ip") or dev.get("last_external_ip") or "—"
                mode_s = dev.get("connection_mode") or ("LAN" if dev.get("verified_in_lan") else "WAN")
                prov = dev.get("provenance") if isinstance(dev.get("provenance"), dict) else {}
                hw_src = "Nativa SO/DMI" if (prov.get("hardware_source") == "native_os" or dev.get("full_access")) else "Estimación navegador"
                if dev.get("verified_in_lan"):
                    ver_s = f"Verificado LAN{' (' + dev.get('lan_verified_at') + ')' if dev.get('lan_verified_at') else ''}"
                elif dev.get("verified_by_master_key"):
                    ver_s = f"Clave maestra WAN{' (' + dev.get('master_verified_at') + ')' if dev.get('master_verified_at') else ''}"
                else:
                    ver_s = "Sin verificar LAN"
                root_s = " · Root" if dev.get("root_access") else ""
                mtls_on = bool(dev.get("mtls_enabled"))
                mtls_s = " · mTLS X.509" if mtls_on else ""
                serial_s = dev.get("certificate_serial") or ""
                sub = f"{dev.get('os_info') or dev.get('os_distro') or ''} · IP {ip_txt} ({mode_s}) · {ver_s} · {hw_src}{root_s}{mtls_s} · {serial_s} · Clientes: {c_labels or dev.get('clients_count', 1)}".strip(" ·")
                r = Adw.ActionRow(title=f"{name}{' (Este equipo)' if dev.get('is_current') else ''}", subtitle=sub)
                btn_mtls = Gtk.Button(label="Renovar .p12" if mtls_on else "Certificado .p12")
                btn_mtls.add_css_class("suggested-action")
                btn_mtls.set_valign(Gtk.Align.CENTER)
                btn_mtls.connect("clicked", lambda _b, tid=did, nm=str(name): self._issue_mtls_p12_dialog(tid, nm))
                r.add_suffix(btn_mtls)
                if mtls_on:
                    btn_mtls_rev = Gtk.Button(label="Revocar mTLS")
                    btn_mtls_rev.set_valign(Gtk.Align.CENTER)
                    btn_mtls_rev.connect(
                        "clicked",
                        lambda _b, tid=did, nm=str(name): _confirm_action(
                            self,
                            f"¿Revocar certificado mTLS de {nm}?",
                            i18n_t("devices.mtls_revoke_confirm", fallback="Dejará de iniciar sesión automáticamente mediante certificado cliente."),
                            "Revocar mTLS",
                            lambda: _run_bg(
                                lambda: self.conn.api_post("/api/auth/mtls/revoke", {"id": tid}),
                                lambda r2: (self.on_toast(i18n_t("devices.mtls_revoked_ok", fallback="Certificado mTLS revocado") if _is_http_ok(r2) else _resp_msg(r2, "Error")), self.refresh_auth_devices()),
                            ),
                        ),
                    )
                    r.add_suffix(btn_mtls_rev)
                btn_ren = Gtk.Button(label="Renombrar")
                btn_ren.set_valign(Gtk.Align.CENTER)
                btn_ren.connect("clicked", lambda _b, tid=did, nm=str(name): self._open_rename_device_dialog(tid, nm))
                r.add_suffix(btn_ren)
                if not dev.get("is_current"):
                    btn_rev = Gtk.Button(label="Revocar")
                    btn_rev.add_css_class("destructive-action")
                    btn_rev.set_valign(Gtk.Align.CENTER)
                    btn_rev.connect(
                        "clicked",
                        lambda _b, tid=did, nm=str(name): _confirm_action(
                            self,
                            f"¿Revocar a {nm}?",
                            "Perderá el acceso inmediato.",
                            "Revocar",
                            lambda: _run_bg(lambda: self.conn.api_post("/api/auth/revoke", {"id": tid}), lambda r2: (self.on_toast("Dispositivo revocado" if _is_http_ok(r2) else _resp_msg(r2, "Error")), self.refresh_auth_devices())),
                        ),
                    )
                    r.add_suffix(btn_rev)
                self.auth_dev_list.append(r)

        _run_bg(_req, _done)

    def _issue_mtls_p12_dialog(self, dev_id, dev_name):
        def _req():
            return self.conn.api_post("/api/auth/mtls/issue", {"id": dev_id}, timeout=20.0)

        def _done(res):
            body = _resp_body(res)
            if not _is_http_ok(res) or not isinstance(body, dict) or not body.get("ok") or not body.get("p12_base64"):
                self.on_toast(_resp_msg(res, "Error generando certificado .p12"))
                return
            import base64 as _b64
            fn = str(body.get("filename") or f"recursos-cockpit-{dev_id}.p12")
            pwd = str(body.get("import_password") or "")
            fp = str(body.get("fingerprint") or "")
            exp = str(body.get("expires_at") or "")
            dl_dir = os.path.expanduser("~/Descargas")
            if not os.path.isdir(dl_dir):
                dl_dir = os.path.expanduser("~/Downloads")
            if not os.path.isdir(dl_dir):
                dl_dir = os.path.expanduser("~")
            out_path = os.path.join(dl_dir, fn)
            try:
                raw_p12 = _b64.b64decode(body["p12_base64"])
                fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "wb") as wf:
                    wf.write(raw_p12)
                os.chmod(out_path, 0o600)
            except Exception as exc:
                self.on_toast(f"Error guardando .p12: {exc}")
                return

            dlg = Adw.AlertDialog(
                heading=i18n_t("devices.mtls_modal_title", fallback="Certificado de cliente TLS (.p12)"),
                body=(
                    f"Dispositivo: {dev_name}\n"
                    f"Archivo guardado: {out_path}\n"
                    f"Contraseña de importación: {pwd}\n"
                    f"Válido hasta: {exp}\n"
                    f"Huella SHA-256: {fp[:24]}…\n\n"
                    + i18n_t(
                        "devices.mtls_install_hint",
                        fallback="Ubuntu/Chrome: Ajustes → Privacidad y seguridad → Gestionar certificados → Tus certificados → Importar.",
                    )
                ),
            )
            dlg.add_response("close", "Cerrar")
            dlg.add_response("copy", i18n_t("devices.mtls_copy_pwd", fallback="Copiar contraseña"))
            can_nss = bool(shutil.which("pk12util") and os.path.isdir(os.path.expanduser("~/.pki/nssdb")))
            if can_nss:
                dlg.add_response("import_nss", "Importar en Chrome")
            dlg.set_response_appearance("copy", Adw.ResponseAppearance.SUGGESTED)

            def _on_resp(_d, resp_id):
                if resp_id == "copy":
                    try:
                        Gdk.Display.get_default().get_clipboard().set(pwd)
                        self.on_toast(i18n_t("devices.mtls_copy_pwd", fallback="Contraseña copiada"))
                    except Exception:
                        pass
                elif resp_id == "import_nss":
                    def _do_nss():
                        try:
                            return subprocess.run(
                                ["pk12util", "-i", out_path, "-d", f"sql:{os.path.expanduser('~/.pki/nssdb')}", "-W", pwd],
                                capture_output=True, text=True, timeout=15,
                            )
                        except Exception as e_nss:
                            return e_nss

                    def _nss_done(r_nss):
                        if isinstance(r_nss, Exception):
                            self.on_toast(str(r_nss))
                        else:
                            self.on_toast("Certificado importado en Chrome/Chromium" if r_nss.returncode == 0 else (r_nss.stderr.strip() or "Error importando en NSS"))

                    _run_bg(_do_nss, _nss_done)

            dlg.connect("response", _on_resp)
            dlg.present(self)
            self.on_toast(i18n_t("devices.mtls_issued_ok", fallback="Certificado .p12 emitido correctamente"))
            self.refresh_auth_devices()

        _run_bg(_req, _done)

    def _revoke_others(self):
        _run_bg(
            lambda: self.conn.api_post("/api/auth/revoke_all_others", {}),
            lambda res: (self.on_toast("Otros dispositivos revocados" if _is_http_ok(res) else _resp_msg(res, "Error")), self.refresh_auth_devices()),
        )

    def _toggle_console_pause(self):
        self._console_paused = not self._console_paused
        self.btn_log_pause.set_label("Reanudar" if self._console_paused else "Pausar")

    def _copy_console(self):
        start, end = self.logs_buf.get_bounds()
        txt = self.logs_buf.get_text(start, end, False)
        cb = Gdk.Display.get_default().get_clipboard()
        cb.set(txt)
        self.on_toast("Registros copiados al portapapeles")

    def _on_console_win(self, win):
        self._console_window = win
        self.refresh_logs(reset=True)

    def _on_console_lvl(self, lvl):
        self._console_level = lvl
        self.refresh_logs(reset=True)

    def refresh_logs(self, reset=False):
        self._logs_seq += 1
        seq = self._logs_seq
        if reset:
            self._last_log_id = 0
        win = self._console_window
        lvl = self._console_level
        q = self.entry_log_search.get_text().strip()
        after_id = self._last_log_id if (not reset and win == "live" and self._last_log_id > 0) else None

        def _req():
            params = {"window": win, "level": lvl, "limit": "200"}
            if q:
                params["q"] = q
            if after_id is not None:
                params["after_id"] = str(after_id)
            c_logs, _ = self.conn.api_get("/api/system/console-logs?" + urllib.parse.urlencode(params), timeout=6.0)
            s_logs = None
            if reset:
                s_logs, _ = self.conn.api_get("/api/system/logs?limit=30&refresh=1", timeout=6.0)
            return {"console": c_logs, "sys": s_logs, "reset": reset}

        def _done(res):
            if seq != self._logs_seq:
                return
            c_logs = (res or {}).get("console") or {}
            if isinstance(c_logs, dict):
                entries = c_logs.get("entries") or c_logs.get("lines") or c_logs.get("logs") or []
                lines = []
                max_id = self._last_log_id
                for item in entries[-250:]:
                    if isinstance(item, dict):
                        eid = int(item.get("id") or 0)
                        if eid > max_id:
                            max_id = eid
                        ts = item.get("time_str") or item.get("timestamp") or ""
                        lv = str(item.get("level") or "INFO").upper()
                        src = item.get("source") or ""
                        dev = item.get("device") or ""
                        msg = item.get("message") or ""
                        meta = f"({src}{' · ' + dev if dev else ''}) " if (src or dev) else ""
                        lines.append(f"[{ts}] [{lv}] {meta}{msg}".strip())
                    else:
                        lines.append(str(item))
                self._last_log_id = max_id
                if res.get("reset"):
                    self.logs_buf.set_text("\n".join(lines) if lines else "Sin registros disponibles para este filtro.")
                elif lines:
                    end_it = self.logs_buf.get_end_iter()
                    self.logs_buf.insert(end_it, "\n" + "\n".join(lines))

            s_logs = (res or {}).get("sys")
            if isinstance(s_logs, dict):
                _clear_list_box(self.faults_list)
                # Corregido: /api/system/logs devuelve logs/entries + failed_units (lista de dicts)
                faults = s_logs.get("logs") or s_logs.get("entries") or []
                failed_u = s_logs.get("failed_units") or []
                self._sys_faults = faults if isinstance(faults, list) else []
                if not self._sys_faults and not failed_u:
                    self.faults_list.append(Adw.ActionRow(title="Sistema sin fallos activos", subtitle="Todas las unidades systemd están saludables"))
                else:
                    for u in failed_u[:10]:
                        if isinstance(u, dict):
                            self.faults_list.append(Adw.ActionRow(title=f"Unidad caída · {u.get('unit') or 'systemd'}", subtitle=f"{u.get('description') or ''} ({u.get('sub') or 'failed'})"))
                    for f in self._sys_faults[:20]:
                        if isinstance(f, dict):
                            self.faults_list.append(Adw.ActionRow(title=str(f.get("unit") or f.get("source") or f.get("category") or "Fallo"), subtitle=f"[{f.get('level') or 'ERR'}] {f.get('time_str') or ''} {f.get('message') or ''}"))
                hist_ai = s_logs.get("ai_fault_history") or []
                if hist_ai:
                    self._render_ai_faults(hist_ai)

        _run_bg(_req, _done)

    def _apply_credentials_lock_ui(self, locked):
        self._creds_edit_locked = bool(locked)
        for w in (self._cred_editable_widgets or []):
            w.set_sensitive(not self._creds_edit_locked)
        if self._creds_edit_locked:
            self.row_creds_lock.set_title(i18n_t("creds.lock_banner_locked_title", fallback="Edición bloqueada (solo lectura)"))
            self.row_creds_lock.set_subtitle(i18n_t("creds.lock_banner_locked_desc", fallback="Introduce la contraseña maestra para desbloquear."))
            self.btn_creds_lock.set_label(i18n_t("creds.btn_unlock", fallback="Desbloquear edición"))
        else:
            self.row_creds_lock.set_title(i18n_t("creds.lock_banner_unlocked_title", fallback="Edición desbloqueada"))
            self.row_creds_lock.set_subtitle(i18n_t("creds.lock_banner_unlocked_desc", fallback="Puedes editar y guardar en la bóveda cifrada."))
            self.btn_creds_lock.set_label(i18n_t("creds.btn_lock", fallback="Bloquear edición"))

    def refresh_credentials(self):
        def _req():
            d, c = self.conn.api_get("/api/settings/credentials", timeout=6.0)
            return d if c == 200 else None

        def _done(res):
            if not isinstance(res, dict):
                return
            self._apply_credentials_lock_ui(bool(res.get("edit_locked")))
            r = res.get("router") or {}
            ph = res.get("pihole") or {}
            sv = res.get("services") or {}
            self.cred_r_ip.set_text(str(r.get("router_ip") or ""))
            self.cred_r_port.set_text(str(r.get("router_port") or 22))
            self.cred_r_user.set_text(str(r.get("router_user") or ""))
            self.row_cred_r_status.set_subtitle(f"{'Conectado' if r.get('online') else 'Sin conexión'}{' · ' + r['model'] if r.get('model') else ''}")
            mode = str(ph.get("mode") or "local_db")
            self._creds_pihole_mode = mode
            for mid, mb in (self._ph_mode_btns or {}).items():
                if mid == mode and not mb.get_active():
                    mb.set_active(True)
            self.cred_ph_db.set_text(str(ph.get("db_path") or "/etc/pihole/pihole-FTL.db"))
            self.cred_ph_url.set_text(str(ph.get("url") or ""))
            self.row_cred_ph_status.set_subtitle(f"{'Conectado' if ph.get('online') else 'Sin conexión'} · {ph.get('devices_count') or 0} dispositivos")
            self.cred_immich_url.set_text(str(sv.get("immich_url") or ""))
            self.cred_duck_dom.set_text(str(sv.get("duckdns_domain") or ""))

        _run_bg(_req, _done)

    def _toggle_credentials_lock(self):
        if not self._creds_edit_locked:
            cdlg = Adw.AlertDialog(
                heading=i18n_t("creds.lock_confirm_title", fallback="Confirmar bloqueo de edición"),
                body=i18n_t(
                    "creds.lock_confirm_desc",
                    fallback="Mientras el bloqueo esté activo no se podrán modificar credenciales ni endpoints hasta desbloquear con la contraseña maestra.",
                ),
            )
            cdlg.add_response("cancel", i18n_t("common.cancel", fallback="Cancelar"))
            cdlg.add_response("lock", i18n_t("creds.lock_confirm_btn", fallback="Confirmar bloqueo"))
            cdlg.set_response_appearance("lock", Adw.ResponseAppearance.DESTRUCTIVE)

            def _on_lock_resp(_d, resp_id):
                if resp_id != "lock":
                    return
                _run_bg(
                    lambda: self.conn.api_post("/api/settings/credentials/lock", {"action": "lock"}, timeout=6.0),
                    lambda res: (
                        self.on_toast(_resp_msg(res, i18n_t("creds.locked_toast", fallback="Edición bloqueada"))),
                        self.refresh_credentials(),
                    ),
                )

            cdlg.connect("response", _on_lock_resp)
            cdlg.present(self.get_root())
            return
        dlg = Adw.AlertDialog(
            heading=i18n_t("creds.unlock_modal_title", fallback="Desbloquear edición de credenciales"),
            body=i18n_t("creds.unlock_modal_desc", fallback="Introduce la contraseña maestra para habilitar la edición."),
        )
        pw_entry = Gtk.PasswordEntry()
        pw_entry.set_show_peek_icon(True)
        pw_entry.set_property("placeholder-text", i18n_t("creds.unlock_master_key_placeholder", fallback="Contraseña maestra..."))
        dlg.set_extra_child(pw_entry)
        dlg.add_response("cancel", i18n_t("common.cancel", fallback="Cancelar"))
        dlg.add_response("unlock", i18n_t("creds.unlock_confirm_btn", fallback="Desbloquear"))
        dlg.set_response_appearance("unlock", Adw.ResponseAppearance.SUGGESTED)

        def _on_resp(_d, resp_id):
            if resp_id != "unlock":
                return
            mk = pw_entry.get_text()
            _run_bg(
                lambda: self.conn.api_post("/api/settings/credentials/lock", {"action": "unlock", "master_key": mk}, timeout=8.0),
                lambda res: (
                    self.on_toast(_resp_msg(res, i18n_t("creds.unlocked_toast", fallback="Edición desbloqueada"))),
                    self.refresh_credentials() if _is_http_ok(res) else None,
                ),
            )

        dlg.connect("response", _on_resp)
        dlg.present(self.get_root())

    def _creds_test(self, target):
        if target == "router":
            payload = {
                "action": "test_router",
                "router": {
                    "router_ip": self.cred_r_ip.get_text().strip(),
                    "router_port": int(self.cred_r_port.get_text().strip() or "22") if self.cred_r_port.get_text().strip().isdigit() else 22,
                    "router_user": self.cred_r_user.get_text().strip(),
                    "router_pass": self.cred_r_pass.get_text(),
                },
            }
        else:
            payload = {
                "action": "test_pihole",
                "pihole": {
                    "mode": self._creds_pihole_mode,
                    "db_path": self.cred_ph_db.get_text().strip(),
                    "url": self.cred_ph_url.get_text().strip(),
                    "password": self.cred_ph_pass.get_text(),
                },
            }
        _run_bg(
            lambda: self.conn.api_post("/api/settings/credentials", payload, timeout=12.0),
            lambda res: self.on_toast(_resp_msg(res, "Prueba completada")),
        )

    def _creds_save(self, section, lock_after=False):
        payload = {"action": "save", "lock_after_save": bool(lock_after)}
        if section == "router":
            payload["router"] = {
                "router_ip": self.cred_r_ip.get_text().strip(),
                "router_port": int(self.cred_r_port.get_text().strip() or "22") if self.cred_r_port.get_text().strip().isdigit() else 22,
                "router_user": self.cred_r_user.get_text().strip(),
                "router_pass": self.cred_r_pass.get_text(),
            }
        elif section == "pihole":
            payload["pihole"] = {
                "mode": self._creds_pihole_mode,
                "db_path": self.cred_ph_db.get_text().strip(),
                "url": self.cred_ph_url.get_text().strip(),
                "password": self.cred_ph_pass.get_text(),
            }
        else:
            payload["services"] = {
                "gemini_api_key": self.cred_gemini_key.get_text().strip(),
                "immich_url": self.cred_immich_url.get_text().strip(),
                "immich_api_key": self.cred_immich_key.get_text().strip(),
                "duckdns_domain": self.cred_duck_dom.get_text().strip(),
                "duckdns_token": self.cred_duck_tok.get_text().strip(),
                "telegram_bot_token": self.cred_tg_tok.get_text().strip(),
            }

        def _done(res):
            self.on_toast(_resp_msg(res, i18n_t("creds.saved_toast", fallback="Credenciales guardadas")))
            if _is_http_ok(res):
                for e in (self.cred_r_pass, self.cred_ph_pass, self.cred_gemini_key, self.cred_immich_key, self.cred_duck_tok, self.cred_tg_tok):
                    e.set_text("")
            self.refresh_credentials()

        _run_bg(lambda: self.conn.api_post("/api/settings/credentials", payload, timeout=12.0), _done)

    def _render_ai_faults(self, items):
        _clear_list_box(self.ai_faults_list)
        if not items:
            self.ai_faults_grp.set_visible(False)
            return
        self.ai_faults_grp.set_visible(True)
        for it in items[:12]:
            if not isinstance(it, dict):
                continue
            lvl = str(it.get("danger_level") or "medium").upper()
            title = f"[{lvl}] {it.get('title') or it.get('unit') or 'Diagnóstico'}"
            sub = f"{it.get('summary') or ''}  →  {it.get('solution') or ''}".strip(" →")
            row = Adw.ActionRow(title=title, subtitle=sub)
            btn_g = Gtk.Button(label=i18n_t("more.ai_fault_search_google", fallback="Buscar en Google"))
            btn_g.set_icon_name("system-search-symbolic")
            btn_g.set_valign(Gtk.Align.CENTER)
            g_url = _build_google_error_url(it)
            btn_g.connect("clicked", lambda _b, u=g_url: _open_external_url(u))
            row.add_suffix(btn_g)
            self.ai_faults_list.append(row)

    def _ai_simplify_logs(self):
        self.on_toast("Analizando fallos con IA...")
        faults_payload = list(self._sys_faults)

        def _req():
            return self.conn.api_post("/api/system/logs/ai-simplify", {"faults": faults_payload, "lang": self.conn.ui_locale or "es"}, timeout=20.0)

        def _done(res):
            body = _resp_body(res) or {}
            insights = body.get("insights") if isinstance(body.get("insights"), dict) else {}
            hist = body.get("history") if isinstance(body.get("history"), list) else []
            items = list(insights.values()) if insights else hist
            if items and _is_http_ok(res) and body.get("ok") is not False:
                self._render_ai_faults(items)
                self.on_toast(f"IA: {len(items)} diagnóstico(s) listo(s)")
            elif not _is_http_ok(res) or body.get("ok") is False:
                err_txt = str(body.get("error") or _resp_msg(res, "Error al simplificar con IA"))
                err_code = str(body.get("code") or "")
                _clear_list_box(self.ai_faults_list)
                self.ai_faults_grp.set_visible(True)
                row = Adw.ActionRow(
                    title=i18n_t("more.ai_fault_error_title", fallback="Error al simplificar con IA") + (f" · {err_code}" if err_code else ""),
                    subtitle=err_txt,
                )
                btn_g = Gtk.Button(label=i18n_t("more.ai_fault_error_google_btn", fallback="Buscar error en Google"))
                btn_g.set_icon_name("system-search-symbolic")
                btn_g.add_css_class("destructive-action")
                btn_g.set_valign(Gtk.Align.CENTER)
                g_url = _build_google_error_url({"unit": "ai simplify", "code": err_code, "error": err_txt, "google_query": body.get("google_query")})
                btn_g.connect("clicked", lambda _b, u=g_url: _open_external_url(u))
                row.add_suffix(btn_g)
                self.ai_faults_list.append(row)
                self.on_toast(err_txt)
            else:
                self.on_toast(str(body.get("error") or "Sin fallos pendientes para analizar"))

        _run_bg(_req, _done)

    def _on_nlog_tick(self):
        if self.stack.get_visible_child_name() != "native-logs":
            self._nlog_timer_id = None
            return False
        if not self._nlog_paused:
            self.refresh_native_logs(reset=False)
        return True

    def _toggle_nlog_pause(self):
        self._nlog_paused = not self._nlog_paused
        self.btn_nlog_pause.set_label(
            i18n_t("console.resume_btn", fallback="Reanudar")
            if self._nlog_paused
            else i18n_t("console.pause_btn", fallback="Pausar")
        )

    def _copy_native_logs(self):
        start, end = self.nlog_buf.get_bounds()
        txt = self.nlog_buf.get_text(start, end, False)
        cb = Gdk.Display.get_default().get_clipboard()
        cb.set(txt)
        self.on_toast(i18n_t("native_logs.copied", fallback="Logs copiados al portapapeles"))

    def _on_nlog_platform(self, plat):
        self._nlog_platform = plat
        self.refresh_native_logs(reset=True)

    def _on_nlog_win(self, win):
        self._nlog_window = win
        self.refresh_native_logs(reset=True)

    def _on_nlog_lvl(self, lvl):
        self._nlog_level = lvl
        self.refresh_native_logs(reset=True)

    def _upload_native_logs_now(self):
        self.btn_nlog_upload.set_sensitive(False)
        self.on_toast(i18n_t("native_logs.uploading", fallback="Subiendo logs..."))

        def _req():
            return self.conn.flush_native_logs_now(include_recent_on_empty=True)

        def _done(res):
            self.btn_nlog_upload.set_sensitive(True)
            ok, _cnt, msg = res
            self.on_toast(msg or (i18n_t("native_logs.uploaded_ok", {"count": _cnt}, fallback=f"{_cnt} registros subidos") if ok else i18n_t("native_logs.load_error", fallback="Error subiendo logs")))
            if ok:
                self.refresh_native_logs(reset=True)

        _run_bg(_req, _done)

    def _clear_native_logs(self):
        plat = self._nlog_platform

        def _req():
            qs = urllib.parse.urlencode({"platform": plat}) if plat != "all" else ""
            return self.conn.api_delete("/api/native-logs" + (f"?{qs}" if qs else ""), timeout=8.0)

        def _done(res):
            body = _resp_body(res) or {}
            deleted = int(body.get("deleted") or 0) if isinstance(body, dict) else 0
            if _is_http_ok(res):
                self.on_toast(i18n_t("native_logs.cleared_ok", {"count": deleted}, fallback=f"{deleted} registros eliminados"))
                self.refresh_native_logs(reset=True)
            else:
                self.on_toast(_resp_msg(res, i18n_t("native_logs.load_error", fallback="Error eliminando logs")))

        _run_bg(_req, _done)

    def refresh_native_logs(self, reset=False):
        self._nlog_seq += 1
        seq = self._nlog_seq
        if reset:
            self._nlog_last_id = 0
        plat = self._nlog_platform
        win = self._nlog_window
        lvl = self._nlog_level
        q = self.entry_nlog_search.get_text().strip()
        after_id = self._nlog_last_id if (not reset and self._nlog_last_id > 0) else None

        def _req():
            params = {"window": win, "platform": plat, "level": lvl, "limit": "250"}
            if q:
                params["q"] = q
            if after_id is not None:
                params["after_id"] = str(after_id)
            data, code = self.conn.api_get("/api/native-logs?" + urllib.parse.urlencode(params), timeout=6.0)
            return data if code == 200 and isinstance(data, dict) else None

        def _done(payload):
            if seq != self._nlog_seq or not isinstance(payload, dict):
                return
            cp = payload.get("counts_by_platform") or {}
            cl = payload.get("counts_by_level") or {}
            devs = payload.get("devices") or []
            ret_d = int(payload.get("retention_days") or 7)
            tot_r = int(payload.get("total_retained") or 0)
            self.nlog_summary_lbl.set_text(
                f"Retención {ret_d}d · {tot_r} entradas · {len(devs)} dispositivos · "
                f"Ubuntu {cp.get('ubuntu', 0)} · Android {cp.get('android', 0)} · TV {cp.get('android_tv', 0)} · Err {cl.get('ERROR', 0)}"
            )
            entries = payload.get("entries") or []
            lines = []
            max_id = self._nlog_last_id
            for item in entries[-300:]:
                if not isinstance(item, dict):
                    continue
                eid = int(item.get("id") or 0)
                if eid > max_id:
                    max_id = eid
                p_code = {"ubuntu": "UBU", "android": "AND", "android_tv": "TV"}.get(str(item.get("platform") or "").lower(), "APP")
                ver = f" v{item.get('app_version')}" if item.get("app_version") else ""
                dev_n = item.get("device_name") or item.get("device_id") or "app"
                lines.append(
                    f"[{item.get('time_str') or ''}] [{p_code}] [{item.get('level') or 'INFO'}] [{dev_n}{ver}] [{item.get('tag') or 'app'}] {item.get('message') or ''}"
                )
            self._nlog_last_id = max_id
            if reset:
                self.nlog_buf.set_text("\n".join(lines) if lines else i18n_t("native_logs.empty", fallback="Todavía no se han recibido logs de aplicaciones nativas."))
            elif lines:
                end_it = self.nlog_buf.get_end_iter()
                cur_txt = self.nlog_buf.get_text(self.nlog_buf.get_start_iter(), end_it, False)
                if cur_txt == i18n_t("native_logs.empty", fallback="Todavía no se han recibido logs de aplicaciones nativas."):
                    self.nlog_buf.set_text("\n".join(lines))
                else:
                    self.nlog_buf.insert(end_it, "\n" + "\n".join(lines))

        _run_bg(_req, _done)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        vi = data.get("version_info") or {}
        cur = vi.get("local_version") or vi.get("current_version") or vi.get("version") or get_server_bundled_version()
        rem = vi.get("remote_version") or vi.get("github_version") or cur
        self.row_web_local.set_subtitle(f"v{cur}")
        self.row_web_github.set_subtitle(f"v{rem} · {'Actualización disponible' if vi.get('update_available') else 'Al día'}")


class DexView(Gtk.Box):
    """Vista Samsung DeX / Proyección USB (exclusiva de Ubuntu Nativo, 100 % asíncrona)."""

    def __init__(self, dex_controller, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.dex = dex_controller
        self.on_toast = on_toast
        self._devices = []

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.status_banner = Adw.PreferencesGroup(title="Samsung DeX y Modo Escritorio USB")
        self.row_status = Adw.ActionRow(title="Estado USB", subtitle="Esperando dispositivo móvil por cable USB...")
        btn_scan = Gtk.Button(label="Detectar USB")
        btn_scan.set_valign(Gtk.Align.CENTER)
        btn_scan.connect("clicked", lambda _b: self.refresh_usb())
        self.row_status.add_suffix(btn_scan)
        self.status_banner.add(self.row_status)
        body.append(self.status_banner)

        cfg_grp = Adw.PreferencesGroup(title="Configuración de Proyección")
        self._dev_choices = []
        self.dd_dev = Gtk.DropDown.new_from_strings(["Detección automática"])
        row_dev = Adw.ActionRow(title="Dispositivo objetivo")
        self.dd_dev.set_valign(Gtk.Align.CENTER)
        row_dev.add_suffix(self.dd_dev)
        cfg_grp.add(row_dev)

        self.res_options = ["1920x1080", "2560x1440", "1600x900", "1280x720"]
        self.dd_res = Gtk.DropDown.new_from_strings(self.res_options)
        row_res = Adw.ActionRow(title="Resolución virtual")
        self.dd_res.set_valign(Gtk.Align.CENTER)
        row_res.add_suffix(self.dd_res)
        cfg_grp.add(row_res)

        self.fps_options = ["60", "30"]
        self.dd_fps = Gtk.DropDown.new_from_strings(["60 FPS", "30 FPS"])
        row_fps = Adw.ActionRow(title="Tasa de refresco")
        self.dd_fps.set_valign(Gtk.Align.CENTER)
        row_fps.add_suffix(self.dd_fps)
        cfg_grp.add(row_fps)

        self.sw_fullscreen = Adw.SwitchRow(title="Pantalla completa")
        self.sw_uhid = Adw.SwitchRow(title="Teclado y ratón físico UHID")
        self.sw_uhid.set_active(True)
        self.sw_screen_off = Adw.SwitchRow(title="Apagar pantalla del teléfono")
        cfg_grp.add(self.sw_fullscreen)
        cfg_grp.add(self.sw_uhid)
        cfg_grp.add(self.sw_screen_off)
        body.append(cfg_grp)

        act_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.btn_start = Gtk.Button(label="Iniciar Proyección DeX USB")
        self.btn_start.add_css_class("suggested-action")
        self.btn_start.connect("clicked", lambda _b: self._start_dex())
        btn_stop = Gtk.Button(label="Detener Proyección")
        btn_stop.add_css_class("destructive-action")
        btn_stop.connect("clicked", lambda _b: self._stop_dex())
        act_box.append(self.btn_start)
        act_box.append(btn_stop)
        body.append(act_box)

        self.dev_list = Gtk.ListBox()
        self.dev_list.add_css_class("boxed-list")
        self.dev_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dev_grp = Adw.PreferencesGroup(title="Dispositivos Android USB Detectados")
        dev_grp.add(self.dev_list)
        body.append(dev_grp)

    def refresh_usb(self):
        def _req():
            deps = self.dex.check_dependencies(auto_install=False)
            devs = self.dex.list_connected_devices(usb_only=True)
            return {"deps": deps, "devs": devs, "running": self.dex.is_session_running()}

        def _done(res):
            deps = res.get("deps") or {}
            devs = res.get("devs") or []
            running = bool(res.get("running"))
            self._devices = devs
            if running:
                self.row_status.set_subtitle("Proyección USB activa")
            elif not deps.get("ready"):
                self.row_status.set_subtitle("Faltan dependencias locales: adb / scrcpy")
            elif devs:
                self.row_status.set_subtitle(f"{len(devs)} dispositivo(s) USB listo(s)")
            else:
                self.row_status.set_subtitle("Esperando dispositivo móvil por cable USB...")

            if devs:
                self._dev_choices = [d["id"] for d in devs]
                self.dd_dev.set_model(Gtk.StringList.new([f"{d.get('model') or d['id']} ({d['id']})" for d in devs]))
            else:
                self._dev_choices = []
                self.dd_dev.set_model(Gtk.StringList.new(["Detección automática"]))

            _clear_list_box(self.dev_list)
            if not devs:
                self.dev_list.append(Adw.ActionRow(title="Sin dispositivos Android conectados por USB"))
                return
            for d in devs:
                self.dev_list.append(Adw.ActionRow(title=str(d.get("model") or d.get("id")), subtitle=f"Serie {d.get('serial')} · Android {d.get('android_version') or '?'} · {d.get('state')}"))

        _run_bg(_req, _done)

    def _start_dex(self):
        res_idx = self.dd_res.get_selected()
        res_str = self.res_options[res_idx] if 0 <= res_idx < len(self.res_options) else "1920x1080"
        fps_idx = self.dd_fps.get_selected()
        fps_val = int(self.fps_options[fps_idx]) if 0 <= fps_idx < len(self.fps_options) else 60
        idx = self.dd_dev.get_selected()
        dev_id = self._dev_choices[idx] if 0 <= idx < len(self._dev_choices) else (self._devices[0]["id"] if self._devices else None)
        fs = self.sw_fullscreen.get_active()
        uhid = self.sw_uhid.get_active()
        off = self.sw_screen_off.get_active()
        self.btn_start.set_sensitive(False)

        def _req():
            return self.dex.start_dex_session(
                device_id=dev_id,
                resolution=res_str,
                fullscreen=fs,
                max_fps=fps_val,
                use_uhid=uhid,
                turn_screen_off=off,
            )

        def _done(ok):
            self.btn_start.set_sensitive(True)
            self.on_toast("Iniciando proyección USB..." if ok is True else "Conecta y autoriza un dispositivo Android por USB")
            self.refresh_usb()

        _run_bg(_req, _done)

    def _stop_dex(self):
        stopped = self.dex.stop_dex_session()
        self.on_toast("Proyección USB detenida" if stopped else "No había ninguna proyección activa")
        self.refresh_usb()
