# Walkthrough v14.12.0 / Nativos v2.5.0 — Borrado en lote de caras erróneas en VideoFace

## Versiones Actualizadas
- `./VERSION`: `14.12.0`
- `./UBUNTU_VERSION`: `2.5.0`
- `./ANDROID_VERSION`: `2.5.0`

## Cambios Implementados

### 1. Backend ([server.py](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/server.py))
- Añadida `delete_videoface_clusters(cfg, group_no, cluster_ids, db_path_override=None, sync_history=True)` con validación de entrada (`group_no > 0`, enteros únicos positivos, límite `500`), bloqueo transaccional `BEGIN IMMEDIATE` sobre `ivf-state.sqlite3`, eliminación parametrizada de `unmatched_clusters WHERE group_no = ? AND promoted_to IS NULL AND id IN (...)` y mantenimiento automático de `promote_groups` (elimina el grupo si `remaining_count == 0` o reancla `anchor_id` al nuevo `MIN(id)` si el ancla anterior fue eliminada).
- Limpieza sincronizada de `videoface_group_clusters` en `recursos_history.db`, resincronización del resumen y registro en `videoface_events`.
- Nueva acción `delete_clusters` en `execute_videoface_action` y retorno extendido (`deleted_count`, `remaining_count`, `group_empty`) en `POST /api/videoface/action`.

### 2. Internacionalización ([dictionary.csv](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/i18n/dictionary.csv))
- Añadidas 14 claves `apps.videoface.*` en las 33 columnas de idiomas (`1352` filas totales, `0` filas desalineadas).

### 3. Interfaces Web, Ubuntu GTK 4 y Android / Android TV
- **Web ([VideoFacePanel.tsx](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/VideoFacePanel.tsx))**: modo selección múltiple en `VideoFaceGroupModal` (`Seleccionar erróneas`, `Todas`, `Ninguna`, contador `{count} seleccionadas`, `Ctrl+clic`, rango con `Shift+clic`), marcado/desmarcado de todas las caras de un vídeo o de cada miniatura individual en la tira del vídeo, modal de confirmación (`role="alertdialog"`) con aviso si se vaciará todo el grupo y recarga/cierre automático al finalizar.
- **Ubuntu GTK 4 ([native_views.py](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/native_views.py))**: barra de selección en `VideoFaceGroupDialog` (`Seleccionar erróneas`, `Todas`, `Ninguna`, `Borrar (N)`), `Gtk.CheckButton` sincronizados en las miniaturas y tiras de vídeo, botón `Marcar caras del vídeo` por tarjeta y confirmación destructiva con `Adw.AlertDialog`.
- **Android / Android TV ([NativeVideoFaceViews.kt](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeVideoFaceViews.kt))**: `FilterChip` de selección múltiple en `VideoFaceGroupInspectorDialog`, botones `Todas`/`Ninguna`/`Borrar (N)`, iconos de selección rápida en miniaturas, botón `Marcar caras del vídeo` / `Desmarcar vídeo` en tarjetas y diálogo `DestructiveConfirmDialog`.

## Verificaciones Ejecutadas
| Comprobación | Resultado |
| :--- | :--- |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | Exit `0` |
| `npm run build` | `built in 5.83s` |
| `python3 -m py_compile server.py desktop_app/*.py` | Exit `0` |
| Validación `./i18n/dictionary.csv` + claves en `src/`, `desktop_app/`, `android_app/` | `33` cols, `1352` filas, `ragged: []`, `missing: []` |
| Prueba unitaria aislada `delete_videoface_clusters` (`/tmp/test_ivf_delete_unit.sqlite3`) | `PASSED` (validación negativa, reanclaje de `anchor_id`, eliminación de grupo vacío) |
| `bash packaging/build_deb.sh` + `sudo apt-get install -y ./dist/recursos-cockpit_2.5.0_amd64.deb` | `ii recursos-cockpit 2.5.0 amd64` (`7,1M`, GPG firmado) |
| `bash packaging/build_apk.sh` | `BUILD SUCCESSFUL in 1m 27s`, 0 errores/warnings en Kotlin (`14M`, firmada) |
