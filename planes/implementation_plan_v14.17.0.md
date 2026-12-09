# Plan de Implementación v14.17.0 — Control, Reproducción y Edición de Doblaje IA (`ImmichDubbing`)

## 1. Justificación y ubicación
- **Dominio natural**: Vista `/programas` → pestaña `multimedia` (junto a `Emby`, `qBittorrent` e `ImmichVideoFace`), respetando la regla de no duplicar controles entre vistas. Alias de URL semánticos admitidos: `/programas/multimedia`, `/doblaje` y `/programas/doblaje`.
- **Motor existente**: `/home/servidor/servicios/immich-dubbing/batch_processor.py` + `/mnt/almacenamiento/servicios/immich-dubbing/db/dubbing.db` (`faster-whisper` + `Ollama Qwen 2.5` + `Coqui XTTS-v2`).

## 2. Arquitectura unificada (Zero-Hardcoding + `recursos_history.db` + Paridad Multiplataforma)
1. **Motor Python y Systemd**:
   - Entorno aislado en `/mnt/almacenamiento/servicios/immich-dubbing/.venv` (Python 3.11 + `faster-whisper`, `TTS`, `torch`, `torchaudio`, `soundfile`).
   - Mejoras en `batch_processor.py`: variables de entorno opcionales (`DUBBING_*`), tabla `video_segments` en `dubbing.db`, recuperación automática de filas huérfanas `IN_PROGRESS`/`DUBBING` al iniciar, CLI (`--scan-only`, `--limit N`, `--redub-video <path> --segments-json <json>`) y modo daemon continuo (ciclo cada `300 s` cuando no quedan pendientes).
   - Servicio `immich-dubbing.service` con cuotas cgroup v2 (`Nice=10`, `CPUQuota=1200%`, `MemoryHigh=8G`, `MemoryMax=10G`).
2. **Backend REST Zero-Trust (`server.py`)**:
   - Tablas históricas `dubbing_events` y `dubbing_snapshots` en `recursos_history.db`.
   - Autodescubrimiento dinámico `_discover_dubbing_config()`, telemetría cgroup v2 (`_get_dubbing_resource_usage`), progreso/ETA (`_compute_dubbing_progress`) e integración en `EXTRAS_CACHE["dubbing"]` y `/api/metrics`.
   - Endpoints protegidos por `check_trust_status`:
     - `GET /api/dubbing/status` (`status`, `q`, `limit`, `offset`)
     - `GET /api/dubbing/detail?video_id=<id>`
     - `GET /api/dubbing/thumb?video_id=<id>`
     - `GET /api/dubbing/subtitles?video_id=<id>&format=vtt`
     - `GET / HEAD /api/dubbing/video?video_id=<id>&track=dubbed|original` (con soporte `Range` `206 Partial Content`)
     - `POST /api/dubbing/action` (`start`, `stop`, `restart`, `start_ollama`, `scan_library`, `process_batch`, `save_translation`, `requeue_video`, `restore_original`).
3. **Clientes 100 % Paritarios**:
   - **Web**: `src/components/VideoDubbingPanel.tsx` + reproductor HTML5 con `<track kind="subtitles">`, conmutador `Doblado / Original`, subtítulo sincronizado y editor completo de frases (guardar rápido / guardar y re-doblar audio IA / restaurar original).
   - **Ubuntu Nativo (`GTK 4 + Libadwaita`)**: sección en `ProgramsView` + diálogo `VideoDubbingDialog` con `Gtk.MediaFile` + `Gtk.Picture` + `Gtk.MediaControls`, conmutador `Doblado / Original` y editor completo de frases.
   - **Android / Android TV (`Jetpack Compose + Material 3`)**: `NativeDubbingViews.kt` (`NativeDubbingSection` + `VideoDubbingEditorDialog` con `TextureView` + `MediaPlayer`, conmutador de pista y editor completo de frases).

## 3. Versiones objetivo
- Web + Backend (`./VERSION`): `14.16.0` → `14.17.0`
- Ubuntu `.deb` (`./UBUNTU_VERSION`): `2.9.0` → `2.10.0`
- Android `.apk` (`./ANDROID_VERSION`): `2.9.0` → `2.10.0`
