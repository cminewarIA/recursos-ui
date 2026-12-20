# Plan de Implementación — `v14.19.0` / Android `v2.12.0`

## Objetivo
Implementar el **widget adaptativo de telemetría** en `android_app/` (`com.cminewar.recursoscockpit.widget`) con eficiencia energética estricta, añadir la proyección ligera `GET /api/metrics?scope=widget` en `server.py`, ampliar `i18n/dictionary.csv`, compilar/firmar los paquetes (`.deb` y `.apk`), desplegar localmente y publicar en `origin/main`.

## Cambios Planificados
1. **Versiones e i18n:** `VERSION` → `14.19.0`, `ANDROID_VERSION` → `2.12.0` (`UBUNTU_VERSION` se mantiene en `2.11.0`); `14` claves `widget.*` en `i18n/dictionary.csv` (33 columnas exactas).
2. **Backend (`server.py`):** proyección `GET /api/metrics?scope=widget` bajo `METRICS_LOCK` sin tocar `_METRICS_SERIALIZED_CACHE`, con CPU/GPU/RAM/red, `lan_latency_ms`/`wan_latency_ms`, fuentes activas y últimas `32` muestras de `history` (`history_net_unit: "MB/s"`).
3. **Android XML y dependencias:** `androidx.work:work-runtime-ktx:2.9.0`, paleta WCAG AA/AAA clara/oscura, drawables, `xml/recursos_widget_info.xml` (`minWidth/minHeight/minResize = 40dp`, `maxResize = 560x480dp`), 6 layouts `RemoteViews` (`compact`, `medium`, `wide`, `expanded`, `max`, `preview`) y registro de `<receiver>` en `AndroidManifest.xml`.
4. **Android Kotlin (`widget/`):** `WidgetTelemetrySnapshot`, `WidgetSizeBucket`, `SparklineBitmapCache` (`RGB_565` seguro para Binder `< 1 MB`), `WidgetSnapshotStore` + `WidgetRenderStateCache`, `WidgetPowerScheduler` (pantalla ON/OFF, `PowerSaveMode`, `DataSaver`, `WorkManager` 30 min), `WidgetSyncCoordinator` (flujo compartido con `MainActivity` sin peticiones extra + backoff exponencial), `RecursosWidgetSyncWorker`, `RecursosAdaptiveWidgetProvider` (`RemoteViews(Map<SizeF, RemoteViews>)` en API 31+ y fallback API 26–30).
5. **Integración:** `ApiService.fetchWidgetMetrics()` (con fallback a `/api/metrics`) y hooks en `MainActivity` (`onStart`/`onStop`, muestras en vivo y cambios de tema).
6. **Build, empaquetado, despliegue y publicación:** `tsc` + `vite build`, paridad de `manual.html`/`docs/index.html`, `.deb` `2.11.0` reinstalado, `.apk` `2.12.0` firmada, reinicio de `system-dashboard.service`, pruebas HTTP en vivo y `git push origin main`.
