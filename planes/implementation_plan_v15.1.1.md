# Plan de Depuración Integral · Recursos Cockpit `v15.1.1` (Ubuntu `3.1.1` · Android `3.1.1`)

Consolidación de los hallazgos de la auditoría en vivo y de los 4 auditores profundos (**Backend/CI**, **Web/Manual**, **Ubuntu GTK 4** y **Android/Widget**):

## Fase 0 · i18n y restauración
- Restaurar `server.py` desde `HEAD` (`413c6ec`, 27 257 líneas).
- Añadir `common.cancel` y `common.close` en las 31 columnas de idioma de `i18n/dictionary.csv`.

## Fase 1 · Backend (`server.py`, `i18n_catalog.py`, `scripts/`, `packaging/`, `.github/workflows/`)
- `import tempfile` global, `try/finally` en `DUBBING_BATCH_LOCK`, `proc.kill()` tras `TimeoutExpired`, `sudo -n systemctl` en dubbing.
- Single-flight + stale-while-revalidate en `_get_videoface_suggestions_by_group()` (firma `(pending_groups, promoted_count)` en lugar de `db_mtime`) para eliminar estampida de CPU (130 %) y timeouts.
- Zero-Trust / mTLS: respaldo en memoria en `load_trusted_devices()`, throttling de `last_seen` (60 s), no auto-rehabilitar dispositivos LAN revocados, revalidar certificación dentro del segundo lock de `issue_mtls_client_cert_p12()`, proxy confiable estricto (loopback + env explícita).
- Contrato `/api/v1/telemetry/snapshot` y `/api/v1/telemetry/stream`: unidades `bps` en `lan.series`, `epoch_ts` reales, NIC real desde `interfaces_list`, `timestamp_utc` desde una única lectura `time.time()`, `Last-Event-ID`, `BoundedSemaphore(24)` y cierre limpio ante `BrokenPipeError`.
- Excluir `.json` en `/assets/*`, corregir `BrokenPipeError` (no loguear `500`), `subprocess.run` en `speedtest-cli`, liberar `METRICS_LOCK` antes de `gzip.compress`, limpiar código muerto de temas/stubs y `scripts/build_theme_pack.py`.
- `i18n_catalog.py` (`import urllib.parse`, temporales por PID), `packaging/build_deb.sh` (`set -euo pipefail`, validar keyring), `packaging/install_tv_apk.sh` (emparejar `$VERSION`), `.github/workflows/build-deb.yml` (checksums sin symlinks duplicados).

## Fase 2 · Web y Manual (`src/`, `static/manual.html`, `docs/index.html`, `vite.config.ts`)
- `AppTopBar.tsx`: sustituir 10 claves inexistentes por `hardware.*` y `network.subtabs.*`; añadir `dex` en Ubuntu nativo.
- `src/index.css`: corregir especificidad de `@supports (color: light-dark(...))`, restaurar clases estructurales en uso (mapa GeoIP, rejillas, gráficas, pestaña activa, botones, modales, logs) con la paleta neutra `v15.0.0`, y eliminar clases huérfanas.
- `LoginModal.tsx`: contraste correcto en claro/oscuro.
- `telemetrySync.ts`, `App.tsx`, `MoreView.tsx`, `OverviewView.tsx`, `VideoDubbingPanel.tsx`, `VideoFacePanel.tsx`, `GlobalSearchModal.tsx`, `scrollContain.ts`, `vite.config.ts`.
- `static/manual.html` y `docs/index.html`: corregir TDZ `isFileProto`, autodetección de idioma y esquema `recursos_color_scheme`, eliminar menciones legacy a `./themes/*.json`.

## Fase 3 · Ubuntu GTK 4 (`desktop_app/*.py`)
- `recursos_app.py`: `_headers()` → `_build_auth_headers()`, `try/except` en todos los hilos `_worker`, eliminar push/pull legacy a `/api/ui/appearance`, limpiar atributos/métodos muertos.
- `native_theme.py` y `native_charts.py`: devolver tuplas RGB float semánticas (`nominal`, `critical`, `warning`, `thermal`, `surface`, `fg`, `muted`, etc.) y conversión defensiva en Cairo.
- `native_views.py`: `import shutil, subprocess` + `pk12util` en fondo, corregir 2-tupla y fuga de timer/mp4 en `VideoDubbingDialog`, corregir `self.sug_frame` en `ImmichPersonAutocompleteBox.set_value`, `stop_dex_session` en fondo, guarda VTE `_cleaned_up`, eliminar doble render en `_fill_vf_suggested`, acotar `_vf_tex_cache`.
- `telemetry_sync.py` y `native_core.py`: descompresión `gzip` y limpieza de métodos legacy.

## Fase 4 · Android & Android TV (`android_app/app/src/`)
- `CockpitDashboard.kt`: `ModalBottomSheet` real para `showQuickActionsSheet` (con búsqueda global, actualizar ahora, cambiar servidor y sistema), `BackHandler`, badge dinámico `designLang.displayName`.
- Retirar llamadas/parámetros legacy de temas en `MainActivity.kt`, `CockpitDashboard.kt`, `NativeProgramsSystemViews.kt`, `ApiService.kt`, `SecurePreferences.kt`, `Models.kt` (eliminando los 10 warnings Kotlin).
- `Theme.kt`, `DesignSystem.kt`, `RecursosAdaptiveWidgetProvider.kt`, `res/values*/{colors,themes}.xml`: tokens M3 completos (cero morado default), detección DeX reactiva a `LocalConfiguration.current`, widget migrado a `DesignSystemDetector` y paleta neutra.
- `TelemetrySyncRepository.kt` y `WidgetSyncCoordinator.kt`: corregir `304 Not Modified` en `resolveState()`, ampliar `exceedsWidgetDelta()` (red/temp/latencia), evitar drift acumulativo comparando contra último snapshot renderizado, codificar `hostId`, evitar fetch descartado cada 3 s.
- `I18nDictionary.resolveSystemLocale(ctx)` para idioma IA, `ON_PAUSE` en `NativeDubbingViews.kt`, `per_page=30` en releases GitHub, `livePrimary`/`liveSecondary` en `ChartInspectorRequest`, debounce 350 ms en `nlogQuery`, `EXTRA_IS_SENSITIVE` en portapapeles `.p12`.
