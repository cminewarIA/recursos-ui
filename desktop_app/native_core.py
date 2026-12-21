#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recursos Cockpit — Núcleo Nativo Ubuntu (Conexión LAN/WAN, Zero-Trust, API REST y OTA)
100 % libre de WebKit2 y puentes HTML. Gestiona descubrimiento de nodos, autenticación
por certificado único o contraseña maestra, telemetría del equipo cliente y llamadas
REST directas contra server.py.
"""

import base64
import collections
import concurrent.futures
import gzip
import hashlib
import json
import logging
import os
import platform
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

try:
    import psutil
except ImportError:
    psutil = None

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
for _cand_dir in (
    SCRIPT_DIR,
    os.path.abspath(os.path.join(SCRIPT_DIR, "..")),
    "/usr/lib/recursos-cockpit",
    "/usr/share/recursos-cockpit",
):
    if os.path.isdir(_cand_dir) and _cand_dir not in sys.path:
        sys.path.insert(0, _cand_dir)

try:
    from i18n_catalog import (
        get_canonical_version as _catalog_get_version,
        load_dictionary as _catalog_load_dictionary,
        resolve_catalog_base_dir as _catalog_base_dir,
        schedule_background_dictionary_sync as _catalog_schedule_sync,
        sync_dictionary_from_github as _catalog_sync_github,
        t as _catalog_t,
    )
    HAS_I18N_CATALOG = True
except Exception:
    HAS_I18N_CATALOG = False

    def _catalog_get_version(*_a, **_kw):
        return "0.0.0"

    def _catalog_load_dictionary(*_a, **_kw):
        return {"default_locale": "es", "locales": {"es": "Español"}, "entries": {}}

    def _catalog_t(key, lang=None, fallback=None, base_dir=None, **params):
        text = fallback if fallback is not None else key
        for pk, pv in params.items():
            text = text.replace("{" + str(pk) + "}", str(pv))
        return text

    def _catalog_base_dir(*_a, **_kw):
        return os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

    def _catalog_schedule_sync(*_a, **_kw):
        return None

    def _catalog_sync_github(*_a, **_kw):
        return {"ok": False, "updated": False, "source": "local", "supported_locales": ["es"]}


_ACTIVE_LOCALE = "es"
_ALLOWED_GITHUB_HOSTS = frozenset({
    "github.com",
    "api.github.com",
    "raw.githubusercontent.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
})


def detect_system_locale():
    """Detecta automáticamente el idioma del sistema desde LC_ALL/LC_MESSAGES/LANG con fallback a 'en'."""
    supported = set(get_supported_locales().keys()) or {"en", "es"}
    candidates = [
        os.environ.get("LC_ALL", ""),
        os.environ.get("LC_MESSAGES", ""),
        os.environ.get("LANG", ""),
    ]
    try:
        import locale as _loc
        sys_loc = _loc.getlocale()[0] or ""
        if sys_loc:
            candidates.append(sys_loc)
    except Exception:
        pass
    for raw in candidates:
        clean = str(raw or "").split(".")[0].split("@")[0].strip().lower()
        if not clean or clean in ("c", "posix"):
            continue
        if clean in supported:
            return clean
        base = clean.split("_")[0].split("-")[0]
        if base in supported:
            return base
    return "en" if "en" in supported else next(iter(supported), "en")


def set_active_locale(locale_code=None):
    global _ACTIVE_LOCALE
    clean = str(locale_code or "").strip().lower()
    _ACTIVE_LOCALE = clean if clean else detect_system_locale()


def get_active_locale():
    return _ACTIVE_LOCALE


def get_supported_locales():
    try:
        base_dir = _catalog_base_dir(os.path.abspath(os.path.join(SCRIPT_DIR, "..")))
        cat = _catalog_load_dictionary(base_dir=base_dir)
        locales = cat.get("locales") if isinstance(cat, dict) else None
        if isinstance(locales, dict) and locales:
            return dict(locales)
    except Exception:
        pass
    return {"es": "Español", "en": "English"}


def i18n_t(key, params=None, fallback=None, locale=None):
    base_dir = _catalog_base_dir(os.path.abspath(os.path.join(SCRIPT_DIR, "..")))
    target_lang = locale or _ACTIVE_LOCALE
    kw = dict(params) if isinstance(params, dict) else {}
    try:
        val = _catalog_t(key, lang=target_lang, base_dir=base_dir, fallback=fallback, **kw)
        if val and val != key:
            return val
    except Exception:
        pass
    text = fallback if fallback is not None else key
    for pk, pv in kw.items():
        text = text.replace("{" + str(pk) + "}", str(pv))
    return text


def sync_dictionary_ota():
    try:
        return _catalog_sync_github(force=True, timeout=8.0)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


class NativeClientLogBuffer:
    """Buffer circular thread-safe de logs del cliente Ubuntu con respaldo rotado y captura de crashes."""

    def __init__(self, max_entries=600):
        self._lock = threading.Lock()
        self._entries = collections.deque(maxlen=max_entries)
        self._next_seq = 1
        self._last_uploaded_seq = 0
        self._urgent_event = threading.Event()
        self._cache_dir = os.path.expanduser("~/.cache/recursos-cockpit")
        self._log_file = os.path.join(self._cache_dir, "ubuntu_client.log")
        self._crash_file = os.path.join(self._cache_dir, "last_crash.log")
        self._installed = False
        self._tls = threading.local()
        self._last_dedup_map = collections.OrderedDict()

    def _load_previous_crash_unlocked(self):
        if not os.path.isfile(self._crash_file):
            return
        try:
            with open(self._crash_file, "r", encoding="utf-8", errors="replace") as f:
                crash_txt = f.read().strip()
            os.remove(self._crash_file)
            if crash_txt:
                self._append_unlocked("ERROR", "crash", f"Cierre inesperado previo:\n{crash_txt[:2000]}")
        except Exception:
            pass

    def _append_unlocked(self, level, tag, message, ts_val=None):
        clean_msg = str(message or "").replace("\r", "").strip()
        if not clean_msg:
            return None
        clean_msg = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1***", clean_msg, flags=re.IGNORECASE)[:2200]
        clean_lvl = str(level or "INFO").strip().upper()
        if clean_lvl not in ("DEBUG", "INFO", "WARN", "ERROR"):
            clean_lvl = "INFO"
        clean_tag = re.sub(r"[^a-zA-Z0-9._:/-]", "", str(tag or "ubuntu").strip())[:48] or "ubuntu"
        now_ts = float(ts_val) if ts_val is not None else time.time()
        dedup_key = (clean_lvl, clean_tag, clean_msg)
        prev_ts = self._last_dedup_map.get(dedup_key)
        if prev_ts is not None and (now_ts - prev_ts) < 10.0:
            return None
        self._last_dedup_map[dedup_key] = now_ts
        self._last_dedup_map.move_to_end(dedup_key)
        while len(self._last_dedup_map) > 64:
            self._last_dedup_map.popitem(last=False)
        seq = self._next_seq
        self._next_seq += 1
        entry = {
            "seq": seq,
            "ts": now_ts,
            "level": clean_lvl,
            "tag": clean_tag,
            "message": clean_msg,
        }
        self._entries.append(entry)
        try:
            os.makedirs(self._cache_dir, exist_ok=True)
            if os.path.isfile(self._log_file) and os.path.getsize(self._log_file) > 262144:
                prev = self._log_file + ".1"
                if os.path.exists(prev):
                    os.remove(prev)
                os.replace(self._log_file, prev)
            stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now_ts))
            with open(self._log_file, "a", encoding="utf-8") as lf:
                lf.write(f"[{stamp}] [{clean_lvl}] [{clean_tag}] {clean_msg}\n")
        except Exception:
            pass
        if clean_lvl == "ERROR" or (seq - self._last_uploaded_seq) >= 25:
            self._urgent_event.set()
        return entry

    def log(self, level, tag, message, ts_val=None):
        with self._lock:
            self._append_unlocked(level, tag, message, ts_val=ts_val)

    def write_crash_file(self, crash_text):
        try:
            os.makedirs(self._cache_dir, exist_ok=True)
            with open(self._crash_file, "w", encoding="utf-8") as f:
                f.write(str(crash_text or "")[:4000])
        except Exception:
            pass

    def take_pending_batch(self, max_count=100, include_recent_on_empty=False):
        with self._lock:
            pending = [e for e in self._entries if e["seq"] > self._last_uploaded_seq]
            if not pending and include_recent_on_empty and self._entries:
                pending = list(self._entries)[-max_count:]
            return pending[:max_count]

    def mark_uploaded_up_to(self, max_seq):
        with self._lock:
            if max_seq > self._last_uploaded_seq:
                self._last_uploaded_seq = max_seq

    def install_hooks(self):
        with self._lock:
            if self._installed:
                return
            self._installed = True
            self._load_previous_crash_unlocked()

        buf = self

        class _NativeStreamTee:
            def __init__(self, orig, default_level, tag_name):
                self._orig = orig
                self._default_level = default_level
                self._tag = tag_name
                self._line_buf = ""

            def write(self, s):
                try:
                    if self._orig is not None:
                        self._orig.write(s)
                except Exception:
                    pass
                if getattr(buf._tls, "in_log", False):
                    return len(s) if s else 0
                buf._tls.in_log = True
                try:
                    self._line_buf += str(s or "")
                    while "\n" in self._line_buf:
                        line, self._line_buf = self._line_buf.split("\n", 1)
                        clean = line.strip()
                        if clean:
                            low = clean.lower()
                            lvl = "ERROR" if any(k in low for k in ("traceback", "error", "exception", "critical", "fatal")) else self._default_level
                            buf.log(lvl, self._tag, clean)
                finally:
                    buf._tls.in_log = False
                return len(s) if s else 0

            def flush(self):
                try:
                    if self._orig is not None:
                        self._orig.flush()
                except Exception:
                    pass

            def isatty(self):
                return bool(self._orig and hasattr(self._orig, "isatty") and self._orig.isatty())

            def __getattr__(self, name):
                return getattr(self._orig, name)

        class _NativeLoggingHandler(logging.Handler):
            def emit(self, record):
                if getattr(buf._tls, "in_log", False):
                    return
                buf._tls.in_log = True
                try:
                    lvl = "ERROR" if record.levelno >= logging.ERROR else ("WARN" if record.levelno >= logging.WARNING else ("DEBUG" if record.levelno <= logging.DEBUG else "INFO"))
                    buf.log(lvl, f"py:{record.name}", self.format(record))
                except Exception:
                    pass
                finally:
                    buf._tls.in_log = False

        try:
            if not isinstance(sys.stdout, _NativeStreamTee):
                sys.stdout = _NativeStreamTee(sys.stdout, "INFO", "stdout")
            if not isinstance(sys.stderr, _NativeStreamTee):
                sys.stderr = _NativeStreamTee(sys.stderr, "WARN", "stderr")
        except Exception:
            pass

        try:
            root_logger = logging.getLogger()
            if not any(isinstance(h, _NativeLoggingHandler) for h in root_logger.handlers):
                h = _NativeLoggingHandler()
                h.setFormatter(logging.Formatter("%(message)s"))
                root_logger.addHandler(h)
        except Exception:
            pass

        orig_excepthook = sys.excepthook

        def _excepthook(exc_type, exc_value, exc_tb):
            txt = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
            buf.log("ERROR", "crash", txt)
            buf.write_crash_file(txt)
            if callable(orig_excepthook):
                orig_excepthook(exc_type, exc_value, exc_tb)

        sys.excepthook = _excepthook

        if hasattr(threading, "excepthook"):
            orig_thook = threading.excepthook

            def _thook(args):
                txt = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
                buf.log("ERROR", "thread-crash", txt)
                buf.write_crash_file(txt)
                if callable(orig_thook):
                    orig_thook(args)

            threading.excepthook = _thook

        buf.log("INFO", "lifecycle", f"Cliente nativo Ubuntu iniciado (v{get_app_version()})")


_NATIVE_LOG_BUFFER = NativeClientLogBuffer()


def log_native_event(level="INFO", tag="ubuntu", message=""):
    _NATIVE_LOG_BUFFER.log(level, tag, message)


def install_native_log_capture():
    _NATIVE_LOG_BUFFER.install_hooks()


def is_allowed_github_url(url):
    try:
        parsed = urllib.parse.urlparse(str(url or "").strip())
        return parsed.scheme == "https" and (parsed.hostname or "").lower() in _ALLOWED_GITHUB_HOSTS
    except Exception:
        return False


def _read_version_file(filename, fallback="2.1.0"):
    for path in (
        os.path.join(SCRIPT_DIR, "..", filename),
        os.path.join(SCRIPT_DIR, filename),
        f"/usr/lib/recursos-cockpit/{filename}",
        f"/usr/share/recursos-cockpit/{filename}",
        f"./{filename}",
    ):
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    v = f.read().strip().lstrip("vV")
                    if v:
                        return v
            except Exception:
                pass
    return fallback


def get_app_version():
    """Versión independiente del cliente nativo Ubuntu desde ./UBUNTU_VERSION."""
    return _read_version_file("UBUNTU_VERSION", fallback="2.1.0")


def get_android_client_version():
    """Versión independiente del cliente Android desde ./ANDROID_VERSION."""
    return _read_version_file("ANDROID_VERSION", fallback="2.1.0")


def get_server_bundled_version():
    """Versión del servidor/web desde ./VERSION."""
    ver = _catalog_get_version(os.path.abspath(os.path.join(SCRIPT_DIR, "..")))
    if ver and ver != "0.0.0":
        return ver
    return _read_version_file("VERSION", fallback="0.0.0")


def parse_semver_tuple(ver_str):
    clean = str(ver_str or "").strip().lstrip("vV").split("-")[0].split("+")[0]
    parts = []
    for p in clean.split("."):
        m = re.match(r"^(\d+)", p.strip())
        parts.append(int(m.group(1)) if m else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def fmt_bytes(val):
    try:
        n = float(val or 0)
    except Exception:
        return "0 B"
    if n < 0:
        n = 0.0
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    idx = 0
    while n >= 1024.0 and idx < len(units) - 1:
        n /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(n)} B"
    return f"{n:.1f} {units[idx]}"


def fmt_speed(bytes_per_sec):
    try:
        bps = float(bytes_per_sec or 0)
    except Exception:
        return "0 B/s"
    if bps < 0:
        bps = 0.0
    if bps < 1024:
        return f"{bps:.0f} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024.0:.1f} KB/s"
    if bps < 1024 * 1024 * 1024:
        return f"{bps / (1024.0 * 1024.0):.2f} MB/s"
    return f"{bps / (1024.0 * 1024.0 * 1024.0):.2f} GB/s"


def fmt_pct(val):
    try:
        return f"{float(val or 0):.1f}%"
    except Exception:
        return "0.0%"


def fmt_temp(val):
    if val is None:
        return "—"
    try:
        return f"{float(val):.1f} °C"
    except Exception:
        return "—"


_UBUNTU_ROOT_CACHE = {"checked": False, "root_access": False, "root_method": "none"}
_UBUNTU_ROOT_LOCK = threading.Lock()


def detect_ubuntu_root_status(force=False):
    with _UBUNTU_ROOT_LOCK:
        if _UBUNTU_ROOT_CACHE["checked"] and not force:
            return dict(_UBUNTU_ROOT_CACHE)
    has_root = False
    method = "none"
    try:
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            has_root = True
            method = "uid0"
        else:
            p = subprocess.run(["sudo", "-n", "true"], capture_output=True, text=True, timeout=1.5)
            if p.returncode == 0:
                has_root = True
                method = "sudo"
    except Exception:
        pass
    with _UBUNTU_ROOT_LOCK:
        _UBUNTU_ROOT_CACHE["checked"] = True
        _UBUNTU_ROOT_CACHE["root_access"] = has_root
        _UBUNTU_ROOT_CACHE["root_method"] = method
        return dict(_UBUNTU_ROOT_CACHE)


def _read_sysfs_str(path):
    try:
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                val = f.read().strip()
                if val and val.lower() not in ("to be filled by o.e.m.", "default string", "none", "n/a"):
                    return val
    except Exception:
        pass
    return ""


def _is_valid_wan_domain(dom):
    raw = str(dom or "").strip()
    if not raw:
        return False
    host = raw
    if "://" in raw:
        host = urllib.parse.urlparse(raw).hostname or ""
    else:
        host = raw.split("/")[0].split(":")[0]
    host = host.strip().lower()
    if not host or host in ("localhost", "127.0.0.1", "::1") or host.endswith(".local"):
        return False
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host) or ":" in host:
        return False
    return "." in host


def collect_native_device_telemetry():
    """Recopila telemetría real del equipo Ubuntu para identificación única en el servidor."""
    hostname = socket.gethostname() or "ubuntu-desktop"
    arch = platform.machine() or "x86_64"
    kernel = f"Linux {platform.release()}"
    os_distro = f"{platform.system()} {platform.release()}"
    if os.path.isfile("/etc/os-release"):
        try:
            with open("/etc/os-release", "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith("PRETTY_NAME="):
                        os_distro = line.split("=", 1)[1].strip().strip('"')
                        break
        except Exception:
            pass

    vendor = _read_sysfs_str("/sys/class/dmi/id/sys_vendor")
    model = _read_sysfs_str("/sys/class/dmi/id/product_name") or hostname
    board = _read_sysfs_str("/sys/class/dmi/id/board_name")
    machine_id = _read_sysfs_str("/etc/machine-id") or _read_sysfs_str("/var/lib/dbus/machine-id") or hostname
    hw_seed = f"ubuntu_native:{machine_id}:{vendor}:{model}:{arch}"
    hw_id = "ubu_" + hashlib.sha256(hw_seed.encode("utf-8")).hexdigest()[:16]

    local_ip = ""
    iface_name = ""
    mac_addr = ""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.25)
            s.connect(("192.0.2.1", 80))
            local_ip = s.getsockname()[0]
    except Exception:
        pass

    if psutil and local_ip:
        try:
            for ifn, addrs in psutil.net_if_addrs().items():
                has_ip = any(getattr(a, "address", "") == local_ip for a in addrs)
                if has_ip:
                    iface_name = ifn
                    for a in addrs:
                        if getattr(a, "family", None) == getattr(psutil, "AF_LINK", -1):
                            mac_addr = str(a.address or "").upper()
                    break
        except Exception:
            pass

    cpu_model = platform.processor() or arch
    if os.path.isfile("/proc/cpuinfo"):
        try:
            with open("/proc/cpuinfo", "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.lower().startswith("model name"):
                        cpu_model = line.split(":", 1)[1].strip()
                        break
        except Exception:
            pass

    ram_bytes = int(psutil.virtual_memory().total) if psutil else 0
    phys_cores = int(psutil.cpu_count(logical=False) or 1) if psutil else 1
    log_cores = int(psutil.cpu_count(logical=True) or 1) if psutil else 1
    root_info = detect_ubuntu_root_status()
    ver = get_app_version()

    battery_percent = None
    battery_charging = None
    ps_root = "/sys/class/power_supply"
    if os.path.isdir(ps_root):
        try:
            for ps_name in sorted(os.listdir(ps_root)):
                ps_dir = os.path.join(ps_root, ps_name)
                ps_type = _read_sysfs_str(os.path.join(ps_dir, "type")).lower()
                ps_scope = _read_sysfs_str(os.path.join(ps_dir, "scope")).lower()
                if ps_type != "battery" or ps_scope == "device":
                    continue
                cap_raw = _read_sysfs_str(os.path.join(ps_dir, "capacity"))
                if cap_raw.isdigit():
                    battery_percent = max(0, min(100, int(cap_raw)))
                    st_raw = _read_sysfs_str(os.path.join(ps_dir, "status")).lower()
                    battery_charging = st_raw in ("charging", "full")
                    break
        except Exception:
            pass

    return {
        "client_type": "ubuntu_native",
        "client_label": i18n_t("native_ubuntu.client_label", fallback="App Nativa Ubuntu GTK 4 (.deb)"),
        "access_level": "FULL_NATIVE_ACCESS",
        "full_access": True,
        "telemetry_source": "native_os",
        "battery_percent": battery_percent,
        "battery_charging": battery_charging,
        "dex_capable": True,
        "app_version": ver,
        "client_version": ver,
        "root_access": bool(root_info.get("root_access")),
        "root_method": str(root_info.get("root_method") or "none"),
        "hardware_id": hw_id,
        "install_id": hw_id,
        "name": f"{vendor} {model}".strip() if vendor and not model.lower().startswith(vendor.lower()) else model,
        "hostname": hostname,
        "manufacturer": vendor or "Linux",
        "model": model,
        "board": board,
        "chassis_type": "Ubuntu Desktop (GTK 4 / Libadwaita)",
        "os_distro": os_distro,
        "os_info": os_distro,
        "kernel": kernel,
        "arch": arch,
        "architecture": arch,
        "cpu_model": cpu_model,
        "cpu_cores_physical": phys_cores,
        "cpu_cores_logical": log_cores,
        "ram_total_bytes": ram_bytes,
        "ram_total_gb": round(ram_bytes / (1024.0 ** 3), 1) if ram_bytes else 0.0,
        "local_ip": local_ip,
        "interface_name": iface_name,
        "mac_address": mac_addr,
    }


def encode_telemetry_header(telemetry_dict):
    try:
        raw = json.dumps(telemetry_dict, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return base64.b64encode(raw).decode("ascii")
    except Exception:
        return ""


class ServerConnectionManager:
    """
    Cliente nativo Zero-Trust de red y API REST para Ubuntu GTK 4.
    Gestiona descubrimiento LAN (Avahi + subred), conmutación WAN DDNS,
    desbloqueo por contraseña maestra, actualizaciones OTA .deb y llamadas API directas.
    """

    def __init__(self, config_dir=None):
        if config_dir is None:
            config_dir = os.path.expanduser("~/.config/recursos-cockpit")
        self.config_dir = config_dir
        self.config_file = os.path.join(self.config_dir, "client_config.json")
        self.lock = threading.RLock()
        self.active_url = ""
        self.pending_unlock_url = ""
        self.connection_mode = "DISCONNECTED"  # DISCONNECTED, SCANNING, LAN, WAN, REVOKED
        self.latest_metrics = None
        self.device_token = ""
        self.saved_host = ""
        self.node_port = int(os.environ.get("RECURSOS_NODE_PORT", "8085"))
        self.wan_domain = os.environ.get("RECURSOS_WAN_DOMAIN", "").strip()
        self.is_revoked = False
        self.ui_theme = "system"  # system, light, dark
        self.ui_theme_id = "ubuntu-yaru"
        self.ui_interface_id = "yaru-split"
        self.ui_appearance_updated_at = 0
        self.ui_locale = detect_system_locale()
        self.discovered_nodes = []
        self.github_release_info = None
        self._deb_install_lock = threading.Lock()
        self._log_flush_lock = threading.Lock()
        self._stop_log_uploader = threading.Event()
        self.device_telemetry = collect_native_device_telemetry()
        self._load_config()
        # Idioma siempre autodetectado del SO (sin persistencia manual)
        self.ui_locale = detect_system_locale()
        set_active_locale(self.ui_locale)
        self._start_native_log_uploader()
        try:
            _catalog_schedule_sync(
                _catalog_base_dir(os.path.abspath(os.path.join(SCRIPT_DIR, ".."))),
                interval_sec=1800.0,
            )
        except Exception:
            pass

    def _load_config(self):
        try:
            if os.path.isfile(self.config_file):
                with open(self.config_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.device_token = str(data.get("device_token") or "")
                self.saved_host = str(data.get("saved_host") or "")
                self.node_port = int(data.get("node_port", 8085) or 8085)
                self.wan_domain = str(data.get("wan_domain") or self.wan_domain or "").strip()
                self.is_revoked = bool(data.get("is_revoked", False))
                theme = str(data.get("ui_theme") or "system").strip().lower()
                if theme in ("system", "light", "dark"):
                    self.ui_theme = theme
                tid = str(data.get("ui_theme_id") or "").strip().lower()
                if tid:
                    self.ui_theme_id = tid
                iid = str(data.get("ui_interface_id") or "").strip().lower()
                if iid:
                    self.ui_interface_id = iid
                try:
                    self.ui_appearance_updated_at = int(data.get("ui_appearance_updated_at") or 0)
                except Exception:
                    self.ui_appearance_updated_at = 0
                self.ui_locale = detect_system_locale()
        except Exception:
            pass

    def _save_config(self):
        with self.lock:
            try:
                os.makedirs(self.config_dir, exist_ok=True)
                tmp_file = f"{self.config_file}.tmp"
                payload = {
                    "device_token": self.device_token,
                    "saved_host": self.saved_host,
                    "node_port": self.node_port,
                    "wan_domain": self.wan_domain,
                    "is_revoked": self.is_revoked,
                    "ui_theme": self.ui_theme,
                    "hardware_id": self.device_telemetry.get("hardware_id", ""),
                }
                fd = os.open(tmp_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2)
                try:
                    os.chmod(tmp_file, 0o600)
                except Exception:
                    pass
                os.replace(tmp_file, self.config_file)
            except Exception:
                pass

    def _mark_revoked(self, pending_url=""):
        with self.lock:
            self.is_revoked = True
            if pending_url:
                self.pending_unlock_url = pending_url
            self.active_url = ""
            self.connection_mode = "REVOKED"
            self._save_config()

    def set_theme_pref(self, mode):
        if mode in ("system", "light", "dark"):
            with self.lock:
                self.ui_theme = mode
                self._save_config()

    def set_appearance_pref(self, theme_id=None, interface_id=None, color_mode=None, updated_at=None):
        with self.lock:
            if theme_id:
                self.ui_theme_id = str(theme_id).strip().lower()
            if interface_id:
                self.ui_interface_id = str(interface_id).strip().lower()
            if color_mode in ("system", "light", "dark"):
                self.ui_theme = color_mode
            if updated_at is not None:
                try:
                    self.ui_appearance_updated_at = max(self.ui_appearance_updated_at, int(updated_at))
                except Exception:
                    pass
            self._save_config()

    def fetch_themes_catalog(self):
        return self.api_get("/api/themes", timeout=6.0)

    def sync_themes_catalog(self):
        return self.api_post("/api/themes/sync", {}, timeout=12.0)

    def fetch_ui_appearance(self):
        return self.api_get("/api/ui/appearance", timeout=4.0)

    def push_ui_appearance(self, theme_id=None, interface_id=None, color_mode=None):
        payload = {}
        if theme_id:
            payload["theme_id"] = str(theme_id).strip().lower()
        if interface_id:
            payload["interface_id"] = str(interface_id).strip().lower()
        if color_mode in ("system", "light", "dark"):
            payload["color_mode"] = color_mode
        data, code = self.api_post("/api/ui/appearance", payload, timeout=5.0)
        if code == 200 and isinstance(data, dict) and data.get("updated_at"):
            self.set_appearance_pref(
                theme_id=data.get("theme_id"),
                interface_id=data.get("interface_id"),
                color_mode=data.get("color_mode"),
                updated_at=data.get("updated_at"),
            )
        return data, code

    def set_locale_pref(self, loc):
        clean = str(loc or "").strip().lower()
        if clean:
            with self.lock:
                self.ui_locale = clean
                set_active_locale(clean)
                self._save_config()

    def refresh_device_telemetry(self):
        self.device_telemetry = collect_native_device_telemetry()
        self.device_telemetry["connection_mode"] = self.connection_mode
        return self.device_telemetry

    def _build_auth_headers(self, extra=None):
        ver = get_app_version()
        with self.lock:
            tel = dict(self.device_telemetry) if isinstance(self.device_telemetry, dict) else {}
            tok = self.device_token
        headers = {
            "User-Agent": f"RecursosCockpit-Linux/{ver} (Ubuntu; GTK4-Libadwaita; FullAccess)",
            "Accept-Encoding": "gzip",
            "X-Recursos-Client": "ubuntu_native",
            "X-Device-Telemetry": encode_telemetry_header(tel),
        }
        origin_ip = str(tel.get("local_ip") or "").strip()
        if origin_ip and origin_ip not in ("127.0.0.1", "::1", "localhost"):
            headers["X-Recursos-Origin-IP"] = origin_ip
        dev_name = str(tel.get("hostname") or tel.get("name") or "").strip()
        if dev_name:
            headers["X-Recursos-Device-Name"] = dev_name[:48]
        if tok:
            headers["X-Device-Token"] = tok
            headers["Authorization"] = f"Bearer {tok}"
        if extra:
            headers.update(extra)
        return headers

    def _probe(self, base_url, timeout=0.65):
        """Returns (reachable, is_revoked, server_version)."""
        try:
            url = f"{base_url.rstrip('/')}/api/version"
            req = urllib.request.Request(url, headers=self._build_auth_headers())
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    body_bytes = resp.read()
                    if "gzip" in str(resp.headers.get("Content-Encoding") or "").lower() or body_bytes[:2] == b"\x1f\x8b":
                        try:
                            body_bytes = gzip.decompress(body_bytes)
                        except Exception:
                            pass
                    body = body_bytes.decode("utf-8", errors="ignore")
                    srv_ver = ""
                    try:
                        parsed = json.loads(body)
                        srv_ver = str(
                            parsed.get("current_version")
                            or parsed.get("local_version")
                            or parsed.get("version")
                            or ""
                        ).strip()
                        pub_dom = str(parsed.get("public_domain") or "").strip()
                        if _is_valid_wan_domain(pub_dom):
                            with self.lock:
                                if pub_dom != self.wan_domain:
                                    self.wan_domain = pub_dom
                                    self._save_config()
                    except Exception:
                        pass
                    is_rec = "Recursos" in body or "version" in body or "current_version" in body
                    return is_rec, False, srv_ver
        except urllib.error.HTTPError as he:
            if he.code == 403:
                return True, True, ""
        except Exception:
            pass
        return False, False, ""

    def _get_local_subnet_base(self):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.25)
                s.connect(("192.0.2.1", 80))
                local_ip = s.getsockname()[0]
            parts = local_ip.split(".")
            if len(parts) == 4 and (
                local_ip.startswith("192.168.")
                or local_ip.startswith("10.")
                or local_ip.startswith("172.")
            ):
                return f"{parts[0]}.{parts[1]}.{parts[2]}"
        except Exception:
            pass
        return None

    def _discover_via_avahi(self, timeout=0.8):
        try:
            p = subprocess.run(
                ["avahi-browse", "-rpt", "_recursos._tcp"],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            if p.returncode != 0 or not p.stdout:
                return []
            found = []
            seen = set()
            for raw_line in p.stdout.splitlines():
                if not raw_line.startswith("="):
                    continue
                cols = raw_line.split(";")
                if len(cols) < 9:
                    continue
                if cols[2].strip() != "IPv4":
                    continue
                addr = cols[7].strip()
                try:
                    pnum = int(cols[8].strip())
                except Exception:
                    pnum = self.node_port or 8085
                if addr and pnum > 0 and (addr, pnum) not in seen:
                    seen.add((addr, pnum))
                    found.append((addr, pnum))
            return found
        except Exception:
            return []

    def _accept_discovered_url(self, cand, mode, host_to_save="", port_to_save=None, is_rev=False):
        with self.lock:
            if host_to_save:
                self.saved_host = host_to_save
            if port_to_save:
                self.node_port = int(port_to_save)
            if is_rev:
                self.is_revoked = True
                self.active_url = ""
                self.pending_unlock_url = cand
                self.connection_mode = "REVOKED"
            else:
                self.is_revoked = False
                self.active_url = cand
                self.pending_unlock_url = ""
                self.connection_mode = mode
            self._save_config()
        if not is_rev:
            self.register_device_with_server(cand)
            log_native_event("INFO", "connection", f"Conectado al servidor ({mode}): {cand}")
        else:
            log_native_event("WARN", "auth", f"Dispositivo pendiente o revocado en {cand}")
        return cand

    def discover_server(self):
        """Autodescubrimiento automático LAN (guardado -> localhost -> Avahi -> subred /24) y failover WAN."""
        self.connection_mode = "SCANNING"
        port = self.node_port or 8085
        found_list = []

        # 1. Host guardado
        if self.saved_host:
            cand = f"http://{self.saved_host}:{port}"
            ok, is_rev, ver = self._probe(cand, timeout=0.9)
            if ok:
                found_list.append({"url": cand, "host": self.saved_host, "port": port, "version": ver, "revoked": is_rev})
                self.discovered_nodes = found_list
                return self._accept_discovered_url(cand, "LAN", self.saved_host, port, is_rev=is_rev)

        # 2. Loopback local
        for host_cand in ("127.0.0.1", "localhost"):
            cand = f"http://{host_cand}:{port}"
            ok, is_rev, ver = self._probe(cand, timeout=0.45)
            if ok:
                found_list.append({"url": cand, "host": host_cand, "port": port, "version": ver, "revoked": is_rev})
                self.discovered_nodes = found_list
                return self._accept_discovered_url(cand, "LAN", host_cand, port, is_rev=is_rev)

        # 3. Avahi / mDNS
        for m_host, m_port in self._discover_via_avahi():
            cand = f"http://{m_host}:{m_port}"
            ok, is_rev, ver = self._probe(cand, timeout=0.55)
            if ok:
                found_list.append({"url": cand, "host": m_host, "port": m_port, "version": ver, "revoked": is_rev})
                self.discovered_nodes = found_list
                return self._accept_discovered_url(cand, "LAN", m_host, m_port, is_rev=is_rev)

        # 4. Subred local /24 en paralelo (y prueba WAN en paralelo si hay dominio configurado)
        wan_dom = (self.wan_domain or "").strip().rstrip("/")
        wan_valid = bool(wan_dom and _is_valid_wan_domain(wan_dom))
        wan_cand = (
            wan_dom if wan_dom.startswith(("http://", "https://")) else f"https://{wan_dom}"
        ) if wan_valid else ""

        subnet = self._get_local_subnet_base()
        if subnet:
            priority_octets = (2, 1, 10, 50, 100, 150, 200)
            cands = [(f"{subnet}.{last}", port) for last in priority_octets]
            cands.append(("recursos.local", port))
            for h, p in cands:
                cand = f"http://{h}:{p}"
                ok, is_rev, ver = self._probe(cand, timeout=0.35)
                if ok:
                    found_list.append({"url": cand, "host": h, "port": p, "version": ver, "revoked": is_rev})
                    self.discovered_nodes = found_list
                    return self._accept_discovered_url(cand, "LAN", h, p, is_rev=is_rev)

            priority_set = set(priority_octets)
            rest_hosts = [f"{subnet}.{i}" for i in range(1, 255) if i not in priority_set]
            stop_scan = threading.Event()

            def _probe_worker(host_ip):
                if stop_scan.is_set():
                    return None
                cand_u = f"http://{host_ip}:{port}"
                ok_p, rev_p, ver_p = self._probe(cand_u, timeout=0.3)
                if ok_p:
                    return ("LAN", cand_u, host_ip, port, ver_p, rev_p)
                return None

            def _probe_wan_worker():
                if not wan_cand or stop_scan.is_set():
                    return None
                ok_w, rev_w, ver_w = self._probe(wan_cand, timeout=2.5)
                if ok_w:
                    return ("WAN", wan_cand, wan_dom, 443, ver_w, rev_w)
                return None

            wan_fallback_res = None
            executor = concurrent.futures.ThreadPoolExecutor(max_workers=33)
            try:
                futures = [executor.submit(_probe_worker, h) for h in rest_hosts]
                if wan_valid:
                    futures.append(executor.submit(_probe_wan_worker))
                for fut in concurrent.futures.as_completed(futures):
                    res = fut.result()
                    if not res:
                        continue
                    mode_p, cand_u, h_ip, p_num, ver_p, rev_p = res
                    if mode_p == "LAN":
                        stop_scan.set()
                        found_list.append({"url": cand_u, "host": h_ip, "port": p_num, "version": ver_p, "revoked": rev_p})
                        self.discovered_nodes = found_list
                        return self._accept_discovered_url(cand_u, "LAN", h_ip, p_num, is_rev=rev_p)
                    wan_fallback_res = res
                if wan_fallback_res is not None:
                    _mode_p, cand_u, h_ip, p_num, ver_p, rev_p = wan_fallback_res
                    found_list.append({"url": cand_u, "host": h_ip, "port": p_num, "version": ver_p, "revoked": rev_p})
                    self.discovered_nodes = found_list
                    return self._accept_discovered_url(cand_u, "WAN", is_rev=rev_p)
            finally:
                stop_scan.set()
                executor.shutdown(wait=False, cancel_futures=True)

        # 5. Failover WAN DDNS (HTTPS) si no había subred o falló lo anterior
        if wan_valid and wan_cand:
            ok, is_rev, ver = self._probe(wan_cand, timeout=3.5)
            if ok:
                found_list.append({"url": wan_cand, "host": wan_dom, "port": 443, "version": ver, "revoked": is_rev})
                self.discovered_nodes = found_list
                return self._accept_discovered_url(wan_cand, "WAN", is_rev=is_rev)

        with self.lock:
            self.discovered_nodes = found_list
            self.active_url = ""
            self.connection_mode = "DISCONNECTED"
        return ""

    def set_manual_host(self, raw_host, port=None):
        clean = str(raw_host or "").strip()
        if not clean:
            return False, i18n_t("more.ubuntu_host_invalid", fallback="Introduce una dirección IP o dominio válido.")
        is_https = clean.lower().startswith("https://")
        parsed_host = clean
        parsed_port = port
        if "://" in clean:
            parsed = urllib.parse.urlparse(clean)
            parsed_host = (parsed.hostname or "").strip()
            if parsed.port and parsed_port is None:
                parsed_port = parsed.port
        elif ":" in clean and clean.count(":") == 1:
            h_part, p_part = clean.split(":", 1)
            if p_part.isdigit():
                parsed_host = h_part.strip()
                if parsed_port is None:
                    parsed_port = int(p_part)
        if not parsed_host or not re.match(r"^[A-Za-z0-9.\-]+$", parsed_host):
            return False, i18n_t("more.ubuntu_host_invalid", fallback="Dirección IP o host no válido.")

        if is_https or (_is_valid_wan_domain(parsed_host) and parsed_port in (None, 443)):
            cand = f"https://{parsed_host}" + (f":{parsed_port}" if parsed_port and parsed_port != 443 else "")
            mode = "WAN"
        else:
            t_port = int(parsed_port or self.node_port or 8085)
            cand = f"http://{parsed_host}:{t_port}"
            mode = "LAN"

        ok, is_rev, _ver = self._probe(cand, timeout=3.0)
        if is_rev:
            self._accept_discovered_url(
                cand,
                mode,
                host_to_save=parsed_host if mode == "LAN" else "",
                port_to_save=parsed_port if mode == "LAN" else None,
                is_rev=True,
            )
            if mode == "WAN":
                self.wan_domain = parsed_host
                self._save_config()
            return False, "REVOKED"
        if ok:
            if mode == "WAN":
                self.wan_domain = parsed_host
            self._accept_discovered_url(
                cand,
                mode,
                host_to_save=parsed_host if mode == "LAN" else "",
                port_to_save=parsed_port if mode == "LAN" else None,
                is_rev=False,
            )
            return True, cand
        return False, i18n_t("native_ubuntu.no_sync_server", fallback="No se pudo conectar con el servidor especificado.")

    def unlock_with_master_password(self, password, base_url=None):
        """Desbloquea y certifica este equipo Ubuntu mediante contraseña maestra contra /api/auth/unlock."""
        target = (base_url or self.pending_unlock_url or self.active_url or "").strip().rstrip("/")
        if not target:
            return False, 0, {"error": "No hay servidor destino."}
        clean_pwd = str(password or "").strip()
        if not clean_pwd:
            return False, 400, {"error": "Introduce la contraseña maestra."}
        url = f"{target}/api/auth/unlock"
        payload = {
            "key": clean_pwd,
            "device_telemetry": self.refresh_device_telemetry(),
        }
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = self._build_auth_headers({"Content-Type": "application/json"})
        req = urllib.request.Request(url, data=raw, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=6.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore") or "{}")
                tok = str(data.get("token") or "").strip()
                if data.get("success") and tok:
                    with self.lock:
                        self.device_token = tok
                        self.is_revoked = False
                        self.active_url = target
                        self.pending_unlock_url = ""
                        self.connection_mode = "WAN" if target.startswith("https://") else "LAN"
                        self._save_config()
                    self.register_device_with_server(target)
                    log_native_event("INFO", "auth", f"Dispositivo certificado correctamente mediante clave maestra en {target}")
                    return True, 200, data
                return False, resp.status, data
        except urllib.error.HTTPError as he:
            log_native_event("WARN", "auth", f"Error HTTP {he.code} al certificar clave maestra en {target}")
            try:
                err_data = json.loads(he.read().decode("utf-8", errors="ignore") or "{}")
            except Exception:
                err_data = {}
            return False, he.code, err_data
        except Exception as exc:
            log_native_event("ERROR", "auth", f"Excepción al certificar clave maestra en {target}: {exc}")
            return False, 0, {"error": str(exc)}

    def register_device_with_server(self, base_url=None):
        target_base = (base_url or self.active_url or "").strip().rstrip("/")
        if not target_base or self.is_revoked:
            return False
        try:
            payload = {"device_telemetry": self.refresh_device_telemetry()}
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                f"{target_base}/api/auth/register-device",
                data=raw,
                headers=self._build_auth_headers({"Content-Type": "application/json"}),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore") or "{}")
                    tok = str(data.get("token") or "").strip()
                    with self.lock:
                        if tok and tok != self.device_token:
                            self.device_token = tok
                            self.is_revoked = False
                            self._save_config()
                    return True
        except urllib.error.HTTPError as he:
            if he.code == 403:
                self._mark_revoked(target_base)
        except Exception:
            pass
        return False

    @staticmethod
    def _read_http_body(resp):
        raw = resp.read()
        try:
            enc = str(resp.headers.get("Content-Encoding") or "").lower()
        except Exception:
            enc = ""
        if "gzip" in enc or raw[:2] == b"\x1f\x8b":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        return raw.decode("utf-8", errors="ignore")

    @staticmethod
    def _is_revocation_response(path, parsed_body=None):
        clean_path = str(path or "").split("?", 1)[0].strip()
        if isinstance(parsed_body, dict):
            if parsed_body.get("is_trusted") is False or parsed_body.get("revoked") is True:
                return True
        return clean_path in ("/api/metrics", "/api/auth/status", "/api/version", "/api/auth/register-device")

    def api_get(self, path, timeout=5.0):
        with self.lock:
            base = (self.active_url or "").strip().rstrip("/")
            revoked = self.is_revoked
        if not base or revoked:
            return None, 403 if revoked else 0
        url = f"{base}{path if path.startswith('/') else '/' + path}"
        req = urllib.request.Request(url, headers=self._build_auth_headers())
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = self._read_http_body(resp)
                return json.loads(body) if body else {}, resp.status
        except urllib.error.HTTPError as he:
            try:
                err_txt = self._read_http_body(he)
                err_parsed = json.loads(err_txt) if err_txt else {}
            except Exception:
                err_parsed = {"error": f"HTTP {he.code}"}
            if he.code == 403 and self._is_revocation_response(path, err_parsed):
                self._mark_revoked(base)
            return err_parsed if isinstance(err_parsed, (dict, list)) else None, he.code
        except Exception as exc:
            return {"_error": str(exc)}, 0

    def api_post(self, path, payload=None, timeout=8.0):
        with self.lock:
            base = (self.active_url or "").strip().rstrip("/")
            revoked = self.is_revoked
        if not base or revoked:
            return {"error": "No conectado"}, 403 if revoked else 0
        url = f"{base}{path if path.startswith('/') else '/' + path}"
        raw = json.dumps(payload if payload is not None else {}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=raw,
            headers=self._build_auth_headers({"Content-Type": "application/json"}),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = self._read_http_body(resp)
                return (json.loads(body) if body else {"ok": True}), resp.status
        except urllib.error.HTTPError as he:
            try:
                err_txt = self._read_http_body(he)
                err_body = json.loads(err_txt or "{}")
            except Exception:
                err_body = {"error": f"HTTP {he.code}"}
            if he.code == 403 and self._is_revocation_response(path, err_body):
                self._mark_revoked(base)
            return err_body, he.code
        except Exception as exc:
            return {"error": str(exc)}, 0

    def api_get_bytes(self, path, timeout=10.0):
        with self.lock:
            base = (self.active_url or "").strip().rstrip("/")
            revoked = self.is_revoked
        if not base or revoked:
            return b"", (403 if revoked else 0), ""
        url = f"{base}{path if path.startswith('/') else '/' + path}"
        req = urllib.request.Request(url, headers=self._build_auth_headers({"Accept-Encoding": "identity"}))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                ct = str(resp.headers.get("Content-Type") or "").strip()
                return raw, resp.status, ct
        except urllib.error.HTTPError as he:
            if he.code == 403 and self._is_revocation_response(path, {}):
                self._mark_revoked(base)
            return b"", he.code, ""
        except Exception:
            return b"", 0, ""

    def api_download_to_temp(self, path, suffix=".mp4", timeout=30.0):
        with self.lock:
            base = (self.active_url or "").strip().rstrip("/")
            revoked = self.is_revoked
        if not base or revoked:
            return "", (403 if revoked else 0)
        url = f"{base}{path if path.startswith('/') else '/' + path}"
        req = urllib.request.Request(url, headers=self._build_auth_headers({"Accept-Encoding": "identity"}))
        tmp_path = ""
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                with tempfile.NamedTemporaryFile(delete=False, prefix="recursos_vf_", suffix=suffix) as tf:
                    tmp_path = tf.name
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        tf.write(chunk)
                return tmp_path, resp.status
        except urllib.error.HTTPError as he:
            if he.code == 403 and self._is_revocation_response(path, {}):
                self._mark_revoked(base)
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            return "", he.code
        except Exception:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
            return "", 0

    def api_delete(self, path, timeout=8.0):
        with self.lock:
            base = (self.active_url or "").strip().rstrip("/")
            revoked = self.is_revoked
        if not base or revoked:
            return {"error": "No conectado"}, 403 if revoked else 0
        url = f"{base}{path if path.startswith('/') else '/' + path}"
        req = urllib.request.Request(
            url,
            headers=self._build_auth_headers(),
            method="DELETE",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = self._read_http_body(resp)
                return (json.loads(body) if body else {"ok": True}), resp.status
        except urllib.error.HTTPError as he:
            try:
                err_txt = self._read_http_body(he)
                err_body = json.loads(err_txt or "{}")
            except Exception:
                err_body = {"error": f"HTTP {he.code}"}
            if he.code == 403 and self._is_revocation_response(path, err_body):
                self._mark_revoked(base)
            return err_body, he.code
        except Exception as exc:
            return {"error": str(exc)}, 0

    def _start_native_log_uploader(self):
        def _loop():
            while not self._stop_log_uploader.is_set():
                _NATIVE_LOG_BUFFER._urgent_event.wait(timeout=12.0)
                _NATIVE_LOG_BUFFER._urgent_event.clear()
                if self._stop_log_uploader.is_set():
                    break
                with self.lock:
                    ready = bool((self.active_url or "").strip() and not self.is_revoked)
                if ready:
                    try:
                        self.flush_native_logs_now(include_recent_on_empty=False)
                    except Exception:
                        pass

        threading.Thread(target=_loop, daemon=True, name="UbuntuLogUploader").start()

    def flush_native_logs_now(self, include_recent_on_empty=False):
        with self.lock:
            base = (self.active_url or "").strip().rstrip("/")
            revoked = self.is_revoked
            dev_id = str((self.device_telemetry or {}).get("hardware_id") or "").strip()
            dev_name = str((self.device_telemetry or {}).get("hostname") or socket.gethostname() or "ubuntu-desktop").strip()
        if not base or revoked:
            return False, 0, i18n_t("native_logs.load_error", fallback="Servidor no conectado")

        if not self._log_flush_lock.acquire(blocking=False):
            return True, 0, ""
        try:
            batch = _NATIVE_LOG_BUFFER.take_pending_batch(max_count=100, include_recent_on_empty=include_recent_on_empty)
            if not batch:
                return True, 0, i18n_t("native_logs.uploaded_empty", fallback="Sin registros nuevos pendientes de subir")
            payload = {
                "platform": "ubuntu",
                "app_version": get_app_version(),
                "device_id": dev_id,
                "device_name": dev_name,
                "entries": [
                    {
                        "ts": item["ts"],
                        "level": item["level"],
                        "tag": item["tag"],
                        "message": item["message"],
                    }
                    for item in batch
                ],
            }
            url = f"{base}/api/native-logs/ingest"
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=raw,
                headers=self._build_auth_headers({"Content-Type": "application/json"}),
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=6.0) as resp:
                if 200 <= resp.status < 300:
                    body = json.loads(self._read_http_body(resp) or "{}")
                    if not include_recent_on_empty:
                        _NATIVE_LOG_BUFFER.mark_uploaded_up_to(batch[-1]["seq"])
                    else:
                        pending_max = max((e["seq"] for e in batch), default=0)
                        _NATIVE_LOG_BUFFER.mark_uploaded_up_to(pending_max)
                    inserted = int(body.get("inserted") or len(batch))
                    return True, inserted, i18n_t("native_logs.uploaded_ok", {"count": inserted}, fallback=f"{inserted} registros subidos al servidor")
            return False, 0, "HTTP error"
        except urllib.error.HTTPError as he:
            if he.code == 403:
                self._mark_revoked(base)
            return False, 0, f"HTTP {he.code}"
        except Exception as exc:
            return False, 0, str(exc)
        finally:
            self._log_flush_lock.release()

    def api_get_metrics_history(self, window_sec=3600, before_ts=None, after_ts=None, limit=180):
        qs = {"window_sec": str(window_sec), "limit": str(int(limit))}
        if before_ts is not None:
            qs["before_ts"] = str(before_ts)
        if after_ts is not None:
            qs["after_ts"] = str(after_ts)
        return self.api_get("/api/metrics/history?" + urllib.parse.urlencode(qs), timeout=6.0)

    def api_get_entity_history(self, kind, entity_id, window_sec=3600, before_ts=None, after_ts=None, limit=180):
        qs = {
            "kind": str(kind),
            "id": str(entity_id),
            "window_sec": str(window_sec),
            "limit": str(int(limit)),
        }
        if before_ts is not None:
            qs["before_ts"] = str(before_ts)
        if after_ts is not None:
            qs["after_ts"] = str(after_ts)
        return self.api_get("/api/metrics/entity-history?" + urllib.parse.urlencode(qs), timeout=6.0)

    def api_get_ping_history(self, window_sec=3600, before_ts=None, after_ts=None, limit=120):
        qs = {"window_sec": str(window_sec), "limit": str(int(limit))}
        if before_ts is not None:
            qs["before_ts"] = str(before_ts)
        if after_ts is not None:
            qs["after_ts"] = str(after_ts)
        return self.api_get("/api/net/ping-history?" + urllib.parse.urlencode(qs), timeout=6.0)

    def api_get_process_history(self, hours=24, metric="cpu"):
        qs = urllib.parse.urlencode({"hours": str(int(hours)), "metric": str(metric)})
        return self.api_get(f"/api/metrics/process-history?{qs}", timeout=6.0)

    def run_local_speedtest(self, on_progress=None):
        """Mide latencia, descarga y subida reales cliente↔servidor usando /api/net/speedtest/payload."""
        base = (self.active_url or "").strip().rstrip("/")
        if not base or self.is_revoked:
            return {"ok": False, "error": i18n_t("native_ubuntu.no_sync_server", fallback="Sin conexión al servidor")}
        try:
            # 1. Ping (3 muestras)
            if callable(on_progress):
                on_progress("ping", 0.12, 0.0)
            latencies = []
            for _ in range(3):
                t0 = time.perf_counter()
                req = urllib.request.Request(f"{base}/api/version", headers=self._build_auth_headers())
                with urllib.request.urlopen(req, timeout=4.0) as r:
                    r.read(256)
                latencies.append((time.perf_counter() - t0) * 1000.0)
            ping_ms = round(sum(latencies) / max(1, len(latencies)), 2)

            # 2. Descarga (8 MB)
            if callable(on_progress):
                on_progress("download", 0.35, 0.0)
            dl_mb = 8
            t_dl0 = time.perf_counter()
            req_dl = urllib.request.Request(
                f"{base}/api/net/speedtest/payload?bytes={dl_mb * 1024 * 1024}",
                headers=self._build_auth_headers({"Accept-Encoding": "identity"}),
            )
            dl_bytes = 0
            with urllib.request.urlopen(req_dl, timeout=20.0) as resp:
                while True:
                    chunk = resp.read(262144)
                    if not chunk:
                        break
                    dl_bytes += len(chunk)
            dt_dl = max(0.001, time.perf_counter() - t_dl0)
            dl_mbps = round((dl_bytes * 8.0) / (dt_dl * 1_000_000.0), 2)
            if callable(on_progress):
                on_progress("upload", 0.7, dl_mbps)

            # 3. Subida (4 MB)
            ul_bytes = 4 * 1024 * 1024
            payload = os.urandom(65536) * (ul_bytes // 65536)
            t_ul0 = time.perf_counter()
            req_ul = urllib.request.Request(
                f"{base}/api/net/speedtest/payload",
                data=payload,
                headers=self._build_auth_headers({"Content-Type": "application/octet-stream"}),
                method="POST",
            )
            with urllib.request.urlopen(req_ul, timeout=20.0) as resp:
                resp.read(128)
            dt_ul = max(0.001, time.perf_counter() - t_ul0)
            ul_mbps = round((len(payload) * 8.0) / (dt_ul * 1_000_000.0), 2)
            if callable(on_progress):
                on_progress("done", 1.0, dl_mbps)
            return {
                "ok": True,
                "scope": "local",
                "ping_ms": ping_ms,
                "download_mbps": dl_mbps,
                "upload_mbps": ul_mbps,
                "server_name": base,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def fetch_metrics(self):
        data, code = self.api_get("/api/metrics", timeout=4.0)
        if code == 200 and isinstance(data, dict):
            new_token = str((data.get("auth_status") or {}).get("token") or "").strip()
            pub_dom = str(
                (data.get("version_info") or {}).get("public_domain")
                or (data.get("system") or {}).get("public_domain")
                or ""
            ).strip()
            with self.lock:
                cfg_changed = False
                if new_token and new_token != self.device_token:
                    self.device_token = new_token
                    self.is_revoked = False
                    cfg_changed = True
                if pub_dom and pub_dom != self.wan_domain and _is_valid_wan_domain(pub_dom):
                    self.wan_domain = pub_dom
                    cfg_changed = True
                if cfg_changed:
                    self._save_config()
                self.latest_metrics = data
            return data, 200
        return None, code

    def get_installed_deb_version(self):
        try:
            p = subprocess.run(
                ["dpkg-query", "-W", "-f=${Version}", "recursos-cockpit"],
                capture_output=True,
                text=True,
                timeout=2.0,
            )
            if p.returncode == 0 and p.stdout.strip():
                return p.stdout.strip()
        except Exception:
            pass
        return get_app_version()

    def check_github_deb_release(self):
        repo = "cminewarIA/recursos-ui"
        installed = self.get_installed_deb_version()
        ua = f"RecursosCockpit-Linux/{installed}"
        remote_ver = ""
        deb_url = ""
        asset_name = "recursos-cockpit.deb"
        sha_url = ""
        release_url = f"https://github.com/{repo}/releases"
        try:
            req = urllib.request.Request(
                f"https://raw.githubusercontent.com/{repo}/main/UBUNTU_VERSION",
                headers={"User-Agent": ua},
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                txt = resp.read().decode("utf-8", errors="ignore").strip().lstrip("vV")
                if re.match(r"^\d+\.\d+\.\d+$", txt):
                    remote_ver = txt
        except Exception:
            pass
        try:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{repo}/releases?per_page=15",
                headers={"User-Agent": ua, "Accept": "application/vnd.github+json"},
            )
            with urllib.request.urlopen(req, timeout=6.0) as resp:
                rels = json.loads(resp.read().decode("utf-8", errors="ignore") or "[]")
            for rel in rels:
                if rel.get("draft"):
                    continue
                tag = str(rel.get("tag_name") or "").lower()
                if not (tag.startswith("ubuntu-v") or tag.startswith("native-")):
                    continue
                for asset in rel.get("assets") or []:
                    name = str(asset.get("name") or "")
                    dl = str(asset.get("browser_download_url") or "")
                    if name.lower().endswith(".deb") and is_allowed_github_url(dl) and not deb_url:
                        deb_url = dl
                        asset_name = name
                        release_url = str(rel.get("html_url") or release_url)
                        m = re.search(r"(\d+\.\d+\.\d+)", name)
                        if m:
                            remote_ver = m.group(1)
                    elif "sha256" in name.lower() and is_allowed_github_url(dl):
                        sha_url = dl
                if deb_url:
                    break
        except Exception:
            pass

        eff_ver = remote_ver or installed
        update_available = bool(deb_url and parse_semver_tuple(eff_ver) > parse_semver_tuple(installed))
        info = {
            "installed_version": installed,
            "latest_version": eff_ver,
            "deb_download_url": deb_url,
            "deb_asset_name": asset_name,
            "sha256_url": sha_url,
            "release_url": release_url,
            "update_available": update_available,
        }
        self.github_release_info = info
        return info

    def install_deb_update(self, info=None):
        if not self._deb_install_lock.acquire(blocking=False):
            return False, i18n_t("more.updating_btn", fallback="Actualizando...")
        tmp_deb = ""
        try:
            meta = info or self.github_release_info or self.check_github_deb_release()
            deb_url = str(meta.get("deb_download_url") or "").strip()
            if not deb_url or not is_allowed_github_url(deb_url):
                return False, i18n_t("native_ubuntu.no_deb_url", fallback="No hay paquete .deb disponible en GitHub Releases.")
            req = urllib.request.Request(
                deb_url,
                headers={"User-Agent": f"RecursosCockpit-Updater/{get_app_version()}", "Accept-Encoding": "identity"},
            )
            with urllib.request.urlopen(req, timeout=45.0) as resp:
                deb_bytes = resp.read()
            if len(deb_bytes) < 8192 or not deb_bytes.startswith(b"!<arch>\n"):
                return False, i18n_t("native_ubuntu.deb_corrupt", fallback="El archivo .deb descargado no es válido.")

            # Verificación SHA-256 si está publicada en GitHub Releases
            sha_url = str(meta.get("sha256_url") or "").strip()
            asset_name = str(meta.get("deb_asset_name") or "").strip()
            if sha_url and is_allowed_github_url(sha_url):
                try:
                    s_req = urllib.request.Request(sha_url, headers={"User-Agent": f"RecursosCockpit-Updater/{get_app_version()}"})
                    with urllib.request.urlopen(s_req, timeout=10.0) as s_resp:
                        sha_txt = self._read_http_body(s_resp)
                    expected_hash = ""
                    for line in sha_txt.splitlines():
                        parts = line.strip().split()
                        if len(parts) >= 2 and (not asset_name or asset_name in parts[1]):
                            expected_hash = parts[0].strip().lower()
                            break
                    if expected_hash and len(expected_hash) == 64:
                        actual_hash = hashlib.sha256(deb_bytes).hexdigest().lower()
                        if actual_hash != expected_hash:
                            return False, i18n_t("native_ubuntu.deb_corrupt", fallback="Error de integridad SHA-256 en el paquete .deb.")
                except Exception:
                    pass

            with tempfile.NamedTemporaryFile(delete=False, prefix="recursos_cockpit_upd_", suffix=".deb") as tf:
                tmp_deb = tf.name
                tf.write(deb_bytes)

            root_info = detect_ubuntu_root_status()
            apt_cmd = ["apt-get", "install", "-y", "--allow-downgrades", tmp_deb]
            if root_info.get("root_method") == "uid0":
                cmd = apt_cmd
            elif root_info.get("root_method") == "sudo":
                cmd = ["sudo", "-n"] + apt_cmd
            else:
                has_pkexec = subprocess.run(["which", "pkexec"], capture_output=True).returncode == 0
                cmd = (["pkexec"] if has_pkexec else ["sudo"]) + apt_cmd

            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if res.returncode != 0:
                dpkg_cmd = ["dpkg", "-i", "--force-overwrite", tmp_deb]
                prefix = [] if root_info.get("root_method") == "uid0" else (["sudo", "-n"] if root_info.get("root_method") == "sudo" else (["pkexec"] if subprocess.run(["which", "pkexec"], capture_output=True).returncode == 0 else ["sudo"]))
                res = subprocess.run(prefix + dpkg_cmd, capture_output=True, text=True, timeout=120)
                if res.returncode == 0:
                    subprocess.run(prefix + ["apt-get", "install", "-f", "-y"], capture_output=True, text=True, timeout=120)
            if os.path.exists(tmp_deb):
                os.remove(tmp_deb)
            if res.returncode == 0:
                return True, i18n_t("native_ubuntu.deb_updated_ok", fallback="Aplicación Ubuntu actualizada correctamente.")
            err = (res.stderr or res.stdout or "Permisos insuficientes").strip()[:200]
            return False, err
        except Exception as exc:
            return False, str(exc)[:200]
        finally:
            if tmp_deb and os.path.exists(tmp_deb):
                try:
                    os.remove(tmp_deb)
                except Exception:
                    pass
            self._deb_install_lock.release()
