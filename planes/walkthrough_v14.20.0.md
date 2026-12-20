# Walkthrough · Autenticación Mutua TLS mTLS X.509 (`v14.20.0` · Ubuntu `2.12.0` · Android `2.13.0`)

## 1. Resumen Ejecutivo
Se ha implementado soporte completo de **certificados de cliente TLS reales (`mTLS X.509`, archivo `.p12`)** validados por **Caddy (`verify_if_given`)** con paridad en **Backend (`v14.20.0`)**, **Web (React 19)**, **Ubuntu Nativo (GTK 4 `2.12.0`)** y **Android / Android TV (Jetpack Compose `2.13.0`)**.

Cualquier dispositivo con un `.p12` emitido e instalado se identifica con exactitud criptográfica desde el propio handshake TLS en **cualquier navegador o red (LAN/WAN)** y entra directamente al panel **sin mostrar jamás la pantalla de contraseña maestra**, incluso sin cookies ni `localStorage`.

---

## 2. Arquitectura y Cambios Implementados

### Backend PKI & Validación Anti-Spoofing ([`server.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/server.py))
- **CA Privada Local (`.mtls_ca/`)**: excluida de Git (`.gitignore`) y de actualizaciones OTA (`_download_and_apply_github_tarball`). Generada automáticamente al arrancar `server.py` (RSA `4096`, `10` años, `ca.key` `0600` y `ca.crt` `0644`).
- **Emisión `.p12` en memoria (`issue_mtls_client_cert_p12`)**: RSA `2048`, EKU `CLIENT_AUTH`, validez `3` años, contraseña aleatoria legible de `12` caracteres; la clave privada de cliente **nunca** se almacena en el servidor. En `trusted_devices.json` se guardan únicamente metadatos públicos (`mtls_fingerprint`, `mtls_serial`, `mtls_issued_at`, `mtls_expires_at`, `mtls_revoked`, `mtls_last_used_at`).
- **Validación mTLS en `check_trust_status`**: `_extract_verified_mtls_from_headers` solo acepta cabeceras `X-MTLS-Client-*` si el socket directo proviene de un proxy inverso de confianza (`_is_trusted_proxy_ip`), compara la huella SHA-256 en tiempo constante (`hmac.compare_digest`), comprueba expiración y revocación, y emite cookie `_sysmon_trust` en el propio `GET /`.
- **Preservación en consolidación de dispositivos**: actualizado `consolidate_devices_by_hardware()` para conservar siempre los metadatos `mtls_*` más recientes al fusionar clientes del mismo equipo físico.
- **Endpoints REST**:
  - `GET /api/auth/mtls/ca` (descarga `recursos-cockpit-ca.crt`).
  - `POST /api/auth/mtls/issue` (emite/renueva `.p12`).
  - `POST /api/auth/mtls/revoke` (revocación inmediata sin reiniciar Caddy).
  - Metadatos `mtls_*` expuestos en `GET /api/auth/devices` y `verified_by_mtls` en `GET /api/auth/status`.

### Proxy Inverso Caddy (`/home/servidor/servicios/caddy/`)
- Backups creados: `Caddyfile.bak_pre_mtls` y `docker-compose.yml.bak_pre_mtls`.
- Volumen solo lectura añadido en `docker-compose.yml`: `/home/servidor/servicios/dashboard/.mtls_ca/ca.crt:/etc/caddy/mtls_ca.crt:ro`.
- En `recursos.cminewar.duckdns.org` (`Caddyfile`): activado `client_auth { mode verify_if_given ... }` y reenvío de `X-MTLS-Client-Fingerprint`, `X-MTLS-Client-Serial`, `X-MTLS-Client-Subject` y `X-MTLS-Client-Issuer`.

### Paridad Multiplataforma & i18n
- **Web**: [`MoreView.tsx`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/MoreView.tsx) y [`telemetry.ts`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/types/telemetry.ts) — pastilla `mTLS X.509`, botón `Certificado .p12` / `Renovar .p12`, modal con contraseña copiable, huella SHA-256, caducidad, instrucciones de importación y botón `Revocar mTLS`.
- **Ubuntu GTK 4 (`2.12.0`)**: [`desktop_app/native_views.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/native_views.py) — guarda `.p12` en `~/Descargas` (`0600`), muestra `Adw.AlertDialog` con copia de contraseña e importación opcional a Chrome/Chromium (`pk12util` cuando está disponible), más botón `Revocar mTLS`.
- **Android / Android TV (`2.13.0`)**: [`NativeProgramsSystemViews.kt`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeProgramsSystemViews.kt) — lanza el instalador nativo `KeyChain.createInstallIntent()` con el `.p12` embebido, copia de contraseña al portapapeles y revocación mTLS.
- **i18n**: `19` claves `devices.mtls_*` / `devices.verification_mtls` añadidas en las `33` columnas de [`i18n/dictionary.csv`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/i18n/dictionary.csv) (`1496` filas totales).

---

## 3. Verificaciones Ejecutadas
| Prueba | Resultado |
|---|---|
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | `0` errores |
| `python3 -m py_compile` (`server.py`, `desktop_app/*.py`) | OK |
| `i18n` + `Zero-Hardcoding` | `CHECKS_OK zero_hardcoding=OK csv_rows=1496 mtls_keys=17 missing=0` |
| `npm run build` (`vite 8.3.8`) | Construido en `8.08 s` |
| `build_deb.sh` + `dpkg -i` | `recursos-cockpit_2.12.0_amd64.deb` firmado GPG e instalado |
| `build_apk.sh` (`Gradle` + `lintVitalRelease`) | `BUILD SUCCESSFUL in 1m 53s`, `recursos-cockpit_2.13.0.apk` firmado |
| Caddy `caddy validate` + `docker compose up -d` | `Valid configuration` |
| Test 1: HTTPS sin `.p12` (`verify_if_given`) | `200 OK` (`version=14.20.0`) |
| Test 2: Handshake mTLS real `.p12` vía Caddy v2.11.9 | `A_CADDY_REAL_MTLS: 0 trusted=True mtls=True` |
| Test 3: Acceso WAN (`8.8.8.8`) con huella válida tras consolidación | `200 OK`, `has_masterKeyInput=False`, `set_cookie=True` |
| Test 4: Anti-spoofing (huella falsa desde WAN) | `403 Forbidden` |
| Test 5: Revocación inmediata (`POST /api/auth/mtls/revoke`) | `403 Forbidden` |
