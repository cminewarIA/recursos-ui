# Walkthrough v14.21.1 — Verificación y Optimización Máxima de Hardware (`ImmichVideoFace` + `ImmichDubbing` + `Ollama`)

## Hardware Detectado
- **CPU**: Intel Xeon E5-2680 v4 @ 2.40GHz (**14 núcleos físicos / 28 hilos**, AVX2 + FMA)
- **RAM**: 23 GiB (~12 GiB disponibles)
- **GPU**: NVIDIA GeForce GTX 1650 (4096 MiB totales / ~3048–3115 MiB CUDA libres reales)

## Fallos Críticos Encontrados y Corregidos
1. **`XTTS-v2` roto por `ImportError`**: `transformers==5.27.0` eliminó `BeamSearchScorer`, impidiendo cargar `TTS 0.22.0`. Corregido fijando `transformers==4.46.3` (`tokenizers==0.20.3`, `huggingface-hub==0.36.2`) en `/mnt/almacenamiento/servicios/immich-dubbing/.venv`.
2. **Error `CUBLAS_STATUS_NOT_SUPPORTED` en `Whisper large-v3 int8_float16`**: provocado por mezclar `site-packages/nvidia/cu13/lib` (`libcublas.so.13`) con `/usr/local/lib/ollama/cuda_v12` (`libcublas.so.12`). Corregido usando **CUDA 12 puro** en `_preload_cuda_libraries()` y en `immich-dubbing.service`.
3. **Ollama `qwen2.5:3b` desbordado a CPU por 1 MiB**: con `num_ctx=4096`, `llama-server` proyectaba `2002 MiB` sobre `3025 MiB` libres (`1023 MiB` margen < `1024 MiB` requerido) y tardaba **144 s**. Reduciendo `num_ctx` a `2048` en `batch_processor.py` (con `OLLAMA_FLASH_ATTENTION=1` y `OLLAMA_KV_CACHE_TYPE=q8_0`), carga íntegro en la GTX 1650 y pasó a **3,79 s** (**0,43 s** de generación pura, **48,4 tok/s**).
4. **Pérdida de entorno CUDA al lanzar lotes desde la Web (`server.py` v14.21.1)**: añadido `_build_dubbing_subprocess_env(cfg)` para propagar `LD_LIBRARY_PATH` y `DUBBING_*` de `immich-dubbing.service` a `scan_library`, `process_batch` y `redub_video`.
5. **Bloqueos SQLite y reintento infinito de vídeo corrupto en `ImmichVideoFace`**: `ivf-state.sqlite3` y `dubbing.db` estaban en `journal_mode=delete` (se observaron `OperationalError: database is locked`). Migrados a **WAL** con `busy_timeout=30000`, y excluidos en `already_scanned()` los errores permanentes de contenedor (`moov atom not found`, `Invalid data found`, `No video stream`), eliminando el bucle cada 15 min por `NdL50t7V_720p.mp4`.
6. **Micro-ajuste en `batch_processor.py`**: comprobación de `limit` alcanzado antes de la espera cooperativa del guardián de Emby.

## Optimizaciones de Hardware Aplicadas
### `ImmichDubbing` (`/home/servidor/servicios/immich-dubbing/batch_processor.py`)
- **Orquestación GPU por fases (VRAM Time-Slicing)**: evita OOM en 4 GB VRAM alternando secuencialmente en CUDA:
  1. `Whisper large-v3` (`int8_float16`, `beam=5`, `BatchedInferencePipeline` `batch=8`) → descarga explícita de VRAM.
  2. `Ollama qwen2.5:3b` (`num_ctx=2048`, `keep_alive=0` al cerrar bloque) → descarga explícita de VRAM.
  3. `XTTS-v2` (`gpu=True`, **latentes de voz cacheados** con `get_conditioning_latents()` + `inference()` por frase) → descarga explícita de VRAM.
