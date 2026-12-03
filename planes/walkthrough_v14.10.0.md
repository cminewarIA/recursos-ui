# Walkthrough Verificado — v14.10.0 / Nativo v2.3.0 (`antelopev2`, Persistencia SQLite y Autocompletado Immich)

## 1. Migración a Precisión Máxima (`antelopev2` ResNet-100 + GTX 1650 CUDA)
- **Respaldo previo**: Generado volcado completo comprimido de la base PostgreSQL de Immich previo al cambio de espacio de embeddings.
- **Immich**: Actualizado `system-config.facialRecognition` a `modelName = "antelopev2"` (`minScore = 0.72`, `maxDistance = 0.45`, `minFaces = 3`) y lanzado el trabajo `faceDetection` (`force = true`) para regenerar la galería de referencia (`45,003` tareas pendientes detectadas en vivo durante la verificación).
- **`ImmichVideoFace`**:
  - Descargados y validados los modelos `antelopev2` (`glintr100.onnx`, `scrfd_10g_bnkps.onnx`) en CUDA (`CUDAExecutionProvider`, `det_size = 1280`).
  - Ajustada la configuración de máxima precisión: `max_long_edge = 1920`, `min_fps = 15.0`, `max_frames = 20000`, `min_score = 0.72`, `batch_size = 8`, `cluster.distance = 0.50`, `min_observations = 4`, `match.max_distance = 0.36`, `top_k = 7`, `min_margin = 0.07`, `probe_observations = 15`.
  - Guardia en `scan_worker.py` (`is_immich_face_jobs_busy()`): pausa automáticamente el análisis de vídeos cada 60 s mientras Immich recalcula los rostros en fotografías para evitar mezclar embeddings incompatibles (`immich-videoface-scanner.service` verificado `active`).

## 2. Persistencia Unificada en `recursos_history.db`
- Esquema unificado creado tanto en `server.py` como en `packaging/debian/postinst`:
  - `videoface_events`: registro de acciones manuales y de control (`8` filas verificadas).
  - `videoface_snapshots`: histórico periódico de métricas de VideoFace, modelo activo y recálculo Immich (`4` filas verificadas).
  - `videoface_runs`: espejo local de ejecuciones (`15` filas verificadas).
  - `videoface_groups`: seguimiento local de grupos faciales pendientes/asignados (`24` filas verificadas).

## 3. Autocompletado Inteligente de Nombres de Immich y Paridad Nativa
- **Versiones**: `./VERSION` (`14.10.0`), `./UBUNTU_VERSION` (`2.3.0`), `./ANDROID_VERSION` (`2.3.0`). Corregido el uso de `ANDROID_VERSION` en `server.py` (limpieza de APKs obsoletos), `packaging/install_all.sh` y `packaging/install_tv_apk.sh`.
- **Backend (`server.py`)**: endpoint Zero-Trust `GET /api/videoface/person-thumb?person_id=<uuid>` (verificado HTTP `200`, `image/jpeg`), lista `people` deduplicada con nombres completos de Immich (`86` personas con nombre devueltas en vivo) y exposición en `/api/videoface/status` de `model`, `det_size`, `min_fps`, `max_long_edge`, `immich_face_jobs_pending` e `history_snapshots`.
- **Frontend (`src/components/VideoFacePanel.tsx`)**: componente `ImmichPersonAutocomplete` con búsqueda normalizada sin tildes ni distinción de mayúsculas/minúsculas, texto fantasma inline para autocompletar el nombre completo de Immich mediante `Tab`/`ArrowRight`/`Enter`/clic, avatares circulares autenticados vía `/api/videoface/person-thumb` e indicador de coincidencia exacta.
- **Diccionario y Docs**: añadidos literales `apps.videoface.*` en `i18n/dictionary.csv` (`1,325` filas × `33` columnas), actualizados `README.md`, `static/manual.html` y `docs/index.html`.
- **Paridad Nativa**: actualización de `desktop_app/native_views.py` (Ubuntu GTK 4) y `android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeProgramsSystemViews.kt` (Android / TV Compose) con modelo activo, estado de recálculo Immich y contador histórico SQLite.

## 4. Verificaciones Ejecutadas
| Comprobación | Resultado |
|---|---|
| `python3 -m py_compile` (`server.py`, `i18n_catalog.py`, `desktop_app/*.py`) | OK |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | OK (0 errores) |
| `npm run build` | OK (`static/index.html` y activos `index-aBGdNQvg.css` / `index-CQj3cwOF.js`) |
| `sha256sum static/manual.html docs/index.html` | Idéntico (`fe29f7e54a6510592cd1097cf95cb51977d361cbc0ed81d68f1b83f4fe7baa5d`) |
| Paquete Debian `recursos-cockpit_2.3.0_amd64.deb` | Compilado, firmado GPG e instalado (`dpkg -l` -> `2.3.0`, `/usr/bin/recursos-cockpit --help` OK) |
| APK Android/TV `recursos-cockpit_2.3.0.apk` | Compilada (`assembleRelease` OK en 1m 18s) y firmada; sin dispositivo TV conectado por ADB en ese momento |
| Endpoints HTTP en vivo (`127.0.0.1:8085`) | `/api/version` (`14.10.0`, `package_needs_install: false`), `/`, `/manual`, `/readme`, `/programas/multimedia`, `/programas/videoface`, `/api/videoface/status` -> HTTP `200`; `/api/videoface/person-thumb` -> HTTP `200` JPEG (`5,811` bytes) |
| Tablas SQLite `videoface_*` en `recursos_history.db` | 4 tablas activas (`events: 8`, `snapshots: 4`, `runs: 15`, `groups: 24`) |
