# Walkthrough Verificado — v14.11.1 (Depuración Integral y Saneamiento de Código)

## 1. Bugs Críticos Corregidos
- **Bucle infinito de recompilación `.deb` y descargas `.deb`/`.apk` rotas (`server.py`)**:
  - `auto_install_watcher_worker()`, `ensure_local_deb_built_and_installed()` y `perform_auto_update_and_install()` comparaban la versión del paquete Debian instalado (`UBUNTU_VERSION`) frente a `VERSION` (`14.x.x`), lo que forzaba recompilaciones `.deb` continuas cada 60 s y modificaba localmente `packaging/keys/recursos-cockpit-signing-key.asc`. Corregido para comparar exclusivamente frente a `read_native_client_version("UBUNTU_VERSION")` y comprobar compatibilidad SemVer desacoplada.
  - Los endpoints `/download/recursos-cockpit.deb` y `/download/recursos-cockpit.apk` leían `get_app_version()` (`VERSION`) en lugar de `UBUNTU_VERSION` y `ANDROID_VERSION`, devolviendo redirecciones 302 inválidas en lugar de servir los binarios locales `2.3.0` (o resolver el `download_url` real desde `get_github_native_releases_info()`).
- **Acumulación de bundles obsoletos (`vite.config.ts`)**:
  - `emitStandaloneStaticHtmlPlugin()` limpiaba parcialmente solo los archivos nuevos en `static/assets/`, dejando `dist/assets/` y `static/assets/` con más de 100 artefactos antiguos tras sucesivas compilaciones. Ahora lee `dist/index.html`, detecta los bundles activos de la compilación y purga cualquier `index-*.(js|css)` obsoleto en ambos directorios.

## 2. Eliminación de Código Duplicado, Muerto y Zero-Hardcoding
- **`server.py`**:
  - Eliminada la definición duplicada de `_parse_semver_tuple()`, unificando la implementación robusta (soporte de prefijos `vV` y sufijos `-`/`+`).
  - Eliminadas 3 funciones top-level sin referencias: `get_system_errors_summary()`, `prune_service_console_logs()` y `_format_transport_badge()`.
  - Sustituidas todas las referencias literales a ruta personal en `/home` por `os.path.expanduser("~")` manteniendo comprobaciones `os.path.exists()` (`home_refs = 0` verificado por AST/regex).
- **Frontend (`src/`) y Diccionario (`i18n/dictionary.csv`)**:
  - Eliminados los símbolos sin uso `BentoCard` / `BentoCardProps` en `src/components/MotionPrimitives.tsx`, `getAuthPersistenceConfig` en `src/utils/api.ts`, y `normalizeExternalRoute` / `extractInitialSubTabFromRoute` en `src/utils/formatters.ts`.
  - Eliminada la clave huérfana `apps.videoface.kpi_pending` en `i18n/dictionary.csv` (`1,338` filas × `33` columnas, `0` errores, `0` duplicados).

## 3. Verificaciones Ejecutadas
| Comprobación | Resultado |
|---|---|
| `python3 -m py_compile server.py i18n_catalog.py themes_catalog.py desktop_app/*.py scripts/*.py packaging/*.py` | OK |
| Auditoría AST `server.py` | `dups=[]`, `bare_excepts=0`, `unused_imports=[]`, `dead_fn=[]`, `home_refs=0` |
| Integridad `./i18n/dictionary.csv` | 1,338 filas × 33 columnas, 0 errores, 0 duplicados |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | OK (0 errores) |
| `npm run build` | OK (`1.10 s`; únicamente `index--q3tZ_QP.css` y `index-CCya8IC9.js` en `dist/assets/` y `static/assets/`) |
| Servicio `system-dashboard.service` tras esperar >7 s | `active`, `SIGNING_KEY_STATUS=[]` (sin bucle de recompilación) y 0 errores en `journalctl` |
| Endpoints HTTP en vivo (`127.0.0.1:8085`) | `/api/version` (`14.11.1`, `ubuntu=2.3.0`, `android=2.3.0`, `package_needs_install=false`), `/download/recursos-cockpit.deb` (`200`, `7,396,676` B), `/download/recursos-cockpit.apk` (`200`, `13,743,097` B), `/`, `/manual`, `/readme`, `/programas/multimedia`, `/programas/videoface`, `/api/videoface/status` -> HTTP `200` |