- `ffmpeg -threads 28` (hilos lógicos completos) y `OMP_NUM_THREADS=14` (núcleos físicos AVX2).
- `dubbing.db` en modo **WAL** (`synchronous=NORMAL`, `busy_timeout=30000`).
- Guarda cooperativa con `/run/emby-guardian-paused.json`.

### `ImmichVideoFace` (`/mnt/almacenamiento/servicios/immich-videoface/app/`)
- `state.py`: **SQLite WAL**, `timeout=30.0`, `busy_timeout=30000` y omisión de vídeos con corrupción permanente de contenedor.
- `video.py`: `ffmpeg -threads 0` y cola de frames `maxsize=32`.
- `faces.py`: `effective_rec_batch_size` elevado a `16–32` en CUDA.
- `cli.py`: guarda de VRAM para el segundo worker CUDA ajustada a `1100 MiB`.

### Unidades `systemd`
- `immich-videoface-scanner.service`: `CPUQuota=2600%`, `IVF_GPU_WORKERS=2`, `IVF_HWACCEL=cuda`, `IVF_REC_BATCH_SIZE=16`, `IVF_FRAME_CHUNK=16`.
- `immich-dubbing.service`: `CPUQuota=2800%`, `DUBBING_MIN_CUDA_VRAM_MB=2200`, `DUBBING_WHISPER_BATCH_SIZE=8`, `DUBBING_GPU_STAGE_BATCH=5`, `LD_LIBRARY_PATH` CUDA 12 puro.
- `ollama.service.d/override.conf`: `Nice=5`, `CPUWeight=200`, `IOWeight=200`, `IOSchedulingClass=best-effort`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`.

### Panel Web (`server.py` v14.21.1)
- `./VERSION` actualizado a `14.21.1` (PATCH), desplegado y `system-dashboard.service` activo.
- `_build_dubbing_subprocess_env(cfg)` inyecta CUDA/env en todos los subprocesos lanzados desde la interfaz.
- Etiqueta `whisper_model` en `/api/dubbing/status` ahora muestra `large-v3 (beam 5 · batch 8 · VAD · auto)`.

## Resultados Verificados en Vivo
- **`ImmichVideoFace`**:
  - `ivf-state.sqlite3`: `journal_mode=wal`.
  - `immich-videoface-scanner.service`: `active`, detecta `Nothing to scan.` sin bucle por `NdL50t7V_720p.mp4`.
  - `ivf.sh parity --samples 4`: **`PASS`** (IoU `0.98`/`0.96`, distancia coseno mediana `0.0492`, pico VRAM `1518 MiB` / `28.5 W`).
- **`ImmichDubbing` (`--limit 1`, vídeo real `3Jwva8Ay_720p.mp4`)**:
  - `dubbing.db`: `journal_mode=wal`.
  - Exit code `0`, `DUBBED`: `383 → 384`, backup guardado y MP4 actualizado en el NAS.
  - **Fase 1 (Whisper `large-v3 int8_float16`, `batch=8`)**: transcripción HQ en **5 s**, GPU pico **100 %** (`2708 MiB`, `40.83 W`) → descargado a `704 MiB`.
  - **Fase 2A (Ollama `qwen2.5:3b`, `num_ctx=2048`)**: benchmark verificado en **3,79 s** (**0,43 s** eval, **48,4 tok/s** en GPU) → descargado dejando `3079 MiB` libres.
  - **Fase 2B (`XTTS-v2 gpu=True` + latentes cacheados + FFmpeg 28 hilos)**: `2510 MiB` VRAM, audio remultiplexado con copia de seguridad.
- **APIs HTTP `200 OK`**:
  - `/api/version` (`14.21.1`), `/programas/reconocimiento`, `/programas/traductor`.
  - `/api/videoface/status` (`3735` escaneados, `1` corrupto aislado, `296` grupos).
  - `/api/dubbing/status`, `/api/dubbing/detail?video_id=3710`, `/api/dubbing/subtitles?video_id=3710` (`text/vtt`), `/api/dubbing/thumb?video_id=3710` (`image/jpeg`), `HEAD /api/dubbing/video?video_id=3710` (`200 video/mp4`, `125771407` bytes).
