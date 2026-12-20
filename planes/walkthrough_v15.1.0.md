# Walkthrough · Recursos Cockpit `v15.1.0` (Ubuntu `3.1.0` · Android `3.1.0`)

Implementadas sugerencias automáticas de nombre para los grupos faciales pendientes de `ImmichVideoFace`, comparando sus embeddings 512-D (`antelopev2`) contra la galería combinada de **Immich** (`face_search` de personas nombradas + embeddings de vídeo ya promovidos en `ivf-state.sqlite3`).

## 1. Cambios principales

- **Backend ([server.py](../server.py))**:
  - `_discover_videoface_config()` lee `[db]` de `config.toml` (`db_container`, `db_name`, `db_user`, Zero-Hardcoding).
  - `_get_videoface_suggestions_by_group()` consulta dinámicamente las columnas reales en Immich Postgres (`personGroupId` / `personId` / `id`), combina embeddings `face_search` de personas nombradas y embeddings ya promovidos de `ivf-state.sqlite3`, normaliza L2 y aplica matching multi-probe (centroide ponderado por observaciones + top 3 clips más observados, media de `top_k = 5` vecinos por persona).
  - Deduplica candidatos por nombre y devuelve hasta **3 sugerencias** por grupo (`high <= 0.40`, `medium <= 0.50`, `low <= 0.62`).
  - Caché en memoria `_VIDEOFACE_SUGGESTIONS_CACHE` (TTL `180 s`, invalidación automática por `mtime` de `state_db` y tras `promote`, `promote_batch`, `delete_clusters` y `undo`).
  - Expuesto en `GET /api/videoface/status` (`groups[].suggested_person`, `groups[].suggested_candidates`, `suggestion_meta`) y en `GET /api/videoface/group-detail` (`group.suggested_person`, `group.suggested_candidates`).
- **Diccionario ([i18n/dictionary.csv](../i18n/dictionary.csv))**:
  - 5 claves nuevas en los 31 idiomas (`apps.videoface.suggested_label`, `suggested_hint`, `suggested_other`, `bulk_fill_suggested`, `suggested_filled_toast`), verificadas (`1503` filas, `33` columnas, `0` duplicados, CRLF limpio).
- **Web ([VideoFacePanel.tsx](../src/components/VideoFacePanel.tsx), [telemetry.ts](../src/types/telemetry.ts))**:
  - Chips clicables con avatar, nombre y `%` de similitud en cada tarjeta de grupo y en el modal de detalle (rellena el nombre y desmarca *Crear nueva*, sin auto-enviar).
  - Botón *«Rellenar sugeridos (N)»* para completar de golpe grupos vacíos con coincidencia `high`/`medium` (`>= 50 %`) y activar el modo lote para revisar antes de aplicar.
- **Ubuntu GTK 4 ([native_views.py](../desktop_app/native_views.py))**:
  - `ImmichPersonAutocompleteBox.set_value()`, botones de sugerencia en tarjetas y en `VideoFaceGroupDetailDialog`, y botón *«Rellenar sugeridos (N)»*.
- **Android / Android TV ([NativeVideoFaceViews.kt](../android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeVideoFaceViews.kt))**:
  - Chips horizontales `AssistChip` en tarjetas y `VideoFaceGroupDetailDialog`, más botón *«Rellenar sugeridos (N)»*.
- **Limpieza**: eliminado `/mnt/almacenamiento/servicios/immich-videoface/videoface.db` vacío (`0` bytes).

## 2. Verificación y resultados

| Comprobación | Resultado |
| --- | --- |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | `PASS` (0 errores) |
| `python3 -m py_compile server.py desktop_app/native_views.py` | `PASS` |
| Integridad `i18n/dictionary.csv` | `PASS` (`1503` filas, `33` cols, `0` dups, `0` bad_len) |
| Zero-Hardcoding (`/home/servidor`) | `PASS` (`0` coincidencias) |
| `npm run build` (Vite 8) | `PASS` (`4.24s`) |
| `build_deb.sh` + `dpkg -i` | `PASS` (`recursos-cockpit_3.1.0_amd64.deb`, GPG) |
| `build_apk.sh` (Gradle release) | `PASS` (`BUILD SUCCESSFUL in 1m 45s`, `recursos-cockpit_3.1.0.apk`) |
| `system-dashboard.service` | `active` (`15.1.0` / `u3.1.0` / `a3.1.0`) |
| `GET /api/videoface/status` | `59` personas, `1481` embeddings, **`33` grupos con sugerencia**, **`6` alta confianza** (frío `4085.9 ms`, cacheado `335.6 ms`) |
| `GET /api/videoface/group-detail?group_no=262` | `Emilia Mernes` (`87%`, `dist=0.133`, `high`, `thumb=True`) |
| Ubuntu GTK 4 AST + `ImmichPersonAutocompleteBox.set_value` | `PASS` |
