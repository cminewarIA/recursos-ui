#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Vistas 100 % Nativas en GTK 4 + Libadwaita
Paridad funcional completa con la interfaz web para todos los dominios:
- Inicio (Overview, KPIs, alertas del sistema, tráfico en vivo, latencia ping, seguridad)
- Equipo (CPU + sensores térmicos + top procesos, RAM + top procesos, GPU, Almacenamiento, ventana histórica 1h/6h/24h)
- Red (Tráfico WAN/LAN + historial Ping, Speedtest WAN/local + borrado, Mapa GeoIP + filtros/IA/limpiar,
       Fail2ban + selector jail + historial completo, DNS/Pi-hole/Top clientes/DuckDNS logs,
       Dispositivos LAN + WoL + apagado remoto + bóveda SSH router)
- Programas (Procesos orden CPU/RAM, Docker con Start/Restart/Stop, Servicios systemd con Start/Restart/Stop,
             Multimedia Emby/Torrents, Bot Telegram completo con switches/whitelist/actividad)
- Sistema (4 versiones desacopladas Web/GitHub/Ubuntu/Android + Auto-Update + commits,
           Dispositivos certificados con Renombrar/Revocar, Consola filtrable + Fallos/Unidades + IA + VTE 4,
           Manual Nativo, Preferencias)
