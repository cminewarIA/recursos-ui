# Plan de Implementación v14.9.0 / Nativo v2.2.0 — Integración de ImmichVideoFace en Recursos Cockpit

## 1. Justificación y Coherencia de Dominio
- **Ubicación lógica (`/programas/multimedia` con alias `/videoface`)**: Siguiendo el principio de coherencia por dominio (sin redundancias entre vistas), el módulo de reconocimiento facial en vídeos (`ImmichVideoFace`) se integra en la subvista **Multimedia** de `/programas` (`/programas/multimedia`, alias `/programas/videoface` y `/videoface`) junto a Emby y qBittorrent.
- **Portabilidad y Zero-Hardcoding**:
  - `server.py` descubre la instalación del servicio de forma 100 % dinámica mediante `RECURSOS_VIDEOFACE_DIR`, rutas relativas (`../immich-videoface`, `~/servicios/immich-videoface`, `/opt/immich-videoface`), lectura de `config.toml` con `tomllib`, lectura en memoria de `.env` (sin exponer secretos al cliente), descubrimiento dinámico de la unidad systemd (`systemctl list-unit-files`) y detección del archivo de log (`RECURSOS_VIDEOFACE_LOG`, `IVF_LOG_FILE`, `/var/log/...`).
  - Se evita abrir un servidor web paralelo inseguro en puerto 8087: toda la supervisión, visor de grupos faciales pendientes (`crop_jpeg`), asignaciones (`promote`), lotes manuales (`scan_batch`), comprobación (`check`), aplicación (`commit`) y reversión (`undo`) pasan por las APIs Zero-Trust de `server.py`.

## 2. Arquitectura y Cambios por Capa
1. **Servicio Subyacente (`ImmichVideoFace`)**:
   - Instalación aislada NVMe (código y `.venv` con `uv` + CUDA) y persistencia/logs en HDD (base SQLite `ivf-state.sqlite3`, modelos `insightface`, informes y `full_scan.log`).
   - Adaptación dinámica en `immich_db.py` para compatibilidad con esquemas PostgreSQL modernos de Immich (`personGroupId` además de `personId`/`id`) y liberación explícita de memoria entre lotes en `cli.py`.
   - Worker continuo `scan_worker.py` con guardias anti-bloqueo (RAM disponible, VRAM libre, actividad de Emby, disponibilidad de Immich y NAS) y unidad systemd endurecida (`MemoryHigh`, `MemoryMax`, `MemorySwapMax`, `OOMScoreAdjust`, `Nice`, `IOSchedulingClass=idle`, `CPUQuota`).
2. **Backend (`server.py` + `recursos_history.db`)**:
   - Tabla `videoface_events` en `recursos_history.db` para auditoría persistente local.
   - Resumen ligero en `/api/metrics` (`payload["videoface"]`) y extensión dinámica de `systemd_services` si la unidad está instalada.
   - Endpoints Zero-Trust: `GET /api/videoface/status`, `GET /api/videoface/crop?cluster_id=...`, `POST /api/videoface/action`.
3. **Diccionario (`./i18n/dictionary.csv`)**:
   - 38 claves `apps.videoface.*` con 33 columnas íntegras.
4. **Interfaz Web React 19 (`Alethia × Zeus Vision`)**:
   - Nuevos tipos en `src/types/telemetry.ts`, alias de enrutamiento en `src/utils/formatters.ts`, componente modular en 3 capas `src/components/VideoFacePanel.tsx` e integración en `src/components/AppsMediaView.tsx`.
5. **Paridad Nativa Multiplataforma**:
   - Ubuntu GTK 4 (`desktop_app/native_views.py`): grupo `Adw.PreferencesGroup` con estado, KPIs, último log y controles `Iniciar`/`Detener` + `Escanear lote`.
   - Android / Android TV Jetpack Compose (`NativeProgramsSystemViews.kt`): `ElevatedCard` Material 3 en la rama `"media"` con KPIs y botones con foco D-Pad.
6. **Versionado Desacoplado**:
   - `./VERSION`: `14.9.0`, `./UBUNTU_VERSION`: `2.2.0`, `./ANDROID_VERSION`: `2.2.0`.
