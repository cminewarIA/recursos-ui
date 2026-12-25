# Walkthrough — v15.2.0 / Ubuntu 3.2.0 / Android 3.2.0

## Resumen de cambios
1. **Sincronización inicial con GitHub**: `git fetch origin` (`0 0`), guardia de tamaño en `server.py` y recuperación del ajuste de TTL de `_check_ollama_online` presente en producción (`180s` online / `30s` offline).
2. **Centralización exclusiva en Router Asus (SSH) y Pi-hole**:
   - Eliminadas fuentes `gateway` UPnP, `ip neigh` local, síntesis `server` y mezcla con `_SERVER_DIRECT_NET_SPEEDS`/`_SERVER_PEER_LAN_SPEEDS` en `fetch_wifi_worker()`, `get_arp_and_pihole_names()`, bucle maestro de telemetría y `_build_canonical_telemetry_v1()`.
   - El catálogo unificado (`/api/network/devices-db`) expone **exclusivamente** `sources ⊆ {"asus", "pihole"}` y `summary.sources_status = {"asus", "pihole"}`.
   - Web (`NetworkDevicesModal.tsx`, `OverviewView.tsx`, `NetworkSecurityView.tsx`), Ubuntu (`native_views.py`) y Android/Widget (`NativeNetworkViews.kt`, `NativeOverviewEquipmentViews.kt`, `NativeDialogs.kt`, `WidgetTelemetrySnapshot.kt`) consumen exclusivamente datos de Router Asus y Pi-hole y redirigen la configuración hacia **Ajustes → Credenciales**.
3. **Módulo unificado de Credenciales y Bloqueo de Edición**:
   - Bóveda cifrada local AES-256-GCM (`.system_credentials.vault`, permisos `0600`, excluida en `.gitignore`, `packaging/build_deb.sh` y lista OTA de `server.py`) con migración automática desde `.router_credentials.json`.
   - Endpoints: `GET/POST /api/settings/credentials` (`test_router`, `test_pihole`, `save`, `clear_section`) y `POST /api/settings/credentials/lock` (`lock`, `unlock` con `ADMIN_MASTER_KEY`).
   - Con bloqueo activo (`edit_locked: true`), todas las escrituras responden **`HTTP 423 Locked`** (incluido `POST /api/network/router-credentials`).
   - Soporte flexible de Pi-hole (`local_db`, `remote_api` v6, `hybrid`) y claves opcionales de servicios/IA (`gemini_api_key`, `immich_url`, `immich_api_key`, `duckdns_domain`, `duckdns_token`, `telegram_bot_token`).
   - UI completa en Web ([CredentialsSettingsPanel.tsx](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/CredentialsSettingsPanel.tsx), `/sistema/credenciales`), Ubuntu GTK 4 (`SystemView`) y Android/TV (`NativeSystemTab`).
4. **Botón «Buscar en Google» en simplificación de errores por IA**:
   - Backend: `_build_fault_google_query()` adjunta `google_query` y `sample_message` a los diagnósticos IA en `simplify_system_faults_with_ai()` y `_lookup_stored_fault_insights()`.
   - Web (`OverviewView.tsx`, `MoreView.tsx`), Ubuntu GTK 4 (`_build_google_error_url` + `_open_external_url`) y Android/TV (`openGoogleErrorSearch`).

## Verificaciones ejecutadas
- **Versiones desacopladas**: `VERSION=15.2.0`, `UBUNTU_VERSION=3.2.0`, `ANDROID_VERSION=3.2.0`.
- **Validaciones estáticas**:
  - `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`: **0 errores**.
  - `python3 -m py_compile server.py i18n_catalog.py desktop_app/*.py`: **0 errores** (`server.py`: `1.3M`, AST `653` sentencias).
  - Zero-Hardcoding (`/home/servidor`): **0 coincidencias**.
  - Manual SHA-256 idéntico entre `static/manual.html` y `docs/index.html`: `e8e5eca2d87312c1c968f8572d6c41e69c4732b23e149104f67acea5f32efd96`.
  - Integridad `i18n/dictionary.csv`: `1,561` filas de datos, `33` cols, `0` duplicados, sin doble CRLF; **`0` claves faltantes** en Web (`1,119` refs), Ubuntu (`337` refs) y Android (`172` refs).
- **Compilación**:
  - `npm run build`: **OK** (`5.56s`).
  - `packaging/build_deb.sh` + `dpkg -i dist/recursos-cockpit_3.2.0_amd64.deb`: **OK** (firmado GPG).
  - `packaging/build_apk.sh` (`recursos-cockpit_3.2.0.apk`): **OK** (firmado GPG; 2 avisos menores de variables sin usar en Kotlin: `routerPass` y `net`).
- **Pruebas en vivo (`http://127.0.0.1:8085`)**:
  - `GET /api/version`: `HTTP 200` (`73.2ms`) → `15.2.0` / `ubuntu=3.2.0` / `android=3.2.0` / `installed_deb=3.2.0`.
  - `GET /api/network/devices-db?refresh=1`: `HTTP 200` (`62.7ms`) → `63` dispositivos, **`all_sources=['asus', 'pihole']`**, **`bad_devs=0`**, `sources_status` exclusivo `{"asus", "pihole"}`, `router_wan_available: True`, `Router Asus · RT-AX56U`.
  - `GET /api/v1/telemetry/snapshot?bucket_profile=full`: `HTTP 200` (`5.3ms`) → `lan.iface='RT-AX56U'`, `lan.unit='bps'`, `60` puntos en `cpu`, `ram`, `lan` y `gpu`.
  - `GET /api/settings/credentials`: `HTTP 200` (`18.6ms`), migración automática Asus desde `.router_credentials.json`, sin secretos en texto plano, `edit_locked=False`.
  - `POST /api/settings/credentials` (`test_router`): `HTTP 200` (`322.8ms`, `RT-AX56U`).
  - `POST /api/settings/credentials` (`test_pihole`): `HTTP 200` (`15.2ms`, `1954` dispositivos, `73635` consultas hoy).
  - **Ciclo de bloqueo de edición**: `lock=200` → `save=423` → `legacy_save=423` → `bad_unlock=403` → `real_unlock=200`.
  - Rutas SPA: `/sistema/credenciales=200`, `/credenciales=200`.
  - Check `_build_fault_google_query()` y Ubuntu GTK 4 `_build_google_error_url()`: **OK**.
  - Nota: en el instante de la prueba `ai_fault_history` en SQLite estaba vacío (`0` filas); la generación de `google_query` se verificó unitariamente.
