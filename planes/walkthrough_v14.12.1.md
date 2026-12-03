# Verificación y Registro de Depuración Integral (v14.12.1 · Nativo v2.5.1)

## Versiones Publicadas
- **Servidor / Web React / Manual (`./VERSION`)**: `14.12.1`
- **Cliente Nativo Ubuntu GTK 4 (`./UBUNTU_VERSION`)**: `2.5.1`
- **Cliente Nativo Android / Android TV (`./ANDROID_VERSION`)**: `2.5.1`

## Resumen de Correcciones Realizadas

### 1. Backend (`server.py`), Internacionalización (`i18n_catalog.py`), Packaging y CI
- **Seguridad Zero-Trust y HTTP**:
  - Restringido el acceso (`403 Forbidden`) a `/api/maps/config`, `/api/maps/tile/*`, `/visipics.rdp`, `/visipics_externo.rdp`, `/Asus_Router_CA.crt`, `/download/recursos-cockpit.*` y al parámetro `refresh=1` de `/api/dictionary` e `/i18n/dictionary.csv` cuando `!auth["is_trusted"]`.
  - Validación estricta de extensiones web seguras, rechazo de dotfiles y verificación `os.path.realpath` en `/assets/*` (bloqueo de `/assets/index.html` y traversal).
  - Retirado `"i18n_catalog.py"` de `ALLOWED_WEB_SYNC_FILES`.
  - Validación RFC de hostnames en `resolve_request_domain()` (prevención de inyección CSP por `X-Forwarded-Host`).
  - Prioridad de `X-Forwarded-For` (*rightmost-untrusted*) sobre cabeceras proxy simples en `get_client_ip()`.
  - `do_HEAD` implementado mediante `_HeadNoBodyWfile` + retorno temprano tras `end_headers()` para omitir cuerpo en streaming/descargas.
  - Validación SSDP `Location` frente a `gw_ip`, validación estricta de `jail` y filtrado de IPv4/IPv6 privados o link-local en Fail2ban, parseo seguro de `entry_id` en `/api/net/speedtest/history/clear`, validación de `type`/`target` en `/api/service/action` y puerto `-p` + `shlex.quote` en `send_wol_magic_packet()`.
- **Concurrencia, Fugas y Procesos**:
  - Añadidos `HISTORY_LOCK` (`get_history_snapshot()`), `TELEGRAM_STORAGE_LOCK` + escrituras atómicas `0o600` (sin auto-registro de primer admin si falla la lectura de whitelist), `RECENT_HTTP_CLIENTS_LOCK` (acotado a 512), `_DEB_BUILD_LOCK`, `_DEX_CTRL_LOCK`, copias seguras bajo `SECURITY_LOCK`/`ROUTER_CREDS_LOCK`/`VERSION_LOCK`.
  - Cierre garantizado de descriptores en Speedtest (`proc.stdout`/`stderr`, `proc.wait`), conteo de subida en Speedtest solo con `status_code < 400`, cierre en `uevent`, limpieza mDNS/Zeroconf en `finally` de `run_server()`, `shutil.which("npm")`, caché thread-safe + cierre `he.close()` en `i18n_catalog.py`.
- **Packaging y GitHub Actions**:
  - `packaging/build_deb.sh`: uso de `mktemp -d` + `trap EXIT` y preservación de sumas `.apk` + `.deb` en `SHA256SUMS.txt`.
  - `packaging/debian/postinst`: validación de 15 tablas incluyendo `videoface_group_clusters` y `service_console_logs` con `finally: ro_conn.close()`.
  - `.github/workflows/build-deb.yml`: `fetch-depth: 0` y diff `before..sha`.
- *Aviso conservado*: `_DEFAULT_SECONDARY_KEY_HASH` se mantuvo en `server.py` sin borrar para no provocar bloqueo WAN mientras `system-dashboard.service` no defina `RECURSOS_ADMIN_SECRET_HASH`.

