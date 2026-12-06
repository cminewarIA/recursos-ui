# Walkthrough de Verificación — v14.13.0 (Web/Server) · v2.6.0 (Ubuntu & Android)

## Cambios Realizados
- **Desacoplamiento completo Tema Visual × Interfaz (60+ combinaciones compatibles)**:
  - **6 Interfaces Canónicas** (`editorial-dock`, `pro-sidebar`, `tactical-corner`, `top-command`, `right-modular`, `kiosk-dense`) independientes del tema elegido y combinables con los **10 temas visuales** del catálogo (Alethia Matrix, Material Design 3 · Google UI, Navidad · Escarcha Boreal, Cyberpunk 2077 y GTA III / Vice City / San Andreas / IV / V / VI).
- **Backend y Sincronización Global (`themes_catalog.py`, `server.py`, `vite.config.ts`, `i18n/dictionary.csv`)**:
  - Enriquecimiento automático `native_palette: { light, dark }` (colores resueltos, contraste WCAG, formas y paleta de gráficas) para todos los temas del catálogo sin modificar `.rcpack.gz`.
  - Nueva tabla `ui_appearance_prefs` en SQLite WAL (`recursos_history.db`), endpoints autenticados `GET/POST /api/ui/appearance` e inyección `ui_appearance` en `/api/metrics`.
  - 19 nuevas claves traducidas en las 33 columnas de `i18n/dictionary.csv` (1370 claves verificadas, 0 duplicados).
- **Web SPA (`src/themes/`, `src/index.css`, `src/components/NavigationSidebar.tsx`, `src/components/MoreView.tsx`, `src/App.tsx`)**:
  - Selector dual en `/sistema/temas`: **Selector de Interfaces** (6 tarjetas con wireframes en vivo tintados por el tema activo) + **Selector de Temas Visuales**.
  - Soporte completo para las 6 disposiciones y densidad alta (`kiosk-dense`), con contraste automático claro/oscuro.
- **Ubuntu Nativo GTK 4 + Libadwaita + Cairo (`desktop_app/native_theme.py`, `native_core.py`, `native_charts.py`, `native_views.py`, `recursos_app.py`, `packaging/build_deb.sh`)**:
  - `NativeThemeEngine` con overrides `@define-color`, radios/formas por tema, paleta dinámica Cairo en gráficas y reconstrucción en vivo de las 6 interfaces preservando `content_stack`.
  - Selector dual en *Sistema → Preferencias* y sincronización bidireccional con `/api/ui/appearance`.
- **Android / Android TV Nativo Jetpack Compose + Material 3 (`Models.kt`, `SecurePreferences.kt`, `ApiService.kt`, `Theme.kt`, `NativeCharts.kt`, `CockpitDashboard.kt`, `NativeProgramsSystemViews.kt`, `MainActivity.kt`)**:
  - `ColorScheme`, `Shapes` y `LocalCockpitPalette` dinámicos desde `native_palette`.
  - Las 6 disposiciones implementadas nativamente en `CockpitDashboard` compatibles con táctil y D-Pad TV, más selector dual en *Sistema → Ajustes* y sincronización bidireccional con el servidor.

## Resultados de Verificación
- `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`: **OK (0 errores)**
- `python3 -m py_compile` + auditoría AST de duplicados: **PY_AST_OK**
- Prueba funcional `themes_catalog` + `NativeThemeEngine`: **THEME_ENGINE_OK (10 temas, 6 interfaces)**
- Prueba SQLite WAL `get_ui_appearance_pref` / `set_ui_appearance_pref`: **SERVER_APPEARANCE_DB_OK**
- Integridad `i18n/dictionary.csv`: **I18N_CSV_OK (1370 filas, 33 columnas, 0 duplicados)**
- Auditoría léxica Kotlin (18 archivos `.kt`): **KOTLIN_LEX_OK**
- Empaquetado Debian `bash packaging/build_deb.sh`: **OK (`dist/recursos-cockpit_2.6.0_amd64.deb` firmado GPG con `native_theme.py` incluido)**
- Compilación y Lint web (`compile_applet` + `lint_applet`): **OK**