- DeX USB (Exclusivo Ubuntu Nativo: scrcpy + adb)
"""

import os
import threading
import urllib.parse

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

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
)
from native_core import (
    fmt_bytes,
    fmt_pct,
    fmt_speed,
    fmt_temp,
    get_android_client_version,
    get_app_version,
    get_server_bundled_version,
    get_supported_locales,
    i18n_t,
    sync_dictionary_ota,
)


def _run_bg(fn, on_done=None):
    def _worker():
        try:
            res = fn()
        except Exception as exc:
            res = {"_error": str(exc)}
        if callable(on_done):
            GLib.idle_add(lambda: (on_done(res), False)[1])

    threading.Thread(target=_worker, daemon=True).start()


def _clear_list_box(lb):
    child = lb.get_first_child()
    while child is not None:
        nxt = child.get_next_sibling()
        lb.remove(child)
        child = nxt


def _make_scrolled_clamp(max_width=1160):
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


def _make_subtab_bar(tabs, on_select):
    """Barra segmentada nativa para subsecciones de cada dominio."""
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
    box.add_css_class("linked")
    box.set_halign(Gtk.Align.START)
    first_btn = None
    btns = {}
    for tab_id, label in tabs:
        btn = Gtk.ToggleButton(label=label)
        if first_btn is None:
            first_btn = btn
            btn.set_active(True)
        else:
            btn.set_group(first_btn)
        btn.connect("toggled", lambda b, tid=tab_id: on_select(tid) if b.get_active() else None)
        box.append(btn)
        btns[tab_id] = btn
    return box, btns


class OverviewView(Gtk.Box):
    """Vista Inicio: KPIs ejecutivos, alertas del sistema, tráfico en vivo, latencia y accesos rápidos."""

    def __init__(self, conn, on_toast, on_navigate):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self.on_navigate = on_navigate
        self._cpu_hist = []
        self._ram_hist = []
        self._wan_rx_hist = []
        self._wan_tx_hist = []

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        # Banner de alertas del sistema (visible solo si hay fallos activos)
        self.alerts_group = Adw.PreferencesGroup(title="Alertas del Sistema")
        self.alerts_group.set_visible(False)
        self.row_alerts = Adw.ActionRow(title="Sin fallos activos", subtitle="")
        btn_open_alerts = Gtk.Button(label="Abrir consola")
        btn_open_alerts.add_css_class("warning")
        btn_open_alerts.set_valign(Gtk.Align.CENTER)
        btn_open_alerts.connect("clicked", lambda _b: self.on_navigate("sistema", "console"))
        self.row_alerts.add_suffix(btn_open_alerts)
        self.alerts_group.add(self.row_alerts)
        body.append(self.alerts_group)

        # Hero estado del servidor
        self.hero_group = Adw.PreferencesGroup(
            title=i18n_t("nav.overview", fallback="Resumen del Servidor")
        )
        self.row_host = Adw.ActionRow(title="Servidor", subtitle="Conectando...")
        self.lbl_uptime = _make_mono_label("—", ["dim-label"])
        self.row_host.add_suffix(self.lbl_uptime)
        self.hero_group.add(self.row_host)
        body.append(self.hero_group)

        # Anillos KPI (CPU, RAM, GPU, Disco)
        kpi_flow = Gtk.FlowBox()
        kpi_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        kpi_flow.set_homogeneous(True)
        kpi_flow.set_max_children_per_line(4)
        kpi_flow.set_min_children_per_line(2)
        kpi_flow.set_row_spacing(12)
        kpi_flow.set_column_spacing(12)

        self.gauge_cpu = RadialGaugeWidget(title="CPU")
        self.gauge_ram = RadialGaugeWidget(title="RAM")
        self.gauge_gpu = RadialGaugeWidget(title="GPU")
        self.gauge_disk = RadialGaugeWidget(title=i18n_t("nav.storage", fallback="Disco"))
        for g in (self.gauge_cpu, self.gauge_ram, self.gauge_gpu, self.gauge_disk):
            kpi_flow.append(_make_card_frame(g))
        body.append(kpi_flow)

        # Gráficas en vivo (CPU/RAM + Tráfico WAN)
        charts_grid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        charts_grid.set_homogeneous(True)
        self.chart_sys = AreaChartWidget(title="CPU / RAM", unit="%", height=164, primary_level="nominal", secondary_level="info")
        self.chart_net = AreaChartWidget(title="Tráfico WAN (RX / TX)", unit="B/s", height=164, primary_level="info", secondary_level="secondary")
        charts_grid.append(_make_card_frame(self.chart_sys))
        charts_grid.append(_make_card_frame(self.chart_net))
        body.append(charts_grid)

        # Resumen de Red, Latencia y Seguridad
        self.net_group = Adw.PreferencesGroup(title=i18n_t("nav.network", fallback="Red y Seguridad"))
        self.row_wan = Adw.ActionRow(title="Tráfico WAN", subtitle="Entrada / Salida en tiempo real")
        self.lbl_wan = _make_mono_label("—")
        self.row_wan.add_suffix(self.lbl_wan)
        self.net_group.add(self.row_wan)

        self.row_lan = Adw.ActionRow(title="Tráfico LAN", subtitle="Red local y dispositivos conectados")
        self.lbl_lan = _make_mono_label("—")
        self.row_lan.add_suffix(self.lbl_lan)
        self.net_group.add(self.row_lan)

        self.row_ping = Adw.ActionRow(title="Latencia Ping", subtitle="Objetivos monitorizados")
        self.lbl_ping = _make_mono_label("—")
        self.row_ping.add_suffix(self.lbl_ping)
        self.net_group.add(self.row_ping)

        self.row_sec = Adw.ActionRow(title="Seguridad (Fail2ban / Pi-hole)", subtitle="Estado de protección activa")
        self.lbl_sec = _make_mono_label("—")
        self.row_sec.add_suffix(self.lbl_sec)
        self.net_group.add(self.row_sec)
        body.append(self.net_group)

        # Accesos rápidos con deep-linking directo
        quick_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for label, target, sub in (
            (i18n_t("nav.equipment", fallback="Ver Equipo"), "equipo", "cpu"),
            (i18n_t("nav.network", fallback="Mapa GeoIP"), "red", "map"),
            ("Speedtest", "red", "speedtest"),
            (i18n_t("nav.programs", fallback="Programas"), "programas", "processes"),
            (i18n_t("nav.more", fallback="Sistema"), "sistema", "updates"),
        ):
            btn = Gtk.Button(label=label)
            btn.connect("clicked", lambda _b, t=target, s=sub: self.on_navigate(t, s))
            quick_box.append(btn)
        body.append(quick_box)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        sys_d = data.get("system") or {}
        cpu = data.get("cpu") or {}
        ram = data.get("ram") or {}
        gpu = data.get("gpu") or {}
        disks = data.get("disks") or []
        net = data.get("net") or {}
        sec = data.get("security") or {}
        wifi_sum = data.get("wifi_summary") or {}
        sys_errs = data.get("system_errors") or {}

        err_total = int(sys_errs.get("total_errors") or 0)
        failed_units = sys_errs.get("failed_units") or []
        if err_total > 0 or failed_units:
            self.alerts_group.set_visible(True)
            self.row_alerts.set_title(f"{err_total} fallo(s) reciente(s) del sistema")
            if failed_units:
                self.row_alerts.set_subtitle(f"Unidades con error: {', '.join(str(u) for u in failed_units[:4])}")
            else:
                self.row_alerts.set_subtitle("Pulsa 'Abrir consola' para revisar o analizar con IA")
        else:
            self.alerts_group.set_visible(False)

        host = sys_d.get("hostname") or "Servidor"
        os_str = sys_d.get("os") or "Linux"
        kernel = sys_d.get("kernel") or ""
        ip_loc = sys_d.get("local_ip") or net.get("local_ip") or ""
        self.row_host.set_title(f"{host}  ({ip_loc})" if ip_loc else host)
        self.row_host.set_subtitle(f"{os_str} · {kernel}".strip(" ·"))
        self.lbl_uptime.set_text(str(sys_d.get("uptime_str") or "—"))

        cpu_pct = float(cpu.get("usage_percent") or 0.0)
        cpu_temp = cpu.get("temp_c")
        self.gauge_cpu.update_value(
            cpu_pct,
            f"{cpu_pct:.0f}%",
            subtitle=fmt_temp(cpu_temp) if cpu_temp is not None else f"{cpu.get('logical_cores', 1)} hilos",
            status_text="Alto" if cpu_pct >= 80 else "Óptimo",
        )

        ram_pct = float(ram.get("percent") or 0.0)
        self.gauge_ram.update_value(
            ram_pct,
            f"{ram_pct:.0f}%",
            subtitle=f"{fmt_bytes(ram.get('used_bytes'))}/{fmt_bytes(ram.get('total_bytes'))}",
            status_text="Alto" if ram_pct >= 85 else "Óptimo",
        )

        gpu_avail = bool(gpu.get("available") or gpu.get("active"))
        gpu_pct = float(gpu.get("gpu_util_percent") or gpu.get("usage_percent") or 0.0) if gpu_avail else 0.0
        self.gauge_gpu.update_value(
            gpu_pct,
            f"{gpu_pct:.0f}%" if gpu_avail else "N/A",
            subtitle=fmt_temp(gpu.get("temp_c") or gpu.get("temperature")) if gpu_avail else "Sin GPU",
            status_text="Activa" if gpu_avail else "Inactiva",
            level="info" if gpu_avail else "nominal",
        )

        primary_disk = next((d for d in disks if d.get("mountpoint") == "/"), disks[0] if disks else None)
        disk_pct = float((primary_disk or {}).get("percent") or 0.0)
        self.gauge_disk.update_value(
            disk_pct,
            f"{disk_pct:.0f}%",
            subtitle=f"{fmt_bytes((primary_disk or {}).get('free_bytes'))} libre" if primary_disk else "—",
            status_text="Lleno" if disk_pct >= 88 else "Óptimo",
        )

        # Series en vivo (ventana móvil 60 muestras)
        self._cpu_hist.append(cpu_pct)
        self._ram_hist.append(ram_pct)
        wan_rx = float(net.get("wan_rx_bytes_sec") if net.get("wan_rx_bytes_sec") is not None else net.get("rx_bytes_sec") or 0.0)
        wan_tx = float(net.get("wan_tx_bytes_sec") if net.get("wan_tx_bytes_sec") is not None else net.get("tx_bytes_sec") or 0.0)
        self._wan_rx_hist.append(wan_rx)
        self._wan_tx_hist.append(wan_tx)
        for arr in (self._cpu_hist, self._ram_hist, self._wan_rx_hist, self._wan_tx_hist):
            if len(arr) > 60:
                del arr[0]

        self.chart_sys.set_data(self._cpu_hist, self._ram_hist, label_a="CPU %", label_b="RAM %", fixed_max=100.0)
        self.chart_net.set_data(self._wan_rx_hist, self._wan_tx_hist, label_a="Descarga WAN", label_b="Subida WAN")

        lan_rx = float(net.get("lan_rx_bytes_sec") or 0.0)
        lan_tx = float(net.get("lan_tx_bytes_sec") or 0.0)
        self.lbl_wan.set_text(f"↓ {fmt_speed(wan_rx)}   ↑ {fmt_speed(wan_tx)}")
        online_dev = wifi_sum.get("online_clients")
        dev_str = f" · {online_dev} equipos" if online_dev is not None else ""
        self.lbl_lan.set_text(f"↓ {fmt_speed(lan_rx)}   ↑ {fmt_speed(lan_tx)}{dev_str}")

        ping_targets = (net.get("ping_latency") or {}).get("targets") or []
        if ping_targets:
            p_parts = []
            for pt in ping_targets[:3]:
                ms = pt.get("last_ms")
                lbl = pt.get("label") or pt.get("ip") or "Ping"
                p_parts.append(f"{lbl}: {float(ms):.1f} ms" if ms is not None else f"{lbl}: —")
            self.lbl_ping.set_text("  ·  ".join(p_parts))
        else:
            self.lbl_ping.set_text("—")

        f2b = sec.get("fail2ban") or {}
        pih = sec.get("pihole") or {}
        banned = f2b.get("total_banned", len(f2b.get("banned_ips") or []))
        blocked_pct = pih.get("percent_blocked") or pih.get("ads_percentage_today") or 0.0
        self.lbl_sec.set_text(f"Fail2ban: {banned} bloqueadas · DNS: {float(blocked_pct):.1f}% bloq.")


class EquipmentView(Gtk.Box):
    """Vista Equipo: CPU (+ sensores térmicos + top procesos), RAM (+ top procesos), GPU y Almacenamiento con historial 1h/6h/24h."""

    def __init__(self, conn, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self._history_loaded = False
        self._history_window_sec = 3600

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        tab_bar, self._tab_btns = _make_subtab_bar(
            [("cpu", "CPU"), ("ram", "RAM"), ("gpu", "GPU"), ("storage", "Almacenamiento")],
            lambda tid: self.stack.set_visible_child_name(tid),
        )
        top_bar.append(tab_bar)

        # Selector de ventana histórica SQLite (1h / 6h / 24h)
        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        top_bar.append(spacer)
        win_bar, _ = _make_subtab_bar(
            [("3600", "1h"), ("21600", "6h"), ("86400", "24h")],
            self._on_history_window,
        )
        top_bar.append(win_bar)

        body.append(top_bar)
        body.append(self.stack)

        # --- Subvista CPU ---
        cpu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.cpu_info_group = Adw.PreferencesGroup(title="Procesador")
        self.row_cpu_model = Adw.ActionRow(title="Modelo", subtitle="—")
        self.lbl_cpu_stats = _make_mono_label("—")
        self.row_cpu_model.add_suffix(self.lbl_cpu_stats)
        self.cpu_info_group.add(self.row_cpu_model)
        cpu_box.append(self.cpu_info_group)

        self.chart_cpu_hist = AreaChartWidget(title="Historial CPU (%)", unit="%", height=180, primary_level="nominal")
        cpu_box.append(_make_card_frame(self.chart_cpu_hist))

        self.cores_bars = HorizontalBarListWidget(row_height=26)
        cores_group = Adw.PreferencesGroup(title="Uso por núcleo")
        cores_group.add(_make_card_frame(self.cores_bars))
        cpu_box.append(cores_group)

        self.thermal_list = Gtk.ListBox()
        self.thermal_list.add_css_class("boxed-list")
        self.thermal_list.set_selection_mode(Gtk.SelectionMode.NONE)
        thermal_grp = Adw.PreferencesGroup(title="Sensores Térmicos")
        thermal_grp.add(self.thermal_list)
        cpu_box.append(thermal_grp)

        self.top_cpu_list = Gtk.ListBox()
        self.top_cpu_list.add_css_class("boxed-list")
        self.top_cpu_list.set_selection_mode(Gtk.SelectionMode.NONE)
        top_cpu_grp = Adw.PreferencesGroup(title="Top Procesos por CPU")
        top_cpu_grp.add(self.top_cpu_list)
        cpu_box.append(top_cpu_grp)
        self.stack.add_named(cpu_box, "cpu")

        # --- Subvista RAM ---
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

        self.chart_ram_hist = AreaChartWidget(title="Historial Memoria RAM (%)", unit="%", height=180, primary_level="info")
        ram_box.append(_make_card_frame(self.chart_ram_hist))

        self.top_ram_list = Gtk.ListBox()
        self.top_ram_list.add_css_class("boxed-list")
        self.top_ram_list.set_selection_mode(Gtk.SelectionMode.NONE)
        top_ram_grp = Adw.PreferencesGroup(title="Top Procesos por RAM")
        top_ram_grp.add(self.top_ram_list)
        ram_box.append(top_ram_grp)
        self.stack.add_named(ram_box, "ram")

        # --- Subvista GPU ---
        gpu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.gpu_group = Adw.PreferencesGroup(title="Acelerador Gráfico (GPU)")
        self.row_gpu_name = Adw.ActionRow(title="GPU", subtitle="—")
        self.lbl_gpu_meta = _make_mono_label("—")
        self.row_gpu_name.add_suffix(self.lbl_gpu_meta)
        self.gpu_group.add(self.row_gpu_name)

        self.row_gpu_vram = Adw.ActionRow(title="Memoria VRAM")
        self.lbl_gpu_vram = _make_mono_label("—")
        self.row_gpu_vram.add_suffix(self.lbl_gpu_vram)
        self.gpu_group.add(self.row_gpu_vram)

        self.row_gpu_power = Adw.ActionRow(title="Potencia / Relojes / Video")
        self.lbl_gpu_power = _make_mono_label("—")
        self.row_gpu_power.add_suffix(self.lbl_gpu_power)
        self.gpu_group.add(self.row_gpu_power)
        gpu_box.append(self.gpu_group)

        self.chart_gpu_hist = AreaChartWidget(title="Historial GPU (%)", unit="%", height=180, primary_level="secondary")
        gpu_box.append(_make_card_frame(self.chart_gpu_hist))

        self.gpu_procs_list = Gtk.ListBox()
        self.gpu_procs_list.add_css_class("boxed-list")
        self.gpu_procs_list.set_selection_mode(Gtk.SelectionMode.NONE)
        gpu_proc_group = Adw.PreferencesGroup(title="Procesos en GPU")
        gpu_proc_group.add(self.gpu_procs_list)
        gpu_box.append(gpu_proc_group)
        self.stack.add_named(gpu_box, "gpu")

        # --- Subvista Almacenamiento ---
        st_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.chart_disk_io = AreaChartWidget(title="Actividad E/S de Discos (Lectura / Escritura)", unit="B/s", height=170, primary_level="nominal", secondary_level="warning")
        st_box.append(_make_card_frame(self.chart_disk_io))

        self.disks_list = Gtk.ListBox()
        self.disks_list.add_css_class("boxed-list")
        self.disks_list.set_selection_mode(Gtk.SelectionMode.NONE)
        disks_group = Adw.PreferencesGroup(title="Unidades y Volúmenes")
        disks_group.add(self.disks_list)
        st_box.append(disks_group)
        self.stack.add_named(st_box, "storage")

    def select_subtab(self, tid):
        btn = self._tab_btns.get(tid)
        if btn is not None:
            btn.set_active(True)
        self.stack.set_visible_child_name(tid)

    def _on_history_window(self, sec_str):
        try:
            self._history_window_sec = int(sec_str)
        except Exception:
            self._history_window_sec = 3600
        self.load_history()

    def on_shown(self):
        if not self._history_loaded:
            self._history_loaded = True
            self.load_history()

    def load_history(self):
        w = self._history_window_sec

        def _fetch():
            data, code = self.conn.api_get(f"/api/metrics/history?window_sec={w}&limit=180", timeout=6.0)
            return data if code == 200 else None

        def _apply(res):
            if not isinstance(res, dict):
                return
            ser = res.get("series") or {}
            if ser.get("cpu"):
                self.chart_cpu_hist.set_data(ser.get("cpu"), fixed_max=100.0)
            if ser.get("ram"):
                self.chart_ram_hist.set_data(ser.get("ram"), fixed_max=100.0)
            if ser.get("gpu"):
                self.chart_gpu_hist.set_data(ser.get("gpu"), fixed_max=100.0)
            if ser.get("disk_r") or ser.get("disk_w"):
                self.chart_disk_io.set_data(ser.get("disk_r") or [], ser.get("disk_w") or [], label_a="Lectura", label_b="Escritura")

        _run_bg(_fetch, _apply)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        cpu = data.get("cpu") or {}
        self.row_cpu_model.set_title(str(cpu.get("model") or "CPU"))
        freq = cpu.get("freq_mhz")
        load1 = cpu.get("load_1m")
        load5 = cpu.get("load_5m")
        load15 = cpu.get("load_15m")
        sub_parts = [f"{cpu.get('physical_cores', '?')}C / {cpu.get('logical_cores', '?')}T"]
        if freq:
            sub_parts.append(f"{float(freq):.0f} MHz")
        if load1 is not None:
            l_str = f"Load {float(load1):.2f}"
            if load5 is not None and load15 is not None:
                l_str += f" / {float(load5):.2f} / {float(load15):.2f}"
            sub_parts.append(l_str)
        self.row_cpu_model.set_subtitle(" · ".join(sub_parts))
        self.lbl_cpu_stats.set_text(f"{fmt_pct(cpu.get('usage_percent'))}  ·  {fmt_temp(cpu.get('temp_c'))}")

        cores = cpu.get("per_core_percent") or []
        self.cores_bars.set_items([(f"Núcleo {i}", float(v or 0), f"{float(v or 0):.0f}%", None) for i, v in enumerate(cores[:32])])

        # Sensores térmicos
        _clear_list_box(self.thermal_list)
        sensors = cpu.get("thermal_sensors") or []
        if not sensors:
            self.thermal_list.append(Adw.ActionRow(title="Temperatura principal", subtitle=fmt_temp(cpu.get("temp_c"))))
        else:
            for s in sensors[:14]:
                lbl = str(s.get("label") or s.get("name") or "Sensor")
                val = s.get("temp_c") if s.get("temp_c") is not None else s.get("current")
                r = Adw.ActionRow(title=lbl, subtitle=str(s.get("chip") or s.get("source") or ""))
                r.add_suffix(_make_mono_label(fmt_temp(val)))
                self.thermal_list.append(r)

        # Top procesos por CPU y RAM
        procs = data.get("system_processes") or []
        _clear_list_box(self.top_cpu_list)
        top_cpu = sorted(procs, key=lambda p: float(p.get("cpu_norm_percent") or p.get("cpu_percent") or 0), reverse=True)[:6]
        if not top_cpu:
            self.top_cpu_list.append(Adw.ActionRow(title="Sin procesos activos"))
        else:
            for p in top_cpu:
                r = Adw.ActionRow(title=str(p.get("name") or "Proceso"), subtitle=f"PID {p.get('pid')} · {p.get('user') or '—'}")
                r.add_suffix(_make_mono_label(f"{float(p.get('cpu_norm_percent') or p.get('cpu_percent') or 0):.1f}% CPU"))
                self.top_cpu_list.append(r)

        _clear_list_box(self.top_ram_list)
        top_ram = sorted(procs, key=lambda p: float(p.get("mem_mb") or 0), reverse=True)[:6]
        if not top_ram:
            self.top_ram_list.append(Adw.ActionRow(title="Sin procesos activos"))
        else:
            for p in top_ram:
                r = Adw.ActionRow(title=str(p.get("name") or "Proceso"), subtitle=f"PID {p.get('pid')} · {p.get('user') or '—'}")
                r.add_suffix(_make_mono_label(f"{float(p.get('mem_mb') or 0):.0f} MB"))
                self.top_ram_list.append(r)

        ram = data.get("ram") or {}
        self.lbl_ram_used.set_text(f"{fmt_bytes(ram.get('used_bytes'))} / {fmt_bytes(ram.get('total_bytes'))} ({fmt_pct(ram.get('percent'))})")
        self.lbl_ram_cache.set_text(f"{fmt_bytes(ram.get('cached_bytes'))} / {fmt_bytes(ram.get('buffers_bytes'))}")
        zram = " · ZRAM" if ram.get("zram_active") else ""
        self.lbl_ram_swap.set_text(f"{fmt_bytes(ram.get('swap_used_bytes'))} / {fmt_bytes(ram.get('swap_total_bytes'))} ({fmt_pct(ram.get('swap_percent'))}){zram}")

        gpu = data.get("gpu") or {}
        gpu_avail = bool(gpu.get("available") or gpu.get("active"))
        if gpu_avail:
            self.row_gpu_name.set_title(str(gpu.get("name") or "GPU"))
            self.row_gpu_name.set_subtitle(f"Driver {gpu.get('driver') or '—'}")
            self.lbl_gpu_meta.set_text(f"{fmt_pct(gpu.get('gpu_util_percent') or gpu.get('usage_percent'))} · {fmt_temp(gpu.get('temp_c') or gpu.get('temperature'))}")
            v_used = gpu.get("vram_used_mb") or 0
            v_tot = gpu.get("vram_total_mb") or 0
            self.lbl_gpu_vram.set_text(f"{v_used} / {v_tot} MB ({fmt_pct(gpu.get('vram_percent'))})")
            pw = gpu.get("power_watts")
            clk = gpu.get("clock_graphics_mhz")
            self.lbl_gpu_power.set_text(f"{f'{float(pw):.1f} W' if pw is not None else '—'} · {f'{int(clk)} MHz' if clk else '—'}")
            _clear_list_box(self.gpu_procs_list)
            g_procs = gpu.get("processes") or []
            if not g_procs:
                self.gpu_procs_list.append(Adw.ActionRow(title="Sin procesos activos en GPU"))
            else:
                for gp in g_procs[:12]:
                    r = Adw.ActionRow(title=str(gp.get("name") or "Proceso"), subtitle=f"PID {gp.get('pid') or '—'}")
                    r.add_suffix(_make_mono_label(f"{gp.get('vram_mb', 0)} MB"))
                    self.gpu_procs_list.append(r)
        else:
            self.row_gpu_name.set_title("GPU no detectada")
            self.row_gpu_name.set_subtitle("Este servidor no expone telemetría GPU activa")
            self.lbl_gpu_meta.set_text("—")

        # Discos
        disks = data.get("disks") or []
        _clear_list_box(self.disks_list)
        if not disks:
            self.disks_list.append(Adw.ActionRow(title="Sin discos detectados"))
        else:
            for d in disks:
                title = str(d.get("label") or d.get("mountpoint") or "Disco")
                sub = f"{d.get('device') or ''} · {d.get('mountpoint') or ''} · {d.get('transport') or d.get('fstype') or ''}".strip(" ·")
                row = Adw.ActionRow(title=title, subtitle=sub)
                rw = f"R {fmt_speed(d.get('read_bytes_sec'))} / W {fmt_speed(d.get('write_bytes_sec'))}"
                temp_s = f" · {fmt_temp(d.get('temp_c'))}" if d.get("temp_c") is not None else ""
                row.add_suffix(_make_mono_label(f"{fmt_pct(d.get('percent'))} ({fmt_bytes(d.get('used_bytes'))}/{fmt_bytes(d.get('total_bytes'))}) · {rw}{temp_s}"))
                self.disks_list.append(row)


class NetworkView(Gtk.Box):
    """Vista Red: Tráfico + Ping History, Speedtest completo, Mapa GeoIP + IA + filtros, Fail2ban + historial, DNS + logs, LAN + WoL + Shutdown + Router SSH."""

    def __init__(self, conn, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self._selected_geo = None
        self._geo_direction = "all"
        self._all_lan_devices = []
        self._f2b_jails = ["sshd", "recidive", "caddy", "nginx-http-auth"]
        self._wan_rx = []
        self._wan_tx = []
        self._lan_rx = []
        self._lan_tx = []
        self._ping_hist_loaded = False

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, self._tab_btns = _make_subtab_bar(
            [
                ("traffic", "Tráfico"),
                ("speedtest", "Velocidad"),
                ("map", "Mapa GeoIP"),
                ("security", "Seguridad"),
                ("dns", "DNS"),
                ("lan", "Dispositivos LAN"),
            ],
            self._on_subtab,
        )
        body.append(tab_bar)
        body.append(self.stack)

        # --- 1. Tráfico ---
        tr_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.chart_wan = AreaChartWidget(title="Tráfico WAN (Internet)", unit="B/s", height=160, primary_level="info", secondary_level="secondary")
        self.chart_lan = AreaChartWidget(title="Tráfico LAN (Local)", unit="B/s", height=160, primary_level="nominal", secondary_level="warning")
        self.chart_ping_hist = AreaChartWidget(title="Historial Latencia Ping (1h)", unit="ms", height=150, primary_level="info", secondary_level="nominal")
        tr_box.append(_make_card_frame(self.chart_wan))
        tr_box.append(_make_card_frame(self.chart_lan))
        tr_box.append(_make_card_frame(self.chart_ping_hist))

        self.ifaces_list = Gtk.ListBox()
        self.ifaces_list.add_css_class("boxed-list")
        self.ifaces_list.set_selection_mode(Gtk.SelectionMode.NONE)
        if_group = Adw.PreferencesGroup(title="Interfaces de Red y Latencia Ping")
        if_group.add(self.ifaces_list)
        tr_box.append(if_group)
        self.stack.add_named(tr_box, "traffic")

        # --- 2. Test de Velocidad ---
        sp_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        sp_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.btn_run_wan_sp = Gtk.Button(label="Ejecutar Speedtest WAN")
        self.btn_run_wan_sp.add_css_class("suggested-action")
        self.btn_run_wan_sp.connect("clicked", lambda _b: self._start_speedtest("wan"))
        self.btn_run_lan_sp = Gtk.Button(label="Probar Red Local")
        self.btn_run_lan_sp.connect("clicked", lambda _b: self._start_speedtest("local_node"))
        btn_sp_clear = Gtk.Button(label="Limpiar historial")
        btn_sp_clear.add_css_class("destructive-action")
        btn_sp_clear.connect("clicked", lambda _b: self._clear_speedtest_history())
        sp_actions.append(self.btn_run_wan_sp)
        sp_actions.append(self.btn_run_lan_sp)
        sp_actions.append(btn_sp_clear)
        sp_box.append(sp_actions)

        self.sp_progress = Gtk.ProgressBar()
        self.sp_progress.set_show_text(True)
        self.sp_progress.set_text("Listo para medir velocidad")
        sp_box.append(self.sp_progress)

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

        # --- 3. Mapa GeoIP Nativo (Cairo) ---
        map_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        map_toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btn_zin = Gtk.Button(label="+")
        btn_zin.connect("clicked", lambda _b: self.geo_map.adjust_zoom(1.3))
        btn_zout = Gtk.Button(label="−")
        btn_zout.connect("clicked", lambda _b: self.geo_map.adjust_zoom(1.0 / 1.3))
        btn_zrst = Gtk.Button(label="Restablecer")
        btn_zrst.connect("clicked", lambda _b: self.geo_map.reset_view())
        btn_geo_ref = Gtk.Button(label="Actualizar")
        btn_geo_ref.connect("clicked", lambda _b: self.refresh_geoip())
        btn_geo_clr = Gtk.Button(label="Limpiar historial")
        btn_geo_clr.add_css_class("destructive-action")
        btn_geo_clr.connect("clicked", lambda _b: self._clear_geo_history())
        for b in (btn_zin, btn_zout, btn_zrst, btn_geo_ref, btn_geo_clr):
            map_toolbar.append(b)
        map_box.append(map_toolbar)

        # Filtros dirección + búsqueda
        geo_filter_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        dir_bar, _ = _make_subtab_bar(
            [("all", "Todas"), ("in", "Entrantes"), ("out", "Salientes")],
            self._on_geo_dir_change,
        )
        self.entry_geo_search = Gtk.SearchEntry()
        self.entry_geo_search.set_placeholder_text("Filtrar IP, servicio, dominio o país...")
        self.entry_geo_search.set_hexpand(True)
        self.entry_geo_search.connect("activate", lambda _e: self.refresh_geoip())
        btn_geo_find = Gtk.Button(label="Buscar")
        btn_geo_find.connect("clicked", lambda _b: self.refresh_geoip())
        geo_filter_bar.append(dir_bar)
        geo_filter_bar.append(self.entry_geo_search)
        geo_filter_bar.append(btn_geo_find)
        map_box.append(geo_filter_bar)

        self.geo_map = NativeGeoMapWidget(on_select_connection=self._on_geo_selected)
        map_box.append(_make_card_frame(self.geo_map))

        self.geo_inspector = Adw.PreferencesGroup(title="Inspector de Conexión")
        self.row_geo_sel = Adw.ActionRow(title="Pulsa cualquier nodo del mapa", subtitle="Verás IP, país, ISP, puerto, identificación IA y bloqueo rápido")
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

        # Resumen Top Servicios / Top Países
        geo_sum_grp = Adw.PreferencesGroup(title="Resumen GeoIP")
        self.row_geo_services = Adw.ActionRow(title="Top Servicios", subtitle="—")
        self.row_geo_countries = Adw.ActionRow(title="Top Países", subtitle="—")
        geo_sum_grp.add(self.row_geo_services)
        geo_sum_grp.add(self.row_geo_countries)
        map_box.append(geo_sum_grp)

        self.geo_list = Gtk.ListBox()
        self.geo_list.add_css_class("boxed-list")
        self.geo_list.set_selection_mode(Gtk.SelectionMode.NONE)
        geo_list_grp = Adw.PreferencesGroup(title="Conexiones Externas Registradas")
        geo_list_grp.add(self.geo_list)
        map_box.append(geo_list_grp)
        self.stack.add_named(map_box, "map")

        # --- 4. Seguridad (Fail2ban) ---
        sec_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        ban_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_ban_ip = Gtk.Entry()
        self.entry_ban_ip.set_placeholder_text("IP a bloquear (ej. 203.0.113.10)")
        self.entry_ban_ip.set_hexpand(True)
        self.dd_f2b_jail = Gtk.DropDown.new_from_strings(self._f2b_jails)
        btn_ban_now = Gtk.Button(label="Bloquear en Fail2ban")
        btn_ban_now.add_css_class("destructive-action")
        btn_ban_now.connect("clicked", lambda _b: self._ban_manual_ip())
        ban_bar.append(self.entry_ban_ip)
        ban_bar.append(self.dd_f2b_jail)
        ban_bar.append(btn_ban_now)
        sec_box.append(ban_bar)

        self.f2b_list = Gtk.ListBox()
        self.f2b_list.add_css_class("boxed-list")
        self.f2b_list.set_selection_mode(Gtk.SelectionMode.NONE)
        f2b_grp = Adw.PreferencesGroup(title="IPs Bloqueadas Activas (Fail2ban)")
        f2b_grp.add(self.f2b_list)
        sec_box.append(f2b_grp)

        self.f2b_hist_list = Gtk.ListBox()
        self.f2b_hist_list.add_css_class("boxed-list")
        self.f2b_hist_list.set_selection_mode(Gtk.SelectionMode.NONE)
        f2b_h_grp = Adw.PreferencesGroup(title="Historial Completo de Bloqueos")
        f2b_h_grp.add(self.f2b_hist_list)
        sec_box.append(f2b_h_grp)
        self.stack.add_named(sec_box, "security")

        # --- 5. DNS / DuckDNS ---
        dns_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.dns_duck_group = Adw.PreferencesGroup(title="DuckDNS y Pi-hole")
        self.row_duck = Adw.ActionRow(title="DuckDNS", subtitle="—")
        btn_duck_upd = Gtk.Button(label="Forzar actualización")
        btn_duck_upd.set_valign(Gtk.Align.CENTER)
        btn_duck_upd.connect("clicked", lambda _b: self._force_duckdns())
        self.row_duck.add_suffix(btn_duck_upd)
        self.dns_duck_group.add(self.row_duck)
        self.row_pihole = Adw.ActionRow(title="Pi-hole 24h", subtitle="—")
        self.lbl_pihole = _make_mono_label("—")
        self.row_pihole.add_suffix(self.lbl_pihole)
        self.dns_duck_group.add(self.row_pihole)
        dns_box.append(self.dns_duck_group)

        self.dns_domains_list = Gtk.ListBox()
        self.dns_domains_list.add_css_class("boxed-list")
        self.dns_domains_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dns_dom_grp = Adw.PreferencesGroup(title="Top Dominios DNS (24h)")
        dns_dom_grp.add(self.dns_domains_list)
        dns_box.append(dns_dom_grp)

        self.dns_clients_list = Gtk.ListBox()
        self.dns_clients_list.add_css_class("boxed-list")
        self.dns_clients_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dns_cli_grp = Adw.PreferencesGroup(title="Top Clientes DNS")
        dns_cli_grp.add(self.dns_clients_list)
        dns_box.append(dns_cli_grp)

        self.dns_logs_list = Gtk.ListBox()
        self.dns_logs_list.add_css_class("boxed-list")
        self.dns_logs_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dns_log_grp = Adw.PreferencesGroup(title="Registros en Vivo de DuckDNS")
        dns_log_grp.add(self.dns_logs_list)
        dns_box.append(dns_log_grp)
        self.stack.add_named(dns_box, "dns")

        # --- 6. Dispositivos LAN / WoL / Shutdown / Credenciales Router SSH ---
        lan_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        lan_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_lan_search = Gtk.SearchEntry()
        self.entry_lan_search.set_placeholder_text("Filtrar por nombre, IP o MAC...")
        self.entry_lan_search.set_hexpand(True)
        self.entry_lan_search.connect("search-changed", lambda _e: self._render_lan_devices())
        btn_lan_ref = Gtk.Button(label="Refrescar")
        btn_lan_ref.connect("clicked", lambda _b: self.refresh_lan_devices())
        lan_top.append(self.entry_lan_search)
        lan_top.append(btn_lan_ref)
        lan_box.append(lan_top)

        self.lan_list = Gtk.ListBox()
        self.lan_list.add_css_class("boxed-list")
        self.lan_list.set_selection_mode(Gtk.SelectionMode.NONE)
        lan_grp = Adw.PreferencesGroup(title="Dispositivos en Red Local")
        lan_grp.add(self.lan_list)
        lan_box.append(lan_grp)

        # Bóveda cifrada AES-256-GCM de credenciales SSH del Router
        router_grp = Adw.PreferencesGroup(title="Credenciales SSH del Router (AES-256-GCM)")
        self.exp_router = Adw.ExpanderRow(title="Configurar acceso SSH al router", subtitle="Sin configurar")
        self.entry_r_ip = Gtk.Entry()
        self.entry_r_ip.set_placeholder_text("IP del router (ej. 192.168.1.1)")
        r_ip_row = Adw.ActionRow(title="IP del Router")
        r_ip_row.add_suffix(self.entry_r_ip)
        self.exp_router.add_row(r_ip_row)

        self.entry_r_port = Gtk.Entry()
        self.entry_r_port.set_text("22")
        r_port_row = Adw.ActionRow(title="Puerto SSH")
        r_port_row.add_suffix(self.entry_r_port)
        self.exp_router.add_row(r_port_row)

        self.entry_r_user = Gtk.Entry()
        self.entry_r_user.set_placeholder_text("Usuario SSH (ej. admin)")
        r_user_row = Adw.ActionRow(title="Usuario")
        r_user_row.add_suffix(self.entry_r_user)
        self.exp_router.add_row(r_user_row)

        self.entry_r_pass = Gtk.PasswordEntry()
        self.entry_r_pass.set_show_peek_icon(True)
        r_pass_row = Adw.ActionRow(title="Contraseña SSH")
        r_pass_row.add_suffix(self.entry_r_pass)
        self.exp_router.add_row(r_pass_row)

        r_act_row = Adw.ActionRow(title="Acciones de bóveda")
        r_btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        r_btns.set_valign(Gtk.Align.CENTER)
        btn_r_test = Gtk.Button(label="Probar SSH")
        btn_r_test.connect("clicked", lambda _b: self._router_creds_action("test"))
        btn_r_save = Gtk.Button(label="Guardar")
        btn_r_save.add_css_class("suggested-action")
        btn_r_save.connect("clicked", lambda _b: self._router_creds_action("save"))
        btn_r_clr = Gtk.Button(label="Borrar")
        btn_r_clr.add_css_class("destructive-action")
        btn_r_clr.connect("clicked", lambda _b: self._router_creds_action("clear"))
        for b in (btn_r_test, btn_r_save, btn_r_clr):
            r_btns.append(b)
        r_act_row.add_suffix(r_btns)
        self.exp_router.add_row(r_act_row)
        router_grp.add(self.exp_router)
        lan_box.append(router_grp)
        self.stack.add_named(lan_box, "lan")

    def select_subtab(self, tid):
        btn = self._tab_btns.get(tid)
        if btn is not None:
            btn.set_active(True)
        self._on_subtab(tid)

    def _on_subtab(self, tid):
        self.stack.set_visible_child_name(tid)
        if tid == "traffic":
            self.refresh_ping_history()
        elif tid == "speedtest":
            self.refresh_speedtest()
        elif tid == "map":
            self.refresh_geoip()
        elif tid == "security":
            self.refresh_fail2ban_history()
        elif tid == "dns":
            self.refresh_dns()
        elif tid == "lan":
            self.refresh_lan_devices()
            self.refresh_router_creds()

    def refresh_ping_history(self):
        def _req():
            d, c = self.conn.api_get("/api/net/ping-history?window_sec=3600&limit=120", timeout=6.0)
            return d if c == 200 else None

        def _done(res):
            if not isinstance(res, dict):
                return
            targets = ((res.get("series") or {}).get("targets")) or []
            if len(targets) >= 2:
                self.chart_ping_hist.set_data(
                    targets[0].get("data") or [],
                    targets[1].get("data") or [],
                    label_a=str(targets[0].get("label") or "Target 1"),
                    label_b=str(targets[1].get("label") or "Target 2"),
                )
            elif len(targets) == 1:
                self.chart_ping_hist.set_data(
                    targets[0].get("data") or [],
                    label_a=str(targets[0].get("label") or "Ping"),
                )

        _run_bg(_req, _done)

    def _start_speedtest(self, scope):
        self.sp_progress.set_text("Iniciando test de velocidad...")
        self.sp_progress.set_fraction(0.1)

        def _req():
            return self.conn.api_post("/api/net/speedtest/run", {"scope": scope}, timeout=8.0)

        def _done(_res):
            self.on_toast("Test de velocidad en marcha...")
            GLib.timeout_add(1200, self._poll_speedtest)

        _run_bg(_req, _done)

    def _poll_speedtest(self):
        def _req():
            d, c = self.conn.api_get("/api/net/speedtest/status", timeout=5.0)
            return d if c == 200 else None

        def _done(st):
            if not isinstance(st, dict):
                return
            pct = max(0.0, min(1.0, float(st.get("progress_pct") or 0) / 100.0))
            phase = str(st.get("phase") or "idle")
            self.sp_progress.set_fraction(pct if st.get("running") else (1.0 if phase == "done" else 0.0))
            self.sp_progress.set_text(
                f"{phase.upper()} · ↓ {float(st.get('download_mbps') or 0):.1f} Mbps · ↑ {float(st.get('upload_mbps') or 0):.1f} Mbps · Ping {float(st.get('ping_ms') or 0):.1f} ms"
            )
            if st.get("running"):
                GLib.timeout_add(1200, self._poll_speedtest)
            else:
                self.refresh_speedtest()

        _run_bg(_req, _done)
        return False

    def _delete_speedtest_entry(self, entry_id):
        _run_bg(
            lambda: self.conn.api_delete(f"/api/net/speedtest/history?id={entry_id}", timeout=6.0),
            lambda _r: (self.on_toast("Medición eliminada"), self.refresh_speedtest()),
        )

    def _clear_speedtest_history(self):
        _run_bg(
            lambda: self.conn.api_post("/api/net/speedtest/history/clear", {}, timeout=6.0),
            lambda _r: (self.on_toast("Historial de Speedtest vaciado"), self.refresh_speedtest()),
        )

    def refresh_speedtest(self):
        def _req():
            d, c = self.conn.api_get("/api/net/speedtest/history?limit=25", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            _clear_list_box(self.sp_history_list)
            items = (res or {}).get("items") or []
            if not items:
                self.row_sp_summary.set_subtitle("Sin mediciones registradas aún")
                self.sp_history_list.append(Adw.ActionRow(title="Sin mediciones guardadas"))
                return
            dls = [float(it.get("download_mbps") or 0) for it in items]
            uls = [float(it.get("upload_mbps") or 0) for it in items]
            pings = [float(it.get("ping_ms") or 0) for it in items if float(it.get("ping_ms") or 0) > 0]
            avg_dl = sum(dls) / len(dls)
            avg_ul = sum(uls) / len(uls)
            avg_p = (sum(pings) / len(pings)) if pings else 0.0
            self.row_sp_summary.set_subtitle(
                f"Máx ↓ {max(dls):.1f} / ↑ {max(uls):.1f} Mbps  ·  Media ↓ {avg_dl:.1f} / ↑ {avg_ul:.1f} Mbps  ·  Ping medio {avg_p:.1f} ms ({len(items)} tests)"
            )
            for it in items:
                eid = it.get("id")
                row = Adw.ActionRow(
                    title=f"{it.get('server_name') or it.get('scope') or 'Test'}",
                    subtitle=f"{it.get('created_at') or ''} · {it.get('server_location') or ''}".strip(" ·"),
                )
                row.add_suffix(
                    _make_mono_label(
                        f"↓ {float(it.get('download_mbps') or 0):.1f}  ↑ {float(it.get('upload_mbps') or 0):.1f} Mbps · {float(it.get('ping_ms') or 0):.0f} ms"
                    )
                )
                if eid is not None:
                    btn_del = Gtk.Button(label="Eliminar")
                    btn_del.set_valign(Gtk.Align.CENTER)
                    btn_del.connect("clicked", lambda _b, i=eid: self._delete_speedtest_entry(i))
                    row.add_suffix(btn_del)
                self.sp_history_list.append(row)

        _run_bg(_req, _done)

    def _on_geo_dir_change(self, direction):
        self._geo_direction = direction
        self.refresh_geoip()

    def _clear_geo_history(self):
        _run_bg(
            lambda: self.conn.api_post("/api/net/history/clear", {}, timeout=6.0),
            lambda _r: (self.on_toast("Historial GeoIP vaciado"), self.refresh_geoip()),
        )

    def refresh_geoip(self):
        q = self.entry_geo_search.get_text().strip()
        direction = self._geo_direction

        def _req():
            qs = f"limit=300&direction={urllib.parse.quote(direction)}"
            if q:
                qs += f"&q={urllib.parse.quote(q)}"
            hist, c1 = self.conn.api_get(f"/api/net/history?{qs}", timeout=7.0)
            geo, _c2 = self.conn.api_get("/api/net/geoip", timeout=6.0)
            return {"hist": hist if c1 == 200 else {}, "geo": geo if isinstance(geo, dict) else {}}

        def _done(res):
            hist = (res or {}).get("hist") or {}
            geo = (res or {}).get("geo") or {}
            conns = hist.get("connections") or []
            srv = geo.get("server_node") or hist.get("server_node")
            self.geo_map.set_geo_data(conns, srv)

            svc_cat = hist.get("services_catalog") or []
            if svc_cat:
                self.row_geo_services.set_subtitle(
                    "  ·  ".join(f"{s.get('name') or s.get('service') or s} ({s.get('count', '')})" if isinstance(s, dict) else str(s) for s in svc_cat[:6])
                )
            else:
                self.row_geo_services.set_subtitle("—")

            ctry_cat = hist.get("countries_catalog") or []
            if ctry_cat:
                self.row_geo_countries.set_subtitle(
                    "  ·  ".join(f"{c.get('country') or c.get('name') or c} ({c.get('count', '')})" if isinstance(c, dict) else str(c) for c in ctry_cat[:6])
                )
            else:
                self.row_geo_countries.set_subtitle("—")

            _clear_list_box(self.geo_list)
            if not conns:
                self.geo_list.append(Adw.ActionRow(title="Sin conexiones GeoIP para el filtro actual"))
                return
            for c in conns[:40]:
                ip = c.get("remote_ip") or c.get("ip") or "—"
                loc = f"{c.get('city') or ''} {c.get('country') or ''}".strip() or "Ubicación pendiente"
                dir_tag = "←" if str(c.get("direction") or "").lower() == "in" else "→"
                row = Adw.ActionRow(
                    title=f"{dir_tag} {ip}  ·  {c.get('service') or c.get('process') or c.get('domain') or 'Conexión'}",
                    subtitle=f"{loc} · {c.get('isp') or c.get('org') or ''} · Puerto {c.get('remote_port') or c.get('port') or '—'}",
                )
                btn_sel = Gtk.Button(label="Inspeccionar")
                btn_sel.set_valign(Gtk.Align.CENTER)
                btn_sel.connect("clicked", lambda _b, item=c: self._on_geo_selected(item))
                row.add_suffix(btn_sel)
                self.geo_list.append(row)

        _run_bg(_req, _done)

    def _on_geo_selected(self, conn_dict):
        self._selected_geo = conn_dict
        ip = conn_dict.get("remote_ip") or conn_dict.get("ip") or "—"
        loc = f"{conn_dict.get('city') or ''}, {conn_dict.get('country') or ''}".strip(", ")
        isp = conn_dict.get("isp") or conn_dict.get("org") or "—"
        self.row_geo_sel.set_title(f"{ip} ({conn_dict.get('direction') or 'out'})")
        self.row_geo_sel.set_subtitle(f"{loc} · {isp} · {conn_dict.get('process') or conn_dict.get('service') or '—'}")
        has_ip = bool(ip and ip != "—")
        self.btn_geo_ban.set_sensitive(has_ip)
        self.btn_geo_ai.set_sensitive(has_ip)
        self.row_geo_ai_res.set_visible(False)

    def _identify_selected_geo_ai(self):
        if not self._selected_geo:
            return
        self.on_toast("Analizando conexión con IA...")
        conn_item = dict(self._selected_geo)

        def _req():
            return self.conn.api_post(
                "/api/net/ai-identify",
                {"connections": [conn_item], "lang": self.conn.ui_locale or "es"},
                timeout=18.0,
            )

        def _done(res):
            body = res[0] if isinstance(res, tuple) else res
            items = (body or {}).get("items") or (body or {}).get("results") or []
            if items and isinstance(items[0], dict):
                it = items[0]
                title = str(it.get("title") or it.get("service_name") or it.get("risk") or "Diagnóstico IA")
                desc = str(it.get("summary") or it.get("explanation") or it.get("description") or "")
                self.row_geo_ai_res.set_title(title)
                self.row_geo_ai_res.set_subtitle(desc)
            else:
                self.row_geo_ai_res.set_title("Resultado IA")
                self.row_geo_ai_res.set_subtitle(str((body or {}).get("summary") or (body or {}).get("error") or "Sin diagnóstico disponible"))
            self.row_geo_ai_res.set_visible(True)

        _run_bg(_req, _done)

    def _ban_selected_geo(self):
        if not self._selected_geo:
            return
        ip = self._selected_geo.get("remote_ip") or self._selected_geo.get("ip")
        if ip:
            self._ban_ip(ip)

    def _ban_manual_ip(self):
        ip = self.entry_ban_ip.get_text().strip()
        if not ip:
            return
        idx = self.dd_f2b_jail.get_selected()
        jail = self._f2b_jails[idx] if 0 <= idx < len(self._f2b_jails) else "sshd"
        self._ban_ip(ip, jail=jail)
        self.entry_ban_ip.set_text("")

    def _ban_ip(self, ip, jail="sshd"):
        def _req():
            return self.conn.api_post("/api/fail2ban/ban", {"ip": ip, "jail": jail}, timeout=6.0)

        def _done(_res):
            self.on_toast(f"IP {ip} bloqueada en Fail2ban ({jail})")
            self.refresh_fail2ban_history()

        _run_bg(_req, _done)

    def _unban_ip(self, ip, jail="sshd"):
        def _req():
            return self.conn.api_post("/api/fail2ban/unban", {"ip": ip, "jail": jail}, timeout=6.0)

        def _done(_res):
            self.on_toast(f"IP {ip} desbloqueada")
            self.refresh_fail2ban_history()

        _run_bg(_req, _done)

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
                    sub = f"Jail: {jail} · {h.get('country') or ''} · {h.get('banned_at_str') or h.get('time') or ''}".strip(" ·")
                    self.f2b_hist_list.append(Adw.ActionRow(title=str(ip), subtitle=sub))
                else:
                    self.f2b_hist_list.append(Adw.ActionRow(title=str(h)))

        _run_bg(_req, _done)

    def refresh_dns(self):
        def _req():
            duck, _ = self.conn.api_get("/api/dns/duckdns", timeout=5.0)
            traf, _ = self.conn.api_get("/api/dns/traffic?limit=80", timeout=5.0)
            logs, _ = self.conn.api_get("/api/dns/logs", timeout=5.0)
            return {"duck": duck, "traf": traf, "logs": logs}

        def _done(res):
            duck = (res or {}).get("duck") or {}
            traf = (res or {}).get("traf") or {}
            logs_d = (res or {}).get("logs") or {}
            dom = duck.get("domain") or duck.get("domains") or "No configurado"
            ip_pub = duck.get("current_ip") or duck.get("ip") or "—"
            self.row_duck.set_subtitle(f"{dom} · IP pública: {ip_pub}")

            sm = traf.get("summary") or {}
            self.lbl_pihole.set_text(
                f"{sm.get('total_queries_24h', 0)} consultas · {float(sm.get('pct_blocked_24h') or 0):.1f}% bloq."
            )
            _clear_list_box(self.dns_domains_list)
            top = traf.get("top_domains") or []
            if not top:
                self.dns_domains_list.append(Adw.ActionRow(title="Sin tráfico DNS registrado"))
            else:
                for d in top[:25]:
                    row = Adw.ActionRow(title=str(d.get("domain") or "—"))
                    row.add_suffix(_make_mono_label(f"{d.get('count', 0)} req · {d.get('blocked_count', 0)} bloq."))
                    self.dns_domains_list.append(row)

            _clear_list_box(self.dns_clients_list)
            clients = traf.get("top_clients") or []
            if not clients:
                self.dns_clients_list.append(Adw.ActionRow(title="Sin clientes DNS registrados"))
            else:
                for cl in clients[:20]:
                    name = cl.get("name") or cl.get("client") or cl.get("ip") or "Cliente"
                    row = Adw.ActionRow(title=str(name), subtitle=str(cl.get("ip") or ""))
                    row.add_suffix(_make_mono_label(f"{cl.get('count', 0)} consultas"))
                    self.dns_clients_list.append(row)

            _clear_list_box(self.dns_logs_list)
            dlogs = logs_d.get("logs") or []
            if not dlogs:
                self.dns_logs_list.append(Adw.ActionRow(title="Sin registros DuckDNS disponibles"))
            else:
                for entry in dlogs[:20]:
                    if isinstance(entry, dict):
                        self.dns_logs_list.append(
                            Adw.ActionRow(
                                title=str(entry.get("message") or entry.get("status") or entry),
                                subtitle=str(entry.get("timestamp") or entry.get("time") or ""),
                            )
                        )
                    else:
                        self.dns_logs_list.append(Adw.ActionRow(title=str(entry)))

        _run_bg(_req, _done)

    def _force_duckdns(self):
        def _req():
            return self.conn.api_post("/api/dns/duckdns/update", {}, timeout=8.0)

        _run_bg(_req, lambda _r: (self.on_toast("DuckDNS actualizado"), self.refresh_dns()))

    def refresh_router_creds(self):
        def _req():
            d, c = self.conn.api_get("/api/network/router-credentials", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            if not isinstance(res, dict):
                return
            if res.get("router_ip"):
                self.entry_r_ip.set_text(str(res.get("router_ip")))
            if res.get("router_port"):
                self.entry_r_port.set_text(str(res.get("router_port")))
            if res.get("router_user"):
                self.entry_r_user.set_text(str(res.get("router_user")))
            st = "Configurado y cifrado" if res.get("configured") else "Sin configurar"
            self.exp_router.set_subtitle(f"{st} · Puerta de enlace: {res.get('gateway_ip') or '—'}")

        _run_bg(_req, _done)

    def _router_creds_action(self, action):
        payload = {
            "action": action,
            "router_ip": self.entry_r_ip.get_text().strip(),
            "router_port": int(self.entry_r_port.get_text().strip() or "22") if self.entry_r_port.get_text().strip().isdigit() else 22,
            "router_user": self.entry_r_user.get_text().strip(),
            "router_pass": self.entry_r_pass.get_text(),
        }

        def _req():
            return self.conn.api_post("/api/network/router-credentials", payload, timeout=12.0)

        def _done(res):
            body = res[0] if isinstance(res, tuple) else res
            msg = (body or {}).get("message") or (body or {}).get("error") or f"Acción {action} completada"
            self.on_toast(msg)
            if action in ("save", "clear"):
                self.entry_r_pass.set_text("")
                self.refresh_router_creds()

        _run_bg(_req, _done)

    def refresh_lan_devices(self):
        def _req():
            d, c = self.conn.api_get("/api/network/devices-db", timeout=6.0)
            return d if c == 200 else None

        def _done(res):
            if isinstance(res, dict) and isinstance(res.get("devices"), list):
                self._all_lan_devices = res.get("devices") or []
                self._render_lan_devices()

        _run_bg(_req, _done)

    def _render_lan_devices(self):
        q = self.entry_lan_search.get_text().strip().lower()
        _clear_list_box(self.lan_list)
        filtered = [
            d for d in self._all_lan_devices
            if not q or q in f"{d.get('name', '')} {d.get('hostname', '')} {d.get('ip', '')} {d.get('mac', '')} {d.get('vendor', '')}".lower()
        ]
        if not filtered:
            self.lan_list.append(Adw.ActionRow(title="Sin dispositivos que coincidan"))
            return
        for dev in filtered[:60]:
            name = dev.get("name") or dev.get("hostname") or dev.get("ip") or "Dispositivo"
            online = bool(dev.get("online") or dev.get("is_online"))
            status = "En línea" if online else "Inactivo"
            sub = f"{dev.get('ip') or '—'} · {dev.get('mac') or '—'} · {dev.get('vendor') or ''} · {status}".strip(" ·")
            row = Adw.ActionRow(title=str(name), subtitle=sub)
            mac = str(dev.get("mac") or "").strip()
            ip = str(dev.get("ip") or "").strip()
            if mac:
                btn_wol = Gtk.Button(label="WoL")
                btn_wol.set_valign(Gtk.Align.CENTER)
                btn_wol.connect(
                    "clicked",
                    lambda _b, m=mac, i=ip: _run_bg(
                        lambda: self.conn.api_post("/api/wol/wake", {"mac": m, "ip": i}),
                        lambda _r: self.on_toast(f"Paquete Wake-on-LAN enviado a {m}"),
                    ),
                )
                row.add_suffix(btn_wol)
            if online and ip:
                btn_off = Gtk.Button(label="Apagar")
                btn_off.add_css_class("destructive-action")
                btn_off.set_valign(Gtk.Align.CENTER)
                btn_off.connect(
                    "clicked",
                    lambda _b, m=mac, i=ip, n=str(name): _run_bg(
                        lambda: self.conn.api_post("/api/wol/shutdown", {"mac": m, "ip": i, "name": n}),
                        lambda res: self.on_toast((res[0] or {}).get("message") or (res[0] or {}).get("error") or f"Orden de apagado enviada a {n}"),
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
        wan_rx = float(net.get("wan_rx_bytes_sec") if net.get("wan_rx_bytes_sec") is not None else net.get("rx_bytes_sec") or 0.0)
        wan_tx = float(net.get("wan_tx_bytes_sec") if net.get("wan_tx_bytes_sec") is not None else net.get("tx_bytes_sec") or 0.0)
        lan_rx = float(net.get("lan_rx_bytes_sec") or 0.0)
        lan_tx = float(net.get("lan_tx_bytes_sec") or 0.0)
        for arr, val in ((self._wan_rx, wan_rx), (self._wan_tx, wan_tx), (self._lan_rx, lan_rx), (self._lan_tx, lan_tx)):
            arr.append(val)
            if len(arr) > 60:
                del arr[0]
        self.chart_wan.set_data(self._wan_rx, self._wan_tx, label_a="Descarga WAN", label_b="Subida WAN")
        self.chart_lan.set_data(self._lan_rx, self._lan_tx, label_a="Descarga LAN", label_b="Subida LAN")

        # Interfaces + Ping
        _clear_list_box(self.ifaces_list)
        for nic in (net.get("interfaces_list") or [])[:12]:
            r = Adw.ActionRow(
                title=f"{nic.get('name') or 'nic'}  ({nic.get('ip') or '—'})",
                subtitle=f"MAC {nic.get('mac') or '—'} · {'UP' if nic.get('is_up') else 'DOWN'} · {nic.get('speed_mbps') or 0} Mbps",
            )
            r.add_suffix(_make_mono_label(f"↓ {fmt_speed(nic.get('rx_bytes_sec'))}  ↑ {fmt_speed(nic.get('tx_bytes_sec'))}"))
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

        # Fail2ban lista viva + jails dinámicas
        f2b = (data.get("security") or {}).get("fail2ban") or {}
        dyn_jails = [str(j) for j in (f2b.get("jails") or []) if j]
        if dyn_jails and set(dyn_jails) != set(self._f2b_jails):
            self._f2b_jails = dyn_jails
            self.dd_f2b_jail.set_model(Gtk.StringList.new(self._f2b_jails))

        details = f2b.get("banned_details") or []
        _clear_list_box(self.f2b_list)
        if not details:
            self.f2b_list.append(Adw.ActionRow(title="Sin IPs bloqueadas actualmente"))
        else:
            for item in details[:40]:
                ip = item.get("ip") or "—"
                jail = item.get("jail") or "sshd"
                r = Adw.ActionRow(
                    title=ip,
                    subtitle=f"Jail: {jail} · {item.get('country') or ''} {item.get('banned_at_str') or ''}".strip(" ·"),
                )
                btn_unban = Gtk.Button(label="Desbloquear")
                btn_unban.set_valign(Gtk.Align.CENTER)
                btn_unban.connect("clicked", lambda _b, i=ip, j=jail: self._unban_ip(i, j))
                r.add_suffix(btn_unban)
                self.f2b_list.append(r)

        if not self._all_lan_devices and isinstance(data.get("wifi_clients"), list):
            self._all_lan_devices = data.get("wifi_clients") or []
            self._render_lan_devices()


class ProgramsView(Gtk.Box):
    """Vista Programas: Procesos (orden CPU/RAM), Docker (Start/Restart/Stop), Servicios systemd, Multimedia y Bot Telegram completo."""

    def __init__(self, conn, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self._processes = []
        self._services = []
        self._proc_sort = "cpu"
        self._updating_tg_switches = False

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, self._tab_btns = _make_subtab_bar(
            [
                ("processes", "Procesos"),
                ("docker", "Contenedores"),
                ("services", "Servicios"),
                ("media", "Multimedia"),
                ("bots", "Bot Telegram"),
            ],
            self._on_subtab,
        )
        body.append(tab_bar)
        body.append(self.stack)

        # --- Procesos ---
        proc_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        proc_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_proc_search = Gtk.SearchEntry()
        self.entry_proc_search.set_placeholder_text("Buscar proceso por nombre o PID...")
        self.entry_proc_search.set_hexpand(True)
        self.entry_proc_search.connect("search-changed", lambda _e: self._render_processes())
        sort_bar, _ = _make_subtab_bar([("cpu", "Por CPU"), ("ram", "Por RAM")], self._on_proc_sort)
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
        self.docker_list = Gtk.ListBox()
        self.docker_list.add_css_class("boxed-list")
        self.docker_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dock_grp = Adw.PreferencesGroup(title="Contenedores Docker")
        dock_grp.add(self.docker_list)
        self.stack.add_named(dock_grp, "docker")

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

        # --- Multimedia (Emby + Torrents) ---
        media_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.emby_list = Gtk.ListBox()
        self.emby_list.add_css_class("boxed-list")
        self.emby_list.set_selection_mode(Gtk.SelectionMode.NONE)
        emby_grp = Adw.PreferencesGroup(title="Emby / Sesiones Activas")
        emby_grp.add(self.emby_list)
        media_box.append(emby_grp)

        self.torrents_list = Gtk.ListBox()
        self.torrents_list.add_css_class("boxed-list")
        self.torrents_list.set_selection_mode(Gtk.SelectionMode.NONE)
        tor_grp = Adw.PreferencesGroup(title="Torrents Activos")
        tor_grp.add(self.torrents_list)
        media_box.append(tor_grp)
        self.stack.add_named(media_box, "media")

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
                lambda _r: (self.on_toast("Prueba de Telegram enviada"), self.refresh_telegram()),
            ),
        )
        btn_tg_clr = Gtk.Button(label="Limpiar historial")
        btn_tg_clr.add_css_class("destructive-action")
        btn_tg_clr.connect(
            "clicked",
            lambda _b: _run_bg(
                lambda: self.conn.api_post("/api/telegram_bot/activity/clear", {}),
                lambda _r: (self.on_toast("Actividad de Telegram vaciada"), self.refresh_telegram()),
            ),
        )
        for w in (self.entry_tg_msg, btn_tg_send, btn_tg_test, btn_tg_clr):
            bot_bar.append(w)
        bot_box.append(bot_bar)

        # Estado + Notificaciones del bot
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

        # Lista blanca de Chat IDs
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
        tg_grp = Adw.PreferencesGroup(title="Actividad del Bot de Telegram")
        tg_grp.add(self.tg_list)
        bot_box.append(tg_grp)
        self.stack.add_named(bot_box, "bots")

    def select_subtab(self, tid):
        btn = self._tab_btns.get(tid)
        if btn is not None:
            btn.set_active(True)
        self._on_subtab(tid)

    def _on_subtab(self, tid):
        self.stack.set_visible_child_name(tid)
        if tid == "bots":
            self.refresh_telegram()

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
            lambda _r: (self.on_toast("Mensaje enviado por Telegram"), self.refresh_telegram()),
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
            lambda _r: self.on_toast("Preferencias de Telegram guardadas"),
        )

    def _add_tg_whitelist(self):
        uid = self.entry_tg_uid.get_text().strip()
        if not uid:
            return
        self.entry_tg_uid.set_text("")
        _run_bg(
            lambda: self.conn.api_post("/api/telegram_bot/whitelist/add", {"user_id": uid}),
            lambda res: (
                self.on_toast((res[0] or {}).get("message") or (res[0] or {}).get("error") or "Lista blanca actualizada"),
                self.refresh_telegram(),
            ),
        )

    def _remove_tg_whitelist(self, uid):
        _run_bg(
            lambda: self.conn.api_post("/api/telegram_bot/whitelist/remove", {"user_id": uid}),
            lambda res: (
                self.on_toast((res[0] or {}).get("message") or (res[0] or {}).get("error") or "Usuario revocado"),
                self.refresh_telegram(),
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
                        title = str(ev.get("title") or ev.get("command") or ev.get("action") or "Evento")
                        sub = f"{ev.get('content') or ev.get('message') or ''} · {ev.get('timestamp') or ev.get('time_str') or ev.get('user_name') or ''}".strip(" ·")
                        self.tg_list.append(Adw.ActionRow(title=title, subtitle=sub))

        _run_bg(_req, _done)

    def _render_processes(self):
        q = self.entry_proc_search.get_text().strip().lower()
        filtered = [
            p for p in self._processes
            if not q or q in f"{p.get('name', '')} {p.get('pid', '')} {p.get('user', '')}".lower()
        ]
        if self._proc_sort == "ram":
            filtered.sort(key=lambda p: float(p.get("mem_mb") or 0), reverse=True)
        else:
            filtered.sort(key=lambda p: float(p.get("cpu_norm_percent") or p.get("cpu_percent") or 0), reverse=True)

        top_bars = [
            (
                f"{p.get('name', 'proc')} ({p.get('pid', '')})",
                float(p.get("mem_mb") or 0) if self._proc_sort == "ram" else float(p.get("cpu_norm_percent") or p.get("cpu_percent") or 0),
                f"{float(p.get('mem_mb') or 0):.0f} MB · CPU {float(p.get('cpu_norm_percent') or p.get('cpu_percent') or 0):.1f}%",
                None,
            )
            for p in filtered[:8]
        ]
        self.proc_bars.set_items(top_bars)

        _clear_list_box(self.proc_list)
        if not filtered:
            self.proc_list.append(Adw.ActionRow(title="Sin procesos que coincidan"))
            return
        for p in filtered[:40]:
            r = Adw.ActionRow(
                title=str(p.get("name") or "Proceso"),
                subtitle=f"PID {p.get('pid')} · Usuario {p.get('user') or '—'} · Hilos {p.get('num_threads') or 1}",
            )
            r.add_suffix(
                _make_mono_label(
                    f"{float(p.get('cpu_norm_percent') or p.get('cpu_percent') or 0):.1f}% CPU · {float(p.get('mem_mb') or 0):.0f} MB"
                )
            )
            self.proc_list.append(r)

    def _render_services(self):
        q = self.entry_svc_search.get_text().strip().lower()
        filtered = [
            s for s in self._services
            if not q or q in f"{s.get('name', '')} {s.get('unit', '')} {s.get('description', '')}".lower()
        ]
        _clear_list_box(self.svc_list)
        if not filtered:
            self.svc_list.append(Adw.ActionRow(title="Sin servicios encontrados"))
            return
        for s in filtered[:40]:
            unit = s.get("unit") or s.get("name") or ""
            active = bool(s.get("active"))
            r = Adw.ActionRow(
                title=str(s.get("name") or unit),
                subtitle=f"{unit} · {'Activo' if active else 'Detenido'} · {float(s.get('memory_mb') or 0):.1f} MB",
            )
            btn_rst = Gtk.Button(label="Reiniciar")
            btn_rst.set_valign(Gtk.Align.CENTER)
            btn_rst.connect("clicked", lambda _b, u=unit: self._service_action("systemd", u, "restart"))
            btn_tog = Gtk.Button(label="Detener" if active else "Iniciar")
            btn_tog.set_valign(Gtk.Align.CENTER)
            if active:
                btn_tog.add_css_class("destructive-action")
            btn_tog.connect("clicked", lambda _b, u=unit, a=("stop" if active else "start"): self._service_action("systemd", u, a))
            r.add_suffix(btn_rst)
            r.add_suffix(btn_tog)
            self.svc_list.append(r)

    def _service_action(self, svc_type, target, action):
        _run_bg(
            lambda: self.conn.api_post("/api/service/action", {"type": svc_type, "target": target, "action": action}, timeout=12.0),
            lambda res: self.on_toast(
                (res[0] or {}).get("message") or (res[0] or {}).get("error") or f"Acción '{action}' enviada a {target}"
            ),
        )

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        self._processes = data.get("system_processes") or []
        self._render_processes()

        # Docker con acciones Start / Restart / Stop
        _clear_list_box(self.docker_list)
        dockers = data.get("docker_activities") or []
        if not dockers:
            self.docker_list.append(Adw.ActionRow(title="Sin contenedores Docker activos"))
        else:
            for c in dockers[:30]:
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
                btn_tog.connect("clicked", lambda _b, n=cname, a=("stop" if running else "start"): self._service_action("docker", n, a))
                r.add_suffix(btn_rst)
                r.add_suffix(btn_tog)
                self.docker_list.append(r)

        # Servicios
        self._services = data.get("systemd_services") or data.get("services") or []
        self._render_services()

        # Emby & Torrents
        _clear_list_box(self.emby_list)
        emby = data.get("emby") or {}
        if not emby.get("online") and not emby.get("available"):
            self.emby_list.append(Adw.ActionRow(title="Emby no conectado"))
        else:
            self.emby_list.append(
                Adw.ActionRow(
                    title=str(emby.get("server_name") or "Emby"),
                    subtitle=f"Películas: {emby.get('movies_count', 0)} · Series: {emby.get('series_count', 0)} · Streams: {emby.get('active_streams', 0)}",
                )
            )
            for sess in (emby.get("sessions") or [])[:12]:
                self.emby_list.append(
                    Adw.ActionRow(
                        title=str(sess.get("item_name") or "Reproducción"),
                        subtitle=f"{sess.get('user') or ''} · {sess.get('device') or sess.get('client') or ''}",
                    )
                )

        _clear_list_box(self.torrents_list)
        torrents = data.get("torrents") or []
        if not torrents:
            self.torrents_list.append(Adw.ActionRow(title="Sin torrents activos"))
        else:
            for t in torrents[:25]:
                r = Adw.ActionRow(
                    title=str(t.get("name") or "Torrent"),
                    subtitle=f"{t.get('state') or ''} · {float(t.get('progress') or 0) * 100.0:.1f}%",
                )
                r.add_suffix(_make_mono_label(f"↓ {fmt_speed(t.get('dlspeed'))}  ↑ {fmt_speed(t.get('upspeed'))}"))
                self.torrents_list.append(r)


class SystemView(Gtk.Box):
    """Vista Sistema: 4 versiones desacopladas + Auto-Update + Commits, Certificados + Renombrar, Consola filtrable + Fallos/IA + VTE 4, Manual y Preferencias."""

    def __init__(self, conn, on_toast, on_theme_change, on_reconnect_request):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self.on_theme_change = on_theme_change
        self.on_reconnect_request = on_reconnect_request
        self._console_window = "live"
        self._console_level = "all"
        self._sys_faults = []
        self._updating_auto_sw = False

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, self._tab_btns = _make_subtab_bar(
            [
                ("updates", "Actualizaciones"),
                ("devices", "Certificados"),
                ("console", "Consola y Logs"),
                ("manual", "Manual Nativo"),
                ("prefs", "Preferencias"),
            ],
            self._on_subtab,
        )
        body.append(tab_bar)
        body.append(self.stack)

        # --- 1. Actualizaciones (4 Versiones Desacopladas + Auto-Update + Commits) ---
        upd_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        upd_grp = Adw.PreferencesGroup(title="Versiones Desacopladas y Actualizaciones OTA")

        self.row_web_local = Adw.ActionRow(title="Servidor Web Local", subtitle=f"v{get_server_bundled_version()}")
        upd_grp.add(self.row_web_local)

        self.row_web_github = Adw.ActionRow(title="GitHub Oficial (Web / Servidor)", subtitle="Comprobando...")
        btn_upd_srv = Gtk.Button(label="Actualizar servidor")
        btn_upd_srv.set_valign(Gtk.Align.CENTER)
        btn_upd_srv.connect("clicked", lambda _b: self._update_remote_server())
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

        self.sw_auto_update = Adw.SwitchRow(
            title="Instalación automática del servidor",
            subtitle="Aplica automáticamente nuevas versiones detectadas en GitHub",
        )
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

        # --- 2. Dispositivos Certificados ---
        dev_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        dev_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_dev_ref = Gtk.Button(label="Refrescar certificados")
        btn_dev_ref.connect("clicked", lambda _b: self.refresh_auth_devices())
        btn_rev_all = Gtk.Button(label="Revocar otros equipos")
        btn_rev_all.add_css_class("destructive-action")
        btn_rev_all.connect("clicked", lambda _b: self._revoke_others())
        dev_top.append(btn_dev_ref)
        dev_top.append(btn_rev_all)
        dev_box.append(dev_top)

        self.auth_dev_list = Gtk.ListBox()
        self.auth_dev_list.add_css_class("boxed-list")
        self.auth_dev_list.set_selection_mode(Gtk.SelectionMode.NONE)
        dev_grp = Adw.PreferencesGroup(title="Dispositivos Físicos Autorizados (Certificado Único)")
        dev_grp.add(self.auth_dev_list)
        dev_box.append(dev_grp)
        self.stack.add_named(dev_box, "devices")

        # --- 3. Consola Nativa VTE + Logs Filtrables + Fallos del Sistema ---
        con_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)

        # Fallos del sistema y unidades caídas
        self.faults_list = Gtk.ListBox()
        self.faults_list.add_css_class("boxed-list")
        self.faults_list.set_selection_mode(Gtk.SelectionMode.NONE)
        faults_grp = Adw.PreferencesGroup(title="Fallos y Alertas del Sistema")
        faults_grp.add(self.faults_list)
        con_box.append(faults_grp)

        con_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_log_ref = Gtk.Button(label="Actualizar")
        btn_log_ref.connect("clicked", lambda _b: self.refresh_logs())
        btn_log_ai = Gtk.Button(label="Diagnosticar fallos IA")
        btn_log_ai.add_css_class("suggested-action")
        btn_log_ai.connect("clicked", lambda _b: self._ai_simplify_logs())
        btn_log_clr = Gtk.Button(label="Reconocer alertas")
        btn_log_clr.connect("clicked", lambda _b: _run_bg(lambda: self.conn.api_post("/api/system/logs/ack", {}), lambda _r: (self.on_toast("Alertas reconocidas"), self.refresh_logs())))
        for b in (btn_log_ref, btn_log_ai, btn_log_clr):
            con_bar.append(b)
        con_box.append(con_bar)

        # Filtros consola: ventana + nivel + búsqueda
        con_filters = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        win_bar, _ = _make_subtab_bar([("live", "En vivo"), ("1h", "1h"), ("6h", "6h"), ("24h", "24h")], self._on_console_win)
        lvl_bar, _ = _make_subtab_bar([("all", "Todos"), ("error", "Error"), ("warning", "Aviso"), ("info", "Info")], self._on_console_lvl)
        self.entry_log_search = Gtk.SearchEntry()
        self.entry_log_search.set_placeholder_text("Filtrar logs...")
        self.entry_log_search.set_hexpand(True)
        self.entry_log_search.connect("activate", lambda _e: self.refresh_logs())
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
        logs_sc.set_min_content_height(220)
        logs_sc.set_child(self.logs_view)
        con_box.append(_make_card_frame(logs_sc))

        if HAS_VTE and Vte is not None:
            vte_grp = Adw.PreferencesGroup(title="Terminal Local Nativa (VTE 4)")
            term = Vte.Terminal()
            term.set_size_request(-1, 220)
            try:
                shell = os.environ.get("SHELL") or "/bin/bash"
                term.spawn_async(
                    Vte.PtyFlags.DEFAULT,
                    os.path.expanduser("~"),
                    [shell],
                    None,
                    GLib.SpawnFlags.DEFAULT,
                    None,
                    None,
                    -1,
                    None,
                    None,
                )
            except Exception:
                pass
            vte_grp.add(_make_card_frame(term))
            con_box.append(vte_grp)
        self.stack.add_named(con_box, "console")

        # --- 4. Manual Nativo (Sin WebView) ---
        man_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        man_grp = Adw.PreferencesGroup(title="Manual Nativo de Recursos Cockpit")
        sections = [
            ("Arquitectura 100 % Nativa", "La aplicación Ubuntu utiliza GTK 4, Libadwaita, Cairo y VTE 4 sin motores de navegador embebidos, comunicándose directamente con la API Zero-Trust del servidor."),
            ("Certificación Zero-Trust y Contraseña Maestra", "Cada equipo físico recibe un único certificado persistente. En red local se certifica automáticamente; desde redes externas o tras revocación solicita la contraseña maestra."),
            ("Monitorización de Hardware e Historial SQLite", "Explora CPU por núcleo, sensores térmicos, RAM/Swap/ZRAM, GPU, discos y series históricas (1h / 6h / 24h) persistidas en recursos_history.db."),
            ("Red, Speedtest, Mapa GeoIP, Fail2ban, DNS y Router SSH", "Ejecuta tests de velocidad WAN y LAN, inspecciona conexiones externas con IA en el mapa vectorial Cairo, gestiona bloqueos Fail2ban, revisa Pi-hole/DuckDNS y configura el acceso SSH cifrado AES-256-GCM del router."),
            ("Control de Programas y Bot de Telegram", "Gestiona procesos (orden CPU/RAM), contenedores Docker y servicios systemd (iniciar, reiniciar y detener), sesiones Emby/torrents y avisos o lista blanca del Bot de Telegram."),
            ("Control USB Samsung DeX (Exclusivo Ubuntu)", "Conecta tu móvil Android por USB con depuración habilitada y usa la sección DeX para lanzar proyección de escritorio con teclado y ratón UHID."),
        ]
        for title, desc in sections:
            exp = Adw.ExpanderRow(title=title)
            lbl = Gtk.Label(label=desc, wrap=True, xalign=0.0)
            lbl.set_margin_top(8)
            lbl.set_margin_bottom(10)
            lbl.set_margin_start(14)
            lbl.set_margin_end(14)
            exp.add_row(lbl)
            man_grp.add(exp)
        man_box.append(man_grp)
        self.stack.add_named(man_box, "manual")

        # --- 5. Preferencias ---
        pref_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        app_grp = Adw.PreferencesGroup(title="Apariencia del Sistema (GNOME / Libadwaita)")
        theme_row = Adw.ActionRow(title="Esquema de color", subtitle="Sigue el tema del sistema GNOME o elige claro/oscuro")
        theme_btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        theme_btns.add_css_class("linked")
        theme_btns.set_valign(Gtk.Align.CENTER)
        for mode_id, mode_lbl in (("system", "Sistema"), ("light", "Claro"), ("dark", "Oscuro")):
            b = Gtk.Button(label=mode_lbl)
            b.connect("clicked", lambda _btn, m=mode_id: self.on_theme_change(m))
            theme_btns.append(b)
        theme_row.add_suffix(theme_btns)
        app_grp.add(theme_row)

        # Idioma OTA
        lang_row = Adw.ActionRow(title="Idioma (Diccionario CSV OTA)", subtitle="Sincronizable en segundo plano desde GitHub")
        locales = get_supported_locales()
        lang_codes = list(locales.keys())
        lang_names = [f"{locales[k]} ({k})" for k in lang_codes]
        dd_lang = Gtk.DropDown.new_from_strings(lang_names)
        if self.conn.ui_locale in lang_codes:
            dd_lang.set_selected(lang_codes.index(self.conn.ui_locale))
        dd_lang.set_valign(Gtk.Align.CENTER)
        dd_lang.connect("notify::selected", lambda d, _p: self._on_locale_pick(lang_codes[d.get_selected()]))
        btn_sync_i18n = Gtk.Button(label="Sincronizar OTA")
        btn_sync_i18n.set_valign(Gtk.Align.CENTER)
        btn_sync_i18n.connect("clicked", lambda _b: _run_bg(sync_dictionary_ota, lambda _r: self.on_toast("Diccionario sincronizado")))
        lang_row.add_suffix(dd_lang)
        lang_row.add_suffix(btn_sync_i18n)
        app_grp.add(lang_row)
        pref_box.append(app_grp)

        # Conexión manual / cambio de nodo
        conn_grp = Adw.PreferencesGroup(title="Servidor Conectado")
        self.entry_manual_host = Gtk.Entry()
        self.entry_manual_host.set_text(self.conn.saved_host or self.conn.wan_domain or "")
        self.entry_manual_host.set_placeholder_text("IP LAN (192.168.1.x:8085) o dominio HTTPS")
        self.entry_manual_host.set_hexpand(True)
        host_row = Adw.ActionRow(title="Dirección del servidor")
        btn_connect = Gtk.Button(label="Conectar")
        btn_connect.add_css_class("suggested-action")
        btn_connect.set_valign(Gtk.Align.CENTER)
        btn_connect.connect("clicked", lambda _b: self.on_reconnect_request(self.entry_manual_host.get_text().strip()))
        host_row.add_suffix(self.entry_manual_host)
        host_row.add_suffix(btn_connect)
        conn_grp.add(host_row)
        pref_box.append(conn_grp)
        self.stack.add_named(pref_box, "prefs")

    def select_subtab(self, tid):
        btn = self._tab_btns.get(tid)
        if btn is not None:
            btn.set_active(True)
        self._on_subtab(tid)

    def _on_subtab(self, tid):
        self.stack.set_visible_child_name(tid)
        if tid == "updates":
            self.refresh_updates()
        elif tid == "devices":
            self.refresh_auth_devices()
        elif tid == "console":
            self.refresh_logs()

    def _on_locale_pick(self, code):
        self.conn.set_locale_pref(code)
        self.on_toast(f"Idioma guardado: {code}")

    def _toggle_auto_update(self):
        if self._updating_auto_sw:
            return
        en = bool(self.sw_auto_update.get_active())
        _run_bg(
            lambda: self.conn.api_post("/api/system/auto-update", {"enabled": en}, timeout=6.0),
            lambda _r: self.on_toast("Auto-actualización activada" if en else "Auto-actualización desactivada"),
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
            web_upd = bool(ver.get("update_available"))
            self.row_web_local.set_subtitle(f"v{cur_web}")
            self.row_web_github.set_subtitle(f"v{rem_web} · {'Actualización disponible' if web_upd else 'Al día'}")

            inst_u = deb.get("installed_version") or get_app_version()
            lat_u = deb.get("latest_version") or ver.get("ubuntu_version") or nat.get("ubuntu_latest") or inst_u
            u_status = "Actualización disponible" if deb.get("update_available") else "Al día"
            self.row_app_ver.set_subtitle(f"Instalada v{inst_u} · GitHub v{lat_u} · {u_status}")

            and_v = ver.get("android_version") or nat.get("android_latest") or get_android_client_version()
            self.row_android_ver.set_subtitle(f"Versión actual: v{and_v}")

            if "auto_install_enabled" in ver:
                self._updating_auto_sw = True
                self.sw_auto_update.set_active(bool(ver.get("auto_install_enabled")))
                self._updating_auto_sw = False

            _clear_list_box(self.commits_list)
            commits = ver.get("recent_commits") or []
            if not commits:
                self.commits_list.append(Adw.ActionRow(title="Sin commits recientes reportados"))
            else:
                for cm in commits[:10]:
                    if isinstance(cm, dict):
                        sha = str(cm.get("sha") or "")[:7]
                        msg = str(cm.get("message") or cm.get("title") or "Commit")
                        date_s = str(cm.get("date") or cm.get("author") or "")
                        self.commits_list.append(Adw.ActionRow(title=msg, subtitle=f"{sha} · {date_s}".strip(" ·")))

        _run_bg(_req, _done)

    def _update_ubuntu_deb(self):
        self.on_toast("Comprobando e instalando paquete .deb...")
        _run_bg(
            lambda: self.conn.install_deb_update(),
            lambda res: self.on_toast(res[1] if isinstance(res, tuple) else "Finalizado"),
        )

    def _update_remote_server(self):
        self.on_toast("Solicitando actualización del servidor...")
        _run_bg(
            lambda: self.conn.api_post("/api/system/update", {"force": True}, timeout=30.0),
            lambda _r: (self.on_toast("Actualización del servidor completada"), self.refresh_updates()),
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
        entry.set_placeholder_text("Nuevo nombre del dispositivo...")
        box.append(entry)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btns.set_halign(Gtk.Align.END)
        btn_cancel = Gtk.Button(label="Cancelar")
        btn_cancel.connect("clicked", lambda _b: dlg.close())
        btn_save = Gtk.Button(label="Guardar")
        btn_save.add_css_class("suggested-action")

        def _do_save(*_args):
            new_name = entry.get_text().strip()
            if not new_name:
                return
            dlg.close()
            _run_bg(
                lambda: self.conn.api_post("/api/auth/rename-device", {"id": dev_id, "name": new_name}),
                lambda _r: (self.on_toast("Dispositivo renombrado"), self.refresh_auth_devices()),
            )

        entry.connect("activate", _do_save)
        btn_save.connect("clicked", _do_save)
        btns.append(btn_cancel)
        btns.append(btn_save)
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
            devices = (res or {}).get("devices") or []
            if not devices:
                self.auth_dev_list.append(Adw.ActionRow(title="Sin dispositivos certificados"))
                return
            for dev in devices:
                did = dev.get("id") or dev.get("token_hash") or ""
                name = dev.get("name") or dev.get("hostname") or "Dispositivo"
                clients = dev.get("clients") or []
                c_labels = ", ".join(str(c.get("client_label") or c.get("client_type") or "") for c in clients if isinstance(c, dict))
                sub = f"{dev.get('os_distro') or dev.get('os_info') or ''} · IP {dev.get('last_ip') or '—'} · Clientes: {c_labels or '1'}".strip(" ·")
                r = Adw.ActionRow(title=str(name), subtitle=sub)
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
                        lambda _b, tid=did: _run_bg(
                            lambda: self.conn.api_post("/api/auth/revoke", {"id": tid, "token_hash": tid}),
                            lambda _r: (self.on_toast("Dispositivo revocado"), self.refresh_auth_devices()),
                        ),
                    )
                    r.add_suffix(btn_rev)
                self.auth_dev_list.append(r)

        _run_bg(_req, _done)

    def _revoke_others(self):
        _run_bg(
            lambda: self.conn.api_post("/api/auth/revoke_all_others", {}),
            lambda _r: (self.on_toast("Otros dispositivos revocados"), self.refresh_auth_devices()),
        )

    def _on_console_win(self, win):
        self._console_window = win
        self.refresh_logs()

    def _on_console_lvl(self, lvl):
        self._console_level = lvl
        self.refresh_logs()

    def refresh_logs(self):
        win = self._console_window
        lvl = self._console_level
        q = self.entry_log_search.get_text().strip()

        def _req():
            qs = f"window={urllib.parse.quote(win)}&level={urllib.parse.quote(lvl)}&limit=150"
            if q:
                qs += f"&q={urllib.parse.quote(q)}"
            c_logs, _ = self.conn.api_get(f"/api/system/console-logs?{qs}", timeout=6.0)
            s_logs, _ = self.conn.api_get("/api/system/logs?limit=30&refresh=1", timeout=6.0)
            return {"console": c_logs, "sys": s_logs}

        def _done(res):
            c_logs = (res or {}).get("console") or {}
            s_logs = (res or {}).get("sys") or {}

            # 1. Consola del servidor (entries)
            lines = []
            if isinstance(c_logs, dict):
                entries = c_logs.get("entries") or c_logs.get("lines") or c_logs.get("logs") or []
                for item in entries[-150:]:
                    if isinstance(item, dict):
                        ts = item.get("time_str") or item.get("timestamp") or ""
                        lv = str(item.get("level") or "INFO").upper()
                        src = item.get("source") or ""
                        msg = item.get("message") or ""
                        lines.append(f"[{ts}] [{lv}] {f'({src}) ' if src else ''}{msg}".strip())
                    else:
                        lines.append(str(item))
            self.logs_buf.set_text("\n".join(lines) if lines else "Sin registros disponibles para este filtro.")

            # 2. Fallos y unidades con error
            _clear_list_box(self.faults_list)
            faults = s_logs.get("faults") or s_logs.get("errors") or []
            failed_u = s_logs.get("failed_units") or []
            self._sys_faults = faults if isinstance(faults, list) else []
            if not self._sys_faults and not failed_u:
                self.faults_list.append(Adw.ActionRow(title="Sistema sin fallos activos", subtitle="Todas las unidades systemd están saludables"))
            else:
                if failed_u:
                    self.faults_list.append(
                        Adw.ActionRow(title="Unidades systemd en fallo", subtitle=", ".join(str(u) for u in failed_u))
                    )
                for f in self._sys_faults[:20]:
                    if isinstance(f, dict):
                        title = str(f.get("unit") or f.get("source") or f.get("category") or "Fallo")
                        sub = f"[{f.get('level') or 'ERROR'}] {f.get('message') or f.get('raw') or ''}"
                        self.faults_list.append(Adw.ActionRow(title=title, subtitle=sub))
                    else:
                        self.faults_list.append(Adw.ActionRow(title=str(f)))

        _run_bg(_req, _done)

    def _ai_simplify_logs(self):
        self.on_toast("Analizando fallos con IA...")
        faults_payload = list(self._sys_faults)

        def _req():
            return self.conn.api_post(
                "/api/system/logs/ai-simplify",
                {"faults": faults_payload, "lang": self.conn.ui_locale or "es"},
                timeout=18.0,
            )

        def _done(res):
            body = res[0] if isinstance(res, tuple) else res
            items = (body or {}).get("items") or (body or {}).get("results") or []
            if items:
                out = []
                for it in items:
                    if isinstance(it, dict):
                        out.append(
                            f"• [{str(it.get('severity') or it.get('danger') or 'INFO').upper()}] {it.get('title') or it.get('unit') or 'Evento'}\n"
                            f"  {it.get('summary') or it.get('explanation') or ''}\n"
                            f"  Solución: {it.get('solution') or it.get('action') or 'Revisar registro'}"
                        )
                self.logs_buf.set_text("\n\n".join(out) if out else "Análisis IA completado.")
            else:
                summary = (body or {}).get("summary") or (body or {}).get("analysis") or (body or {}).get("message") or "Análisis IA completado."
                self.logs_buf.set_text(str(summary))

        _run_bg(_req, _done)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        vi = data.get("version_info") or {}
        cur = vi.get("local_version") or vi.get("current_version") or vi.get("version") or get_server_bundled_version()
        rem = vi.get("remote_version") or vi.get("github_version") or cur
        self.row_web_local.set_subtitle(f"v{cur}")
        self.row_web_github.set_subtitle(f"v{rem} · {'Actualización disponible' if vi.get('update_available') else 'Al día'}")
        if vi.get("android_version"):
            self.row_android_ver.set_subtitle(f"Versión actual: v{vi.get('android_version')}")


class DexView(Gtk.Box):
    """Vista Samsung DeX / Proyección USB (exclusiva de Ubuntu Nativo)."""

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

        # Parámetros de proyección
        cfg_grp = Adw.PreferencesGroup(title="Configuración de Proyección")
        self.res_options = ["1920x1080", "2560x1440", "1600x900", "1280x720"]
        self.dd_res = Gtk.DropDown.new_from_strings(self.res_options)
        row_res = Adw.ActionRow(title="Resolución virtual")
        self.dd_res.set_valign(Gtk.Align.CENTER)
        row_res.add_suffix(self.dd_res)
        cfg_grp.add(row_res)

        self.sw_fullscreen = Adw.SwitchRow(title="Pantalla completa")
        self.sw_uhid = Adw.SwitchRow(title="Teclado y ratón físico UHID")
        self.sw_uhid.set_active(True)
        self.sw_screen_off = Adw.SwitchRow(title="Apagar pantalla del teléfono")
        cfg_grp.add(self.sw_fullscreen)
        cfg_grp.add(self.sw_uhid)
        cfg_grp.add(self.sw_screen_off)
        body.append(cfg_grp)

        # Botones iniciar / detener
        act_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_start = Gtk.Button(label="Iniciar Proyección DeX USB")
        btn_start.add_css_class("suggested-action")
        btn_start.connect("clicked", lambda _b: self._start_dex())
        btn_stop = Gtk.Button(label="Detener Proyección")
        btn_stop.add_css_class("destructive-action")
        btn_stop.connect("clicked", lambda _b: self._stop_dex())
        act_box.append(btn_start)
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

            _clear_list_box(self.dev_list)
            if not devs:
                self.dev_list.append(Adw.ActionRow(title="Sin dispositivos Android conectados por USB"))
                return
            for d in devs:
                self.dev_list.append(
                    Adw.ActionRow(
                        title=str(d.get("model") or d.get("id")),
                        subtitle=f"Serie {d.get('serial')} · Android {d.get('android_version') or '?'} · Estado: {d.get('state')}",
                    )
                )

        _run_bg(_req, _done)

    def _start_dex(self):
        res_str = self.res_options[self.dd_res.get_selected()]
        dev_id = self._devices[0]["id"] if self._devices else None
        ok = self.dex.start_dex_session(
            device_id=dev_id,
            resolution=res_str,
            fullscreen=self.sw_fullscreen.get_active(),
            use_uhid=self.sw_uhid.get_active(),
            turn_screen_off=self.sw_screen_off.get_active(),
        )
        self.on_toast("Iniciando proyección USB..." if ok else "Conecta y autoriza un dispositivo Android por USB")

    def _stop_dex(self):
        stopped = self.dex.stop_dex_session()
        self.on_toast("Proyección USB detenida" if stopped else "No había ninguna proyección activa")
        self.refresh_usb()