### 2. Frontend Web React (`src/`)
- Alineado `POST /api/system/logs/ai-simplify` (`{ faults, lang }`, `ok`, `insights`/`history`) en `telemetry.ts`, `OverviewView.tsx` y `MoreView.tsx` con narrowing TypeScript para `failed_units`.
- Evitada invocación de `onVersionChange` dentro del updater `setVersionInfo` y limpios timers pendientes en `MoreView.tsx`.
- Garantizado `setIsSyncingThemes(false)` en `finally` de `syncThemesFromGitHub` (`src/themes/index.tsx`).
- Limpieza de mapa Leaflet al desmontar, limpieza de `redrawTimerRef`, centro global neutro `[20, 0]` y uso de hostname dinámico sin literales en `NetworkSecurityView.tsx`.
- Reseteo de `AuthThumb`, `loadSeqRef` en modal y `AuthVideoPlayer` con fallback autenticado `blob:` en `VideoFacePanel.tsx`.
- `AbortController` + pausa por pestaña oculta en `ServiceConsoleView.tsx`, guardia de concurrencia/secuencia en `App.tsx`, y retirada de instancias duplicadas de `<VideoFacePanel />` en `AppsMediaView.tsx`.

### 3. Cliente Nativo Ubuntu GTK 4 (`desktop_app/`)
- `native_core.py`: `threading.RLock` sobre `_save_config()` y estado de conexión, URL de speedtest local corregida (`?bytes=...`) y retirada de definiciones duplicadas de `api_get_bytes`/`api_download_to_temp`.
- `native_charts.py`: limpieza de controlador previo en `set_on_expand`.
- `native_views.py` y `recursos_app.py`: claves `io_read_bps`/`io_write_bps`/`io_total_bps`, `vram_mb`, `dl_info_speed`/`up_info_speed`, `packet_loss_pct`; limpieza de `.mp4` temporal en cierre temprano de diálogo; cancelación de `_speedtest_poll_id` y `_console_timer_id` al cambiar de página (`set_page_active`); `right_unit="%"` en inspector de disco; comprobación de límites en `Gtk.DropDown`; limpieza de rama muerta.

### 4. Cliente Nativo Android / Android TV (`android_app/`)
- `ApkSessionInstaller.kt` + `AndroidManifest.xml`: receiver explícito `ApkInstallStatusReceiver` requerido para `PendingIntent.FLAG_MUTABLE` en `targetSdk = 34`.
- `DiscoveryManager.kt`: eliminadas referencias a `servidor.local` y desregistro garantizado de `ServiceInfoCallback` en `finally`.
- `ApiService.kt`: `/api/version` + `?bytes=...` en `runLocalSpeedtest`, `client.newBuilder()` en `downloadApkToCache`, manejo de 403 con cuerpo vacío y retirada de método `fetchEntityHistory` sin uso.
- `NativeVideoFaceViews.kt`: `LruCache` de 24 MB con `inSampleSize` en `VideoFaceAuthImage` y `onRelease` en `VideoView`.
- Contratos REST exactos en `NativeProgramsSystemViews.kt` (`/api/service/action`, `/api/version`, `/api/system/auto-update`, `/api/system/update`, `/api/auth/*`, `/api/telegram_bot/*` con `notify_network_changes`), `NativeNetworkViews.kt` (`/api/network/router-credentials`, `DELETE /api/net/speedtest/history?id=...`, `lng`, `total_queries_24h`, `net_wan_*`/`net_*`), `NativeDialogs.kt` (`/api/network/devices-db`, `&before_ts=`, `epoch_ts`, `series.targets`), `NativeOverviewEquipmentViews.kt` (inspector GPU por submodo), `NativeViews.kt` (`success != false`), foco D-Pad único y parámetros `I18nDictionary.t`.

## Validaciones Ejecutadas
| Comprobación | Resultado |
| :--- | :--- |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | ✅ Exit 0 |
| `npm run build` | ✅ Exit 0 (`1.15s`) |
| `python3 -m py_compile server.py i18n_catalog.py desktop_app/*.py` | ✅ Exit 0 |
| `bash -n packaging/*.sh packaging/debian/postinst` | ✅ Exit 0 |
| Integridad `i18n/dictionary.csv` | ✅ 1352 filas, 33 columnas uniformes, 1351 claves únicas |
| `bash packaging/build_deb.sh` + `apt-get install` | ✅ `recursos-cockpit_2.5.1_amd64.deb` firmado e instalado |
| `bash packaging/build_apk.sh` | ✅ `recursos-cockpit_2.5.1.apk` compilada (`assembleRelease` + `lintVitalRelease`) |
| Sincronización GitHub + Producción + HTTP en vivo | ✅ Registrada tras despliegue |
