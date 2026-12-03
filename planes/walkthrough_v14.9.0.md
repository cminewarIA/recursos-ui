# Walkthrough Verificado — v14.9.0 / Nativo v2.2.0 (`ImmichVideoFace` + Recursos Cockpit)

## 1. Despliegue de `ImmichVideoFace` (NVMe + HDD + CUDA)
- **Ubicación NVMe**: `/home/servidor/servicios/immich-videoface/` (código fuente, `.venv` Python 3.12 con `uv` + `onnxruntime-gpu`, `config.toml`, `.env`, `ivf.sh`, `scan_worker.py`).
- **Persistencia HDD**: `/mnt/almacenamiento/servicios/immich-videoface/` (`ivf-state.sqlite3`, `insightface/`, `reports/`) y logs en `/mnt/almacenamiento/logs/immich-videoface/full_scan.log`.
- **Política de iconos (`.directory`)**: Generado en todas las carpetas creadas en NVMe y HDD. Limpiado el residual `/home/servidor/ivf-state.sqlite3`.
- **Compatibilidad Immich v3.4.2**:
  - `src/immich_video_face/immich_db.py`: detección dinámica de columnas (`personGroupId` además de `personId`/`id`).
  - `src/immich_video_face/cli.py`: liberación de memoria entre lotes (`del scanner, detector; gc.collect()`) y conservación de recortes `crop_jpeg` (`keep_crops=report or cfg.writeback.bank_unmatched`) para revisión visual en Recursos Cockpit sin escribir archivos HTML innecesarios.
- **Verificación de motor CUDA y paridad**:
  - `onnxruntime`: `['TensorrtExecutionProvider', 'CUDAExecutionProvider', 'CPUExecutionProvider']`.
  - `./ivf.sh check`: `Immich server 3.4.2`, `Face model: buffalo_l (matches Immich)`, `DB schema: ok`, `People: 1325 (111 named)`, `Reference gallery: 41717 faces across 1310 people`.
  - `./ivf.sh parity --samples 2`: `median distance 0.0001, worst 0.0002` — `PASS`.
- **Servicio Systemd endurecido (`immich-videoface-scanner.service`)**:
  - Límites activos: `Nice=15`, `IOSchedulingClass=idle`, `OOMScoreAdjust=600`, `MemoryHigh=3G`, `MemoryMax=4500M`, `MemorySwapMax=512M`, `CPUQuota=300%`.
  - Guardias en `scan_worker.py`: pausa automática si Emby reproduce o el Guardián pausa colas, si RAM disponible `< 3500 MB`, si VRAM libre `< 1000 MB`, o si Immich/NAS no están accesibles.
  - Estado verificado en vivo: `active (running)`, `125` vídeos escaneados, `0` fallos, `4` caras nuevas escritas, `3` grupos pendientes, pico `1.5G` RAM / `906 MiB` VRAM (`2811 MiB` VRAM libre, `13 Gi` RAM disponible).

## 2. Integración en Recursos Cockpit (`v14.9.0` / Nativo `v2.2.0`)
- **Versiones**: `./VERSION` (`14.9.0`), `./UBUNTU_VERSION` (`2.2.0`), `./ANDROID_VERSION` (`2.2.0`).
- **Backend Zero-Hardcoding (`server.py`)**:
  - Descubrimiento dinámico (`_discover_videoface_config()`), persistencia en `recursos_history.db` (`videoface_events`), resumen en `/api/metrics`, inclusión dinámica de la unidad en `systemd_services`, alias de ruta `/videoface` y endpoints Zero-Trust `GET /api/videoface/status`, `GET /api/videoface/crop`, `POST /api/videoface/action`.
  - Corregido además `expected_apk_name` en `server.py` e `install_tv_apk.sh` para usar `ANDROID_VERSION`.
- **Diccionario (`./i18n/dictionary.csv`)**: 38 claves `apps.videoface.*` añadidas (1319 filas totales, 33 columnas exactas, 0 duplicados).
- **Frontend Web (`React 19`)**: `src/types/telemetry.ts`, `src/utils/formatters.ts`, `src/components/VideoFacePanel.tsx` (3 capas Alethia × Zeus Vision) y `src/components/AppsMediaView.tsx`.
- **Paridad Nativa**: `desktop_app/native_views.py` (Ubuntu GTK 4 + Libadwaita) y `android_app/.../NativeProgramsSystemViews.kt` (Android / Android TV Material 3).
- **Documentación**: `README.md`, `static/manual.html` y `docs/index.html` actualizados.

## 3. Verificaciones Ejecutadas
| Comprobación | Resultado |
|---|---|
| `python3 -m py_compile` (todos `.py` de `server.py`, `i18n_catalog.py`, `desktop_app/*.py`) | OK |
| Integridad CSV `./i18n/dictionary.csv` | 1319 filas × 33 columnas, 0 errores, 0 duplicados |
| `sha256sum static/manual.html docs/index.html` + `node --check` | Idéntico (`166d1dcad013aba6236c71b801c2454e0755e9954dc49cb69c71ad8ae26829ba`), 1 bloque JS OK |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | OK (0 errores) |
| `npm run build` | OK (`static/index.html` y `dist/` generados en 1.48 s) |
| Paquete Debian `recursos-cockpit_2.2.0_amd64.deb` | Compilado, firmado GPG, instalado (`dpkg -l` -> `2.2.0`), `/usr/bin/recursos-cockpit --help` OK |
| APK Android/TV `recursos-cockpit_2.2.0.apk` | Compilada (`assembleRelease` OK), firmada e instalada en `Xiaomi MiTV-AESP0` (`192.168.50.30:5555`, `versionName=2.2.0`, `versionCode=20200`) |
| Endpoints HTTP en vivo (`127.0.0.1:8085`) | `/api/version`, `/`, `/manual`, `/readme`, `/programas/multimedia`, `/programas/videoface`, `/api/videoface/status` -> HTTP 200; `/api/videoface/crop?cluster_id=75` -> HTTP 200 JPEG `112x112` |
