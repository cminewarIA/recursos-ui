# Plan de Implementación Nativo v2.1.0 — Paridad Completa Ubuntu (GTK 4) y Android/TV (Jetpack Compose)

## Objetivo
Cerrar todas las brechas funcionales, visuales, de internacionalización (`i18n/dictionary.csv`) e incompatibilidades de API detectadas entre la interfaz Web (`src/` + `server.py`) y los dos clientes 100 % nativos:
- **Ubuntu Linux (`UBUNTU_VERSION = 2.1.0`)**: GTK 4 + Libadwaita + Cairo + VTE 4.
- **Android / Android TV (`ANDROID_VERSION = 2.1.0`)**: Kotlin + Jetpack Compose + Material 3 / Material You + soporte D-Pad TV.

## Fases
1. **Fase 1 — Ubuntu Nativo (`desktop_app/`)**:
   - `native_core.py`: GZIP, listas JSON raíz (`GET /api/auth/devices`), `is_revoked` selectivo, descubrimiento rápido WAN paralelo, endpoints de historial (`entity-history`, `process-history`, `ping-history`), Speedtest local real sobre `/api/net/speedtest/payload`, verificación SHA-256 `.deb` e idioma activo reactivo.
   - `native_charts.py`: `AreaChartWidget` dual-axis y multi-serie con ejes Y/X y hover tooltip, `StackedAreaChartWidget` para procesos 24h, `HorizontalBarListWidget` adaptativo con `max_value`, `NativeGeoMapWidget` con zoom Ctrl+scroll y clustering dinámico.
   - `native_views.py` y `recursos_app.py`: diálogos `Confirm`, `ChartInspectorDialog` (`Live/20m/1h/6h/24h/Todo` + pan `before_ts/after_ts`) y `NetworkDevicesDialog`; paridad en Inicio (incluyendo discos, control rápido WoL/apagar y IA de fallos), Equipo (CPU `temp_sensors`, 6 sub-gráficas GPU, discos `MB/s` + historial individual), Red (Router 20m, Analítica 24h, Mapa GeoIP con IA `signature` + filtros + clustering, Fail2ban jails/unban/history, DuckDNS/Pi-hole clientes/recent_queries, LAN velocidades/banda), Programas (Procesos apilados 24h, Emby/Torrents corregido `*1`, Telegram whitelist/acciones), Sistema (Certificados array JSON, Consola `after_id` + VTE lazy-loaded + Manual buscable + Preferencias i18n en caliente), DeX asíncrono con selector de dispositivo/FPS, y traducción integral vía `i18n_t()`.
2. **Fase 2 — Android / Android TV (`android_app/`)**:
   - Corrección de compilación (`syncRemoteDictionary`), `apiGetJsonArray`, `fetchEntityHistory`, `fetchProcessHistory`, `runLocalSpeedtest`, limpieza de modelos muertos y refresco reactivo por idioma.
   - `NativeCharts.kt`: corrección de mutación en `Canvas`, `NativeAreaChart` dual-axis/ejes/hover/expand, `NativeStackedAreaChart`, `NativeGeoMapCanvas` con clustering + controles D-Pad.
   - `CockpitDashboard.kt` y `NativeViews.kt`: `BackHandler`, indicadores de foco D-Pad, eliminación de chips inertes y placeholders fijos, modales `DestructiveConfirmDialog`, `NativeChartInspectorDialog` y `NetworkDevicesDialog`, paridad completa en las 5 vistas y corrección de las 14 incompatibilidades detectadas con `server.py`, más traducción i18n integral y aviso contractual de DeX si se consulta.
3. **Fase 3 — i18n, Documentación, Empaquetado `.deb` y `.apk` y Verificación**:
   - Validación `i18n/dictionary.csv`, actualización de `README.md` y `planes/walkthrough_native_v2.1.0.md`.
   - Instalación de `gir1.2-vte-3.91`, `py_compile`, smoke tests contra `http://127.0.0.1:8085`, `build_deb.sh` + instalación `.deb` 2.1.0, y compilación APK release `build_apk.sh` 2.1.0.
