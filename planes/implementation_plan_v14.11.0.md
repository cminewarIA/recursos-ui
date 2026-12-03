# Plan de Implementación v14.11.0 — Inspector Visual de Vídeos y Caras Agrupadas en ImmichVideoFace

## 1. Objetivo y Contexto
Permitir revisar con certeza todas las caras agrupadas y todos los vídeos donde aparece una persona detectada dentro de un grupo facial pendiente (`Grupo #N`) antes de confirmarla y asignarla en Immich. Al hacer clic en la miniatura del grupo o en el contador de vídeos (`{videos} vídeos · {obs} apariciones`) dentro de `/programas/multimedia` (`/programas/videoface`), se abre un modal visual interactivo con todas las caras del grupo, los vídeos correspondientes con portada y reproductor HTML5 bajo demanda, y asignación directa con autocompletado de Immich.

## 2. Arquitectura Backend Zero-Hardcoding y Persistencia SQLite (`server.py`)
- **Persistencia en `recursos_history.db`**:
  - Tabla `videoface_group_clusters` (`cluster_id`, `group_no`, `asset_id`, `run_id`, `filename`, `duration_ms`, `taken_at`, `observations`, `best_distance`, `updated_at`) e índice `idx_videoface_group_clusters_group` para consultar y conservar los clusters de cada grupo revisado.
- **Nuevos endpoints Zero-Trust**:
  - `GET /api/videoface/group-detail?group_no=<n>`: consulta `unmatched_clusters` del grupo en modo solo lectura, resuelve en paralelo (`ThreadPoolExecutor`) los metadatos de Immich por `asset_id` con caché en memoria (TTL 1800 s), agrupa todas las caras por vídeo (`videos`) y devuelve la lista completa de recortes (`clusters`), actualizando `videoface_group_clusters`.
  - `GET /api/videoface/asset-thumb?asset_id=<uuid>&size=thumbnail|preview`: proxy autenticado hacia `/api/assets/{asset_id}/thumbnail` en Immich.
  - `GET /api/videoface/asset-video?asset_id=<uuid>`: proxy en streaming con soporte de cabecera HTTP `Range` (`206 Partial Content`) hacia `/api/assets/{asset_id}/video/playback` en Immich.
- **`get_videoface_full_status()`**: añade `clusters_count` en cada elemento de `groups`.

## 3. Diccionario Centralizado (`i18n/dictionary.csv`) e Interfaz React 19
- **Diccionario (`./i18n/dictionary.csv`)**: incorporación de 14 nuevas claves `apps.videoface.*` (33 columnas exactas) para el modal, reproductor de vídeo y mensajes de inspección.
- **Frontend (`src/types/telemetry.ts` y `src/components/VideoFacePanel.tsx`)**:
  - Tipos `VideoFaceClusterDetail`, `VideoFaceGroupVideoItem`, `VideoFaceGroupDetailPayload` y campo opcional `clusters_count` en `VideoFaceGroupItem`.
  - Miniatura de grupo y botón de contador de vídeos interactivos en la tarjeta de grupo (Capa 2).
  - Componente `VideoFaceGroupModal` (*Alethia × Zeus Vision*): cabecera informativa, mosaico clicable de todas las caras agrupadas con salto y resaltado al vídeo origen, rejilla fluida de vídeos con portada, metadatos, reproductor HTML5 integrado bajo demanda, tira de caras detectadas por vídeo y pie con `ImmichPersonAutocomplete` conectado al panel.
