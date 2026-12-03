# Plan de Implementación v14.12.0 / Nativos v2.5.0 — Borrado en lote de caras erróneas en VideoFace

## Justificación de Ubicación (`/programas/multimedia` → Inspector de Grupo VideoFace)
- La gestión de grupos faciales pendientes de ImmichVideoFace reside en `/programas/multimedia` (`VideoFacePanel.tsx` en Web, `VideoFaceGroupDialog` en Ubuntu GTK 4 y `NativeVideoFaceSection`/`VideoFaceGroupDetailDialog` en Android/TV).
- El borrado selectivo en lote de caras erróneas pertenece directamente al modal/diálogo de detalle donde el usuario inspecciona las miniaturas de caras y los vídeos donde aparecieron (`/api/videoface/group-detail`), evitando asignaciones incorrectas al ejecutar `promote`.

## Arquitectura y Contrato Backend (`POST /api/videoface/action`)
- Nueva acción `delete_clusters` con payload `{ "action": "delete_clusters", "group_no": <int>, "cluster_ids": [<int>, ...] }`.
- Elimina de forma atómica (`BEGIN IMMEDIATE`) las filas indicadas en `unmatched_clusters` (`WHERE group_no = ? AND promoted_to IS NULL AND id IN (...)`) dentro de `ivf-state.sqlite3`.
- Mantiene la integridad referencial de `promote_groups`: elimina la fila si `remaining_count == 0`, o actualiza `anchor_id` al nuevo `MIN(id)` del grupo si el ancla anterior fue eliminada.
- Limpia `videoface_group_clusters` y sincroniza el resumen en `recursos_history.db`, registrando evento en `videoface_events`.
- Devuelve JSON `{ "ok": true, "success": true, "message": "...", "deleted_count": N, "remaining_count": M, "group_empty": bool }`.

## Paridad Multiplataforma e i18n
- 14 nuevas claves `apps.videoface.*` en las 33 columnas de `./i18n/dictionary.csv`.
- **Web (`VideoFacePanel.tsx`)**: modo selección en cuadrícula (incluyendo `Ctrl+clic` y rango `Shift+clic`), botones `"Todas"`/`"Ninguna"`, marcado/desmarcado por vídeo completo o por recorte dentro de cada tarjeta de vídeo, diálogo de confirmación y recarga o cierre automático si el grupo queda vacío.
- **Ubuntu GTK 4 (`desktop_app/native_views.py`)**: barra de selección en `VideoFaceGroupDialog`, `Gtk.CheckButton` sincronizado en cuadrícula y tira de vídeo, marcado por vídeo completo y confirmación destructiva con `Adw.AlertDialog`.
- **Android / Android TV (`android_app/.../ui/NativeVideoFaceViews.kt`)**: modo selección en `VideoFaceGroupDetailDialog` con chips/botones accesibles por D-Pad, marcado por miniatura individual o vídeo completo, confirmación con `DestructiveConfirmDialog` y sincronización de estado.
