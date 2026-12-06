# Plan de Implementación — v14.13.0 (Web/Server) · v2.6.0 (Ubuntu .deb & Android .apk)

## Objetivo
Desacoplar por completo el **Tema Visual** (colores, formas de superficie, tipografía y paleta de gráficas) de la **Interfaz / Disposición Espacial** (6 interfaces distintas combinables al 100 % con cualquier tema) con **paridad completa en Web, Ubuntu nativo (GTK 4 + Libadwaita + Cairo) y Android/TV nativo (Jetpack Compose + Material 3 + Canvas)** y **sincronización centralizada desde el servidor** (`recursos_history.db`).

## 6 Interfaces Canónicas Compatibles con Todos los Temas
1. `editorial-dock` — **Dock Flotante Editorial** (`bottom-dock`, `editorial`, `comfortable`)
2. `pro-sidebar` — **Panel Lateral Pro** (`left-sidebar`, `minimal`, `comfortable`)
3. `tactical-corner` — **Cockpit Táctico GTA VI** (`corner-dock`, `hud-tactical`, `comfortable`)
4. `top-command` — **Barra Superior Compacta** (`top-tabs`, `classic-compact`, `comfortable`)
5. `right-modular` — **Vista Dividida Modular** (`right-rail`, `editorial`, `comfortable`)
6. `kiosk-dense` — **Modo Kiosco · Cuadrícula Densa** (`top-bar`, `minimal`, `dense`)

## Capas Implementadas
1. **Backend & Persistencia (`themes_catalog.py`, `server.py`, `vite.config.ts`, `i18n/dictionary.csv`)**:
   - Resolución de paleta nativa sólida y contraste WCAG (`native_palette: { light, dark }`) añadida dinámicamente a todos los temas del catálogo sin alterar `.rcpack.gz`.
   - Tabla `ui_appearance_prefs` en SQLite WAL (`recursos_history.db`) y endpoints autenticados `GET/POST /api/ui/appearance`, además de inyección `ui_appearance` en `/api/metrics`.
   - 19 claves nuevas en `i18n/dictionary.csv` cubriendo las 33 columnas de idiomas.
2. **Web SPA (`src/themes/types.ts`, `src/themes/index.tsx`, `src/index.css`, `src/components/NavigationSidebar.tsx`, `src/components/MoreView.tsx`, `src/App.tsx`)**:
   - Motor de interfaz desacoplado (`data-cockpit-interface`, `data-cockpit-density`) y selector dual en `/sistema/temas` (Selector de Interfaces con previsualización wireframe tintada + Selector de Temas Visuales).
3. **Ubuntu Nativo (`desktop_app/native_theme.py`, `native_core.py`, `native_charts.py`, `native_views.py`, `recursos_app.py`, `packaging/build_deb.sh`)**:
   - Motor `NativeThemeEngine` con `@define-color` de Libadwaita, formas/radios CSS, paleta dinámica Cairo en gráficas y reconstrucción en vivo de las 6 interfaces preservando el estado de `content_stack`.
4. **Android / Android TV Nativo (`Models.kt`, `SecurePreferences.kt`, `ApiService.kt`, `Theme.kt`, `NativeCharts.kt`, `CockpitDashboard.kt`, `NativeProgramsSystemViews.kt`, `MainActivity.kt`)**:
   - `ColorScheme` y `Shapes` Material 3 generados dinámicamente desde `native_palette`, `LocalCockpitPalette` para gráficas Canvas, 6 disposiciones en `CockpitDashboard` compatibles con táctil y D-Pad TV, y selector dual en Ajustes.
