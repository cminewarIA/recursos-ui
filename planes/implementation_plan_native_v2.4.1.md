# Plan de Implementación Nativo v2.4.1 — Autocompletado Inline de Nombres Completos de Immich en Ubuntu GTK 4 y Android / Android TV

## 1. Objetivo
Equiparar el comportamiento del selector de nombres de **ImmichVideoFace** en las aplicaciones nativas de **Ubuntu (GTK 4)** y **Android / Android TV (Jetpack Compose)** respecto a la interfaz web:
- Detección automática e insensible a tildes/mayúsculas del nombre completo exacto de Immich al escribir.
- Previsualización inline dentro del campo de texto del resto del nombre completo (`Tab` / `→` / `Enter` o botón/clic para aceptar).
- Lista desplegable con avatares reales de persona de Immich (`/api/videoface/person-thumb?person_id=...`) e indicador de coincidencia exacta (`✓ Immich: {nombre_completo}`).

## 2. Ubuntu GTK 4 (`desktop_app/native_views.py`)
- Widget **`ImmichPersonAutocompleteBox(Gtk.Box)`** + helper `_vf_resolve_immich_name(raw_text, people)`:
  - Completa automáticamente inline el nombre completo exacto de Immich al escribir hacia adelante, dejando seleccionado el sufijo completado (`select_region`) para aceptar con `Tab`/`→`/`Enter` o seguir escribiendo.
  - Desplegable inferior con avatares `26×26` (`/api/videoface/person-thumb`), indicador de coincidencia exacta y atajos de teclado (`Gtk.EventControllerKey`).
  - Integrado tanto en `VideoFaceGroupDialog` como en `ProgramsView._render_videoface()`.

## 3. Android / Android TV Compose (`NativeVideoFaceViews.kt`)
- Helper `vfResolveImmichName(raw, people)` y componente mejorado **`ImmichPersonAutocompleteField`**:
  - `VisualTransformation` inline dentro de `OutlinedTextField` mostrando en tono atenuado el resto del nombre completo de Immich en tiempo real con `OffsetMapping` seguro para teclados móviles y TV.
  - Soporte `Key.Tab`, `Key.DirectionRight`, `ImeAction.Done`, botón rápido de confirmación (`Icons.Filled.Check`), etiqueta de estado clicable y lista desplegable con avatares circulares de Immich (`/api/videoface/person-thumb`).
  - Corrección del icono de deshacer a `Icons.AutoMirrored.Filled.Undo`.
