# Walkthrough · Recursos Cockpit `v15.0.0` (Ubuntu `3.0.0` · Android `3.0.0`)

Reescritura integral destructiva de UI/UX, sistema de diseño, internacionalización automática y contrato canónico de sincronización de telemetría `v1.0` across Servidor, Web, Ubuntu (`GTK 4 + Libadwaita`) y Android/TV (`Jetpack Compose` + Widget).

## 1. Auditoría de elementos eliminados y reemplazados

- **Eliminados**:
  - `themes/` (todos los JSON y `themes-pack.rcpack.gz`), `themes_catalog.py` (y copias obsoletas en `/home/servidor/servicios/dashboard/`).
  - `src/assets/images/theme_bg_*.jpg` (8 fondos).
  - `src/components/MatrixTelemetryBackdrop.tsx`, `src/components/NavigationSidebar.tsx`, `src/themes/`.
  - Selector manual de idiomas y persistencia manual (`recursos_lang`, `ui_locale`, `I18nDictionary.setActiveLocale`, `dd_lang`/`_on_locale_pick`).
  - Selectores de skins/interfaces legacy (`themes`/`iface_grp`/`themes_grp`, `kiosk-dense`, `tactical-corner`, `editorial-dock`, `top-command`, `right-modular`) en Web, Ubuntu y Android.
  - `TopAppBar` fija y `ScrollableTabRow` heredados en Android (`CockpitDashboard.kt`).
- **Reemplazados**:
  - Web: `src/index.css` (tokens semánticos unificados `color-scheme: light dark`, `light-dark()` + fallback `@media (prefers-color-scheme: dark)`, `tabular-nums`), `src/components/AppTopBar.tsx` (barra compacta `48 px` con menús desplegables estructurados), `src/utils/colorScheme.ts`, `src/sync/telemetrySync.ts`.
  - Android: `theme/DesignSystem.kt` (detección automática One UI en Samsung/DeX vs Material 3), `theme/Color.kt`, `theme/Theme.kt`, `res/xml/locales_config.xml` (`android:localeConfig`), `data/TelemetrySyncRepository.kt`.
  - Ubuntu: `desktop_app/native_theme.py` (estricto Ubuntu Yaru / `Adw.StyleManager`), `desktop_app/telemetry_sync.py`, shell único `Adw.NavigationSplitView` en `desktop_app/recursos_app.py`.

## 2. Contrato canónico de sincronización y caché (`v1.0`)

- Esquema JSON Draft 2020-12: `docs/telemetry-contract-v1.schema.json`.
- Endpoints en `server.py` (manteniendo `/api/metrics` para vistas operativas detalladas):
  - `GET /api/v1/telemetry/snapshot?host_id=...&bucket_profile=full|widget` con `ETag` fuerte y soporte `If-None-Match` (`304 Not Modified`).
  - `GET /api/v1/telemetry/stream?base_seq=...` (SSE con `event: delta` RFC 7396 `base_seq -> seq`, `event: snapshot` ante ausencia o hueco de `seq`, `: keepalive`).
- Reglas de caché implementadas en los 3 clientes (`src/sync/telemetrySync.ts`, `TelemetrySyncRepository.kt`, `desktop_app/telemetry_sync.py`):
  - Clave `(schema_version, host_id, bucket_profile)` con purga automática de esquemas obsoletos.
  - *Stale-while-revalidate* (estado `live` / `stale` / `offline`), deduplicación concurrente por host, *backoff* exponencial con *jitter*, idempotencia (`seq <= last_applied_seq`).
  - Android App + Widget comparten `TelemetrySyncRepository` con compuerta diferencial `>= 1.5 %` o cambio de `connection_state`.

## 3. Verificaciones ejecutadas y resultados

| Comprobación | Resultado |
| --- | --- |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | `PASS` (0 errores) |
| `python3 -m py_compile` (6 archivos: `server.py`, `desktop_app/*.py`) | `PASS` |
| Auditoría AST (`desktop_app/`) sin referencias colgadas | `PASS` |
| Zero-Hardcoding (`/home/servidor` en `src/`, `desktop_app/`, `android_app/app/src/`, `server.py`) | `PASS` (`0` coincidencias) |
| `npm run build` (Vite 8) | `PASS` (`6.45s`, `dist/index.html` 2.58 kB, CSS 133.45 kB, JS 2,410.02 kB) |
| `bash ./packaging/build_deb.sh && sudo dpkg -i dist/recursos-cockpit_3.0.0_amd64.deb` | `PASS` (firmado GPG, instalado sobre `2.13.0`) |
| `bash ./packaging/build_apk.sh` (Gradle release) | `PASS` (`BUILD SUCCESSFUL in 1m 55s`, `dist/recursos-cockpit_3.0.0.apk`, firmado checksum) |
| `system-dashboard.service` tras despliegue en `/home/servidor/servicios/dashboard` | `active` |
| `GET /api/version` | `version: 15.0.0`, `ubuntu_version: 3.0.0`, `android_version: 3.0.0`, `installed_deb_version: 3.0.0` |
| `GET /api/v1/telemetry/snapshot?bucket_profile=full` | `HTTP 200`, `ETag="v1-host-3124a866319a-full-1"`, `cpu:60 ram:60 lan:60 gpu:60 disk:0` |
| Revalidación `If-None-Match` | `HTTP 304 Not Modified` |
| `GET /api/v1/telemetry/snapshot?bucket_profile=widget` | `HTTP 200`, `max series len: 16` (`<= 16`) |
| `GET /api/v1/telemetry/stream?base_seq=0` (SSE) | `HTTP 200`, `text/event-stream`, `event: snapshot` (`id: 1`) + `id: 2` |
| Rutas web (`/`, `/red/trafico`, `/sistema/temas`) y `/api/metrics` | `HTTP 200` |
| Cliente Ubuntu instalado (`detect_system_locale`, `TelemetrySyncClient`, GTK 4 `SystemView`) | `PASS` (`es`, `live seq: 3`, revalidación OK, `is_dark: True`) |

## 4. Notas pendientes (opcionales)

- Avisos benignos de parámetros sin usar en `CockpitDashboard.kt` y `NativeProgramsSystemViews.kt` (firmas de compatibilidad heredadas); pueden limpiarse en un futuro parche.
- El repositorio local tiene cambios sin confirmar ni subir a GitHub (esperando orden `sincroniza`).
