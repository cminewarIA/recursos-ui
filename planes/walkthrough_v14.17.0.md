# Walkthrough · Integración de ImmichDubbing (`v14.17.0` · Ubuntu `2.10.0` · Android `2.10.0`)

## 1. Resumen Ejecutivo
Se ha integrado el motor local de traducción y doblaje de vídeos **ImmichDubbing** (`faster-whisper` + `Ollama` + `Coqui XTTS-v2`) dentro del apartado **Programas → Multimedia** (`/programas/multimedia`) con paridad completa en **Web (React 19)**, **Ubuntu Nativo (GTK 4 + Libadwaita)** y **Android / Android TV (Jetpack Compose + Material 3)**, siguiendo estrictamente las normas de cero hardcoding, persistencia SQLite WAL unificada (`recursos_history.db`) e internacionalización centralizada en `i18n/dictionary.csv`.

---

## 2. Arquitectura y Cambios Realizados

### Motor IA & Servicio Systemd (Host)
- **Entorno Python 3.11 persistente** en `/mnt/almacenamiento/servicios/immich-dubbing/.venv` (`torch 2.15.0+cu132`, `torchaudio 2.11.1`, `faster-whisper 1.2.1`, `tts 0.22.0`, `soundfile 0.14.0`).
- **Script [`batch_processor.py`](file:///home/servidor/servicios/immich-dubbing/batch_processor.py)**:
  - Carga perezosa de librerías ML (`_ensure_ml_imports(need_tts=...)`) para ejecutar `--help` y `--scan-only` en ~`0.14 s`.
  - Variables de entorno configurables (`DUBBING_NAS_DIR`, `DUBBING_DATA_DIR`, `DUBBING_DB_PATH`, `DUBBING_OLLAMA_URL`, `DUBBING_OLLAMA_MODEL`, `DUBBING_WHISPER_MODEL`, `DUBBING_DEVICE`).
  - Nueva tabla `video_segments` (`video_path`, `seq`, `start_sec`, `end_sec`, `text_orig`, `text_es`) para edición granular de traducción y subtítulos.
  - Recuperación automática de trabajos huérfanos (`IN_PROGRESS` / `DUBBING` -> `PENDING`) al arrancar el demonio, bucle continuo cada `300 s`, y nuevos modos CLI: `--scan-only`, `--limit N`, `--redub-video <path> --segments-json <json>`.
  - Refactoreo compartido `_render_dubbed_audio_and_remux()` entre el doblaje automático y el re-doblaje neuronal editado manualmente.
- **Servicio `/etc/systemd/system/immich-dubbing.service`**:
  - Ejecución en CPU (`DUBBING_DEVICE=cpu`, `Nice=10`, `CPUQuota=1200%`, `MemoryHigh=8G`, `MemoryMax=10G`) para convivir sin provocar CUDA OOM con `immich-videoface-scanner.service` en la GPU de 4 GB.
  - Deshabilitado inicialmente (`inactive`) para control directo desde el panel.

### Backend Zero-Trust (`server.py` · `v14.17.0`)
- Detección dinámica en tiempo de ejecución (`_discover_dubbing_config()`), sin rutas ni dominios fijos del servidor físico.
- Tablas unificadas en `recursos_history.db`: `dubbing_events` y `dubbing_snapshots`.
- Telemetría de recursos cgroup v2 en vivo (`_get_dubbing_resource_usage()`: CPU %, RAM MB/límite, GPU/VRAM, procesos/hilos) y progreso estimado (`_compute_dubbing_progress()`).
- Endpoints REST protegidos bajo autenticación Zero-Trust (`X-Device-Token` / red de confianza):
  - `GET /api/dubbing/status` (filtros `DUBBED`, `PENDING`, `ERROR`, `SKIPPED`, `ALL`, búsqueda, progreso, recursos cgroup v2, eventos SQLite y logs).
  - `GET /api/dubbing/detail?video_id=<id>` (metadatos FFprobe, estado de audio original/backup y segmentos extraídos de `video_segments` o directamente de `0:s:0` vía `ffmpeg`).
  - `GET /api/dubbing/subtitles?video_id=<id>&format=vtt` (`text/vtt`).
  - `GET /api/dubbing/thumb?video_id=<id>` (miniatura JPEG cacheada bajo demanda).
  - `GET /HEAD /api/dubbing/video?video_id=<id>&track=dubbed|original` con soporte completo **HTTP `206 Partial Content`** (`Accept-Ranges: bytes`, `Content-Range`).
  - `POST /api/dubbing/action`: `start`, `stop`, `restart`, `start_ollama`, `scan_library`, `process_batch`, `save_translation` (guardado rápido de subtítulos en MP4 vía `ffmpeg` o re-doblaje neuronal XTTS-v2), `requeue_video` y `restore_original`.

### Clientes con Paridad Multiplataforma
- **Web React 19**: [`src/components/VideoDubbingPanel.tsx`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/VideoDubbingPanel.tsx) integrado en [`AppsMediaView.tsx`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/AppsMediaView.tsx), búsqueda rápida en [`GlobalSearchModal.tsx`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/GlobalSearchModal.tsx) y alias de rutas (`/doblaje`, `/dubbing`). Reproductor HTML5 con pista WebVTT `<track>`, fallback autenticado `blob:`, conmutador pista doblada vs original y editor completo de frases/tiempos.
- **Ubuntu GTK 4 + Libadwaita (`2.10.0`)**: `VideoDubbingDialog` y sección en `ProgramsView` en [`desktop_app/native_views.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/native_views.py) con reproductor nativo `Gtk.MediaFile` + `Gtk.Picture` + `Gtk.MediaControls`, subtítulo vivo sincronizado cada `250 ms` y editor nativo de líneas. Corregidos durante la auditoría AST 3 bugs de llamadas a helpers locales (`_make_vf_res_tile`, `_fmt_vf_elapsed` y actualización directa de los widgets de recursos).
- **Android / Android TV Jetpack Compose (`2.10.0`)**: [`NativeDubbingViews.kt`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeDubbingViews.kt) + [`ApiService.kt`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/data/ApiService.kt) (`downloadDubbingVideoToCache`) + [`NativeProgramsSystemViews.kt`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeProgramsSystemViews.kt) + [`CockpitDashboard.kt`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/CockpitDashboard.kt).

### Internacionalización (`i18n/dictionary.csv`)
- Añadidas `61` claves `apps.dubbing.*` en las `33` columnas de idioma (`1432` filas totales verificadas).

---

## 3. Verificaciones y Depuración Ejecutadas (Todas Pasadas)
| Comprobación | Resultado Exacto |
|---|---|
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | `0` errores |
| `npx eslint src/components/... src/types/telemetry.ts src/utils/formatters.ts` | `0` errores |
| `python3 -m py_compile` (`server.py`, `desktop_app/*.py`, `batch_processor.py`) | Salida `0` en todos los archivos |
| Auditoría AST de símbolos en `desktop_app/native_views.py` | `AST_AUDIT_DONE` (`0` llamadas inválidas) |
| Verificación `Zero-Hardcoding` | `0` rutas `/home/servidor` en código fuente del proyecto |
| Integridad `i18n/dictionary.csv` | `33` columnas uniformes, `1432` filas, `0` duplicados, `61/61` claves `apps.dubbing.*` presentes |
| Prueba aislada SRT/VTT + remux FFmpeg sobre MP4 sintético (`/tmp`) | `SRT_VTT_ROUNDTRIP_OK` y `SYNTHETIC_MP4_REMUX_OK` |
| Arranque rápido CLI `batch_processor.py --help` (venv 3.11) | Exit `0` en `0.14 s` |
| `npm run build` (`vite 8.3.8`) | Construido en `6.80 s` (`dist/` + `static/index.html`) |
| `bash ./packaging/build_deb.sh` + `sudo dpkg -i` | `recursos-cockpit_2.10.0_amd64.deb` firmado GPG e instalado (`ii recursos-cockpit 2.10.0`) |
| Prueba GTK 4 Wayland (`ProgramsView._render_dubbing`) | Renderizado correcto contra `:8085` sin tracebacks |
| `bash ./packaging/build_apk.sh` (Gradle + lintRelease) | `BUILD SUCCESSFUL in 1m 42s`, `recursos-cockpit_2.10.0.apk` firmado |
| Despliegue y pruebas HTTP reales en `http://127.0.0.1:8085` | `/api/dubbing/status` (`200`, `391` doblados, `2255` pendientes), `/api/dubbing/detail` (`200`, `10` segmentos), `/api/dubbing/subtitles` (`200 WEBVTT`), `/api/dubbing/thumb` (`200 JPEG`), `/api/dubbing/video` (`206 Partial Content` en `dubbed` y `original`), `/api/metrics` incluye `dubbing` |
| Estado de servicios tras pruebas | `system-dashboard.service`: `active`; `immich-videoface-scanner.service`: `active`; `immich-dubbing.service`: `inactive` |
