#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Vistas 100 % Nativas en GTK 4 + Libadwaita
Paridad funcional completa para todos los dominios:
- Inicio (Overview)
- Equipo (CPU, RAM, GPU, Almacenamiento)
- Red (Tráfico, Speedtest, Mapa GeoIP Cairo, Seguridad Fail2ban, DNS/DuckDNS, Dispositivos LAN/WoL)
- Programas (Procesos, Contenedores Docker, Servicios systemd, Multimedia, Bot de Telegram)
- Sistema (Actualizaciones OTA, Dispositivos Certificados, Consola VTE y Logs, Manual Nativo, Preferencias)
- DeX USB (Exclusivo Ubuntu Nativo: scrcpy + adb)
"""

import os
import threading

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk, Pango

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
    get_app_version,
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


def _clear_box(box):
    child = box.get_first_child()
    while child is not None:
        nxt = child.get_next_sibling()
        box.remove(child)
        child = nxt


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
    """Vista Inicio: KPIs ejecutivos, tráfico en vivo, sistema y dispositivos rápidos."""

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

        # Resumen de Red & Seguridad
        self.net_group = Adw.PreferencesGroup(title=i18n_t("nav.network", fallback="Red y Seguridad"))
        self.row_wan = Adw.ActionRow(title="Tráfico WAN", subtitle="Entrada / Salida en tiempo real")
        self.lbl_wan = _make_mono_label("—")
        self.row_wan.add_suffix(self.lbl_wan)
        self.net_group.add(self.row_wan)

        self.row_lan = Adw.ActionRow(title="Tráfico LAN", subtitle="Red local y dispositivos conectados")
        self.lbl_lan = _make_mono_label("—")
        self.row_lan.add_suffix(self.lbl_lan)
        self.net_group.add(self.row_lan)

        self.row_sec = Adw.ActionRow(title="Seguridad (Fail2ban / Pi-hole)", subtitle="Estado de protección activa")
        self.lbl_sec = _make_mono_label("—")
        self.row_sec.add_suffix(self.lbl_sec)
        self.net_group.add(self.row_sec)
        body.append(self.net_group)

        # Accesos rápidos
        quick_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for label, target in (
            (i18n_t("nav.equipment", fallback="Ver Equipo"), "equipo"),
            (i18n_t("nav.network", fallback="Ver Red"), "red"),
            (i18n_t("nav.programs", fallback="Ver Programas"), "programas"),
            (i18n_t("nav.more", fallback="Sistema"), "sistema"),
        ):
            btn = Gtk.Button(label=label)
            btn.connect("clicked", lambda _b, t=target: self.on_navigate(t))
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

        f2b = sec.get("fail2ban") or {}
        pih = sec.get("pihole") or {}
        banned = f2b.get("total_banned", len(f2b.get("banned_ips") or []))
        blocked_pct = pih.get("percent_blocked") or pih.get("ads_percentage_today") or 0.0
        self.lbl_sec.set_text(f"Fail2ban: {banned} bloqueadas · DNS: {float(blocked_pct):.1f}% bloq.")


class EquipmentView(Gtk.Box):
    """Vista Equipo: subpestañas CPU, RAM, GPU y Almacenamiento con gráficas históricas."""

    def __init__(self, conn, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self._history_loaded = False

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, _ = _make_subtab_bar(
            [("cpu", "CPU"), ("ram", "RAM"), ("gpu", "GPU"), ("storage", "Almacenamiento")],
            lambda tid: self.stack.set_visible_child_name(tid),
        )
        body.append(tab_bar)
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

    def on_shown(self):
        if not self._history_loaded:
            self._history_loaded = True
            self.load_history()

    def load_history(self):
        def _fetch():
            data, code = self.conn.api_get("/api/metrics/history?hours=2", timeout=6.0)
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
        sub_parts = [f"{cpu.get('physical_cores', '?')}C / {cpu.get('logical_cores', '?')}T"]
        if freq:
            sub_parts.append(f"{float(freq):.0f} MHz")
        if load1 is not None:
            sub_parts.append(f"Load {float(load1):.2f}")
        self.row_cpu_model.set_subtitle(" · ".join(sub_parts))
        self.lbl_cpu_stats.set_text(f"{fmt_pct(cpu.get('usage_percent'))}  ·  {fmt_temp(cpu.get('temp_c'))}")

        cores = cpu.get("per_core_percent") or []
        self.cores_bars.set_items([(f"Núcleo {i}", float(v or 0), f"{float(v or 0):.0f}%", None) for i, v in enumerate(cores[:32])])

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
    """Vista Red: Tráfico, Speedtest, Mapa GeoIP Cairo, Seguridad Fail2ban, DNS/DuckDNS, Dispositivos LAN."""

    def __init__(self, conn, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self._selected_geo = None
        self._all_lan_devices = []
        self._wan_rx = []
        self._wan_tx = []
        self._lan_rx = []
        self._lan_tx = []

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, _ = _make_subtab_bar(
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
        tr_box.append(_make_card_frame(self.chart_wan))
        tr_box.append(_make_card_frame(self.chart_lan))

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
        sp_actions.append(self.btn_run_wan_sp)
        sp_actions.append(self.btn_run_lan_sp)
        sp_box.append(sp_actions)

        self.sp_progress = Gtk.ProgressBar()
        self.sp_progress.set_show_text(True)
        self.sp_progress.set_text("Listo para medir velocidad")
        sp_box.append(self.sp_progress)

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
        btn_zrst = Gtk.Button(label="Restablecer vista")
        btn_zrst.connect("clicked", lambda _b: self.geo_map.reset_view())
        btn_geo_ref = Gtk.Button(label="Actualizar GeoIP")
        btn_geo_ref.connect("clicked", lambda _b: self.refresh_geoip())
        for b in (btn_zin, btn_zout, btn_zrst, btn_geo_ref):
            map_toolbar.append(b)
        map_box.append(map_toolbar)

        self.geo_map = NativeGeoMapWidget(on_select_connection=self._on_geo_selected)
        map_box.append(_make_card_frame(self.geo_map))

        self.geo_inspector = Adw.PreferencesGroup(title="Inspector de Conexión")
        self.row_geo_sel = Adw.ActionRow(title="Pulsa cualquier nodo del mapa", subtitle="Verás IP, país, ISP, puerto y acciones rápidas")
        self.btn_geo_ban = Gtk.Button(label="Bloquear IP")
        self.btn_geo_ban.add_css_class("destructive-action")
        self.btn_geo_ban.set_valign(Gtk.Align.CENTER)
        self.btn_geo_ban.set_sensitive(False)
        self.btn_geo_ban.connect("clicked", lambda _b: self._ban_selected_geo())
        self.row_geo_sel.add_suffix(self.btn_geo_ban)
        self.geo_inspector.add(self.row_geo_sel)
        map_box.append(self.geo_inspector)

        self.geo_list = Gtk.ListBox()
        self.geo_list.add_css_class("boxed-list")
        self.geo_list.set_selection_mode(Gtk.SelectionMode.NONE)
        geo_list_grp = Adw.PreferencesGroup(title="Conexiones Externas Activas")
        geo_list_grp.add(self.geo_list)
        map_box.append(geo_list_grp)
        self.stack.add_named(map_box, "map")

        # --- 4. Seguridad (Fail2ban) ---
        sec_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        ban_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.entry_ban_ip = Gtk.Entry()
        self.entry_ban_ip.set_placeholder_text("IP a bloquear (ej. 203.0.113.10)")
        self.entry_ban_ip.set_hexpand(True)
        btn_ban_now = Gtk.Button(label="Bloquear en Fail2ban")
        btn_ban_now.add_css_class("destructive-action")
        btn_ban_now.connect("clicked", lambda _b: self._ban_manual_ip())
        ban_bar.append(self.entry_ban_ip)
        ban_bar.append(btn_ban_now)
        sec_box.append(ban_bar)

        self.f2b_list = Gtk.ListBox()
        self.f2b_list.add_css_class("boxed-list")
        self.f2b_list.set_selection_mode(Gtk.SelectionMode.NONE)
        f2b_grp = Adw.PreferencesGroup(title="IPs Bloqueadas (Fail2ban)")
        f2b_grp.add(self.f2b_list)
        sec_box.append(f2b_grp)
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
        self.stack.add_named(dns_box, "dns")

        # --- 6. Dispositivos LAN / WoL ---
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
        self.stack.add_named(lan_box, "lan")

    def _on_subtab(self, tid):
        self.stack.set_visible_child_name(tid)
        if tid == "speedtest":
            self.refresh_speedtest()
        elif tid == "map":
            self.refresh_geoip()
        elif tid == "dns":
            self.refresh_dns()
        elif tid == "lan":
            self.refresh_lan_devices()

    def _start_speedtest(self, scope):
        self.sp_progress.set_text("Iniciando test de velocidad...")
        self.sp_progress.set_fraction(0.1)

        def _req():
            return self.conn.api_post("/api/net/speedtest/run", {"scope": scope}, timeout=8.0)

        def _done(res):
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

    def refresh_speedtest(self):
        def _req():
            d, c = self.conn.api_get("/api/net/speedtest/history?limit=15", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            _clear_list_box(self.sp_history_list)
            items = (res or {}).get("items") or []
            if not items:
                self.sp_history_list.append(Adw.ActionRow(title="Sin mediciones guardadas"))
                return
            for it in items:
                row = Adw.ActionRow(
                    title=f"{it.get('server_name') or it.get('scope') or 'Test'}",
                    subtitle=f"{it.get('created_at') or ''} · {it.get('server_location') or ''}".strip(" ·"),
                )
                row.add_suffix(
                    _make_mono_label(
                        f"↓ {float(it.get('download_mbps') or 0):.1f}  ↑ {float(it.get('upload_mbps') or 0):.1f} Mbps · {float(it.get('ping_ms') or 0):.0f} ms"
                    )
                )
                self.sp_history_list.append(row)

        _run_bg(_req, _done)

    def refresh_geoip(self):
        def _req():
            d, c = self.conn.api_get("/api/net/geoip", timeout=6.0)
            return d if c == 200 else None

        def _done(res):
            if not isinstance(res, dict):
                return
            conns = res.get("connections") or []
            srv = res.get("server_node")
            self.geo_map.set_geo_data(conns, srv)
            _clear_list_box(self.geo_list)
            if not conns:
                self.geo_list.append(Adw.ActionRow(title="Sin conexiones GeoIP activas"))
                return
            for c in conns[:30]:
                ip = c.get("remote_ip") or c.get("ip") or "—"
                loc = f"{c.get('city') or ''} {c.get('country') or ''}".strip() or "Ubicación pendiente"
                row = Adw.ActionRow(
                    title=f"{ip}  ·  {c.get('service') or c.get('process') or c.get('domain') or 'Conexión'}",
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
        self.btn_geo_ban.set_sensitive(bool(ip and ip != "—"))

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
        self._ban_ip(ip)
        self.entry_ban_ip.set_text("")

    def _ban_ip(self, ip, jail="sshd"):
        def _req():
            return self.conn.api_post("/api/fail2ban/ban", {"ip": ip, "jail": jail}, timeout=6.0)

        def _done(_res):
            self.on_toast(f"IP {ip} bloqueada en Fail2ban")

        _run_bg(_req, _done)

    def _unban_ip(self, ip, jail="sshd"):
        def _req():
            return self.conn.api_post("/api/fail2ban/unban", {"ip": ip, "jail": jail}, timeout=6.0)

        def _done(_res):
            self.on_toast(f"IP {ip} desbloqueada")

        _run_bg(_req, _done)

    def refresh_dns(self):
        def _req():
            duck, _ = self.conn.api_get("/api/dns/duckdns", timeout=5.0)
            traf, _ = self.conn.api_get("/api/dns/traffic", timeout=5.0)
            return {"duck": duck, "traf": traf}

        def _done(res):
            duck = (res or {}).get("duck") or {}
            traf = (res or {}).get("traf") or {}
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
                return
            for d in top[:25]:
                row = Adw.ActionRow(title=str(d.get("domain") or "—"))
                row.add_suffix(_make_mono_label(f"{d.get('count', 0)} req · {d.get('blocked_count', 0)} bloq."))
                self.dns_domains_list.append(row)

        _run_bg(_req, _done)

    def _force_duckdns(self):
        def _req():
            return self.conn.api_post("/api/dns/duckdns/update", {}, timeout=8.0)

        _run_bg(_req, lambda _r: (self.on_toast("DuckDNS actualizado"), self.refresh_dns()))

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
            self.lan_list.append(row)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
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

        # Fail2ban lista viva
        f2b = (data.get("security") or {}).get("fail2ban") or {}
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

        # Actualizar lista LAN si llegó embebida y aún está vacía
        if not self._all_lan_devices and isinstance(data.get("wifi_clients"), list):
            self._all_lan_devices = data.get("wifi_clients") or []
            self._render_lan_devices()


class ProgramsView(Gtk.Box):
    """Vista Programas: Procesos, Docker, Servicios systemd, Multimedia y Bot Telegram."""

    def __init__(self, conn, on_toast):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self._processes = []
        self._services = []

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, _ = _make_subtab_bar(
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
        self.entry_proc_search = Gtk.SearchEntry()
        self.entry_proc_search.set_placeholder_text("Buscar proceso por nombre o PID...")
        self.entry_proc_search.connect("search-changed", lambda _e: self._render_processes())
        proc_box.append(self.entry_proc_search)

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
        btn_tg_send = Gtk.Button(label="Enviar")
        btn_tg_send.add_css_class("suggested-action")
        btn_tg_send.connect("clicked", lambda _b: self._send_tg_message())
        btn_tg_test = Gtk.Button(label="Probar conexión")
        btn_tg_test.connect(
            "clicked",
            lambda _b: _run_bg(
                lambda: self.conn.api_post("/api/telegram_bot/test", {}),
                lambda _r: self.on_toast("Prueba de Telegram enviada"),
            ),
        )
        bot_bar.append(self.entry_tg_msg)
        bot_bar.append(btn_tg_send)
        bot_bar.append(btn_tg_test)
        bot_box.append(bot_bar)

        self.tg_list = Gtk.ListBox()
        self.tg_list.add_css_class("boxed-list")
        self.tg_list.set_selection_mode(Gtk.SelectionMode.NONE)
        tg_grp = Adw.PreferencesGroup(title="Actividad del Bot de Telegram")
        tg_grp.add(self.tg_list)
        bot_box.append(tg_grp)
        self.stack.add_named(bot_box, "bots")

    def _on_subtab(self, tid):
        self.stack.set_visible_child_name(tid)
        if tid == "bots":
            self.refresh_telegram()

    def _send_tg_message(self):
        txt = self.entry_tg_msg.get_text().strip()
        if not txt:
            return
        self.entry_tg_msg.set_text("")
        _run_bg(
            lambda: self.conn.api_post("/api/telegram_bot/send", {"text": txt}),
            lambda _r: (self.on_toast("Mensaje enviado por Telegram"), self.refresh_telegram()),
        )

    def refresh_telegram(self):
        def _req():
            d, c = self.conn.api_get("/api/telegram_bot", timeout=5.0)
            return d if c == 200 else None

        def _done(res):
            _clear_list_box(self.tg_list)
            if not isinstance(res, dict):
                self.tg_list.append(Adw.ActionRow(title="Bot de Telegram no disponible"))
                return
            st_row = Adw.ActionRow(
                title=f"Estado: {'Activo' if res.get('running') or res.get('online') else 'Detenido'}",
                subtitle=str(res.get("bot_username") or res.get("status") or ""),
            )
            self.tg_list.append(st_row)
            for ev in (res.get("activity") or res.get("recent_events") or [])[:25]:
                if isinstance(ev, dict):
                    self.tg_list.append(
                        Adw.ActionRow(
                            title=str(ev.get("command") or ev.get("action") or ev.get("message") or "Evento"),
                            subtitle=str(ev.get("timestamp") or ev.get("user") or ""),
                        )
                    )

        _run_bg(_req, _done)

    def _render_processes(self):
        q = self.entry_proc_search.get_text().strip().lower()
        filtered = [
            p for p in self._processes
            if not q or q in f"{p.get('name', '')} {p.get('pid', '')} {p.get('user', '')}".lower()
        ]
        top_bars = [
            (
                f"{p.get('name', 'proc')} ({p.get('pid', '')})",
                float(p.get("cpu_norm_percent") or p.get("cpu_percent") or 0),
                f"CPU {float(p.get('cpu_norm_percent') or p.get('cpu_percent') or 0):.1f}% · {float(p.get('mem_mb') or 0):.0f} MB",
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
            btn_rst.connect("clicked", lambda _b, u=unit: self._svc_action(u, "restart"))
            btn_tog = Gtk.Button(label="Detener" if active else "Iniciar")
            btn_tog.set_valign(Gtk.Align.CENTER)
            if active:
                btn_tog.add_css_class("destructive-action")
            btn_tog.connect("clicked", lambda _b, u=unit, a=("stop" if active else "start"): self._svc_action(u, a))
            r.add_suffix(btn_rst)
            r.add_suffix(btn_tog)
            self.svc_list.append(r)

    def _svc_action(self, unit, action):
        _run_bg(
            lambda: self.conn.api_post("/api/service/action", {"service": unit, "unit": unit, "action": action}),
            lambda _r: self.on_toast(f"Acción '{action}' enviada a {unit}"),
        )

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        self._processes = data.get("system_processes") or []
        self._render_processes()

        # Docker
        _clear_list_box(self.docker_list)
        dockers = data.get("docker_activities") or []
        if not dockers:
            self.docker_list.append(Adw.ActionRow(title="Sin contenedores Docker activos"))
        else:
            for c in dockers[:30]:
                r = Adw.ActionRow(
                    title=str(c.get("name") or c.get("id") or "Contenedor"),
                    subtitle=f"{c.get('image') or ''} · {c.get('status') or c.get('state') or ''}".strip(" ·"),
                )
                r.add_suffix(_make_mono_label(f"CPU {c.get('cpu_percent', 0)}% · {c.get('mem_usage') or fmt_bytes((c.get('mem_mb') or 0) * 1024 * 1024)}"))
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
    """Vista Sistema: Actualizaciones OTA, Certificados, Consola VTE/Logs, Manual Nativo y Preferencias."""

    def __init__(self, conn, on_toast, on_theme_change, on_reconnect_request):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.conn = conn
        self.on_toast = on_toast
        self.on_theme_change = on_theme_change
        self.on_reconnect_request = on_reconnect_request

        sc, body = _make_scrolled_clamp()
        self.append(sc)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)

        tab_bar, _ = _make_subtab_bar(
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

        # --- 1. Actualizaciones ---
        upd_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        upd_grp = Adw.PreferencesGroup(title="Versiones y Actualizaciones OTA")
        self.row_app_ver = Adw.ActionRow(title="App Nativa Ubuntu (GTK 4)", subtitle=f"Instalada v{get_app_version()}")
        btn_upd_app = Gtk.Button(label="Comprobar / Instalar .deb")
        btn_upd_app.add_css_class("suggested-action")
        btn_upd_app.set_valign(Gtk.Align.CENTER)
        btn_upd_app.connect("clicked", lambda _b: self._update_ubuntu_deb())
        self.row_app_ver.add_suffix(btn_upd_app)
        upd_grp.add(self.row_app_ver)

        self.row_srv_ver = Adw.ActionRow(title="Servidor Remoto", subtitle="Comprobando...")
        btn_upd_srv = Gtk.Button(label="Actualizar servidor")
        btn_upd_srv.set_valign(Gtk.Align.CENTER)
        btn_upd_srv.connect("clicked", lambda _b: self._update_remote_server())
        self.row_srv_ver.add_suffix(btn_upd_srv)
        upd_grp.add(self.row_srv_ver)
        upd_box.append(upd_grp)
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

        # --- 3. Consola Nativa VTE + Logs en Vivo ---
        con_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        con_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_log_ref = Gtk.Button(label="Actualizar logs")
        btn_log_ref.connect("clicked", lambda _b: self.refresh_logs())
        btn_log_ai = Gtk.Button(label="Resumir logs con IA")
        btn_log_ai.connect("clicked", lambda _b: self._ai_simplify_logs())
        btn_log_clr = Gtk.Button(label="Limpiar alertas")
        btn_log_clr.connect("clicked", lambda _b: _run_bg(lambda: self.conn.api_post("/api/system/logs/clear", {}), lambda _r: self.refresh_logs()))
        for b in (btn_log_ref, btn_log_ai, btn_log_clr):
            con_bar.append(b)
        con_box.append(con_bar)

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
            ("Monitorización de Hardware y Red", "Explora CPU por núcleo, RAM/Swap/ZRAM, GPU, discos, tráfico WAN/LAN, test de velocidad, mapa GeoIP vectorial en Cairo, Fail2ban y Pi-hole/DuckDNS."),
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

    def refresh_updates(self):
        def _req():
            return self.conn.check_github_deb_release()

        def _done(info):
            if not isinstance(info, dict):
                return
            inst = info.get("installed_version") or get_app_version()
            lat = info.get("latest_version") or inst
            status = "Actualización disponible" if info.get("update_available") else "Al día"
            self.row_app_ver.set_subtitle(f"Instalada v{inst} · GitHub v{lat} · {status}")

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
            lambda _r: self.on_toast("Actualización del servidor completada"),
        )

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

    def refresh_logs(self):
        def _req():
            c_logs, _ = self.conn.api_get("/api/system/console-logs", timeout=5.0)
            return c_logs

        def _done(res):
            lines = []
            if isinstance(res, dict):
                raw_lines = res.get("lines") or res.get("logs") or []
                for ln in raw_lines[-120:]:
                    lines.append(str(ln))
            self.logs_buf.set_text("\n".join(lines) if lines else "Sin registros disponibles en consola.")

        _run_bg(_req, _done)

    def _ai_simplify_logs(self):
        self.on_toast("Analizando registros con IA...")

        def _req():
            return self.conn.api_post("/api/system/logs/ai-simplify", {}, timeout=15.0)

        def _done(res):
            body = res[0] if isinstance(res, tuple) else res
            summary = (body or {}).get("summary") or (body or {}).get("analysis") or "Análisis completado."
            self.logs_buf.set_text(str(summary))

        _run_bg(_req, _done)

    def update_metrics(self, data):
        if not isinstance(data, dict):
            return
        vi = data.get("version_info") or {}
        cur = vi.get("current_version") or vi.get("version") or "—"
        rem = vi.get("remote_version") or vi.get("github_version") or cur
        self.row_srv_ver.set_subtitle(f"Servidor v{cur} · GitHub v{rem}")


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
