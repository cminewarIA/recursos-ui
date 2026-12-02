#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Aplicación 100 % Nativa de Escritorio Ubuntu (GTK 4 + Libadwaita + Cairo + VTE)
Sin WebKit2, sin contenedores HTML embebidos y sin servidores loopback puente.
Sigue el diseño nativo de GNOME (Adw.NavigationSplitView, Adw.StyleManager, Adw.ToastOverlay)
con bloqueo estricto Zero-Trust hasta completar la certificación LAN o contraseña maestra.
"""

import argparse
import os
import sys
import threading

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
for _cand_dir in (
    SCRIPT_DIR,
    os.path.abspath(os.path.join(SCRIPT_DIR, "..")),
    "/usr/lib/recursos-cockpit",
    "/usr/share/recursos-cockpit",
):
    if os.path.isdir(_cand_dir) and _cand_dir not in sys.path:
        sys.path.insert(0, _cand_dir)

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from dex_controller import DexController
from native_core import ServerConnectionManager, get_app_version, i18n_t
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
        self._active_page = "dex" if self._start_in_dex else "inicio"

        self.set_title(i18n_t("app.brand", fallback="Recursos Cockpit"))
        self.set_default_size(1240, 820)
        self.set_size_request(360, 560)
        self._apply_theme_mode(self.conn.ui_theme)

        # ToastOverlay raíz
        self.toast_overlay = Adw.ToastOverlay()
        self.set_content(self.toast_overlay)

        # Stack raíz: puerta Zero-Trust (conexión/desbloqueo) vs panel principal
        self.root_stack = Gtk.Stack()
        self.root_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.root_stack.set_transition_duration(180)
        self.toast_overlay.set_child(self.root_stack)

        self._build_auth_gate()
        self._build_main_shell()

        # Atajos de teclado nativos
        key_ctrl = Gtk.EventControllerKey.new()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        self.root_stack.set_visible_child_name("gate")
        self._start_discovery_async()

    def _apply_theme_mode(self, mode):
        sm = Adw.StyleManager.get_default()
        if mode == "dark":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        elif mode == "light":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
        else:
            sm.set_color_scheme(Adw.ColorScheme.DEFAULT)
        self.conn.set_theme_pref(mode)

    def show_toast(self, message):
        def _do():
            toast = Adw.Toast.new(str(message))
            toast.set_timeout(3)
            self.toast_overlay.add_toast(toast)
            return False

        GLib.idle_add(_do)

    def _on_dex_status(self, message, _level="info"):
        if message:
            self.show_toast(message)

    def _build_auth_gate(self):
        """Pantalla nativa Zero-Trust: escaneo LAN, selección manual y desbloqueo por contraseña maestra."""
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

        self.gate_subtitle = Gtk.Label(label="Buscando servidor certificado en la red local...")
        self.gate_subtitle.add_css_class("dim-label")
        self.gate_subtitle.set_wrap(True)
        self.gate_subtitle.set_justify(Gtk.Justification.CENTER)
        box.append(self.gate_subtitle)

        # Panel de contraseña maestra (visible en REVOKED o cuando el servidor exige certificación)
        self.unlock_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.unlock_box.set_visible(False)

        self.entry_master_pwd = Gtk.PasswordEntry()
        self.entry_master_pwd.set_show_peek_icon(True)
        self.entry_master_pwd.set_property("placeholder-text", i18n_t("lock.master_pwd_label", fallback="Contraseña maestra"))
        self.entry_master_pwd.connect("activate", lambda _e: self._submit_master_password())
        self.unlock_box.append(self.entry_master_pwd)

        self.lbl_unlock_error = Gtk.Label(label="")
        self.lbl_unlock_error.add_css_class("error")
        self.lbl_unlock_error.set_wrap(True)
        self.lbl_unlock_error.set_visible(False)
        self.unlock_box.append(self.lbl_unlock_error)

        self.btn_unlock = Gtk.Button(label=i18n_t("lock.master_pwd_btn", fallback="Desbloquear y certificar"))
        self.btn_unlock.add_css_class("suggested-action")
        self.btn_unlock.add_css_class("pill")
        self.btn_unlock.connect("clicked", lambda _b: self._submit_master_password())
        self.unlock_box.append(self.btn_unlock)
        box.append(self.unlock_box)

        # Panel de conexión manual + reescaneo
        self.manual_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.manual_box.set_visible(False)
        self.entry_gate_host = Gtk.Entry()
        self.entry_gate_host.set_placeholder_text("IP LAN (ej. 192.168.1.50:8085) o dominio HTTPS")
        self.entry_gate_host.set_text(self.conn.saved_host or self.conn.wan_domain or "")
        self.entry_gate_host.connect("activate", lambda _e: self._connect_manual_from_gate())
        self.manual_box.append(self.entry_gate_host)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_row.set_halign(Gtk.Align.CENTER)
        btn_manual = Gtk.Button(label="Conectar")
        btn_manual.add_css_class("suggested-action")
        btn_manual.connect("clicked", lambda _b: self._connect_manual_from_gate())
        btn_rescan = Gtk.Button(label="Reescanear LAN")
        btn_rescan.connect("clicked", lambda _b: self._start_discovery_async())
        btn_row.append(btn_manual)
        btn_row.append(btn_rescan)
        self.manual_box.append(btn_row)
        box.append(self.manual_box)

        clamp.set_child(box)
        gate_root.set_content(clamp)
        self.root_stack.add_named(gate_root, "gate")

    def _build_main_shell(self):
        """Shell principal GNOME: Adw.NavigationSplitView con barra lateral adaptable."""
        self.split_view = Adw.NavigationSplitView()

        # Colapsar sidebar automáticamente en ventanas estrechas
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 780sp"))
        bp.add_setter(self.split_view, "collapsed", True)
        self.add_breakpoint(bp)

        # --- Sidebar ---
        sidebar_toolbar = Adw.ToolbarView()
        sidebar_hb = Adw.HeaderBar()
        sidebar_hb.set_show_end_title_buttons(False)
        sidebar_hb.set_title_widget(Adw.WindowTitle(title="Recursos", subtitle=f"Ubuntu v{get_app_version()}"))
        sidebar_toolbar.add_top_bar(sidebar_hb)

        self.nav_list = Gtk.ListBox()
        self.nav_list.add_css_class("navigation-sidebar")
        self.nav_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._nav_items = [
            ("inicio", i18n_t("nav.overview", fallback="Inicio"), "go-home-symbolic"),
            ("equipo", i18n_t("nav.equipment", fallback="Equipo"), "computer-symbolic"),
            ("red", i18n_t("nav.network", fallback="Red"), "network-wired-symbolic"),
            ("programas", i18n_t("nav.programs", fallback="Programas"), "application-x-executable-symbolic"),
            ("sistema", i18n_t("nav.more", fallback="Sistema"), "emblem-system-symbolic"),
            ("dex", "Samsung DeX", "phone-symbolic"),
        ]
        self._nav_rows = {}
        for nav_id, label, icon_name in self._nav_items:
            row = Gtk.ListBoxRow()
            row.nav_id = nav_id
            hbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            hbox.set_margin_top(8)
            hbox.set_margin_bottom(8)
            hbox.set_margin_start(8)
            hbox.set_margin_end(8)
            hbox.append(Gtk.Image.new_from_icon_name(icon_name))
            hbox.append(Gtk.Label(label=label, xalign=0.0))
            row.set_child(hbox)
            self.nav_list.append(row)
            self._nav_rows[nav_id] = row

        self.nav_list.connect("row-selected", self._on_nav_row_selected)
        sidebar_sc = Gtk.ScrolledWindow()
        sidebar_sc.set_child(self.nav_list)
        sidebar_toolbar.set_content(sidebar_sc)
        self.split_view.set_sidebar(Adw.NavigationPage.new(sidebar_toolbar, "Navegación"))

        # --- Contenido Principal ---
        content_toolbar = Adw.ToolbarView()
        content_hb = Adw.HeaderBar()
        self.content_title = Adw.WindowTitle(title="Inicio", subtitle="—")
        content_hb.set_title_widget(self.content_title)

        btn_refresh = Gtk.Button.new_from_icon_name("view-refresh-symbolic")
        btn_refresh.set_tooltip_text("Actualizar telemetría (Ctrl+R)")
        btn_refresh.connect("clicked", lambda _b: self._poll_metrics_once())
        content_hb.pack_end(btn_refresh)
        content_toolbar.add_top_bar(content_hb)

        self.content_stack = Gtk.Stack()
        self.content_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.content_stack.set_transition_duration(150)

        self.view_overview = OverviewView(self.conn, self.show_toast, self.navigate_to)
        self.view_equipment = EquipmentView(self.conn, self.show_toast)
        self.view_network = NetworkView(self.conn, self.show_toast)
        self.view_programs = ProgramsView(self.conn, self.show_toast)
        self.view_system = SystemView(
            self.conn,
            self.show_toast,
            self._apply_theme_mode,
            self._reconnect_manual_host,
        )
        self.view_dex = DexView(self.dex, self.show_toast)

        self.content_stack.add_named(self.view_overview, "inicio")
        self.content_stack.add_named(self.view_equipment, "equipo")
        self.content_stack.add_named(self.view_network, "red")
        self.content_stack.add_named(self.view_programs, "programas")
        self.content_stack.add_named(self.view_system, "sistema")
        self.content_stack.add_named(self.view_dex, "dex")

        content_toolbar.set_content(self.content_stack)
        self.split_view.set_content(Adw.NavigationPage.new(content_toolbar, "Panel"))
        self.root_stack.add_named(self.split_view, "main")

    def navigate_to(self, nav_id):
        row = self._nav_rows.get(nav_id)
        if row is not None:
            self.nav_list.select_row(row)

    def _on_nav_row_selected(self, _lb, row):
        if row is None:
            return
        nav_id = getattr(row, "nav_id", "inicio")
        self._active_page = nav_id
        self.content_stack.set_visible_child_name(nav_id)
        label = next((lbl for nid, lbl, _ in self._nav_items if nid == nav_id), "Recursos")
        self.content_title.set_title(label)
        if nav_id == "equipo":
            self.view_equipment.on_shown()
        elif nav_id == "dex":
            self.view_dex.refresh_usb()
        elif nav_id == "sistema":
            self.view_system.refresh_updates()
        self.split_view.set_show_content(True)

    def _on_key_pressed(self, _ctrl, keyval, _keycode, state):
        ctrl_mod = bool(state & Gdk.ModifierType.CONTROL_MASK)
        if keyval == Gdk.KEY_F11:
            if self.is_fullscreen():
                self.unfullscreen()
            else:
                self.fullscreen()
            return True
        if ctrl_mod and keyval in (Gdk.KEY_r, Gdk.KEY_R):
            self._poll_metrics_once()
            return True
        if ctrl_mod and keyval in (Gdk.KEY_1, Gdk.KEY_2, Gdk.KEY_3, Gdk.KEY_4, Gdk.KEY_5, Gdk.KEY_6):
            idx = keyval - Gdk.KEY_1
            if 0 <= idx < len(self._nav_items):
                self.navigate_to(self._nav_items[idx][0])
                return True
        return False

    def _show_gate_state(self, mode, subtitle=""):
        self._is_authenticated = False
        self.root_stack.set_visible_child_name("gate")
        if mode == "SCANNING":
            self.gate_spinner.set_visible(True)
            self.gate_spinner.start()
            self.unlock_box.set_visible(False)
            self.manual_box.set_visible(False)
            self.gate_subtitle.set_text(subtitle or "Buscando servidor en la red local...")
        elif mode == "REVOKED":
            self.gate_spinner.stop()
            self.gate_spinner.set_visible(False)
            self.unlock_box.set_visible(True)
            self.manual_box.set_visible(True)
            self.gate_subtitle.set_text(
                subtitle or "Dispositivo pendiente de certificación. Introduce la contraseña maestra del servidor."
            )
            self.entry_master_pwd.grab_focus()
        else:
            self.gate_spinner.stop()
            self.gate_spinner.set_visible(False)
            self.unlock_box.set_visible(False)
            self.manual_box.set_visible(True)
            self.gate_subtitle.set_text(
                subtitle or "No se encontró ningún servidor en tu red local. Introduce la IP o dominio HTTPS."
            )

    def _start_discovery_async(self):
        self._show_gate_state("SCANNING", "Conectando automáticamente con el servidor...")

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
                self._enter_dashboard()
            elif state == "REVOKED":
                self._show_gate_state("REVOKED")
            else:
                self._show_gate_state("DISCONNECTED")
            return False

        threading.Thread(target=lambda: GLib.idle_add(_done, _worker()), daemon=True).start()

    def _connect_manual_from_gate(self):
        host = self.entry_gate_host.get_text().strip()
        if not host:
            return
        self._reconnect_manual_host(host)

    def _reconnect_manual_host(self, host):
        if not host:
            return
        self._show_gate_state("SCANNING", f"Conectando con {host}...")

        def _worker():
            ok, msg = self.conn.set_manual_host(host)
            return ok, msg

        def _done(res):
            ok, msg = res
            if ok:
                self._enter_dashboard()
                self.show_toast(f"Conectado a {self.conn.active_url}")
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
                self.show_toast("Dispositivo certificado correctamente")
            else:
                if code == 429:
                    msg = "Demasiados intentos fallidos. Espera unos minutos."
                else:
                    msg = "Contraseña maestra incorrecta. Inténtalo de nuevo."
                self.lbl_unlock_error.set_text(msg)
                self.lbl_unlock_error.set_visible(True)
            return False

        threading.Thread(target=lambda: GLib.idle_add(_done, _worker()), daemon=True).start()

    def _enter_dashboard(self):
        self._is_authenticated = True
        self.root_stack.set_visible_child_name("main")
        self.content_title.set_subtitle(f"{self.conn.connection_mode} · {self.conn.active_url}")
        self.navigate_to(self._active_page)
        self._poll_metrics_once()
        if self._poll_timer_id is None:
            self._poll_timer_id = GLib.timeout_add(3000, self._on_poll_tick)

    def _on_poll_tick(self):
        if not self._is_authenticated:
            self._poll_timer_id = None
            return False
        self._poll_metrics_once()
        return True

    def _poll_metrics_once(self):
        if self._is_fetching or not self._is_authenticated:
            return
        self._is_fetching = True

        def _worker():
            return self.conn.fetch_metrics()

        def _done(res):
            self._is_fetching = False
            data, code = res
            if code == 403 or self.conn.is_revoked:
                self._show_gate_state("REVOKED")
                return False
            if isinstance(data, dict):
                self.content_title.set_subtitle(f"{self.conn.connection_mode} · {self.conn.active_url}")
                self.view_overview.update_metrics(data)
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
    parser = argparse.ArgumentParser(description="Recursos Cockpit — Cliente Nativo Ubuntu (GTK 4 + Libadwaita)")
    parser.add_argument("--dex", action="store_true", help="Abrir directamente en la vista Samsung DeX USB")
    parser.add_argument("--host", default=None, help="IP o dominio del servidor remoto")
    parser.add_argument("--port", type=int, default=None, help="Puerto HTTP del servidor en red local")
    args, remaining = parser.parse_known_args()

    app = RecursosNativeApp(start_in_dex=args.dex, manual_host=args.host, manual_port=args.port)
    sys.exit(app.run([sys.argv[0]] + remaining))


if __name__ == "__main__":
    main()
