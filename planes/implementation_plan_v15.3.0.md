# Plan de Implementación — `v15.3.0` (Servidor/Web) · `v3.3.0` (Ubuntu `.deb` / Android `.apk`)

## 1. Objetivo
Consolidar y endurecer la arquitectura de telemetría de red tras la actualización de routers, garantizando en las tres plataformas (**Web React 19**, **Ubuntu GTK 4/Libadwaita** y **Android/TV Jetpack Compose**):

1. **Fuentes exclusivas Asus + Pi-hole con tolerancia a fallos parciales**:
   - Centralizar gráficas de caudal WAN/LAN e inventario de dispositivos exclusivamente en **Router Asus (SSH)** y **Pi-hole** (`local_db` / `remote_api` / `hybrid`).
   - Desactivar y aislar conectores heredados (`gateway_upnp`, `local_arp_neigh`, `host_nic_fallback`, `other_routers`).
   - Mantener memoria temporal acotada (*Last-Known-Good*, `300 s`) por fuente, exponiendo `sources_status.{asus,pihole}` (`healthy` | `stale` | `offline` | `unconfigured`, `stale_age_sec`, `last_ok_at`, `error`) y `telemetry_health` (`healthy` | `degraded` | `offline`).
2. **Módulo de credenciales en Ajustes y bloqueo de edición endurecido**:
   - Bóveda cifrada `AES-256-GCM` (`PBKDF2-HMAC-SHA256` 200k iteraciones), validación estricta de URLs/rutas Pi-hole y eliminación del formulario duplicado heredado en `NetworkDevicesModal.tsx`.
   - Confirmación explícita antes de bloquear la edición (`HTTP 423 Locked` en mutaciones) y reautenticación con clave maestra para desbloquear.
3. **Búsqueda sanitizada de errores en Google desde la simplificación por IA**:
   - Sanitización estricta en backend y en los 3 clientes (eliminando tokens Bearer/JWT/API keys, cookies, `password=`/`secret=`, credenciales embebidas en URLs, URLs e IPs privadas LAN, dominios `.local`/`.lan`, correos, MACs y UUIDs).
   - Panel persistente de error en el flujo de simplificación IA cuando falla el parseo JSON, la petición HTTP o la configuración de clave, con botón directo **«Buscar error en Google»** y **Reintentar**.
4. **Sincronización segura con GitHub y bloqueo anti-secretos**:
   - Crear `scripts/github_sync_guard.sh` (`--pre`, `--post`, `--scan`) con fetch/rebase seguro (`--autostash`, `rebase --abort` ante conflictos) y bloqueo obligatorio de push ante secretos o archivos sensibles.

## 2. Mapa de Archivos Modificados
- **Backend e i18n**: `server.py`, `i18n/dictionary.csv`, `vite.config.ts`.
- **Frontend Web**: `src/types/telemetry.ts`, `src/utils/formatters.ts`, `src/components/CredentialsSettingsPanel.tsx`, `src/components/NetworkDevicesModal.tsx`, `src/components/NetworkSecurityView.tsx`, `src/components/OverviewView.tsx`, `src/components/MoreView.tsx`.
- **Cliente Nativo Ubuntu (`.deb`)**: `desktop_app/native_views.py`.
- **Cliente Nativo Android/TV (`.apk`)**: `android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/{NativeProgramsSystemViews.kt,NativeOverviewEquipmentViews.kt,NativeNetworkViews.kt,NativeDialogs.kt,CockpitDashboard.kt}`.
- **Automatización, Versionado y Documentación**: `scripts/github_sync_guard.sh`, `VERSION`, `UBUNTU_VERSION`, `ANDROID_VERSION`, `README.md`, `planes/walkthrough_v15.3.0.md`.
