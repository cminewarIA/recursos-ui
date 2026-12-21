#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cliente canónico de sincronización y caché v1.0 para Ubuntu (GTK 4 / Libadwaita).
- Clave de caché: (schema_version, host_id, bucket_profile)
- Política stale-while-revalidate + ETag / 304 Not Modified
- Flujo incremental SSE (/api/v1/telemetry/stream) con deltas RFC 7396 (base_seq -> seq)
- Idempotencia (descarta seq <= last_applied_seq) y resync por snapshot ante huecos
- Backoff exponencial con jitter ante errores de red / 429 / 5xx
"""

import gzip
import json
import os
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

SCHEMA_VERSION = "1.0"


def _apply_merge_patch(target, patch):
    if not isinstance(patch, dict):
        return patch
    base = dict(target) if isinstance(target, dict) else {}
    for k, v in patch.items():
        if v is None:
            base.pop(k, None)
        elif isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k] = _apply_merge_patch(base[k], v)
        else:
            base[k] = v
    return base


class TelemetrySyncClient:
    def __init__(self, cache_dir=None, profile="full"):
        self.profile = "widget" if profile == "widget" else "full"
        if cache_dir is None:
            xdg = os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache"))
            cache_dir = os.path.join(xdg, "recursos-cockpit")
        self.cache_dir = cache_dir
        os.makedirs(self.cache_dir, exist_ok=True)
        self._lock = threading.Lock()
        self._current = None
        self._etag = None
        self._in_flight = False
        self._backoff_s = 1.5
        self._next_retry_at = 0.0
        self._purge_obsolete()

    def _cache_path(self, host_id="default"):
        safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in str(host_id or "default"))
        return os.path.join(self.cache_dir, f"telemetry_{SCHEMA_VERSION}_{safe}_{self.profile}.json")

    def _purge_obsolete(self):
        valid_prefix = f"telemetry_{SCHEMA_VERSION}_"
        try:
            for name in os.listdir(self.cache_dir):
                if name.startswith("telemetry_") and name.endswith(".json") and not name.startswith(valid_prefix):
                    os.remove(os.path.join(self.cache_dir, name))
        except OSError:
            pass

    def read_cached(self, host_id="default"):
        with self._lock:
            if self._current is not None:
                return dict(self._current), self.resolve_state(self._current)
        path = self._cache_path(host_id)
        if not os.path.isfile(path):
            return None, "offline"
        try:
            with open(path, "r", encoding="utf-8") as f:
                env = json.load(f)
            snap = env.get("snapshot")
            if isinstance(snap, dict) and snap.get("schema_version") == SCHEMA_VERSION:
                with self._lock:
                    self._current = snap
                    self._etag = env.get("etag") or None
                return dict(snap), self.resolve_state(snap)
        except Exception:
            pass
        return None, "offline"

    def _save_cached(self, snap, etag):
        env = {"etag": etag, "saved_at_ms": int(time.time() * 1000), "snapshot": snap}
        for hid in {snap.get("host_id") or "default", "default"}:
            try:
                p = self._cache_path(hid)
                tmp = p + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(env, f, separators=(",", ":"))
                os.replace(tmp, p)
            except OSError:
                pass

    @staticmethod
    def resolve_state(snap, failed=False):
        if not isinstance(snap, dict):
            return "offline"
        if failed:
            return "offline"
        ts_str = str(snap.get("timestamp_utc") or "")
        ttl_ms = int(snap.get("ttl_ms") or 5000)
        try:
            import datetime as _dt
            ts = _dt.datetime.fromisoformat(ts_str.replace("Z", "+00:00")).timestamp()
            age_ms = (time.time() - ts) * 1000.0
            return "stale" if age_ms > ttl_ms else "live"
        except Exception:
            return "stale"

    def fetch_snapshot(self, base_url, headers=None, host_id="default", force=False, timeout=5.0):
        clean_base = str(base_url or "").rstrip("/")
        if not clean_base:
            return self.read_cached(host_id)
        now = time.monotonic()
        with self._lock:
            if self._in_flight:
                cur = dict(self._current) if self._current else None
                return cur, self.resolve_state(cur)
            if not force and now < self._next_retry_at and self._current is not None:
                return dict(self._current), self.resolve_state(self._current, failed=True)
            self._in_flight = True
            etag = self._etag

        try:
            qs = {"bucket_profile": self.profile}
            if host_id and host_id != "default":
                qs["host_id"] = host_id
            url = f"{clean_base}/api/v1/telemetry/snapshot?{urllib.parse.urlencode(qs)}"
            req_headers = dict(headers or {})
            if etag:
                req_headers["If-None-Match"] = etag
            req = urllib.request.Request(url, headers=req_headers, method="GET")
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if resp.status == 304:
                        with self._lock:
                            self._backoff_s = 1.5
                            self._next_retry_at = 0.0
                            cur = dict(self._current) if self._current else None
                        return cur, "live" if cur else "offline"
                    raw_bytes = resp.read()
                    enc = str(resp.headers.get("Content-Encoding") or "").lower()
                    if "gzip" in enc or raw_bytes[:2] == b"\x1f\x8b":
                        raw_bytes = gzip.decompress(raw_bytes)
                    raw = json.loads(raw_bytes.decode("utf-8"))
                    new_etag = resp.headers.get("ETag")
            except urllib.error.HTTPError as he:
                if he.code == 304:
                    with self._lock:
                        self._backoff_s = 1.5
                        self._next_retry_at = 0.0
                        cur = dict(self._current) if self._current else None
                    return cur, "live" if cur else "offline"
                raise

            if not isinstance(raw, dict) or raw.get("schema_version") != SCHEMA_VERSION:
                return self.read_cached(host_id)
            with self._lock:
                if self._current and self._current.get("host_id") == raw.get("host_id"):
                    if int(raw.get("seq") or 0) < int(self._current.get("seq") or 0):
                        return dict(self._current), "live"
                raw["connection_state"] = "live"
                self._current = raw
                self._etag = new_etag or f'"v1-{raw.get("host_id")}-{self.profile}-{raw.get("seq")}"'
                self._backoff_s = 1.5
                self._next_retry_at = 0.0
            self._save_cached(raw, self._etag)
            return dict(raw), "live"
        except Exception:
            with self._lock:
                jitter = random.uniform(0.05, 0.45)
                self._next_retry_at = time.monotonic() + min(30.0, self._backoff_s) + jitter
                self._backoff_s = min(30.0, self._backoff_s * 1.8)
                cur = dict(self._current) if self._current else None
            return cur, self.resolve_state(cur, failed=True)
        finally:
            with self._lock:
                self._in_flight = False

    def apply_delta_packet(self, pkt):
        """Aplica un delta RFC 7396 de forma idempotente; devuelve True si requiere resync."""
        if not isinstance(pkt, dict) or pkt.get("schema_version") != SCHEMA_VERSION:
            return True
        with self._lock:
            cur = self._current
            if cur is None or pkt.get("host_id") != cur.get("host_id"):
                return True
            seq = int(pkt.get("seq") or 0)
            cur_seq = int(cur.get("seq") or 0)
            if seq <= cur_seq:
                return False  # idempotente: descartado
            if int(pkt.get("base_seq") or -1) != cur_seq:
                return True  # hueco: forzar snapshot
            merged = _apply_merge_patch(cur, pkt.get("delta") or {})
            merged["seq"] = seq
            merged["timestamp_utc"] = pkt.get("timestamp_utc") or cur.get("timestamp_utc")
            merged["ttl_ms"] = pkt.get("ttl_ms") or cur.get("ttl_ms")
            merged["connection_state"] = "live"
            self._current = merged
            self._etag = f'"v1-{merged.get("host_id")}-{self.profile}-{seq}"'
        self._save_cached(merged, self._etag)
        return False
