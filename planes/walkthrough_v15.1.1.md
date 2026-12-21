# Walkthrough — v15.1.1 / Ubuntu 3.1.1 / Android 3.1.1

Depuración y estabilización integral de extremo a extremo sobre el servidor, la interfaz web, el manual interactivo, el cliente nativo de Ubuntu (GTK 4 + Libadwaita + Yaru), el cliente nativo de Android/TV (Kotlin + Jetpack Compose) y el widget adaptativo.

## Versiones desacopladas
- Servidor / Web (`./VERSION`): **`15.1.1`**
- Cliente nativo Ubuntu (`./UBUNTU_VERSION`): **`3.1.1`**
- Cliente nativo Android / Android TV (`./ANDROID_VERSION`): **`3.1.1`**

## Incidencia crítica detectada y resuelta durante la verificación
1. **Truncamiento externo de `server.py` (0 bytes en `Dec 21 00:34`)**:
   - El archivo `server.py` volvió a quedar en 0 bytes tras el checkpoint (3.ª ocurrencia por pestaña abierta en editor).
   - Se restauró desde `HEAD` (`413c6ec`) y se reaplicaron de forma exacta los 3 lotes de `edit_file` de `v15.1.1` registrados en la transcripción (`1,226,115` bytes / `27,418` líneas, coincidencia exacta al byte).
2. **Bug de indentación en `_series_points()` de `server.py`**:
   - La prueba en vivo de `GET /api/v1/telemetry/snapshot?bucket_profile=full` detectó `series_lens` vacío (`0`) cuando existía `epoch_ts`.
   - Causa: el bloque `if ts_list is not None: ... out.append(...)` había quedado fuera del bucle `for`.
   - Corregido en `server.py` (líneas 194–201), redesplegado y verificado con **60 puntos reales** con timestamps epoch para `cpu`, `ram`, `lan` (en `bps`) y `gpu`.

## Resumen de correcciones aplicadas

### 1. Backend, i18n, empaquetado y CI
- `server.py`:
  - `import tempfile` global (corrige `NameError` en `_save_dubbing_subtitles_fast` y `save_translation` y bloqueo en `DUBBING_BATCH_LOCK`).
  - `execute_dubbing_action`: `try/finally` liberando `DUBBING_BATCH_LOCK`, limpieza de subproceso (`kill` + `communicate`) en `TimeoutExpired`, uso de `sudo -n systemctl`.
  - `_get_videoface_suggestions_by_group()`: patrón **single-flight + stale-while-revalidate** usando firma SQLite `(pending_groups, promoted_count)` en lugar de `db_mtime` (elimina estampida de CPU y timeouts en `/api/videoface/status`).
  - Zero-Trust / mTLS: respaldo `_TRUSTED_DEVICES_LAST_GOOD`, throttling de escritura `last_seen` (60 s), bloqueo de autorrehabilitación de dispositivos LAN revocados, revalidación TOCTOU en `issue_mtls_client_cert_p12()`, `_is_trusted_proxy_ip()` limitado a loopback y `RECURSOS_TRUSTED_PROXY_IPS`.
  - Contrato canónico `v1.0`: `metrics.lan.series` usa `net_lan_rx` (fallback `net_wan_rx`) convertido de **MiB/s → bps**; `_series_points()` usa `epoch_ts` con paso `HISTORY_BUCKET_SECONDS` (corregida indentación en bucle); detección dinámica de NIC desde `interfaces_list`/`interfaces`; único `time.time()` para `timestamp_utc`; manejo seguro de `0.0` sin `or`; SSE `/api/v1/telemetry/stream` lee `Last-Event-ID`, limita concurrencia con `_SSE_SEMAPHORE = BoundedSemaphore(24)` y cierra limpiamente ante `BrokenPipeError`; `log_message` omite ruido de `/api/v1/telemetry/`.
  - Varios: manejo limpio de `BrokenPipeError` sin doble cabecera ni logs 500; eliminación de `.json` en `/assets/*` públicos; `speedtest-cli` con `subprocess.run(..., timeout=50.0)`; `gzip.compress` fuera de `METRICS_LOCK`; eliminación de `MAC_RATE_CACHE` y `start_background_themes_ota_sync()`; `/themes/*` ya no se intercepta antes del router SPA.
- `i18n/dictionary.csv`: añadidas `common.cancel`, `common.close` y `native_android.quick_actions` (`1,505` filas de datos / `1,506` líneas totales, `33` columnas, `0` duplicados, sin doble CRLF).
- `i18n_catalog.py`: `import urllib.parse` explícito y temporal por PID.
- `packaging/build_deb.sh`: `set -euo pipefail`, descripción GTK 4 actualizada y guarda contra keyring GPG vacío.
- `packaging/install_tv_apk.sh`: coincidencia exacta de `$VERSION` al seleccionar APK de release.
- `.github/workflows/build-deb.yml`: listado explícito `recursos-cockpit_*.deb recursos-cockpit_*.apk` para evitar symlinks duplicados en `SHA256SUMS.txt`.
- Eliminado `scripts/build_theme_pack.py` huérfano.

