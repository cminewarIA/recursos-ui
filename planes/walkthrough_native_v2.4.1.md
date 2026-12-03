# Walkthrough Verificado — Nativo v2.4.1 (Autocompletado Inline de Nombres Completos de Immich en Ubuntu y Android/TV)

## 1. Ubuntu (`GTK 4 + Libadwaita`, `desktop_app/native_views.py`)
- Añadido helper `_vf_resolve_immich_name()` y widget reutilizable `ImmichPersonAutocompleteBox(Gtk.Box)`:
  - Completa inline dentro del `Gtk.Entry` el nombre completo exacto de Immich al escribir hacia adelante, dejando seleccionado el tramo completado (`select_region`) sin bloquear `Backspace`/`Delete`.
  - Detecta coincidencias exactas sin tildes ni distinción de mayúsculas/minúsculas (`✓ Immich: {nombre_completo}`) e incorpora soporte `Tab`/`→`/`Enter`/`Escape`.
  - Muestra lista desplegable con avatares reales de persona de Immich (`/api/videoface/person-thumb?person_id=...`).
- Integrado tanto en la lista de grupos pendientes de `ProgramsView` como en el pie del modal `VideoFaceGroupDialog`.

## 2. Android y Android TV (`Jetpack Compose`, `NativeVideoFaceViews.kt`)
- Añadido helper `vfResolveImmichName()` y actualizado `ImmichPersonAutocompleteField`:
  - `VisualTransformation` inline dentro de `OutlinedTextField` mostrando en tono atenuado la continuación del nombre completo de Immich en tiempo real con `OffsetMapping` seguro para teclados táctiles y Android TV.
  - Botón rápido de confirmación (`Icons.Filled.Check`), soporte `Key.Tab`, `Key.DirectionRight`, `ImeAction.Done`, etiqueta de estado clicable y desplegable elevado con avatares circulares (`/api/videoface/person-thumb?person_id=...`).
  - Actualizado icono de deshacer a `Icons.AutoMirrored.Filled.Undo`.

## 3. Verificaciones Ejecutadas
| Comprobación | Resultado |
|---|---|
| `python3 -m py_compile` + AST `desktop_app/native_views.py` | OK (`dups=[]`, `unused_imports=[]`) |
| Paquete Debian `recursos-cockpit_2.4.1_amd64.deb` | Compilado, firmado GPG e instalado (`dpkg -l` -> `2.4.1`, `/usr/bin/recursos-cockpit --help` OK) |
| APK Android/TV `recursos-cockpit_2.4.1.apk` | Compilada (`assembleRelease` OK en 1m 14s sin errores ni avisos), firmada e instalada vía ADB en `Xiaomi MiTV-AESP0` (`versionCode=20401`, `versionName=2.4.1`) |
| Servicio `system-dashboard.service` y descargas | `active`; `/api/version` -> `14.11.1` (`ubuntu_version: "2.4.1"`, `android_version: "2.4.1"`, `installed_deb_version: "2.4.1"`, `package_needs_install: false`); `/download/recursos-cockpit.deb` (`200`, `7,402,720` B) y `/download/recursos-cockpit.apk` (`200`, `13,785,539` B) |
