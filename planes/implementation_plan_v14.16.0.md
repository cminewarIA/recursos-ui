# Plan de Implementación v14.16.0 — Visualización completa de caras pendientes y nombrado masivo por lote (ImmichVideoFace)

## 1. Justificación y ubicación
- **Dominio natural**: Vista `/programas` → pestaña `multimedia` (**ImmichVideoFace**), donde reside la sección de revisión de grupos faciales pendientes (`groups`).
- **Problema detectado**:
  1. `server.py` (`get_videoface_full_status`) truncaba la consulta SQL con `LIMIT 24` y ejecutaba una consulta adicional por grupo para obtener el `cluster_id` del recorte. Además, el cliente nativo de Ubuntu (`desktop_app/native_views.py`) recortaba a `groups[:24]` y las miniaturas dentro de cada vídeo en `VideoFaceGroupDialog` a `vclusters[:10]`.
  2. Solo existía la acción individual `promote` (un grupo cada vez), obligando al usuario a aplicar los nombres cara a cara cuando quiere revisar y nombrar muchas caras juntas y aplicarlas todas de una sola vez.

## 2. Arquitectura propuesta (Paridad Web + Ubuntu + Android)
- **Backend (`server.py`)**:
  - Eliminar `LIMIT 24` en `get_videoface_full_status()` y precalcular `best_crop_by_group` en una única consulta SQL sin N+1.
  - Ampliar `max_bytes` de `POST /api/videoface/action` a `262144` (256 KiB) para soportar lotes grandes.
  - Añadir acción `promote_batch` en `execute_videoface_action()` que valida y deduplica `assignments` (`group_no`, `person_name`, `create_new`), agrupa los grupos que van a una misma persona existente o recién creada (creándola una única vez vía `_create_immich_person`), ejecuta `ivf promote ... --into=<id>` por persona (y `ivf promote ...` para grupos sin nombre con `create_new=True`), sincroniza `recursos_history.db` y devuelve `applied_groups`, `failed_groups`, `applied_count`, `failed_count` y `results`.
- **Web (`src/components/VideoFacePanel.tsx`)**:
  - Carga perezosa (`IntersectionObserver` con `rootMargin: '300px'`) en `AuthThumb` para no saturar el servidor cuando haya decenas o cientos de tarjetas de cara.
  - Modo **"Nombrar varias"** + barra de herramientas de lote (selección múltiple de tarjetas iguales para rellenarlas con el mismo nombre y botón **"Aplicar nombres (N)"** en cabecera superior e inferior + **"Limpiar"**), conservando además la capacidad de aplicar en lote cualquier nombre escrito aunque no se pulse individualmente.
- **Ubuntu Nativo (`desktop_app/native_views.py`)**:
  - Pool acotado (`ThreadPoolExecutor(max_workers=6)`) y caché ampliada (`1000` entradas) en `_vf_make_async_picture`.
  - Eliminar `groups[:24]` y `vclusters[:10]`.
  - Paridad completa del modo **"Nombrar varias"**, **"Rellenar (M)"**, **"Aplicar nombres (N)"** y **"Limpiar"** sobre GTK 4 + Libadwaita, con `timeout=300.0` para `promote_batch`.
- **Android / Android TV Nativo (`NativeVideoFaceViews.kt`)**:
  - Paridad Material 3 completa con soporte `promote_batch` (`timeoutMs = 300_000L`), **"Nombrar varias"**, **"Rellenar (M)"**, **"Aplicar nombres (N)"** y **"Limpiar"**.

## 3. Versiones objetivo
- Web + Backend (`./VERSION`): `14.15.0` → `14.16.0`
- Ubuntu `.deb` (`./UBUNTU_VERSION`): `2.8.1` → `2.9.0`
- Android `.apk` (`./ANDROID_VERSION`): `2.8.0` → `2.9.0`
