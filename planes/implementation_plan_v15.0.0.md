# Plan de Reescritura Integral v15.0.0 (Ubuntu v3.0.0 · Android v3.0.0)

## 1. Auditoría Destructiva: Qué se Elimina o Reemplaza

### Eliminados completamente
| Capa | Elemento eliminado | Motivo |
| :--- | :--- | :--- |
| **Catálogo de skins** | `themes/` (`alethia-matrix.json`, `material-you.json`, `themes.json`, `themes-pack.rcpack.gz`), `themes_catalog.py` | Eliminar temas dispares y motor de skins legacy |
| **Fondos temáticos** | `src/assets/images/theme_bg_*.jpg` (8 imágenes GTA/Cyberpunk/Navidad) | Eliminar decoración artificial y peso muerto |
| **Web (React)** | `src/components/MatrixTelemetryBackdrop.tsx` | Fondo Matrix animado innecesario |
| **Web (React)** | `src/components/NavigationSidebar.tsx` | Dock flotante y 6 disposiciones dispares |
| **Web (React)** | `src/themes/index.tsx`, `src/themes/types.ts` | Provider multi-skin reemplazado por `src/utils/colorScheme.ts` |
| **i18n manual** | `STORAGE_KEY` (`recursos_lang`), `setLocale`, selector desplegable `langPickerOpen`/`langSearch` en `MoreView.tsx`; `activeLocaleOverride`/`setActiveLocale` y chips de idioma en Android; `ui_locale`, `set_locale_pref` y `dd_lang` en Ubuntu | i18n 100 % automática desde el sistema/navegador |
| **Android (Compose)** | `TopAppBar`, `ScrollableTabRow`, barra `kiosk-dense`, selector de 6 interfaces y selector de temas (`CockpitDashboard.kt`, `NativeProgramsSystemViews.kt`, `Theme.kt`) | Eliminación total del panel superior heredado y ramas dinámicas; interfaz cerrada One UI vs Material 3 |
| **Ubuntu (GTK 4)** | `_rebuild_interface_shell()`, 6 layouts y 10 skins (`native_theme.py`, `recursos_app.py`, `native_views.py`) | Estética nativa estricta Ubuntu Yaru / Libadwaita |

### Reemplazados por arquitectura nueva
| Capa | Nuevo archivo / módulo | Responsabilidad |
| :--- | :--- | :--- |
| **Contrato** | `docs/telemetry-contract-v1.schema.json` | JSON Schema Draft 2020-12 (`schema_version: "1.0"`) |
| **Backend** | `server.py` → `/api/v1/telemetry/snapshot`, `/api/v1/telemetry/stream` | Snapshot con `ETag`/`304` + SSE deltas RFC 7396 (`base_seq -> seq`) |
| **Web** | `src/utils/colorScheme.ts`, `src/index.css` | Tokens únicos `color-scheme: light dark` / `light-dark()` de alta densidad |
| **Web** | `src/components/AppTopBar.tsx` | Barra superior compacta (`48px`) con menús desplegables accesibles |
| **Web** | `src/sync/telemetrySync.ts` | Caché `(schema_version, host_id, bucket_profile)`, SWR, ETag/304, SSE idempotente |
| **Android** | `theme/DesignSystem.kt`, `theme/Theme.kt`, `theme/Color.kt` | Ramas cerradas **Samsung One UI / DeX** vs **Material 3** |
| **Android** | `data/TelemetrySyncRepository.kt` | Repositorio compartido **App + Widget** (sin llamadas duplicadas, umbral delta `>= 1.5%`) |
| **Android** | `res/xml/locales_config.xml` + `android:localeConfig` | *Per-app language* nativo de Android 13+ |
| **Ubuntu** | `desktop_app/telemetry_sync.py` | Cliente canónico `v1.0` (ETag/304, SSE, SWR, caché en disco) |
| **Ubuntu** | `desktop_app/native_theme.py`, `recursos_app.py` | Yaru / GTK 4 + Libadwaita único (`Adw.NavigationSplitView`) |

## 2. Plan de Migración por Fases (sin romper contratos existentes)
1. **Fase 0**: Publicar `telemetry-contract-v1.schema.json` y este plan.
2. **Fase 1 (Aditiva en backend)**: Incorporar `/api/v1/telemetry/snapshot` y `/api/v1/telemetry/stream` en `server.py` manteniendo `/api/metrics` para subvistas operativas detalladas durante la transición.
3. **Fase 2 (Web)**: Eliminar skins/backdrops/sidebar/i18n manual, activar `AppTopBar` con popovers jerárquicos, `colorScheme.ts`, `telemetrySync.ts` y `OverviewView` conectado a `TelemetrySnapshotV1`.
4. **Fase 3 (Android + Widget)**: Eliminar `TopAppBar` y selectores legacy, aplicar One UI vs Material 3, activar `locales_config.xml` y unificar App + Widget sobre `TelemetrySyncRepository.kt`.
5. **Fase 4 (Ubuntu)**: Eliminar selector de layouts/skins/idioma, aplicar `detect_system_locale()`, Yaru/GTK 4 único y `telemetry_sync.py`.
6. **Fase 5 (Verificación)**: `tsc`, `py_compile`, auditoría Zero-Hardcoding, `npm run build`, `.deb 3.0.0`, `.apk 3.0.0`, despliegue en producción, pruebas `200`/`304`/SSE y prueba GTK 4.
