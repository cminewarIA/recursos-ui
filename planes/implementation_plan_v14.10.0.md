# Plan de Implementación v14.10.0 / Nativo v2.3.0 — Precisión Máxima (`antelopev2`), Persistencia SQLite Unificada y Autocompletado Inteligente de Immich

## 1. Precisión Máxima Absoluta (`antelopev2` ResNet-100 + GTX 1650 CUDA)
- **Immich**: Backup completo de PostgreSQL previo al cambio de espacio vectorial y migración a `modelName = "antelopev2"` (`minScore = 0.72`, `maxDistance = 0.45`, `minFaces = 3`), lanzando `faceDetection` (`force: true`) sobre toda la biblioteca.
- **`ImmichVideoFace`**:
  - Muestreo Full HD (`max_long_edge = 1920`, `min_fps = 15.0`, `max_frames = 20000`).
  - Detección CUDA en alta resolución (`model = "antelopev2"`, `det_size = 1280`, `min_score = 0.72`, `batch_size = 8`).
  - Clustering y emparejamiento estricto (`cluster.distance = 0.50`, `min_observations = 4`, `match.max_distance = 0.36`, `top_k = 7`, `min_margin = 0.07`, `probe_observations = 15`).
  - Guardia en `scan_worker.py` (`is_immich_face_jobs_busy()`) que pausa el escaneo de vídeos mientras Immich recalcula las caras de referencia en fotos.

## 2. Persistencia Unificada en `recursos_history.db`
- Creación en `server.py` y `packaging/debian/postinst` de las tablas:
  - `videoface_events`: auditoría de acciones manuales y de control.
  - `videoface_snapshots`: series históricas periódicas de estado, modelo activo y contadores.
  - `videoface_runs`: espejo local de ejecuciones (`runs`) de VideoFace.
  - `videoface_groups`: seguimiento local de grupos faciales pendientes y asignados.

## 3. Autocompletado Inteligente de Nombres de Immich
- **Backend (`server.py`)**: endpoint Zero-Trust `GET /api/videoface/person-thumb?person_id=<uuid>`, `people` deduplicados con nombre completo exacto de Immich, exposición de parámetros de precisión (`model`, `det_size`, `min_fps`, `max_long_edge`, `immich_face_jobs_pending`) e `history_snapshots`.
- **Frontend (`VideoFacePanel.tsx`)**: componente `ImmichPersonAutocomplete` con búsqueda insensible a tildes/mayúsculas, texto fantasma inline del nombre completo de Immich, completado por `Tab`/`ArrowRight`/`Enter`/clic, desplegable con miniaturas circulares autenticadas e indicador de coincidencia exacta.
- **Paridad Nativa**: actualización de `desktop_app/native_views.py` y `NativeProgramsSystemViews.kt` para mostrar el modelo de IA activo y estado de recálculo de Immich.
