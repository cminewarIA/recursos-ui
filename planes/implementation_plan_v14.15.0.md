# Plan de Implementación — Recursos Cockpit v14.15.0 (Ubuntu v2.8.0 · Android v2.8.0)

## Objetivo
Permitir que las aplicaciones 100 % nativas (**Ubuntu GTK 4** y **Android / Android TV Jetpack Compose**) capturen sus propios logs internos, salida de ejecución/logcat y crashes previos, los envíen de forma automática y bajo demanda al servidor (**Zero-Trust**, con sanitización de secretos) hacia `recursos_history.db`, y cuenten con su propio sub-apartado enlazable (`/sistema/logs-nativos`) en Web, Ubuntu y Android/TV.

## Implementación por Capas
1. **Internacionalización y Versionado Desacoplado**:
   - `./VERSION = 14.15.0`, `./UBUNTU_VERSION = 2.8.0`, `./ANDROID_VERSION = 2.8.0`.
   - Añadidas 27 claves (`more.subtabs.native_logs` y `native_logs.*`) a [`i18n/dictionary.csv`](../i18n/dictionary.csv) en los 31 idiomas oficiales.
2. **Backend SQLite WAL + API REST ([server.py](../server.py))**:
   - Tabla `native_client_logs` e índices por timestamp, plataforma y `device_id` en `recursos_history.db` (retención máxima 7 días / 25 000 filas).
   - Funciones `ingest_native_client_logs()`, `query_native_client_logs()` y `clear_native_client_logs()` con sanitización mediante `redact_service_console_secrets()`.
   - Endpoints Zero-Trust: `GET /api/native-logs`, `POST /api/native-logs/ingest`, `DELETE /api/native-logs` (y alias `/api/system/native-logs`), excluidos de `log_message()` para evitar bucles en consola.
   - Rutas SPA registradas en `VALID_WEB_PREFIXES` (`/logs-nativos`, `/native-logs`, `/client-logs`, `/app-logs`).
3. **Web y Manual ([src/](../src/), [static/manual.html](../static/manual.html), [docs/index.html](../docs/index.html))**:
   - Nuevo componente `NativeClientLogsView` con KPIs clicables por plataforma (`Todas`, `Ubuntu`, `Android`, `Android TV`), selector de dispositivo, ventana (`1h`/`6h`/`24h`/`7d`), nivel (`ALL`/`DEBUG`/`INFO`/`WARN`/`ERROR`), búsqueda, streaming incremental cada 3 s, copia, exportación `.log` y borrado confirmado.
   - Subpestaña dedicada en `MoreView` (`native-logs`), enlace profundo `/sistema/logs-nativos` en `formatters.ts`, acceso rápido en `GlobalSearchModal.tsx` y documentación REST en ambos manuales interactivos.
4. **Ubuntu Nativo GTK 4 + Libadwaita ([desktop_app/](../desktop_app/))**:
   - `NativeClientLogBuffer`, `log_native_event()` e `install_native_log_capture()` en `native_core.py` (tee stdout/stderr sin recursión, `logging.Handler`, `sys.excepthook`/`threading.excepthook` con archivo `last_crash.log`, archivo rotado en `~/.cache/recursos-cockpit/ubuntu_client.log` e hilo de subida periódica + `flush_native_logs_now()`).
   - Subpestaña `native-logs` en `SystemView` (`native_views.py`) con botón *Subir logs ahora*, filtros por plataforma/ventana/nivel/texto, limpieza confirmada y acceso rápido en `recursos_app.py`.
5. **Android / Android TV Jetpack Compose ([android_app/](../android_app/))**:
   - `NativeLogUploader.kt`: buffer circular, manejador de crashes `last_crash.log`, captura incremental de `logcat` del propio PID (`--pid`), redacción local y `flushNow()` al conectar y cada 15 s en `MainActivity.kt`.
   - Subpestaña `native-logs` amigable para D-Pad en `NativeProgramsSystemViews.kt` y acceso directo en `CockpitDashboard.kt`.
