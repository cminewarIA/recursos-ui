# Plan de Implementación v14.12.1 (Web/Backend) · v2.5.1 (Ubuntu/Android)

## Objetivo
Depurar de forma integral las cuatro capas del proyecto (`server.py` + `i18n_catalog.py` + `packaging/` + CI, frontend Web `src/`, cliente nativo Ubuntu GTK 4 `desktop_app/` y cliente nativo Android/TV `android_app/`), corrigiendo vulnerabilidades Zero-Trust, condiciones de carrera, fugas de memoria/descriptores, errores de contrato REST y avisos/problemas de UI sin introducir regresiones.

## Alcance de Versionado (`PATCH` — `GEMINI.md` §6.3)
- `./VERSION`: `14.12.0` -> `14.12.1`
- `./UBUNTU_VERSION`: `2.5.0` -> `2.5.1`
- `./ANDROID_VERSION`: `2.5.0` -> `2.5.1`
- Sin cambios de esquema destructivos sobre `recursos_history.db`.
- Nota explícita de seguridad: `_DEFAULT_SECONDARY_KEY_HASH` en `server.py` se mantiene temporalmente hasta confirmar migración a `RECURSOS_ADMIN_SECRET_HASH` en `systemd` para evitar bloqueo WAN.

## Fases de Trabajo
1. **i18n, Packaging y CI**:
   - `i18n_catalog.py`: caché de rutas OTA, bloqueo thread-safe de `_CSV_BYTES_CACHE` y cierre de handles (`he.close()`).
   - `packaging/build_deb.sh`: directorio temporal seguro con `mktemp -d` y preservación de sumas `.apk` en `SHA256SUMS.txt`.
   - `packaging/debian/postinst`: validación de 15 tablas incluyendo `videoface_group_clusters` y `service_console_logs`, con cierre garantizado `finally: ro_conn.close()`.
   - `.github/workflows/build-deb.yml`: `fetch-depth: 0` y diff `before..sha`.
2. **Backend (`server.py`)**:
   - Corrección de `get_client_ip`, sanitización `resolve_request_domain`, respuesta `do_HEAD` sin cuerpo.
   - Protección Zero-Trust en `/api/maps/*`, `/visipics*.rdp`, `/Asus_Router_CA.crt`, `/assets/*`, `/download/recursos-cockpit.deb` (`_DEB_BUILD_LOCK`) y `?refresh=1`; retirada de `i18n_catalog.py` de `ALLOWED_WEB_SYNC_FILES`.
   - Bloqueo y escrituras atómicas en Telegram (`tg_config`/`tg_whitelist`), `RECENT_HTTP_CLIENTS_LOCK`, copias seguras de `HISTORY` y `SECURITY_CACHE`, `ROUTER_CREDS_LOCK` + puerto SSH `-p` en WoL, validación SSDP, limpieza de procesos/pipes en Speedtest y mDNS, validación de parámetros en Fail2ban, `/api/service/action` e `int(entry_id)`, creación `0o600` y `VERSION_LOCK`.
3. **Frontend Web (`src/`)**:
   - Alinear contrato `POST /api/system/logs/ai-simplify` en `OverviewView.tsx`, `MoreView.tsx` y `telemetry.ts`.
   - Garantizar limpieza de estado en `syncThemesFromGitHub` (`themes/index.tsx`), timers y mapa Leaflet en `NetworkSecurityView.tsx` (eliminando coordenadas/host fijos).
   - Corregir `VideoFacePanel.tsx` (`AuthThumb` reset, secuencia en modal y fallback autenticado para `<video>`).
   - Añadir cancelación `AbortController` + pausa en pestaña oculta en `ServiceConsoleView.tsx`, guardia de secuencia en `App.tsx`, eliminación de instancias duplicadas de `<VideoFacePanel />` en `AppsMediaView.tsx`, y limpieza de estado/timers en `MoreView.tsx`.
4. **Cliente Nativo Ubuntu (`desktop_app/`)**:
   - Proteger `_save_config()` y estado de conexión bajo `self.lock` en `native_core.py`, eliminando definiciones duplicadas.
   - Corregir claves de telemetría (`io_read_bps`/`io_write_bps`/`io_total_bps`, `vram_mb`, `dl_info_speed`/`up_info_speed`, `packet_loss_pct`), limpieza de `.mp4` temporal en `_play_video`, cancelación de `_speedtest_poll_id`, pausa de `_console_timer_id` vía `set_page_active`, `right_unit="%"` en inspector de disco, comprobación de límites en `Gtk.DropDown`, limpieza de rama muerta y `set_on_expand`.
5. **Cliente Nativo Android/TV (`android_app/`)**:
   - `ApkSessionInstaller.kt` + `AndroidManifest.xml`: receiver explícito con `ComponentName` para `targetSdk = 34`.
   - Contratos REST exactos en `NativeProgramsSystemViews.kt`, `NativeNetworkViews.kt`, `NativeDialogs.kt`, `ApiService.kt`, `NativeViews.kt` y `NativeOverviewEquipmentViews.kt`.
   - Limpieza de descubrimiento mDNS en `DiscoveryManager.kt`, caché LRU 24 MB + `onRelease` en `NativeVideoFaceViews.kt`, foco único D-Pad y parámetros i18n en `CockpitDashboard.kt` y `NativeCharts.kt`.
6. **Verificación, Documentación y Sincronización**:
   - `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`, `npm run build`, `python3 -m py_compile`, `bash -n`, validación CSV, `build_deb.sh` + instalación `.deb`, `build_apk.sh`.
   - Actualizar `README.md`, registrar `planes/walkthrough_v14.12.1.md`, publicar en `origin/main` y actualizar `/home/servidor/servicios/dashboard` verificando HTTP en vivo.