### 2. Web y Manual
- `src/components/AppTopBar.tsx`: 10 claves i18n corregidas y soporte `dex` en Ubuntu nativo.
- `src/index.css`: `@supports (color: light-dark(...))` acotado a modo sistema con `--accent-ink` y `--shadow-menu`; clases estructurales restauradas sobre tokens `v15.0.0`; 9 clases huérfanas eliminadas.
- `src/components/LoginModal.tsx`: contraste claro/oscuro corregido.
- `src/sync/telemetrySync.ts`: sin parpadeo `OFFLINE` en rotación SSE (`sseFailures >= 2`), pausa/reanudación con `visibilitychange`, polling condicional 3 s de respaldo.
- `src/App.tsx`: limpieza de `didRegisterCertifiedRef.current` al desmontar efecto.
- `src/components/OverviewView.tsx`: ruta corregida `onNavigate('mas', 'console')`.
- `src/components/GlobalSearchModal.tsx`: límite superior seguro en `selectedIndex`.
- `src/components/VideoFacePanel.tsx`: fallback a `suggested_person` si `suggested_candidates` está vacío.
- `static/manual.html` y `docs/index.html`: `const isFileProto` movido antes de su uso (evita TDZ), migrado a `recursos_color_scheme`, `navigator.languages`, `prefers-color-scheme` y `languagechange`; eliminadas menciones heredadas a `./themes/*.json`.

### 3. Cliente nativo Ubuntu (GTK 4 + Libadwaita + Yaru)
- `desktop_app/recursos_app.py`: corregido `self.conn._headers()` → `self.conn._build_auth_headers()`, `try/except` en worker `_poll_metrics_once`, eliminados métodos/estados heredados de temas/apariencia y mención de idioma OTA.
- `desktop_app/native_theme.py` y `desktop_app/native_charts.py`: `get_active_cairo_palette()` devuelve tuplas RGB `(r,g,b)` en float para todas las claves semánticas; `_as_rgb_tuple()` defensivo evita `TypeError` en hover.
- `desktop_app/telemetry_sync.py` y `desktop_app/native_core.py`: descompresión `gzip` en respuestas.
- `desktop_app/native_views.py`: `import shutil, subprocess`, `pk12util` en `_run_bg()`, eliminadas utilidades de idioma sin uso, corregidos `ImmichPersonAutocompleteBox.set_value()`, desempaquetado 2-tupla y guarda `self._closed` en `VideoDubbingDialog`, y doble render en `_fill_vf_suggested()`.

### 4. Cliente nativo Android / Android TV y Widget
- `theme/Theme.kt`: tokens M3 completos en esquemas One UI y Material 3 (elimina tintes morados por defecto) y detección DeX reactiva a `LocalConfiguration.current`.
- `data/TelemetrySyncRepository.kt`: `resolveState()` en `304` con `maxOf(parsedTsMs, savedAtEpochMs)`, `exceedsWidgetDelta()` ampliado (red bps, temperatura ≥ 2 °C, latencia ≥ 10 ms), `hostId` codificado en URL.
- `widget/WidgetSyncCoordinator.kt`: seguimiento de `lastRenderedWidgetV1` para evitar deriva gradual.
- `widget/RecursosAdaptiveWidgetProvider.kt` + `res/values*/colors.xml`: migrado a `DesignSystemDetector` (One UI AMOLED vs M3 neutral).
- `ui/CockpitDashboard.kt`: `ModalBottomSheet` real para `showQuickActionsSheet`, `BackHandler` actualizado, badge `designLang.displayName`.
- `i18n/I18nDictionary.kt`: añadido `resolveSystemLanguage(ctx)`.
- `ui/NativeProgramsSystemViews.kt`, `ui/NativeDubbingViews.kt`, `ui/NativeVideoFaceViews.kt`, `data/ApiService.kt`, `MainActivity.kt`: warnings limpiados, debounce de 350 ms en `nlogQuery`, bucle de subtítulos solo en reproducción, colores semánticos desde paleta, `per_page=30` en releases y `isDarkTheme` sin sobreescritura obsoleta.

## Verificación real ejecutada

### Compilación y empaquetado
- `npm run build`: **OK** (previamente ejecutado en esta ronda, `dist/` actualizado).
- `bash ./packaging/build_deb.sh` + `sudo dpkg -i dist/recursos-cockpit_3.1.1_amd64.deb`: **OK** (`5.4M`, firmado GPG).
- `bash ./packaging/build_apk.sh`: **OK** (`BUILD SUCCESSFUL in 26s`, `14M`, firmado GPG).
- Checksums en `dist/SHA256SUMS.txt`:
  - `1e26c4a71b04d3d13da96a905562e8dc8a40478885798dffbe10621f0bbc7bf3  recursos-cockpit_3.1.1_amd64.deb`
  - `fe68755ce1267b373066f5b99fd1111baa69dc98ad0fdb83150edda23a0b7e8d  recursos-cockpit_3.1.1.apk`
