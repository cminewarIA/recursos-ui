#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Aplicación 100 % Nativa de Escritorio Ubuntu (GTK 4 + Libadwaita + Cairo + VTE)
Sin WebKit2, sin contenedores HTML embebidos y sin servidores loopback puente.
"""

import argparse
import os
import sys
import threading
import time

# Evitar que GStreamer seleccione decodificadores CUDA nvcodec sin soporte en esta sesión
_NVDEC_DEMOTE_RANKS = (
    "nvh264dec:NONE,nvh265dec:NONE,nvmpegvideodec:NONE,nvmpeg2videodec:NONE,"
    "nvmpeg4videodec:NONE,nvvp8dec:NONE,nvvp9dec:NONE,nvav1dec:NONE,nvjpegdec:NONE,"
    "nvh264sldec:NONE,nvh265sldec:NONE,nvav1sldec:NONE,nvvp8sldec:NONE,nvvp9sldec:NONE"
)
_existing_gst_ranks = os.environ.get("GST_PLUGIN_FEATURE_RANK", "").strip()
if _existing_gst_ranks:
    _cur_keys = {part.split(":", 1)[0].strip() for part in _existing_gst_ranks.split(",") if ":" in part}
    _missing = [p for p in _NVDEC_DEMOTE_RANKS.split(",") if p.split(":", 1)[0] not in _cur_keys]
    if _missing:
        os.environ["GST_PLUGIN_FEATURE_RANK"] = f"{_existing_gst_ranks},{','.join(_missing)}"
else:
    os.environ["GST_PLUGIN_FEATURE_RANK"] = _NVDEC_DEMOTE_RANKS

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
for _cand_dir in reversed((
    SCRIPT_DIR,
    os.path.abspath(os.path.join(SCRIPT_DIR, "..")),
    "/usr/lib/recursos-cockpit",
    "/usr/share/recursos-cockpit",
)):
    if os.path.isdir(_cand_dir):
        if _cand_dir in sys.path:
            sys.path.remove(_cand_dir)
        sys.path.insert(0, _cand_dir)

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from dex_controller import DexController
from native_core import ServerConnectionManager, get_app_version, i18n_t, install_native_log_capture, log_native_event
from native_theme import NativeThemeEngine, normalize_interface_id
from native_views import (
    DexView,
    EquipmentView,
    NetworkView,
    OverviewView,
    ProgramsView,
    SystemView,
)


class RecursosNativeWindow(Adw.ApplicationWindow):
    """Ventana principal 100 % nativa en GTK 4 + Libadwaita."""

    def __init__(self, app, start_in_dex=False, manual_host=None, manual_port=None):
        super().__init__(application=app)
        self.conn = ServerConnectionManager()
        if manual_port:
            self.conn.node_port = int(manual_port)
        self._initial_manual_host = manual_host
        self._start_in_dex = bool(start_in_dex)
        self.dex = DexController(on_status_change=self._on_dex_status)
        self._poll_timer_id = None
        self._is_fetching = False
        self._is_authenticated = False
        self._closing = False
        self._appearance_lock_until = 0.0
        self._active_page = "dex" if self._start_in_dex else "inicio"
        self._last_metrics = None
        self._consecutive_net_failures = 0
        self._is_reconnecting = False

        self.set_title(i18n_t("app.brand", fallback="Recursos Cockpit"))
        self.set_default_size(1280, 840)
        self.set_size_request(360, 560)
        self.theme_engine = NativeThemeEngine()
        self._active_interface_id = normalize_interface_id(self.conn.ui_interface_id)
        self._active_shell_kind = None
        self._split_view = None
        self._nav_list = None
        self._nav_rows = {}
        self._nav_buttons = {}
        self._nav_labels = {}
        self._alerts_count = 0
        self._status_subtitle = "—"
        self.theme_engine.apply_to_gtk(
            window=self,
            theme_id=self.conn.ui_theme_id,
            interface_id=self._active_interface_id,
            color_mode=self.conn.ui_theme,
        )
        self.theme_engine.connect_system_theme_watcher(self._on_system_theme_changed)

        self.toast_overlay = Adw.ToastOverlay()
        self.set_content(self.toast_overlay)

        self.root_stack = Gtk.Stack()
        self.root_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.root_stack.set_transition_duration(180)
        self.toast_overlay.set_child(self.root_stack)

        self._build_auth_gate()
        self._build_main_shell()

        key_ctrl = Gtk.EventControllerKey.new()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        self.connect("close-request", self._on_close_request)

        if self._start_in_dex:
            # Permite usar Samsung DeX USB de inmediato incluso sin servidor cercano,
            # mientras intenta descubrir el servidor en segundo plano.
            self._active_page = "dex"
            self.root_stack.set_visible_child_name("main")
            self.navigate_to("dex")
            self._start_discovery_async(background_only=True)
        else:
            self.root_stack.set_visible_child_name("gate")
            self._start_discovery_async(background_only=False)

    def _on_close_request(self, *_args):
        self._closing = True
        if self._poll_timer_id is not None:
            try:
                GLib.source_remove(self._poll_timer_id)
            except Exception:
                pass
            self._poll_timer_id = None
        try:
            self.view_network.set_page_active(False)
        except Exception:
            pass
        try:
            self.dex.stop_dex_session()
        except Exception:
            pass
        try:
            self.view_system.cleanup()
        except Exception:
            pass
        try:
            log_native_event("INFO", "lifecycle", "Ventana nativa Ubuntu cerrada")
            threading.Thread(target=lambda: self.conn.flush_native_logs_now(False), daemon=True).start()
        except Exception:
            pass
        return False

    def _on_system_theme_changed(self):
        if self._closing:
            return
        self.theme_engine.apply_to_gtk(window=self)
        if hasattr(self, "view_system"):
            self.view_system.refresh_appearance_selectors()
        self.queue_draw()

    def _apply_theme_mode(self, mode):
        self._on_appearance_change(color_mode=mode)

    def _on_appearance_change(self, theme_id=None, interface_id=None, color_mode=None, push_remote=True):
        new_tid = str(theme_id).strip().lower() if theme_id else self.theme_engine.active_theme_id
        new_iid = normalize_interface_id(interface_id) if interface_id else self._active_interface_id
        new_mode = color_mode if color_mode in ("system", "light", "dark") else self.theme_engine.color_mode

        layout_changed = new_iid != self._active_shell_kind
        self._active_interface_id = new_iid
        self.theme_engine.apply_to_gtk(
            window=self,
            theme_id=new_tid,
            interface_id=new_iid,
            color_mode=new_mode,
        )
        self.conn.set_appearance_pref(theme_id=new_tid, interface_id=new_iid, color_mode=new_mode)
        if layout_changed and hasattr(self, "main_shell_host"):
            self._rebuild_interface_shell(new_iid)
        if hasattr(self, "view_system"):
            self.view_system.refresh_appearance_selectors()
        self.queue_draw()

        if push_remote and self._is_authenticated:
            self._appearance_lock_until = time.monotonic() + 3.5

            def _push():
                self.conn.push_ui_appearance(theme_id=new_tid, interface_id=new_iid, color_mode=new_mode)

            threading.Thread(target=_push, daemon=True).start()

    def _sync_themes_catalog_async(self, force_ota=False):
        def _worker():
            if force_ota:
                self.conn.sync_themes_catalog()
            data, code = self.conn.fetch_themes_catalog()
            app_data, app_code = self.conn.fetch_ui_appearance()
            return data if code == 200 else None, app_data if app_code == 200 else None

        def _done(res):
            if self._closing:
                return False
            cat_data, app_data = res
            if isinstance(cat_data, dict) and isinstance(cat_data.get("themes"), list):
                self.theme_engine.load_catalog(cat_data["themes"])
                self.theme_engine.apply_to_gtk(window=self)
                if hasattr(self, "view_system"):
                    self.view_system.refresh_appearance_selectors()
                if force_ota:
                    self.show_toast(
                        i18n_t(
                            "themes.synced_ok",
                            {"count": len(cat_data["themes"])},
                            fallback="Catálogo de temas sincronizado",
                        )
                    )
            if isinstance(app_data, dict):
                self._apply_remote_appearance_if_newer(app_data)
            return False

        threading.Thread(target=lambda: GLib.idle_add(_done, _worker()), daemon=True).start()

    def _apply_remote_appearance_if_newer(self, app_data):
        if not isinstance(app_data, dict) or time.monotonic() < self._appearance_lock_until:
            return
        try:
            remote_ts = int(app_data.get("updated_at") or 0)
        except Exception:
            remote_ts = 0
        if remote_ts <= 0 or remote_ts <= int(self.conn.ui_appearance_updated_at or 0):
            return
        tid = str(app_data.get("theme_id") or self.theme_engine.active_theme_id).strip().lower()
        iid = normalize_interface_id(app_data.get("interface_id") or self._active_interface_id)
        cm = str(app_data.get("color_mode") or self.theme_engine.color_mode).strip().lower()
        if cm not in ("system", "light", "dark"):
            cm = self.theme_engine.color_mode
        self.conn.set_appearance_pref(theme_id=tid, interface_id=iid, color_mode=cm, updated_at=remote_ts)
        self._on_appearance_change(theme_id=tid, interface_id=iid, color_mode=cm, push_remote=False)

    def show_toast(self, message):
        def _do():
            toast = Adw.Toast.new(str(message))
            toast.set_timeout(3)
            self.toast_overlay.add_toast(toast)
            return False

        GLib.idle_add(_do)

    def _on_dex_status(self, message, _level="info"):
        if message:
            log_native_event("ERROR" if str(_level).lower() == "error" else "INFO", "dex", message)
            self.show_toast(message)

    def _build_auth_gate(self):
        gate_root = Adw.ToolbarView()
        hb = Adw.HeaderBar()
        gate_root.add_top_bar(hb)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(460)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.set_valign(Gtk.Align.CENTER)
        box.set_margin_top(28)
        box.set_margin_bottom(28)
        box.set_margin_start(20)
        box.set_margin_end(20)

        self.gate_spinner = Gtk.Spinner()
        self.gate_spinner.set_size_request(36, 36)
        self.gate_spinner.start()
        box.append(self.gate_spinner)

        self.gate_title = Gtk.Label(label=i18n_t("app.brand", fallback="Recursos Cockpit"))
        self.gate_title.add_css_class("title-1")
        box.append(self.gate_title)

        self.gate_subtitle = Gtk.Label(
            label=i18n_t("lock.checking", fallback="Buscando servidor certificado en la red local...")
        )
        self.gate_subtitle.add_css_class("dim-label")
        self.gate_subtitle.set_wrap(True)
        self.gate_subtitle.set_justify(Gtk.Justification.CENTER)
        box.append(self.gate_subtitle)

        self.unlock_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.unlock_box.set_visible(False)

        self.entry_master_pwd = Gtk.PasswordEntry()
        self.entry_master_pwd.set_show_peek_icon(True)
        self.entry_master_pwd.set_property(
            "placeholder-text",
            i18n_t("lock.master_pwd_label", fallback="Contraseña maestra"),
        )
        self.entry_master_pwd.connect("activate", lambda _e: self._submit_master_password())
        self.unlock_box.append(self.entry_master_pwd)

        self.lbl_unlock_error = Gtk.Label(label="")
        self.lbl_unlock_error.add_css_class("error")
        self.lbl_unlock_error.set_wrap(True)
        self.lbl_unlock_error.set_visible(False)
        self.unlock_box.append(self.lbl_unlock_error)

        self.btn_unlock = Gtk.Button(
            label=i18n_t("lock.master_pwd_btn", fallback="Desbloquear y certificar")
        )
        self.btn_unlock.add_css_class("suggested-action")
        self.btn_unlock.add_css_class("pill")
        self.btn_unlock.connect("clicked", lambda _b: self._submit_master_password())
        self.unlock_box.append(self.btn_unlock)
        box.append(self.unlock_box)

        self.manual_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.manual_box.set_visible(False)
        self.entry_gate_host = Gtk.Entry()
        self.entry_gate_host.set_placeholder_text(
            i18n_t("more.ubuntu_manual_host_placeholder", fallback="IP LAN (:8085) o dominio HTTPS")
        )
        self.entry_gate_host.set_text(self.conn.saved_host or self.conn.wan_domain or "")
        self.entry_gate_host.connect("activate", lambda _e: self._connect_manual_from_gate())
        self.manual_box.append(self.entry_gate_host)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_row.set_halign(Gtk.Align.CENTER)
        btn_manual = Gtk.Button(label=i18n_t("more.ubuntu_manual_connect_btn", fallback="Conectar"))
        btn_manual.add_css_class("suggested-action")
        btn_manual.connect("clicked", lambda _b: self._connect_manual_from_gate())
        btn_rescan = Gtk.Button(label=i18n_t("lock.retry_btn", fallback="Reescanear LAN"))
        btn_rescan.connect("clicked", lambda _b: self._start_discovery_async())
        btn_dex_gate = Gtk.Button(label="Samsung DeX USB")
        btn_dex_gate.connect("clicked", lambda _b: (self.root_stack.set_visible_child_name("main"), self.navigate_to("dex")))
        btn_row.append(btn_manual)
        btn_row.append(btn_rescan)
        btn_row.append(btn_dex_gate)
        self.manual_box.append(btn_row)
        box.append(self.manual_box)

        clamp.set_child(box)
        gate_root.set_content(clamp)
        self.root_stack.add_named(gate_root, "gate")

    def _build_main_shell(self):
        self._nav_specs = [
            ("inicio", "nav.inicio", "Inicio", "go-home-symbolic"),
            ("equipo", "nav.equipo", "Equipo", "computer-symbolic"),
            ("red", "nav.red", "Red", "network-wired-symbolic"),
            ("programas", "nav.programas", "Programas", "application-x-executable-symbolic"),
            ("sistema", "nav.mas", "Sistema", "emblem-system-symbolic"),
            ("dex", "more.subtabs.dex", "Samsung DeX", "phone-symbolic"),
        ]

        self.content_stack = Gtk.Stack()
        self.content_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.content_stack.set_transition_duration(150)
        self.content_stack.set_hexpand(True)
        self.content_stack.set_vexpand(True)

        self.view_overview = OverviewView(self.conn, self.show_toast, self.navigate_to)
        self.view_equipment = EquipmentView(self.conn, self.show_toast)
        self.view_network = NetworkView(self.conn, self.show_toast)
        self.view_programs = ProgramsView(self.conn, self.show_toast)
        self.view_system = SystemView(
            self.conn,
            self.show_toast,
            self._apply_theme_mode,
            self._reconnect_manual_host,
            on_locale_changed=self.refresh_i18n,
            theme_engine=self.theme_engine,
            on_appearance_change=self._on_appearance_change,
            on_sync_themes=lambda: self._sync_themes_catalog_async(force_ota=True),
        )
        self.view_dex = DexView(self.dex, self.show_toast)

        self.content_stack.add_named(self.view_overview, "inicio")
        self.content_stack.add_named(self.view_equipment, "equipo")
        self.content_stack.add_named(self.view_network, "red")
        self.content_stack.add_named(self.view_programs, "programas")
        self.content_stack.add_named(self.view_system, "sistema")
        self.content_stack.add_named(self.view_dex, "dex")

        self.main_shell_host = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.main_shell_host.set_hexpand(True)
        self.main_shell_host.set_vexpand(True)
        self.root_stack.add_named(self.main_shell_host, "main")

        self._rebuild_interface_shell(self._active_interface_id)

    def _detach_content_stack(self):
        parent = self.content_stack.get_parent()
        if parent is None:
            return
        if isinstance(parent, Gtk.Overlay):
            parent.set_child(None)
        elif isinstance(parent, Adw.ToolbarView):
            parent.set_content(None)
        elif hasattr(parent, "remove"):
            parent.remove(self.content_stack)
        elif hasattr(parent, "set_child"):
            parent.set_child(None)

    def _make_header_bar(self, compact=False):
        hb = Adw.HeaderBar()
        cur_k, cur_fb = next(((k, fb) for nid, k, fb, _ic in self._nav_specs if nid == self._active_page), ("nav.inicio", "Inicio"))
        self.content_title = Adw.WindowTitle(title=i18n_t(cur_k, fallback=cur_fb), subtitle=self._status_subtitle)
        hb.set_title_widget(self.content_title)

        self.btn_refresh = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        self.btn_refresh.set_tooltip_text(i18n_t("network.refresh", fallback="Actualizar") + " (Ctrl+R)")
        self.btn_refresh.connect("clicked", lambda _b: self._poll_metrics_once(force=True))
        hb.pack_end(self.btn_refresh)

        self.btn_search = Gtk.Button.new_from_icon_name("system-search-symbolic")
        self.btn_search.set_tooltip_text(i18n_t("search.quick_search", fallback="Búsqueda rápida") + " (Ctrl+K)")
        self.btn_search.connect("clicked", lambda _b: self._open_global_search())
        hb.pack_end(self.btn_search)

        self.btn_alerts = Gtk.Button(label=f"⚠ {self._alerts_count}" if self._alerts_count > 0 else "0")
        self.btn_alerts.add_css_class("warning")
        self.btn_alerts.set_visible(self._alerts_count > 0)
        self.btn_alerts.connect("clicked", lambda _b: self.navigate_to("sistema", "console"))
        hb.pack_end(self.btn_alerts)
        if compact:
            hb.set_centering_policy(Adw.CenteringPolicy.LOOSE)
        return hb

    def _make_nav_button_bar(self, orientation=Gtk.Orientation.HORIZONTAL, compact_labels=False, css_class="cockpit-top-tabs"):
        bar = Gtk.Box(orientation=orientation, spacing=4 if compact_labels else 6)
        bar.add_css_class(css_class)
        for nav_id, i18n_k, fallback, icon_name in self._nav_specs:
            btn = Gtk.Button()
            btn.add_css_class("cockpit-nav-btn")
            btn.set_tooltip_text(i18n_t(i18n_k, fallback=fallback))
            inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            inner.set_halign(Gtk.Align.START if orientation == Gtk.Orientation.VERTICAL else Gtk.Align.CENTER)
            inner.append(Gtk.Image.new_from_icon_name(icon_name))
            lbl = Gtk.Label(label=i18n_t(i18n_k, fallback=fallback), xalign=0.0)
            inner.append(lbl)
            btn.set_child(inner)
            btn.connect("clicked", lambda _b, nid=nav_id: self._select_nav_page(nid))
            bar.append(btn)
            self._nav_buttons[nav_id] = btn
            self._nav_labels[nav_id] = (lbl, i18n_k, fallback)
        return bar

    def _rebuild_interface_shell(self, interface_id):
        iid = normalize_interface_id(interface_id)
        self._active_shell_kind = iid
        self._detach_content_stack()
        self._split_view = None
        self._nav_list = None
        self._nav_rows = {}
        self._nav_buttons = {}
        self._nav_labels = {}

        child = self.main_shell_host.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.main_shell_host.remove(child)
            child = nxt

        # Reset margins on content_stack
        self.content_stack.set_margin_bottom(0)
        self.content_stack.set_margin_top(0)
        self.content_stack.set_margin_start(0)
        self.content_stack.set_margin_end(0)

        if iid == "pro-sidebar":
            split_view = Adw.NavigationSplitView()
            split_view.set_vexpand(True)
            split_view.set_hexpand(True)
            sidebar_toolbar = Adw.ToolbarView()
            sidebar_hb = Adw.HeaderBar()
            sidebar_hb.set_show_end_title_buttons(False)
            sidebar_hb.set_title_widget(
                Adw.WindowTitle(title=i18n_t("app.brand", fallback="Recursos"), subtitle=f"Ubuntu v{get_app_version()}")
            )
            sidebar_toolbar.add_top_bar(sidebar_hb)

            nav_list = Gtk.ListBox()
            nav_list.add_css_class("navigation-sidebar")
            nav_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
            for nav_id, i18n_k, fallback, icon_name in self._nav_specs:
                row = Gtk.ListBoxRow()
                row.nav_id = nav_id
                hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                hbox.set_margin_top(8)
                hbox.set_margin_bottom(8)
                hbox.set_margin_start(8)
                hbox.set_margin_end(8)
                hbox.append(Gtk.Image.new_from_icon_name(icon_name))
                lbl = Gtk.Label(label=i18n_t(i18n_k, fallback=fallback), xalign=0.0)
                hbox.append(lbl)
                row.set_child(hbox)
                nav_list.append(row)
                self._nav_rows[nav_id] = row
                self._nav_labels[nav_id] = (lbl, i18n_k, fallback)
            nav_list.connect("row-selected", self._on_nav_row_selected)
            sidebar_sc = Gtk.ScrolledWindow()
            sidebar_sc.set_child(nav_list)
            sidebar_toolbar.set_content(sidebar_sc)
            split_view.set_sidebar(Adw.NavigationPage.new(sidebar_toolbar, i18n_t("nav.desktop_aria", fallback="Navegación")))

            content_toolbar = Adw.ToolbarView()
            content_toolbar.add_top_bar(self._make_header_bar())
            content_toolbar.set_content(self.content_stack)
            split_view.set_content(Adw.NavigationPage.new(content_toolbar, "Panel"))

            self._split_view = split_view
            self._nav_list = nav_list
            self.main_shell_host.append(split_view)
            try:
                bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 780sp"))
                bp.add_setter(split_view, "collapsed", True)
                self.add_breakpoint(bp)
            except Exception:
                pass

        elif iid == "editorial-dock":
            tb = Adw.ToolbarView()
            tb.set_vexpand(True)
            tb.add_top_bar(self._make_header_bar())
            overlay = Gtk.Overlay()
            overlay.set_vexpand(True)
            overlay.set_hexpand(True)
            self.content_stack.set_margin_bottom(64)
            overlay.set_child(self.content_stack)

            dock = self._make_nav_button_bar(Gtk.Orientation.HORIZONTAL, compact_labels=False, css_class="cockpit-editorial-dock")
            dock.set_halign(Gtk.Align.CENTER)
            dock.set_valign(Gtk.Align.END)
            dock.set_margin_bottom(14)
            overlay.add_overlay(dock)
            tb.set_content(overlay)
            self.main_shell_host.append(tb)

        elif iid == "tactical-corner":
            tb = Adw.ToolbarView()
            tb.set_vexpand(True)
            tb.add_top_bar(self._make_header_bar(compact=True))
            overlay = Gtk.Overlay()
            overlay.set_vexpand(True)
            overlay.set_hexpand(True)
            self.content_stack.set_margin_bottom(64)
            overlay.set_child(self.content_stack)

            dock = self._make_nav_button_bar(Gtk.Orientation.HORIZONTAL, compact_labels=True, css_class="cockpit-corner-dock")
            dock.set_halign(Gtk.Align.START)
            dock.set_valign(Gtk.Align.END)
            dock.set_margin_start(16)
            dock.set_margin_bottom(14)
            overlay.add_overlay(dock)
            tb.set_content(overlay)
            self.main_shell_host.append(tb)

        elif iid == "top-command":
            tb = Adw.ToolbarView()
            tb.set_vexpand(True)
            tb.add_top_bar(self._make_header_bar(compact=True))
            top_strip = self._make_nav_button_bar(Gtk.Orientation.HORIZONTAL, compact_labels=False, css_class="cockpit-top-tabs")
            top_strip.set_halign(Gtk.Align.FILL)
            tb.add_top_bar(top_strip)
            tb.set_content(self.content_stack)
            self.main_shell_host.append(tb)

        elif iid == "right-modular":
            tb = Adw.ToolbarView()
            tb.set_vexpand(True)
            tb.add_top_bar(self._make_header_bar())
            split_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            split_box.set_hexpand(True)
            split_box.set_vexpand(True)
            split_box.append(self.content_stack)

            right_rail = self._make_nav_button_bar(Gtk.Orientation.VERTICAL, compact_labels=False, css_class="cockpit-right-rail")
            right_rail.set_size_request(192, -1)
            right_rail.set_vexpand(True)
            split_box.append(right_rail)
            tb.set_content(split_box)
            self.main_shell_host.append(tb)

        else:  # kiosk-dense
            tb = Adw.ToolbarView()
            tb.set_vexpand(True)
            hb = self._make_header_bar(compact=True)
            tb.add_top_bar(hb)
            kiosk_strip = self._make_nav_button_bar(Gtk.Orientation.HORIZONTAL, compact_labels=True, css_class="cockpit-kiosk-bar")
            kiosk_strip.set_halign(Gtk.Align.FILL)
            tb.add_top_bar(kiosk_strip)
            tb.set_content(self.content_stack)
            self.main_shell_host.append(tb)

        self._sync_nav_selection(self._active_page)
        self.content_stack.set_visible_child_name(self._active_page)

    def _sync_nav_selection(self, nav_id):
        if self._nav_list is not None and nav_id in self._nav_rows:
            cur_row = self._nav_list.get_selected_row()
            if cur_row is not self._nav_rows[nav_id]:
                self._nav_list.select_row(self._nav_rows[nav_id])
        for nid, btn in self._nav_buttons.items():
            if nid == nav_id:
                btn.add_css_class("cockpit-nav-active")
            else:
                btn.remove_css_class("cockpit-nav-active")

    def refresh_i18n(self):
        self.set_title(i18n_t("app.brand", fallback="Recursos Cockpit"))
        for _nav_id, (lbl, key, fb) in self._nav_labels.items():
            lbl.set_text(i18n_t(key, fallback=fb))
        _cur_lbl, cur_k, cur_fb = self._nav_labels.get(self._active_page, (None, "nav.inicio", "Inicio"))
        self.content_title.set_title(i18n_t(cur_k, fallback=cur_fb))
        self.btn_refresh.set_tooltip_text(i18n_t("network.refresh", fallback="Actualizar") + " (Ctrl+R)")
        self.btn_search.set_tooltip_text(i18n_t("search.quick_search", fallback="Búsqueda rápida") + " (Ctrl+K)")
        self.gate_subtitle.set_text(i18n_t("lock.checking", fallback="Buscando servidor certificado..."))
        for v in (self.view_overview, self.view_equipment, self.view_network, self.view_programs, self.view_system, self.view_dex):
            if hasattr(v, "refresh_i18n"):
                try:
                    v.refresh_i18n()
                except Exception:
                    pass
        if hasattr(self.view_system, "refresh_appearance_selectors"):
            self.view_system.refresh_appearance_selectors()
        if self._last_metrics:
            self.view_overview.update_metrics(self._last_metrics)

    def navigate_to(self, nav_id, subtab_id=None, search_query=None):
        self._select_nav_page(nav_id)
        if subtab_id:
            if nav_id == "equipo":
                self.view_equipment.select_subtab(subtab_id)
            elif nav_id == "red":
                self.view_network.select_subtab(subtab_id, search_query=search_query)
            elif nav_id == "programas":
                self.view_programs.select_subtab(subtab_id, search_query=search_query)
            elif nav_id == "sistema":
                self.view_system.select_subtab(subtab_id)
        elif search_query and nav_id == "programas":
            self.view_programs.set_search_filter(search_query)

    def _select_nav_page(self, nav_id):
        if not self._is_authenticated and nav_id != "dex":
            self._sync_nav_selection(self._active_page)
            self.root_stack.set_visible_child_name("gate")
            return
        self._active_page = nav_id
        self._sync_nav_selection(nav_id)
        self.content_stack.set_visible_child_name(nav_id)
        _lbl, key, fb = self._nav_labels.get(nav_id, (None, "app.brand", "Recursos"))
        self.content_title.set_title(i18n_t(key, fallback=fb))
        self.view_network.set_page_active(nav_id == "red")
        self.view_system.set_page_active(nav_id == "sistema")
        if nav_id == "equipo":
            self.view_equipment.on_shown()
            if self._last_metrics:
                self.view_equipment.update_metrics(self._last_metrics)
        elif nav_id == "red":
            self.view_network.on_shown()
            if self._last_metrics:
                self.view_network.update_metrics(self._last_metrics)
        elif nav_id == "programas":
            self.view_programs.on_shown()
            if self._last_metrics:
                self.view_programs.update_metrics(self._last_metrics)
        elif nav_id == "dex":
            self.view_dex.refresh_usb()
        elif nav_id == "sistema":
            if self._last_metrics:
                self.view_system.update_metrics(self._last_metrics)
        if self._split_view is not None:
            self._split_view.set_show_content(True)

    def _on_nav_row_selected(self, _lb, row):
        if row is None:
            return
        nav_id = getattr(row, "nav_id", "inicio")
        if nav_id != self._active_page or self.content_stack.get_visible_child_name() != nav_id:
            self._select_nav_page(nav_id)

    def _open_global_search(self):
        dlg = Adw.Window(transient_for=self, modal=True, title=i18n_t("search.quick_search", fallback="Búsqueda global"))
        dlg.set_default_size(580, 500)
        tb = Adw.ToolbarView()
        tb.add_top_bar(Adw.HeaderBar())

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(14)
        box.set_margin_end(14)

        entry = Gtk.SearchEntry()
        entry.set_placeholder_text(i18n_t("search.quick_search", fallback="Buscar vista, proceso, contenedor, servicio, disco o LAN..."))
        box.append(entry)

        sc = Gtk.ScrolledWindow()
        sc.set_vexpand(True)
        lb = Gtk.ListBox()
        lb.add_css_class("boxed-list")
        lb.set_selection_mode(Gtk.SelectionMode.NONE)
        sc.set_child(lb)
        box.append(sc)
        tb.set_content(box)
        dlg.set_content(tb)

        kctrl = Gtk.EventControllerKey.new()
        kctrl.connect("key-pressed", lambda _c, kv, _kc, _st: (dlg.close(), True)[1] if kv == Gdk.KEY_Escape else False)
        dlg.add_controller(kctrl)

        static_entries = [
            (i18n_t("nav.inicio", fallback="Inicio"), "KPIs, tráfico WAN/LAN y aparatos en casa", "inicio", None, None),
            ("Equipo · CPU", "Procesador, núcleos, sondas térmicas e historial", "equipo", "cpu", None),
            ("Equipo · RAM", "Memoria activa, caché, buffers, Swap y ZRAM", "equipo", "ram", None),
            ("Equipo · GPU", "Sub-gráficas GPU, VRAM, potencia y procesos", "equipo", "gpu", None),
            ("Equipo · Almacenamiento", "Volúmenes, E/S MB/s, temperaturas e historial", "equipo", "storage", None),
            ("Red · Tráfico y Analítica", "WAN/LAN, Router 20m, Ping, Top Dominios/Países", "red", "traffic", None),
            ("Red · Test de Velocidad", "Speedtest WAN, red local real e historial", "red", "speedtest", None),
            ("Red · Mapa GeoIP", "Conexiones externas, clustering, IA y bloqueo", "red", "map", None),
            ("Red · Seguridad Fail2ban", "IPs bloqueadas, jails e historial completo", "red", "security", None),
            ("Red · DNS y DuckDNS", "Pi-hole 24h, dominios, clientes y logs DuckDNS", "red", "dns", None),
            ("Red · Dispositivos LAN y Router", "Inventario, WoL, apagado remoto y SSH router", "red", "lan", None),
            ("Programas · Procesos", "Gráfica apilada 24h + procesos por CPU/RAM/VRAM/ES", "programas", "processes", None),
            ("Programas · Contenedores Docker", "Iniciar, reiniciar y detener contenedores", "programas", "docker", None),
            ("Programas · Servicios systemd", "Control de unidades del sistema", "programas", "services", None),
            ("Programas · Multimedia", "Emby, últimos añadidos y torrents", "programas", "media", None),
            ("Programas · ImmichVideoFace", "Reconocimiento facial de vídeos IA, progreso y recursos", "programas", "media", None),
            ("Programas · Doblaje IA (ImmichDubbing)", "Traducción de audio, subtítulos y clonación XTTS-v2", "programas", "media", None),
            ("Programas · Bot de Telegram", "Mensajes, switches, lista blanca y actividad", "programas", "bots", None),
            ("Sistema · Actualizaciones", "Versiones Web, GitHub, Ubuntu y Android, Auto-Update", "sistema", "updates", None),
            ("Sistema · Certificados", "Dispositivos autorizados, detalles, renombrar y revocar", "sistema", "devices", None),
            ("Sistema · Consola y Fallos", "Consola 24h filtrable, fallos, IA y terminal VTE 4", "sistema", "console", None),
            ("Sistema · Logs de Apps Nativas", "Registros enviados desde Ubuntu, Android y TV", "sistema", "native-logs", None),
            ("Sistema · Manual Nativo", "Guía completa con buscador", "sistema", "manual", None),
            ("Sistema · Preferencias", "Tema GNOME, idioma OTA y nodos", "sistema", "prefs", None),
            ("Samsung DeX USB", "Proyección de escritorio USB nativa (scrcpy + UHID)", "dex", None, None),
        ]

        current_matches = []

        def _open_match(nav_id, sub_id, sq):
            dlg.close()
            self.navigate_to(nav_id, sub_id, search_query=sq)

        def _populate():
            nonlocal current_matches
            q = entry.get_text().strip().lower()
            raw_q = entry.get_text().strip()
            child = lb.get_first_child()
            while child is not None:
                nxt = child.get_next_sibling()
                lb.remove(child)
                child = nxt

            matches = []
            for title, sub, nav_id, sub_id, sq in static_entries:
                if not q or q in title.lower() or q in sub.lower():
                    matches.append((title, sub, nav_id, sub_id, sq))

            data = self._last_metrics if isinstance(self._last_metrics, dict) else {}
            if q:
                for p in (data.get("system_processes") or [])[:50]:
                    nm = str(p.get("name") or "")
                    if q in nm.lower() or q in str(p.get("pid") or ""):
                        matches.append((f"Proceso · {nm}", f"PID {p.get('pid')} · CPU {float(p.get('cpu_norm_percent') or p.get('cpu_percent') or 0):.1f}%", "programas", "processes", nm))
                for c in (data.get("docker_activities") or [])[:30]:
                    nm = str(c.get("name") or "")
                    if q in nm.lower() or q in str(c.get("image") or "").lower():
                        matches.append((f"Docker · {nm}", str(c.get("status") or c.get("image") or ""), "programas", "docker", nm))
                for s in (data.get("systemd_services") or [])[:50]:
                    nm = str(s.get("name") or s.get("unit") or "")
                    if q in nm.lower() or q in str(s.get("description") or "").lower():
                        matches.append((f"Servicio · {nm}", str(s.get("state") or ("active" if s.get("active") else "inactive")), "programas", "services", nm))
                for d in (data.get("disks") or []):
                    nm = str(d.get("label") or d.get("mountpoint") or "")
                    if q in nm.lower() or q in str(d.get("device") or "").lower():
                        matches.append((f"Disco · {nm}", str(d.get("mountpoint") or d.get("device") or ""), "equipo", "storage", None))
                for w in (data.get("wifi_clients") or [])[:60]:
                    nm = str(w.get("name") or w.get("hostname") or w.get("ip") or "")
                    if q in nm.lower() or q in str(w.get("ip") or "").lower() or q in str(w.get("mac") or "").lower():
                        matches.append((f"LAN · {nm}", f"{w.get('ip') or ''} · {w.get('mac') or ''}", "red", "lan", raw_q))

            current_matches = matches[:30]
            if not current_matches:
                lb.append(Adw.ActionRow(title=i18n_t("apps.no_results", fallback="Sin resultados para tu búsqueda")))
                return

            for title, sub, nav_id, sub_id, sq in current_matches:
                row = Adw.ActionRow(title=title, subtitle=sub)
                btn_go = Gtk.Button(label=i18n_t("apps.details", fallback="Abrir"))
                btn_go.set_valign(Gtk.Align.CENTER)
                btn_go.connect("clicked", lambda _b, n=nav_id, s=sub_id, q_arg=sq: _open_match(n, s, q_arg))
                row.add_suffix(btn_go)
                lb.append(row)

        entry.connect("search-changed", lambda _e: _populate())
        entry.connect(
            "activate",
            lambda _e: _open_match(current_matches[0][2], current_matches[0][3], current_matches[0][4]) if current_matches else None,
        )
        _populate()
        dlg.present()
        entry.grab_focus()

    def _on_key_pressed(self, _ctrl, keyval, _keycode, state):
        ctrl_mod = bool(state & Gdk.ModifierType.CONTROL_MASK)
        if keyval == Gdk.KEY_F11:
            if self.is_fullscreen():
                self.unfullscreen()
            else:
                self.fullscreen()
            return True
        if ctrl_mod and keyval in (Gdk.KEY_k, Gdk.KEY_K) and self._is_authenticated:
            self._open_global_search()
            return True
        if ctrl_mod and keyval in (Gdk.KEY_r, Gdk.KEY_R) and self._is_authenticated:
            self._poll_metrics_once(force=True)
            return True
        if ctrl_mod and keyval in (Gdk.KEY_1, Gdk.KEY_2, Gdk.KEY_3, Gdk.KEY_4, Gdk.KEY_5, Gdk.KEY_6):
            idx = keyval - Gdk.KEY_1
            if 0 <= idx < len(self._nav_specs) and (self._is_authenticated or self._nav_specs[idx][0] == "dex"):
                self.navigate_to(self._nav_specs[idx][0])
                return True
        return False

    def _show_gate_state(self, mode, subtitle=""):
        self._is_authenticated = False
        if not (self._start_in_dex and self._active_page == "dex"):
            self.root_stack.set_visible_child_name("gate")
        if mode == "SCANNING":
            self.gate_spinner.set_visible(True)
            self.gate_spinner.start()
            self.unlock_box.set_visible(False)
            self.manual_box.set_visible(False)
            self.gate_subtitle.set_text(subtitle or i18n_t("lock.checking", fallback="Buscando servidor en la red local..."))
        elif mode == "REVOKED":
            self.gate_spinner.stop()
            self.gate_spinner.set_visible(False)
            self.unlock_box.set_visible(True)
            self.manual_box.set_visible(True)
            self.gate_subtitle.set_text(
                subtitle or i18n_t("lock.desc", fallback="Dispositivo pendiente de certificación. Introduce la contraseña maestra.")
            )
            self.entry_master_pwd.grab_focus()
        else:
            self.gate_spinner.stop()
            self.gate_spinner.set_visible(False)
            self.unlock_box.set_visible(False)
            self.manual_box.set_visible(True)
            self.gate_subtitle.set_text(
                subtitle or i18n_t("native_ubuntu.no_sync_server", fallback="No se encontró servidor. Introduce IP LAN o dominio HTTPS.")
            )

    def _start_discovery_async(self, background_only=False):
        if not background_only:
            self._show_gate_state("SCANNING", i18n_t("native_ubuntu.searching_node", fallback="Conectando automáticamente con el servidor..."))

        def _worker():
            if self._initial_manual_host:
                host = self._initial_manual_host
                self._initial_manual_host = None
                ok, msg = self.conn.set_manual_host(host)
                if ok:
                    return "CONNECTED"
                return "REVOKED" if msg == "REVOKED" else "DISCONNECTED"
            self.conn.discover_server()
            if self.conn.connection_mode in ("LAN", "WAN") and self.conn.active_url:
                return "CONNECTED"
            return self.conn.connection_mode

        def _done(state):
            if state == "CONNECTED":
                self._enter_dashboard(preserve_view=background_only)
            elif not background_only:
                self._show_gate_state("REVOKED" if state == "REVOKED" else "DISCONNECTED")
            return False

        threading.Thread(target=lambda: GLib.idle_add(_done, _worker()), daemon=True).start()

    def _connect_manual_from_gate(self):
        host = self.entry_gate_host.get_text().strip()
        if host:
            self._reconnect_manual_host(host)

    def _reconnect_manual_host(self, host):
        if not host:
            return
        self._show_gate_state("SCANNING", f"{i18n_t('more.ubuntu_manual_connect_btn', fallback='Conectar')} {host}...")

        def _worker():
            return self.conn.set_manual_host(host)

        def _done(res):
            ok, msg = res
            if ok:
                self._enter_dashboard()
                self.show_toast(f"{i18n_t('more.ubuntu_reconnected', fallback='Conectado a')} {self.conn.active_url}")
            elif msg == "REVOKED":
                self._show_gate_state("REVOKED")
            else:
                self._show_gate_state("DISCONNECTED", str(msg))
            return False

        threading.Thread(target=lambda: GLib.idle_add(_done, _worker()), daemon=True).start()

    def _submit_master_password(self):
        pwd = self.entry_master_pwd.get_text().strip()
        if not pwd:
            return
        self.btn_unlock.set_sensitive(False)
        self.lbl_unlock_error.set_visible(False)
        self.gate_spinner.set_visible(True)
        self.gate_spinner.start()

        def _worker():
            return self.conn.unlock_with_master_password(pwd)

        def _done(res):
            ok, code, _data = res
            self.btn_unlock.set_sensitive(True)
            self.gate_spinner.stop()
            self.gate_spinner.set_visible(False)
            if ok:
                self.entry_master_pwd.set_text("")
                self._enter_dashboard()
                self.show_toast(i18n_t("more.native_verified", fallback="Dispositivo certificado correctamente"))
            else:
                msg = (
                    i18n_t("lock.master_pwd_locked", fallback="Demasiados intentos fallidos. Espera unos minutos.")
                    if code == 429
                    else i18n_t("lock.master_pwd_invalid", fallback="Contraseña maestra incorrecta.")
                )
                self.lbl_unlock_error.set_text(msg)
                self.lbl_unlock_error.set_visible(True)
            return False

        threading.Thread(target=lambda: GLib.idle_add(_done, _worker()), daemon=True).start()

    def _enter_dashboard(self, preserve_view=False):
        self._is_authenticated = True
        self._consecutive_net_failures = 0
        self.root_stack.set_visible_child_name("main")
        self._status_subtitle = f"{self.conn.connection_mode} · {self.conn.active_url}"
        self.content_title.set_subtitle(self._status_subtitle)
        if not preserve_view:
            self.navigate_to(self._active_page)
        self._sync_themes_catalog_async(force_ota=False)
        self._poll_metrics_once(force=True)
        threading.Thread(target=lambda: self.conn.flush_native_logs_now(False), daemon=True).start()
        if self._poll_timer_id is None:
            self._poll_timer_id = GLib.timeout_add(3000, self._on_poll_tick)

    def _on_poll_tick(self):
        if not self._is_authenticated:
            self._poll_timer_id = None
            return False
        self._poll_metrics_once()
        return True

    def _auto_reconnect_async(self):
        if self._is_reconnecting:
            return
        self._is_reconnecting = True
        self.content_title.set_subtitle(i18n_t("status.reconnecting", fallback="Reconectando LAN/WAN..."))

        def _worker():
            self.conn.discover_server()
            return self.conn.connection_mode

        def _done(mode):
            self._is_reconnecting = False
            if mode in ("LAN", "WAN") and self.conn.active_url:
                self._consecutive_net_failures = 0
                self.content_title.set_subtitle(f"{mode} · {self.conn.active_url}")
            elif mode == "REVOKED":
                self._show_gate_state("REVOKED")
            return False

        threading.Thread(target=lambda: GLib.idle_add(_done, _worker()), daemon=True).start()

    def _poll_metrics_once(self, force=False):
        if (self._is_fetching and not force) or not self._is_authenticated:
            return
        self._is_fetching = True

        def _worker():
            return self.conn.fetch_metrics()

        def _done(res):
            self._is_fetching = False
            if self._closing:
                return False
            data, code = res
            if code == 403 or self.conn.is_revoked:
                self._show_gate_state("REVOKED")
                return False
            if not isinstance(data, dict):
                self._consecutive_net_failures += 1
                if self._consecutive_net_failures >= 3:
                    self._auto_reconnect_async()
                return False

            self._consecutive_net_failures = 0
            self._last_metrics = data
            self._status_subtitle = f"{self.conn.connection_mode} · {self.conn.active_url}"
            self.content_title.set_subtitle(self._status_subtitle)
            if isinstance(data.get("ui_appearance"), dict):
                self._apply_remote_appearance_if_newer(data["ui_appearance"])

            sys_errs = data.get("system_errors_summary") or data.get("system_errors") or {}
            err_cnt = int(sys_errs.get("total_errors") or sys_errs.get("total") or 0)
            self._alerts_count = err_cnt
            if err_cnt > 0:
                self.btn_alerts.set_label(f"⚠ {err_cnt}")
                self.btn_alerts.set_tooltip_text(
                    i18n_t("overview.errors_banner", {"count": err_cnt}, fallback=f"{err_cnt} avisos del sistema")
                )
                self.btn_alerts.set_visible(True)
            else:
                self.btn_alerts.set_visible(False)

            self.view_overview.update_metrics(data)
            self.view_network.record_live_sample(data)
            if self._active_page == "equipo":
                self.view_equipment.update_metrics(data)
            elif self._active_page == "red":
                self.view_network.update_metrics(data)
            elif self._active_page == "programas":
                self.view_programs.update_metrics(data)
            elif self._active_page == "sistema":
                self.view_system.update_metrics(data)
            return False

        threading.Thread(target=lambda: GLib.idle_add(_done, _worker()), daemon=True).start()


class RecursosNativeApp(Adw.Application):
    def __init__(self, start_in_dex=False, manual_host=None, manual_port=None):
        super().__init__(application_id="com.cminewar.recursoscockpit", flags=Gio.ApplicationFlags.FLAGS_NONE)
        self._start_in_dex = start_in_dex
        self._manual_host = manual_host
        self._manual_port = manual_port
        self._win = None

    def do_activate(self):
        if self._win is None:
            self._win = RecursosNativeWindow(
                self,
                start_in_dex=self._start_in_dex,
                manual_host=self._manual_host,
                manual_port=self._manual_port,
            )
        self._win.present()


def main():
    install_native_log_capture()
    parser = argparse.ArgumentParser(description="Recursos Cockpit — Cliente Nativo Ubuntu (GTK 4 + Libadwaita)")
    parser.add_argument("--dex", action="store_true", help="Abrir directamente en la vista Samsung DeX USB")
    parser.add_argument("--host", default=None, help="IP o dominio del servidor remoto")
    parser.add_argument("--port", type=int, default=None, help="Puerto HTTP del servidor en red local")
    args, remaining = parser.parse_known_args()

    app = RecursosNativeApp(start_in_dex=args.dex, manual_host=args.host, manual_port=args.port)
    sys.exit(app.run([sys.argv[0]] + remaining))


if __name__ == "__main__":
    main()
