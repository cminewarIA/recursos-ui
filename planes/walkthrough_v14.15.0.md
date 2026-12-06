# Walkthrough y Verificación — Recursos Cockpit v14.15.0 (Ubuntu v2.8.0 · Android v2.8.0)

## Cambios Implementados

### 1. Backend SQLite WAL y Endpoints Zero-Trust ([server.py](../server.py))
- Tabla `native_client_logs` en `recursos_history.db` con índices por timestamp, plataforma (`ubuntu`, `android`, `android_tv`) y `device_id`, retención máxima de **7 días** / **25 000 filas** y sanitización mediante `redact_service_console_secrets()`.
- Funciones `ingest_native_client_logs()`, `query_native_client_logs()` y `clear_native_client_logs()`.
- Endpoints protegidos por Zero-Trust (`403` si `!is_trusted`): `GET /api/native-logs`, `POST /api/native-logs/ingest`, `DELETE /api/native-logs` y alias `/api/system/native-logs`.
- Rutas SPA amigables registradas en `VALID_WEB_PREFIXES`: `/logs-nativos`, `/native-logs`, `/client-logs`, `/app-logs`.

### 2. Web y Manual Interactivo
- Componente [NativeClientLogsView.tsx](../src/components/NativeClientLogsView.tsx) con KPIs clicables por plataforma (`Todas`, `Ubuntu`, `Android`, `Android TV`), selector de dispositivo, ventana (`1h`/`6h`/`24h`/`7d`), filtro por nivel (`ALL`/`DEBUG`/`INFO`/`WARN`/`ERROR`), búsqueda en vivo, streaming incremental cada 3 s, copia, exportación `.log` y limpieza con confirmación.
- Integrado como sub-apartado independiente `/sistema/logs-nativos` en [MoreView.tsx](../src/components/MoreView.tsx), [formatters.ts](../src/utils/formatters.ts), [GlobalSearchModal.tsx](../src/components/GlobalSearchModal.tsx) y el explorador API REST de [manual.html](../static/manual.html) / [docs/index.html](../docs/index.html).

### 3. Apps Nativas (Ubuntu GTK 4 v2.8.0 y Android/TV Material 3 v2.8.0)
- **Ubuntu ([native_core.py](../desktop_app/native_core.py), [recursos_app.py](../desktop_app/recursos_app.py), [native_views.py](../desktop_app/native_views.py))**:
  - `NativeClientLogBuffer` captura stdout/stderr (tee no recursivo), logging de Python y excepciones no capturadas (`last_crash.log`) con respaldo rotado local, subida automática en segundo plano cada 12 s / al conectar / al cerrar y botón manual *Subir logs ahora* en la subpestaña `native-logs` de `SystemView`.
- **Android / Android TV ([NativeLogUploader.kt](../android_app/app/src/main/java/com/cminewar/recursoscockpit/data/NativeLogUploader.kt), [MainActivity.kt](../android_app/app/src/main/java/com/cminewar/recursoscockpit/MainActivity.kt), [NativeProgramsSystemViews.kt](../android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeProgramsSystemViews.kt), [CockpitDashboard.kt](../android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/CockpitDashboard.kt))**:
  - `NativeLogUploader` captura `logcat` incremental del propio PID (`--pid`), eventos internos y `last_crash.log`, con envío automático al conectar y cada 15 s en `Lifecycle.State.STARTED` + subpestaña `native-logs` enfocable por D-Pad con subida manual, filtros y borrado confirmado.

## Verificaciones Ejecutadas
| Comprobación | Resultado |
| :--- | :--- |
| Auditoría `i18n/dictionary.csv` (`src/`, `desktop_app/`, `android_app/`) | **OK** (`Cols=33`, `Rows=1357`, `BadCols=0`, `NonDefaultEmpties=0`, `MissingKeys=0`) |
| `python3 -m py_compile` (servidor, catálogos, Ubuntu nativo, packaging, scripts) | **OK** (exit 0) |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters && npm run build` | **OK** (`2095 modules transformed`, `4.48s`) |
| `bash packaging/build_deb.sh` + `apt-get install --reinstall ./dist/recursos-cockpit_2.8.0_amd64.deb` + `py_compile` instalado | **OK** (`Version: 2.8.0`, `install ok installed`) |
| `bash packaging/build_apk.sh` (`assembleRelease` + firma APK) | **OK** (`dist/recursos-cockpit_2.8.0.apk` en `1m 30s`) |
