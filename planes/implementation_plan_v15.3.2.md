# Plan de Implementación — v15.3.2 (Ubuntu v3.3.2 / Android v3.3.2)

## Objetivo
Depuración integral y adaptación visual universal en **todas las plataformas** (Web React + Tailwind v4, Ubuntu nativo GTK 4 + Libadwaita + Cairo, Android / Android TV Jetpack Compose) y **todos los tamaños de pantalla** (móvil estrecho 360–430 px, tablet, portátil/ventana dividida 1024–1366 px, monitor grande/ultrawide y Android TV), garantizando integridad de datos y cero recortes o desbordamientos.

## Cambios Planificados

### 1. Backend (`server.py`)
- Serialización JSON estricta RFC 8259 (`_sanitize_json_numbers` + `_safe_json_dumps` con `allow_nan=False`) aplicada a `/api/metrics`, `/api/metrics?compact=widget`, `/api/metrics/history`, `/api/metrics/entity-history`, `/api/v1/telemetry/snapshot` y SSE `/api/v1/telemetry/stream`, evitando que un sensor con `NaN`/`Infinity` rompa `JSON.parse()` en Web, Ubuntu o Android.
- Fallback ligero con Pillow puro (`ImageOps.invert` + `ImageEnhance`) en `_render_dark_map_tile()` cuando `numpy` no está instalado en el servidor.

### 2. Interfaz Web (`src/`)
- **`src/index.css`**:
  - Rejillas fluidas con `minmax(min(100%, Npx), 1fr)` en `.ui-summary-grid`, `.cockpit-cores-grid` y `.cockpit-device-meta-grid`.
  - Límites de viewport (`max-width: calc(100vw - 1.5rem)`, `max-height: min(75dvh, 480px)`, `overflow-y: auto`) y anclaje derecho `.ui-dropdown-panel-end` en `.ui-dropdown-panel`.
  - Altura mínima adaptable en `.cockpit-map-box` y `.cockpit-manual-frame` para pantallas horizontales compactas.
  - Restauración de clases de variante ausentes (`cockpit-btn-alethia-dark`, `cockpit-btn-alethia-surface`, `cockpit-provenance-chip--native`, `cockpit-provenance-chip--estimate`) y alineación interna de `AlethiaActionButton`.
- **`src/components/AppTopBar.tsx`**: anclaje derecho para menús desplegables `programas`/`mas`, cajón móvil con `max-h-[calc(100dvh-3.5rem)] overscroll-contain`, truncado limpio y paridad de insignias de alertas.
- **`src/utils/formatters.ts`**: saneamiento de `-0,0` y valores no finitos en `formatTemp`, `formatPct` y `getHealthTone`.
- **Modales Web (`App.tsx`, `GlobalSearchModal.tsx`, `LoginModal.tsx`, `CredentialsSettingsPanel.tsx`, `MoreView.tsx`, `NativeClientLogsView.tsx`, `NetworkSecurityView.tsx`, `VideoFacePanel.tsx`)**:
  - Reparación de clases inexistentes (`cockpit-card`/`cockpit-btn-soft` → `cockpit-bento`/`cockpit-subtile`) en el modal de confirmación de `MoreView.tsx`.
  - Límites `max-h-[92dvh] overflow-y-auto overscroll-contain` y tokens semánticos `var(--bg-surface)` en todos los diálogos.

### 3. App Nativa Ubuntu (`desktop_app/`)
- **`desktop_app/native_charts.py`**: validación `math.isfinite()` en `_fmt_metric_val`, `RadialGaugeWidget.update_value`, `AreaChartWidget`, `StackedAreaChartWidget` y `HorizontalBarListWidget`; guardas de tamaño mínimo en los 5 `_on_draw` de Cairo.
- **`desktop_app/native_views.py`**: helper `_apply_adaptive_dialog_size()` para ajustar dinámicamente `ChartInspectorDialog` y `NetworkDevicesDialog` a la ventana padre.
- **`desktop_app/recursos_app.py`**: altura mínima relajada a `480 px`, ancho de barra lateral acotado (`180–240 px`) y modal de búsqueda global adaptado a la ventana activa.

### 4. App Nativa Android y Android TV (`android_app/`)
- **`NativeViews.kt`**: nuevos contenedores responsivos `AdaptivePairRow` (1 col móvil / 2 col >= 720 dp), `AdaptiveFourUpGrid` (2×2 móvil / 4 en fila >= 720 dp) y `AdaptiveActionFlow` (`FlowRow`), más truncado controlado en `InfoMetricRow`.
- **`NativeCharts.kt`**: guardas `isFinite()` en `formatBytesNative`, `formatChartValue` y `NativeRadialGauge` + `maxLines = 1` sin saltos en el indicador central.
- **`NativeDialogs.kt`, `NativeDubbingViews.kt`, `NativeVideoFaceViews.kt`**: diálogos proporcionales `fillMaxHeight(0.90f..0.92f)` con `widthIn(max = 920..980.dp)` y truncado de cabecera.
- **`NativeOverviewEquipmentViews.kt`**: vista `Inicio` adaptada a móvil, tablet, Samsung DeX y Android TV mediante `AdaptiveFourUpGrid`, `AdaptivePairRow` y `AdaptiveActionFlow`.

## Verificación
1. `python3 -m py_compile server.py i18n_catalog.py desktop_app/*.py` + pruebas unitarias de `_safe_json_dumps`, `_render_dark_map_tile` sin NumPy, integridad de `i18n/dictionary.csv` y balanceo léxico de Kotlin.
2. `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`.
3. Empaquetado `.deb` (`bash packaging/build_deb.sh`).
4. Escaneo de secretos (`bash scripts/github_sync_guard.sh --scan`).
5. Compilación final y lint (`compile_applet` + `lint_applet`).
