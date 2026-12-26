# Walkthrough y Verificación — `v15.3.0` (Servidor/Web) · `v3.3.0` (Ubuntu `.deb` / Android `.apk`)

## 1. Fuentes Exclusivas Asus + Pi-hole y Tolerancia a Fallos Parciales
- **Fuentes activas**: Router Asus (SSH) para gráficas WAN/LAN + clientes en tiempo real, y Pi-hole (`local_db` / `remote_api` / `hybrid`) para catálogo DNS/inventario.
- **Conectores heredados desactivados**: `gateway_upnp` (`_discover_gateway_upnp_info` devuelve `{}`), `local_arp_neigh`, `host_nic_fallback` y `other_routers` (`LEGACY_NON_ASUS_CONNECTORS_DISABLED = True`, `DEPRECATED_NETWORK_SOURCES`).
- **Tolerancia parcial (*Last-Known-Good*, `300 s`)**: si falla temporalmente Asus o Pi-hole mientras el otro responde, se conservan los últimos datos válidos marcados como `stale` con `stale_age_sec`, `sources_status.{asus,pihole}` (`healthy` | `stale` | `offline` | `unconfigured`) y `telemetry_health: "degraded"` visibles en Web, Ubuntu GTK 4 y Android/TV.

## 2. Módulo de Credenciales en Ajustes y Bloqueo de Edición
- **Bóveda cifrada**: `.system_credentials.vault` (`0600`, AES-256-GCM con PBKDF2-HMAC-SHA256 200.000 iteraciones); ningún secreto se devuelve en texto plano en APIs ni logs. Validación estricta de URLs y rutas de Pi-hole (rechaza esquemas no HTTP/HTTPS, direcciones de metadatos cloud y `..`).
- **Eliminación de duplicados**: retirado el formulario heredado de router en `NetworkDevicesModal.tsx`, redirigiendo directamente a **Ajustes → Credenciales**.
- **Bloqueo de edición**: confirmación explícita en Web, Ubuntu (`Adw.AlertDialog`) y Android (`AlertDialog`) antes de bloquear; toda mutación posterior responde `HTTP 423 Locked` (`CREDENTIALS_EDIT_LOCKED`) hasta desbloquear con la contraseña maestra.

## 3. Consulta Sanitizada de Errores en Google desde Simplificación por IA
- **Sanitización endurecida**: elimina `Authorization: Bearer/Basic/Digest/Token <valor>`, tokens Bearer/JWT, claves API (`AIza...`, `ghp_...`, `github_pat_...`, `sk-...`), `Cookie`/`Set-Cookie`, `password=`/`token=`/`secret=`, credenciales embebidas en URLs, URLs e IPs privadas LAN, dominios `.local`/`.lan`, correos, MACs y UUIDs en `server.py`, `src/utils/formatters.ts`, `desktop_app/native_views.py` y `NativeProgramsSystemViews.kt`.
- **Panel ante fallos de IA**: cuando `/api/system/logs/ai-simplify` falla (clave ausente `503`, error HTTP `502`, parseo JSON `GEMINI_PARSE_ERROR` o red), Web, Ubuntu y Android muestran el error junto al botón **«Buscar error en Google»** usando la consulta ya sanitizada.

## 4. Bugs Detectados y Corregidos Durante la Depuración Global
1. **`desktop_app/native_views.py`**: añadido `import re` faltante (habría producido `NameError` al iniciar la app nativa de Ubuntu).
2. **`server.py`, `desktop_app/native_views.py`, `src/utils/formatters.ts`**: corregido orden de expresiones regulares en el sanitizador para que `Authorization: Bearer <token-no-JWT>` no dejase expuesto el token tras eliminar la cabecera.
3. **`server.py`**: corregida referencia inexistente `_VIDEOFACE_CONFIG_CACHE` → `_VIDEOFACE_PEOPLE_CACHE` al invalidar caché tras guardar credenciales.
4. **`desktop_app/recursos_app.py`**: eliminado `import time` sin uso.
5. **`android_app/`**: eliminadas variables locales sin uso (`net` en `NativeOverviewEquipmentViews.kt`; `routerPass`, `routerUser`, `routerPort` en `NativeNetworkViews.kt`) y alineada la telemetría de `CockpitDashboard.kt` con las métricas exclusivas del router Asus.
6. **`src/components/MoreView.tsx` y `src/components/VideoFacePanel.tsx`**: sustituidas llamadas `window.confirm` (por modal inline accesible) y `window.open` (por enlace `<a target="_blank" rel="noopener noreferrer">`) para compatibilidad total en iframe, más clave `common.confirm` añadida en los 31 idiomas de `i18n/dictionary.csv`.
7. **`.gitignore`**: añadidos `*.jks`, `*.keystore`, `android_app/keystore/` y `.credentials_lock.json`.

## 5. Resultados de Verificación
- **TypeScript estricto (`npx tsc --noEmit --noUnusedLocals --noUnusedParameters`)**: `OK` (0 errores, 0 variables/parámetros sin uso).
- **Compilación y lint Web (`compile_applet` + `lint_applet`)**: `OK`.
- **Python (`py_compile` + AST + pruebas unitarias de bóveda `0600`/AES/`423`/SSRF/IA `503`/sanitizador)**: `OK`.
- **Diccionario i18n (`i18n/dictionary.csv`)**: `1.573` claves × `33` columnas, `0` duplicados, `0` claves faltantes en Web, Ubuntu y Android.
- **Kotlin Android (`30` archivos `.kt`)**: balance léxico y referencias verificadas `OK`.
- **Paquete Ubuntu `.deb` (`bash packaging/build_deb.sh`)**: `dist/recursos-cockpit_3.3.0_amd64.deb` compilado y firmado con GPG `OK`.
- **Auditoría anti-secretos (`bash scripts/github_sync_guard.sh --scan`)**: `SECRET_SCAN_CLEAN` (0 secretos, 0 archivos sensibles no ignorados).
- **Sincronización GitHub**: este contenedor no incluye directorio `.git` ni credenciales remotas; se entrega `scripts/github_sync_guard.sh` (`--pre`, `--post "mensaje"`, `--scan`) listo para ejecutar en el repositorio del host.
