# Plan de Implementación — `v15.2.0` / Ubuntu `3.2.0` / Android `3.2.0`

**Objetivos**:
1. Sincronizar con GitHub al inicio del proceso (e integrar el ajuste de TTL de `_check_ollama_online` presente en producción).
2. Centralizar **exclusivamente** en el **Router Asus (SSH)** y en **Pi-hole** la obtención de datos para gráficas de red y catálogo de dispositivos (eliminando fuentes `gateway` UPnP, `arp` local `ip neigh`, `server` sintético y respaldos de NIC local del host en gráficas de red/dispositivos).
3. Implementar un **módulo unificado de Credenciales en Ajustes** (`/sistema/credenciales` en Web, subpestaña `credentials` en Ubuntu GTK 4 y Android/TV) respaldado por bóveda cifrada local AES-256-GCM (`.system_credentials.vault`), con **función de Bloqueo de Edición** (`edit_locked`, persistida y exigida en backend con `HTTP 423 Locked` y desbloqueo por contraseña maestra).
4. Integrar un botón **"Buscar en Google"** al utilizar la **simplificación de errores por IA** en Web, Ubuntu GTK 4 y Android/TV.
5. Compilar, verificar en vivo, actualizar `README.md` y `./planes/`, y sincronizar con GitHub al finalizar.

## Cambios principales
- **Backend (`server.py`)**:
  - Bóveda unificada cifrada AES-256-GCM (`BASE_DIR/.system_credentials.vault`, `0600`) con migración automática desde `.router_credentials.json` y soporte para `router`, `pihole` (`local_db` / `remote_api` / `hybrid`) y `services` (`gemini_api_key`, `immich_url`, `immich_api_key`, `duckdns_domain`, `duckdns_token`, `telegram_bot_token`).
  - Bloqueo de edición `edit_locked` persistido, aplicado en `POST /api/settings/credentials` y `POST /api/network/router-credentials` (`HTTP 423 Locked`) y desbloqueable solo con `ADMIN_MASTER_KEY` mediante `POST /api/settings/credentials/lock`.
  - `_get_pihole_paths()` + soporte opcional de API Pi-hole v6 (`/api/auth`, `/api/stats/summary`, `/api/network/devices`).
  - Centralización exclusiva de gráficas WAN/LAN y catálogo de dispositivos en **Router Asus (SSH)** + **Pi-hole** (cero fuentes `gateway`/`arp`/`server` ni fallback a NIC local).
  - Helper `_build_fault_google_query()` adjuntando `google_query` y `sample_message` en diagnósticos IA.
  - Ajuste de TTL en `_check_ollama_online` (`180s` online / `30s` offline) recogido desde producción.
- **i18n (`./i18n/dictionary.csv`)**: claves de credenciales, bloqueo de edición y búsqueda en Google en las 31 columnas de idioma.
- **Web (`src/`) y Manual (`static/manual.html`, `docs/index.html`)**:
  - Nuevo componente `CredentialsSettingsPanel.tsx` en `/sistema/credenciales` (`/credenciales`).
  - `NetworkDevicesModal.tsx`, `OverviewView.tsx`, `NetworkSecurityView.tsx` y `ExpandedChartModal.tsx` centralizados exclusivamente en Asus + Pi-hole.
  - Botón **Buscar en Google** en diagnósticos IA de `OverviewView.tsx` y `MoreView.tsx`.
- **Ubuntu GTK 4 (`desktop_app/`)**: subpestaña `credentials` con bloqueo/desbloqueo por contraseña maestra, red/dispositivos exclusivos Asus + Pi-hole y botón **Buscar en Google** en alertas IA.
- **Android / TV (`android_app/`)**: subpestaña `credentials` en `NativeSystemTab`, red/dispositivos/widget exclusivos Asus + Pi-hole y botón **Buscar en Google** en alertas IA.

## Versiones desacopladas
- `VERSION`: `15.2.0`
- `UBUNTU_VERSION`: `3.2.0`
- `ANDROID_VERSION`: `3.2.0`
