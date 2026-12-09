# Walkthrough · Optimización ASR & Traducción Hardware-Aware (`v14.17.1`)

## 1. Objetivo
Maximizar la precisión del reconocimiento de voz/texto y traducción en **ImmichDubbing** aprovechando al máximo el hardware del servidor (**Intel Xeon E5-2680 v4** con `14` núcleos físicos / `28` hilos AVX2 + detección dinámica de GPU CUDA libre) sin colisionar por VRAM con `immich-videoface-scanner.service`.

---

## 2. Cambios Realizados

### 1. Motor de Doblaje ([`/home/servidor/servicios/immich-dubbing/batch_processor.py`](file:///home/servidor/servicios/immich-dubbing/batch_processor.py))
- **Modelo y Decodificación de Máxima Precisión**:
  - Modelo por defecto actualizado de `base` a **`large-v3`** (cacheado localmente).
  - Decodificación HQ (`transcribe_audio_hq`) con `beam_size=5`, `best_of=5`, `patience=1.2`, escala de temperaturas `(0.0, 0.2, 0.4, 0.6, 0.8)`, **`Silero VAD`** (`threshold=0.40`, `min_speech_duration_ms=200`, `min_silence_duration_ms=450`, `speech_pad_ms=250`), **`word_timestamps=True`** (afinando cada segmento a la palabra inicial/final), `condition_on_previous_text=False`, `hallucination_silence_threshold=1.5`, `compression_ratio_threshold=2.2`, `log_prob_threshold=-0.85`, `no_speech_threshold=0.55`, `repetition_penalty=1.12` y `no_repeat_ngram_size=3`.
  - Filtrado de segmentos por confianza (`no_speech_prob > 0.72` y `avg_logprob < -1.0`) y descarte de alucinaciones conocidas (`KNOWN_HALLUCINATIONS`).
- **Aprovechamiento Hardware Real (`_detect_physical_cores()` y `_resolve_whisper_runtime()`)**:
  - Detección dinámica de los `14` núcleos físicos en `/sys/devices/system/cpu/*/topology/*` para fijar `OMP_NUM_THREADS=14`, `MKL_NUM_THREADS=14`, `OPENBLAS_NUM_THREADS=14`, `NUMEXPR_NUM_THREADS=14`, `CT2_USE_EXPERIMENTAL_PACKED_GEMM=1` y `torch.set_num_threads(14)` (evitando contención Hyper-Threading/caché L3 en operaciones AVX2 GEMM).
  - Selección híbrida `DUBBING_DEVICE=auto`: comprueba la VRAM libre real vía `torch.cuda.mem_get_info()`. Si `free_mb >= 2500 MB`, ejecuta Whisper en **CUDA `int8_float16`** (y XTTS-v2 en GPU); si VideoFace ocupa la GPU, conmuta automáticamente a **CPU AVX2 `int8`** (`num_workers=1`) con fallback seguro anti-OOM.
- **Preprocesado Vocal FFmpeg (`extract_asr_audio()`)**:
  - Cadena de filtrado exclusiva para ASR (`asr_clean.wav`): `highpass=f=80,lowpass=f=7600,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5:LRA=11` (con fallback automático al flujo sin filtrar si un contenedor corrupto falla), conservando `full_audio.wav` intacto para clonación XTTS-v2 y mezcla con ducking.
- **Detección Multi-Ventana y Cero Doble Transcripción**:
  - En vídeos de `<= 120 s`, la evaluación inicial ejecuta una sola pasada HQ completa (`precomputed_segments`) reutilizada directamente sin volver a transcribir.
  - En vídeos `> 120 s`, sondea `[0s..60s]` y, si no detecta habla, una segunda ventana en el `40 %` de la duración antes de marcar `SKIPPED_NO_SPEECH`.
- **Traducción Contextual en Ollama (`translate_uncensored()`)**:
  - Procesamiento por bloques de `20` frases con las `2` últimas líneas traducidas como contexto, idioma origen explícito en prompt y `options: {"temperature": 0.25, "num_ctx": 4096, "num_thread": 14}`.

### 2. Unidad Systemd (`/etc/systemd/system/immich-dubbing.service`)
- Variables configuradas: `DUBBING_WHISPER_MODEL=large-v3`, `DUBBING_DEVICE=auto`, `DUBBING_BEAM_SIZE=5`, `DUBBING_PATIENCE=1.2`, `DUBBING_VAD_THRESHOLD=0.40`, `DUBBING_MIN_CUDA_VRAM_MB=2500`.
- Cuotas hardware ampliadas: `Nice=5`, `CPUQuota=2600%`, `MemoryHigh=12G`, `MemoryMax=16G`.

### 3. Backend (`v14.17.1`) y Documentación
- [`server.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/server.py): `_discover_dubbing_config()` inspecciona en caché (30 s) `systemctl show -p Environment --value <unit_name>` vía `shlex.split` y expone dinámicamente `whisper_model = "large-v3 (beam 5 · VAD · auto)"`.
- [`VERSION`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/VERSION): actualizada a `14.17.1` (`UBUNTU_VERSION=2.10.0`, `ANDROID_VERSION=2.10.0` sin cambios).
- [`README.md`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/README.md): documentado el nuevo perfil optimizado de ImmichDubbing.

---

## 3. Verificaciones Ejecutadas
- `python3 -m py_compile server.py /home/servidor/servicios/immich-dubbing/batch_processor.py`: **OK** (exit `0`).
- Zero-Hardcoding check en `server.py`: **`ZERO_HARDCODING_OK`** (`0` ocurrencias de rutas fijas).
- CLI `--help` del venv Python 3.11: **`HELP_OK in 0.14s`**.
- **Prueba real end-to-end del pipeline ASR** (solo lectura, sobre 20 s de `Dragon Ball_130.mp4`):
  - Núcleos detectados: `PHYSICAL_CORES = 14`.
  - Auto-selección hardware: `RUNTIME: cpu int8 | VRAM libre 437/3728 MB < 2500 MB (GPU ocupada, usando 14 núcleos AVX2)`.
  - Tiempos y precisión: `LOAD=22.79s | FFMPEG_ASR=1.87s | ASR=27.89s (RTF=1.39) | lang=ja (0.98) | segs=5 | peak_rss=4676MB`.
  - Transcripción obtenida con `word_timestamps`: `5` segmentos precisos (`[0.71->4.47]` .. `[15.65->19.81]`) incluyendo ortografía exacta (`スポボビッチ`).
- Despliegue en `/home/servidor/servicios/dashboard` y reinicio de `system-dashboard.service`:
  - `systemctl is-active system-dashboard.service`: `active`.
  - `GET http://127.0.0.1:8085/api/dubbing/status`: `ok=True`, `whisper_model="large-v3 (beam 5 · VAD · auto)"`, `ollama_model="qwen2.5:3b"`.
  - `immich-videoface-scanner.service`: `active` · `immich-dubbing.service`: `inactive`.
