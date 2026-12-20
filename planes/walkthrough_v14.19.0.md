# Walkthrough — Widget Adaptativo Android `v2.12.0` / Servidor `v14.19.0`

## 1. Cambios Verificados
- **Versiones desacopladas:** `VERSION` `14.19.0`, `ANDROID_VERSION` `2.12.0`, `UBUNTU_VERSION` `2.11.0`.
- **i18n (`i18n/dictionary.csv`):** `14` claves `widget.*` añadidas (`1.477` filas totales, `33` columnas exactas, `0` filas inválidas).
- **Proyección ligera `GET /api/metrics?scope=widget` (`server.py`):**
  - Verificado en vivo en `http://127.0.0.1:8085`: **`2.737` bytes** sin comprimir / **`1.232` bytes** con `gzip` (`HTTP 200`).
  - Incluye `scope: "widget"`, `captured_epoch_ms`, `system`, `cpu`, `gpu`, `ram`, `net` (`lan_latency_ms`, `wan_latency_ms`), `wifi_summary`, `history_net_unit: "MB/s"`, `history` (8 series capadas a `32` muestras), `auth_status` y `ui_appearance`.
  - No modifica ni contamina `_METRICS_SERIALIZED_CACHE` del `/api/metrics` completo (`keys=27`, `has_scope=False`, `hist_cpu_len=241`).
- **Widget adaptativo Android (`android_app/`):**
  - Dependencia `androidx.work:work-runtime-ktx:2.9.0`.
  - 6 layouts `RemoteViews` (`compact`, `medium`, `wide`, `expanded`, `max`, `preview`) con cifras tabulares (`tnum`), `autoSizeTextType="uniform"`, paleta WCAG AA/AAA clara/oscura y `contentDescription` accesible.
  - 8 clases en `com.cminewar.recursoscockpit.widget`: `WidgetTelemetrySnapshot`, `WidgetSizeBucket`, `SparklineBitmapCache` (`RGB_565` seguro para Binder `< 1 MB`), `WidgetSnapshotStore` + `WidgetRenderStateCache`, `WidgetPowerScheduler`, `WidgetSyncCoordinator`, `RecursosWidgetSyncWorker` y `RecursosAdaptiveWidgetProvider` (`RemoteViews(Map<SizeF, RemoteViews>)` API 31+ y fallback API 26–30).
  - Integrado en `ApiService.fetchWidgetMetrics()` (fallback automático a `/api/metrics`) y `MainActivity` (`onStart`/`onStop`, flujo compartido sin peticiones duplicadas y notificación de cambio de tema).

## 2. Compilación, Empaquetado y Firma
- `python3 -m py_compile server.py` → OK.
- `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` → OK.
- `npm run build` → OK (`1.18s`).
- `static/manual.html` === `docs/index.html` SHA-256: `6cd2736fc7bc6231a7c8631991ac336533de4f4f867ae14aae6db11fdf27382a`.
- `dist/recursos-cockpit_2.11.0_amd64.deb` (GPG `4CFC86D58E9146AE`) reinstalado; `static/index.html` coincide por SHA-256 entre repo y `.deb` (`a4fe54ece61ba060476565dc8bda92edca4a2085d372e10677ed9d3b5670d3bc`).
- `dist/recursos-cockpit_2.12.0.apk` (`14.316.933` bytes) compilada con `BUILD SUCCESSFUL in 1m 45s` (`lintVitalRelease` superado) y verificada con `apksigner verify --print-certs` (`CN=Recursos Cockpit`).
- `dist/SHA256SUMS.txt` y firma `SHA256SUMS.txt.asc` actualizados para `.deb` `2.11.0` y `.apk` `2.12.0`.

## 3. Despliegue en Vivo
- `system-dashboard.service`: `active`.
- `HTTP 200` verificado en `/api/version` (`14.19.0`, `ubuntu_version: 2.11.0`, `android_version: 2.12.0`), `/`, `/manual`, `/readme`, `/api/metrics?scope=widget` y `/api/metrics`.
