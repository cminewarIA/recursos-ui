# Walkthrough Verificado — v14.11.0 (Inspector Visual de Vídeos y Caras Agrupadas en ImmichVideoFace)

## 1. Backend Zero-Hardcoding y SQLite Unificado (`server.py`)
- **Tabla SQLite `videoface_group_clusters`**: creada en `init_geoip_history_db()` dentro de `recursos_history.db` junto al índice `idx_videoface_group_clusters_group`, persistiendo cada cara agrupada, su `asset_id`, nombre de archivo, duración, fecha, apariciones y distancia mínima.
- **Nuevos endpoints Zero-Trust**:
  - `GET /api/videoface/group-detail?group_no=<n>`: resuelve todas las caras de `unmatched_clusters` para el grupo indicado y obtiene en paralelo (`ThreadPoolExecutor`) los metadatos reales desde Immich con caché en memoria (TTL 1800 s), devolviendo el mosaico completo de caras (`clusters`) y los vídeos agrupados (`videos`).
  - `GET /api/videoface/asset-thumb?asset_id=<uuid>&size=thumbnail|preview`: proxy autenticado para portadas de vídeo desde Immich.
  - `GET /api/videoface/asset-video?asset_id=<uuid>`: proxy de vídeo en streaming con soporte de cabecera `Range` (`206 Partial Content`) para reproducir cualquier vídeo del grupo directamente en el modal.
- **`get_videoface_full_status()`**: añade `clusters_count` en cada elemento de `groups`.

## 2. Diccionario (`i18n/dictionary.csv`) y Modal Inspector (`VideoFacePanel.tsx`)
- **Diccionario**: añadidas 14 nuevas claves `apps.videoface.*` (total `1,339` filas × `33` columnas, `0` errores, `0` duplicados).
- **Tarjetas de grupo clicables**: tanto la miniatura principal de la cara como el indicador `{videos} vídeos · {obs} apariciones` actúan como disparadores interactivos para inspeccionar el grupo.
- **`VideoFaceGroupModal`**:
  - Mosaico interactivo de **todas** las caras agrupadas (`/api/videoface/crop?cluster_id=...`) con apariciones y distancia; al hacer clic en una cara resalta y desplaza hasta su vídeo correspondiente.
  - Rejilla de **todos** los vídeos del grupo con portada, duración, fecha, ubicación, estadísticas y reproductor HTML5 bajo demanda (`/api/videoface/asset-video`), más tira de recortes detectados en cada vídeo.
  - Pie con `ImmichPersonAutocomplete` conectado al panel para asignar la persona confirmada desde el propio modal.
- **Documentación**: actualizados `./VERSION` (`14.11.0`), `README.md`, `static/manual.html` y `docs/index.html`.

## 3. Verificaciones Ejecutadas
| Comprobación | Resultado |
|---|---|
| `python3 -m py_compile server.py i18n_catalog.py desktop_app/*.py` | OK |
| Integridad `./i18n/dictionary.csv` | 1,339 filas × 33 columnas, 0 errores, 0 duplicados |
| `sha256sum static/manual.html docs/index.html` + `node --check` | Idéntico (`74f1122f3db299dd7e5b4e0e10a46bdd43daea158424c0daaabfa1bb9eae38a1`), 1 bloque JS OK |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | OK (0 errores) |
| `npm run build` | OK (`static/index.html`, `index-C4eP5DW1.css`, `index-B8TL51kx.js`) |
| Endpoints HTTP en vivo (`127.0.0.1:8085`) | `/api/version` (`14.11.0`), `/`, `/manual`, `/readme`, `/programas/multimedia`, `/programas/videoface`, `/api/videoface/status` -> HTTP `200` |
| Inspector de grupo en vivo (`#126`) | `/api/videoface/group-detail?group_no=126` -> HTTP `200` (`37` vídeos, `58` caras agrupadas, `3,563` apariciones); `/api/videoface/asset-thumb` -> HTTP `200` (`image/webp`, `8,738` B); `/api/videoface/asset-video` -> HTTP `206` (`video/mp4`, `1,024` B) |
| SQLite `videoface_group_clusters` (`recursos_history.db`) | `58` filas registradas (`1` grupo, `37` vídeos distintos) |
