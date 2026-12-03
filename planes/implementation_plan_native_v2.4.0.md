# Plan de Implementación Nativo v2.4.0 — Paridad Completa de ImmichVideoFace en Ubuntu GTK 4 y Android / Android TV

## 1. Objetivo y Alcance
Trasladar toda la experiencia de revisión facial de **ImmichVideoFace** implementada en la web (`v14.11.0`/`v14.11.1`) a ambos clientes 100 % nativos sin puentes WebView/WebKit2:
- **Ubuntu (`GTK 4 + Libadwaita`, `UBUNTU_VERSION = 2.4.0`)**
- **Android / Android TV (`Jetpack Compose + Material 3`, `ANDROID_VERSION = 2.4.0`)**

## 2. Paridad Funcional en Ubuntu GTK 4 (`desktop_app/native_core.py` y `desktop_app/native_views.py`)
- **`native_core.py`**: nuevos métodos autenticados `api_get_bytes(path)` y `api_download_to_temp(path)` para recuperar recortes faciales, portadas de vídeo y streams MP4 mediante certificados Zero-Trust.
- **`native_views.py`**:
  - Eliminación del `import math` sin uso y helpers `_vf_norm_search`, `_vf_fmt_duration`, `_vf_texture_from_bytes` y `_vf_make_async_picture`.
  - **Sección multimedia enriquecida**: recarga de `/api/videoface/status`, fila de estado + modelo IA + aviso de recálculo de fotos, controles completos (`Iniciar/Detener`, `Reiniciar`, `Escanear lote`, `Aplicar pendientes`, `Comprobar`, `Actualizar`), lista de grupos pendientes con recorte clicable, botón interactivo `{videos} vídeos · {obs} apariciones`, campo de asignación con autocompletado de personas de Immich y `Adw.ExpanderRow` técnico con historial de ejecuciones (**Deshacer**) y registro en vivo.
  - **Inspector modal `VideoFaceGroupDialog(Adw.Dialog)`**: mosaico de todas las caras agrupadas (`Gtk.FlowBox`), tarjetas de vídeos detectados con portada JPEG y reproductor nativo `Gtk.Video` bajo demanda, y pie de asignación conectado.

## 3. Paridad Funcional en Android / Android TV Compose (`ApiService.kt`, `NativeVideoFaceViews.kt`, `NativeProgramsSystemViews.kt`)
- **`ApiService.kt`**: nuevos helpers `buildAuthHeadersMap()` y `apiGetBytes(baseUrl, path)`.
- **`NativeVideoFaceViews.kt`**:
  - Caché acotada de bitmaps `VideoFaceBitmapCache` y `VideoFaceAuthImage`.
  - **`NativeVideoFaceSection`**: carga en vivo de `/api/videoface/status`, KPIs, acciones completas, tarjetas de grupos pendientes con botón `{videos} vídeos · {obs} apariciones`, autocompletado de nombres completos de Immich por teclado/D-Pad y desglose técnico con ejecuciones (**Deshacer**) y logs.
  - **`VideoFaceGroupInspectorDialog`**: diálogo completo con todas las caras agrupadas, tarjetas de vídeos donde aparece la persona, reproducción nativa integrada con `VideoView` + `MediaController` autenticado con cabeceras Zero-Trust y confirmación directa en el pie.
- **`NativeProgramsSystemViews.kt`**: sustitución de la tarjeta básica por `NativeVideoFaceSection`.
