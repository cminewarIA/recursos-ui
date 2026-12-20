# Plan de Implementación · Recursos Cockpit `v15.1.0` (Ubuntu `3.1.0` · Android `3.1.0`)

## Objetivo
Mostrar **nombres sugeridos automáticamente** en los grupos faciales pendientes de `ImmichVideoFace`, comparando sus embeddings 512-D (`antelopev2`) contra la galería combinada de **Immich** (`face_search` de personas nombradas + caras de vídeo ya promovidas en `ivf-state.sqlite3` resueltas contra nombres vigentes en Immich), con paridad completa en **Servidor/Web (`15.1.0`)**, **Ubuntu GTK 4 (`3.1.0`)** y **Android/TV Compose (`3.1.0`)**.

## Hallazgos previos
- En Immich Postgres, `person` y `asset_face` usan `"personGroupId"` (detectable dinámicamente con `information_schema.columns`).
- Solo 48 de las 90 personas nombradas tienen filas `face_search` (183 embeddings); las caras manuales promovidas por `ImmichVideoFace` no generan `face_search`, pero sí permanecen en `ivf-state.sqlite3` (`1.298` embeddings 512-D de 45 personas).
- La galería combinada (`59` personas nombradas, `1.481` embeddings) con matching multi-probe (centroide ponderado por observaciones + top 3 clips más observados, media de `top_k = 5` vecinos más cercanos por persona) tarda `~0.28 s` en frío sobre 296 grupos pendientes y `< 5 ms` cacheada.

## Diseño
1. **Backend (`server.py`, Zero-Hardcoding)**:
   - Leer `[db]` de `config.toml` (`host` `docker:<container>`, `name`, `user`).
   - Caché `_VIDEOFACE_SUGGESTIONS_CACHE` con TTL `180 s`, invalidación por `mtime` de `state_db` y tras `promote`, `promote_batch`, `delete_clusters` y `undo`.
   - Umbrales de confianza sobre distancia coseno:
     - `high`: `distance <= 0.40` (`>= 60%`)
     - `medium`: `distance <= 0.50` (`>= 50%`)
     - `low`: `distance <= 0.62` (`>= 38%`)
   - Hasta **3 candidatos** deduplicados por nombre (conservando menor distancia) en `groups[].suggested_candidates` y `groups[].suggested_person`, más `suggestion_meta` en `/api/videoface/status` y sugerencias en `group` de `/api/videoface/group-detail`.
2. **Internacionalización (`i18n/dictionary.csv`)**:
   - 5 claves nuevas en las 31 columnas de idioma (33 columnas totales, CRLF).
3. **Paridad de interfaz (Web, Ubuntu GTK 4, Android Compose)**:
   - Chips clicables con nombre y porcentaje (`%`) en cada tarjeta de grupo y en el modal de detalle (rellena el nombre y desmarca *Crear nueva*, sin auto-enviar).
   - Botón **«Rellenar sugeridos (N)»** para completar de golpe los grupos vacíos con sugerencia `high`/`medium` (`>= 50%`) y revisar en modo lote antes de aplicar.
4. **Versionado desacoplado (`MINOR`)**:
   - `./VERSION`: `15.0.0` → `15.1.0`
   - `./UBUNTU_VERSION`: `3.0.0` → `3.1.0`
   - `./ANDROID_VERSION`: `3.0.0` → `3.1.0`
