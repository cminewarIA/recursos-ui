# Plan de Implementación v14.21.0 (Ubuntu v2.13.0 · Android v2.14.0)

## Objetivo
Separar **Reconocimiento Facial (`ImmichVideoFace`)** y **Traductor / Doblaje IA (`ImmichDubbing`)** de la subpestaña **Multimedia (`/programas/multimedia`)** para que cada uno cuente con su propio sub-apartado independiente y URL semántica propia dentro de **Programas (`/programas`)**, manteniendo paridad funcional 100 % nativa en **Web (React 19)**, **Ubuntu (GTK 4 + Libadwaita)** y **Android / Android TV (Jetpack Compose + Material You)**.

## Justificación Arquitectónica (`GEMINI.md`)
- **Regla 3.1 (Coherencia por Dominio)**: Emby y qBittorrent pertenecen a reproducción/descargas (`/programas/multimedia`). Los flujos de IA sobre vídeos (`ImmichVideoFace` y `ImmichDubbing`) son herramientas independientes con paneles extensos de progreso, recursos cgroup v2, colas, editores y controles propios. Darles subpestañas dedicadas reduce la saturación vertical y agiliza el acceso.
- **Regla 3.6 (Deep-Linking Independiente)**: Cada submenú debe ser una página independiente con su propia ruta semántica sincronizada con `History API` y admitida por `server.py` sin `404`.
- **Regla 4 (i18n Centralizada)**: Nuevas claves `apps.subtabs.videoface` y `apps.subtabs.dubbing` registradas en las 33 columnas de `./i18n/dictionary.csv`.
- **Regla 5.5 (Paridad Nativa)**: Replicación exacta en Ubuntu GTK 4 (`ProgramsView`) y Android/TV Compose (`NativeProgramsTab`), incluyendo sus respectivos buscadores globales.
- **Regla 6 (Versionado `MINOR` Desacoplado)**:
  - `./VERSION`: `14.20.0` → `14.21.0`
  - `./UBUNTU_VERSION`: `2.12.0` → `2.13.0`
  - `./ANDROID_VERSION`: `2.13.0` → `2.14.0`

## Nueva Estructura de `/programas` (7 sub-apartados)
| ID interno (Web / Ubuntu / Android) | Ruta canónica | Alias admitidos | Contenido |
| :--- | :--- | :--- | :--- |
| `processes` | `/programas/procesos` | `process`, `procesos` | Gráfica apilada 24h + tabla de procesos |
| `containers` / `docker` | `/programas/contenedores` | `containers`, `docker` | Contenedores Docker |
| `services` | `/programas/servicios` | `services`, `systemd`, `aplicaciones` | Unidades systemd |
| `media` | `/programas/multimedia` | `media`, `multimedia`, `descargas`, `downloads`, `emby`, `torrents` | Emby y qBittorrent |
| `videoface` | `/programas/reconocimiento` | `videoface`, `reconocimiento`, `reconocimiento-facial`, `caras`, `faces`, `facial`, `immich` | Reconocimiento facial IA (`ImmichVideoFace`) |
| `dubbing` | `/programas/traductor` | `dubbing`, `traductor`, `traduccion`, `doblaje`, `subtitulos` | Traductor y doblaje IA (`ImmichDubbing`) |
| `bots` / `telegram` | `/programas/bots` | `bots`, `bot`, `telegram` | Bot de Telegram |

## Verificación Planificada
1. `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`
2. `python3 -m py_compile server.py desktop_app/recursos_app.py desktop_app/native_views.py`
3. Auditoría de `./i18n/dictionary.csv` (33 columnas exactas, 0 duplicados) y comprobación Zero-Hardcoding.
4. Auditoría AST de `ProgramsView` en `desktop_app/native_views.py`.
5. `npm run build`, `packaging/build_deb.sh` + instalación local `.deb`, y `packaging/build_apk.sh`.
6. Despliegue a `/home/servidor/servicios/dashboard` (preservando `.mtls_ca/`, `recursos_history.db`, `.admin_master_key`, `trusted_devices.json`) y reinicio de `system-dashboard.service`.
7. Verificación HTTP `200` en `/api/version` (`14.21.0`) y todas las rutas nuevas y alias, más prueba de instanciación GTK 4 de `ProgramsView` comprobando las 7 subpestañas.
