# Walkthrough de Verificación — v15.3.2 (Ubuntu v3.3.2 / Android v3.3.2)

## Resumen de Cambios Aplicados
1. **Backend (`server.py`)**:
   - Se incorporaron `_sanitize_json_numbers()` y `_safe_json_dumps()` (`allow_nan=False` con saneamiento automático ante `NaN`/`Infinity`) en `/api/metrics`, `/api/metrics?compact=widget`, `/api/metrics/history`, `/api/metrics/entity-history`, `/api/v1/telemetry/snapshot` y SSE `/api/v1/telemetry/stream`.
   - Se añadió respaldo puro en Pillow (`ImageOps.invert` + `ImageEnhance`) en `_render_dark_map_tile()` cuando `numpy` no está disponible.
2. **Web (`src/`)**:
   - `src/index.css`: rejillas fluidas `minmax(min(100%, Npx), 1fr)` en `.ui-summary-grid`, `.cockpit-cores-grid` y `.cockpit-device-meta-grid`; menús desplegables acotados al viewport (`max-width`, `max-height`, `overflow-y: auto`) con `.ui-dropdown-panel-end`; altura mínima adaptada en `.cockpit-map-box` y `.cockpit-manual-frame`; restauración de clases de botón/chip ausentes (`cockpit-btn-alethia-dark`, `cockpit-btn-alethia-surface`, `cockpit-provenance-chip--native`, `cockpit-provenance-chip--estimate`).
   - `src/components/AppTopBar.tsx`: anclaje derecho en menús `programas`/`mas` para evitar recortes en anchos intermedios, cajón móvil con `max-h-[calc(100dvh-3.5rem)] overscroll-contain`, truncado y badges de alertas.
   - `src/utils/formatters.ts`: saneamiento de `-0,0` y valores no finitos en `formatTemp`, `formatPct` y `getHealthTone`.
   - Modales Web (`App.tsx`, `GlobalSearchModal.tsx`, `LoginModal.tsx`, `CredentialsSettingsPanel.tsx`, `MoreView.tsx`, `NativeClientLogsView.tsx`, `NetworkSecurityView.tsx`, `VideoFacePanel.tsx`): corrección de clases inexistentes (`cockpit-card`/`cockpit-btn-soft` → `cockpit-bento`/`cockpit-subtile`), tokens semánticos `var(--bg-surface)` y límites `max-h-[92dvh] overflow-y-auto overscroll-contain`.
3. **Ubuntu Nativo GTK 4 (`desktop_app/`)**:
   - `desktop_app/native_charts.py`: guardas `math.isfinite()` en `_fmt_metric_val`, `RadialGaugeWidget`, `AreaChartWidget`, `StackedAreaChartWidget` y `HorizontalBarListWidget`, más guardas de tamaño mínimo en los 5 `_on_draw` de Cairo.
   - `desktop_app/native_views.py` y `desktop_app/recursos_app.py`: `_apply_adaptive_dialog_size()` para adaptar modales (`ChartInspectorDialog`, `NetworkDevicesDialog`, búsqueda global) al tamaño real de la ventana padre, altura mínima relajada a `480 px` y ancho lateral acotado (`180–240 px`).
4. **Android y Android TV (`android_app/`)**:
   - `NativeViews.kt`: helpers responsivos `AdaptiveFourUpGrid` (4-up en tablet/DeX/TV `>= 720 dp`, 2×2 en móvil), `AdaptivePairRow` (2 columnas `>= 720 dp`, 1 en móvil) y `AdaptiveActionFlow` (`FlowRow`), más truncado controlado en `InfoMetricRow`.
   - `NativeCharts.kt`: guardas `isFinite()` en `formatBytesNative`, `formatChartValue` y `NativeRadialGauge` + texto central sin saltos.
   - `NativeDialogs.kt`, `NativeDubbingViews.kt`, `NativeVideoFaceViews.kt`, `NativeOverviewEquipmentViews.kt`: diálogos proporcionales `fillMaxHeight(0.90f..0.92f)` con `widthIn(max = 920..980.dp)`, truncado de cabeceras y vista `Inicio` adaptativa.

## Resultados de Verificación
- `python3 -m py_compile server.py i18n_catalog.py desktop_app/*.py`: **PASS**
- Pruebas unitarias AST (`_safe_json_dumps`, `_fmt_metric_val`, CSV `1573` claves × `33` columnas, cero `window.open`/`alert`/`confirm`, balance léxico Kotlin, clases CSS verificadas): **PASS**
- `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`: **PASS (0 errores)**
- `bash scripts/github_sync_guard.sh --scan`: **PASS (`SECRET_SCAN_CLEAN`)**
- `bash packaging/build_deb.sh`: **PASS (`dist/recursos-cockpit_3.3.2_amd64.deb` generado y firmado con GPG)**
- `compile_applet` + `lint_applet`: **PASS**
