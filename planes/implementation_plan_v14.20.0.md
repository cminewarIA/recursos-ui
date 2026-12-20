# Plan de Implementación · Autenticación Mutua TLS mTLS X.509 (`v14.20.0` · Ubuntu `2.12.0` · Android `2.13.0`)

## Objetivo
Permitir que cualquier dispositivo certificado mediante un **certificado cliente TLS X.509 (`.p12`)** se identifique con exactitud criptográfica en el handshake TLS de **Caddy (`verify_if_given`)** y acceda directamente al panel web desde cualquier navegador o red WAN/LAN **sin mostrar jamás la pantalla de contraseña maestra**, manteniendo bloqueo Zero-Trust estricto para equipos no autorizados y revocación instantánea.

## Diseño
1. **CA Privada Local (`.mtls_ca/`, excluida de Git y OTA)**:
   - Generada automáticamente al arrancar `server.py` (RSA `4096`, validez `10` años, `ca.key` con permisos `0600` y `ca.crt` con permisos `0644`).
   - Montada en solo lectura en `caddy_proxy` (`/etc/caddy/mtls_ca.crt:ro`).
2. **Certificados Cliente `.p12` por Dispositivo**:
   - Generados en memoria (la clave privada del cliente **nunca** se almacena en el servidor) con RSA `2048`, EKU `CLIENT_AUTH`, validez `3` años y contraseña aleatoria de importación.
   - En `trusted_devices.json` solo se persisten metadatos públicos (`mtls_fingerprint`, `mtls_serial`, `mtls_issued_at`, `mtls_expires_at`, `mtls_revoked`, `mtls_last_used_at`).
3. **Validación Anti-Spoofing en `server.py`**:
   - Caddy valida la cadena TLS contra `/etc/caddy/mtls_ca.crt` (`mode verify_if_given`) y reenvía `X-MTLS-Client-Fingerprint`, `X-MTLS-Client-Serial`, `X-MTLS-Client-Subject` y `X-MTLS-Client-Issuer`.
   - `server.py` acepta dichas cabeceras **únicamente** cuando el socket directo proviene de un proxy inverso de confianza (`_is_trusted_proxy_ip`), compara la huella SHA-256 en tiempo constante (`hmac.compare_digest`), comprueba expiración y revocación, y emite la cookie `_sysmon_trust` en el propio `GET /`.
4. **Paridad Multiplataforma**:
   - **Web** (`MoreView.tsx`), **Ubuntu GTK 4** (`desktop_app/native_views.py`) y **Android / Android TV** (`NativeProgramsSystemViews.kt` con `KeyChain.createInstallIntent()`) permiten emitir, renovar, ver contraseña/huella, instalar y revocar certificados `.p12`.