- `python3 -m py_compile server.py` + `ast.parse("server.py")`: **OK** (`625` sentencias de nivel superior).
- Zero-Hardcoding (`grep -rn '/home/servidor' src/ desktop_app/ android_app/app/src/ server.py i18n_catalog.py static/manual.html docs/index.html`): **0 coincidencias**.

### Pruebas en vivo (`http://127.0.0.1:8085`)
- `system-dashboard.service`: **`active`**, `12` hilos, **`CLOSE-WAIT: 0`**, RSS `183 MB`.
- `GET /api/version`: **HTTP 200** (`48.7 ms`) → `version=15.1.1`, `ubuntu=3.1.1`, `android=3.1.1`, `installed_deb=3.1.1`.
- `POST /api/auth/unlock`: **HTTP 200** (claves `certificate_serial`, `device_id`, `success`, `token`).
- `GET /api/videoface/status`:
  - Primer calentamiento: **HTTP 200** (`7561.9 ms`, `suggestion_meta`: `75` personas, `11515` embeddings, `111` grupos con sugerencia, `61` de alta confianza).
  - **5 peticiones concurrentes**: **todas HTTP 200** entre **`319.6 ms` y `345.3 ms`** (sin estampida ni timeouts).
- `GET /api/dubbing/status`: **HTTP 200** (`204.5 ms`).
- `GET /api/v1/telemetry/snapshot?bucket_profile=full` (tras corregir `_series_points`):
  - **HTTP 200**, `schema_version=1.0`, `seq=3`, `etag="v1-host-3124a866319a-full-3"`.
  - `lan`: `iface='enp7s0'`, `unit='bps'`, `rx_bps=328236`.
  - `series_lens`: `cpu=60`, `ram=60`, `lan=60`, `gpu=60`, `disk=0` con timestamps epoch reales (`1797855103.45` → `1797855398.15`).
  - `If-None-Match` con el mismo ETag: **HTTP 304 Not Modified**.
- `GET /api/v1/telemetry/stream` con `Last-Event-ID`: **HTTP 200**, emitiendo eventos `event: delta` con `base_seq: 1`, `seq: 2`.
- Guardas HTTP: `/assets/nonexistent.json` → **403**, `/manual` → **200**, `/red/testdevelocidad` → **200**.

### Verificación nativa Ubuntu GTK 4 (`/usr/lib/recursos-cockpit`)
- `native_theme.get_active_cairo_palette()`: todas las claves semánticas (`accent`, `border`, `canvas`, `critical`, `danger`, `fg`, `info`, `muted`, `nominal`, `ok`, `secondary`, `surface`, `surface_subtle`, `text_primary`, `text_secondary`, `thermal`, `warn`, `warning`) son tuplas de 3 floats.
- `native_charts._semantic_rgb("surface", True)` → `(0.1647..., 0.1647..., 0.1647...)` sin `TypeError`.
- `ServerConnectionManager._build_auth_headers()`: presente y invocable.
- `TelemetrySyncClient.fetch_snapshot("http://127.0.0.1:8085", force=True)`: respuesta válida (tupla).

### Integridad de i18n (`i18n/dictionary.csv`)
- `1,505` filas de datos (`1,506` con cabecera), `33` columnas, `0` duplicados, sin doble CRLF.
- Referencias comprobadas:
  - Web (`src/`): `1,065` refs, **`0` faltantes**.
  - Ubuntu (`desktop_app/`): `295` refs, **`0` faltantes**.
  - Android (`android_app/app/src/main/java/`): `108` refs, **`0` faltantes**.

## Elementos menores diferidos (no bloqueantes)
- `VideoDubbingPanel.tsx`: `AbortController` en `handleVideoError`.
- `NativeDubbingViews.kt`: pausa explícita en `ON_PAUSE`.
- `NativeOverviewEquipmentViews.kt` / `NativeNetworkViews.kt`: `livePrimary` / `liveSecondary` en `ChartInspectorRequest`.
- `NativeProgramsSystemViews.kt`: `EXTRA_IS_SENSITIVE` al copiar `.p12` al portapapeles.
- `desktop_app/native_views.py`: guarda `self._closed` en `_tick_subtitle` y `_stop_dex` asíncrono en `DexView`.
- `server.py`: `open()` sin `with` en líneas heredadas 148/11192/11194.
- `vite.config.ts`: endpoints heredados de temas en middleware dev.
- Clases Tailwind botánicas heredadas en vistas web secundarias.
