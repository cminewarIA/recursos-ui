# Plan de Implementación v14.11.1 — Depuración Integral y Saneamiento del Proyecto

## 1. Corrección de Bugs Críticos (`server.py` y `vite.config.ts`)
- **Bucle infinito de recompilación `.deb` y desajuste de versiones desacopladas (`server.py`)**:
  - `auto_install_watcher_worker()`, `ensure_local_deb_built_and_installed()` y `perform_auto_update_and_install()` comparaban la versión `.deb` instalada (`UBUNTU_VERSION`, `2.3.0`) contra `get_app_version()` (`VERSION`, `14.x.x`), disparando recompilaciones `.deb` espurias cada 60 s. Se corrigen para comparar exclusivamente contra `read_native_client_version("UBUNTU_VERSION")`.
  - Los endpoints de descarga directa `/download/recursos-cockpit.deb` y `/download/recursos-cockpit.apk` usaban `get_app_version()` en lugar de `UBUNTU_VERSION` y `ANDROID_VERSION`, devolviendo 302 hacia rutas inválidas en lugar de servir el `.deb` / `.apk` vigente o su `download_url` real de GitHub Releases.
- **Acumulación de bundles antiguos en `vite.config.ts`**:
  - `emitStandaloneStaticHtmlPlugin()` espejaba todos los archivos previos acumulados en `dist/assets/` (`emptyOutDir: false`) hacia `static/assets/`. Se actualiza para identificar exclusivamente los bundles activos referenciados por `dist/index.html` y purgar los antiguos `index-*.(js|css)` de ambos directorios.

## 2. Eliminación de Código Duplicado, Funciones Muertas y Zero-Hardcoding
- **Unificación de `_parse_semver_tuple()` en `server.py`**: eliminada la segunda definición redundante y consolidada la versión robusta con limpieza de prefijos `vV` y sufijos `-`/`+`.
- **Funciones muertas eliminadas en `server.py`**: `get_system_errors_summary()`, `prune_service_console_logs()` y `_format_transport_badge()`.
- **Portabilidad Zero-Hardcoding en `server.py`**: sustitución de rutas literales de usuario en `/home` por `os.path.expanduser("~")` manteniendo `os.path.exists()` y comportamiento idéntico.
- **Limpieza en `src/` y `i18n/dictionary.csv`**: eliminación de símbolos exportados sin uso (`BentoCard`, `getAuthPersistenceConfig`, `normalizeExternalRoute`, `extractInitialSubTabFromRoute`) y de la clave huérfana `apps.videoface.kpi_pending`.
