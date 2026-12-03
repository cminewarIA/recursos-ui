# Walkthrough Verificado — Nativo v2.4.0 (`Ubuntu GTK 4` + `Android / Android TV`) y Sincronización Completa (`v14.11.1`)

## 1. Paridad Completa de ImmichVideoFace en Ubuntu (`GTK 4 + Libadwaita`, `v2.4.0`)
- **`desktop_app/native_core.py`**: incorporados `api_get_bytes()` y `api_download_to_temp()` para cargar recortes faciales, portadas de vídeo y flujos MP4 autenticados mediante los certificados Zero-Trust.
- **`desktop_app/native_views.py`**:
  - Eliminado `import math` sin uso e implementados helpers `_vf_norm_search`, `_vf_fmt_duration`, `_vf_texture_from_bytes` y `_vf_make_async_picture` (`Gdk.Texture`).
  - **Vista Multimedia (`ProgramsView`)**: carga `/api/videoface/status`, mantiene las entradas de usuario estables mediante firma de estado (`_vf_last_summary_sig`), añade los controles completos (`Iniciar/Detener`, `Reiniciar`, `Escanear lote`, `Aplicar pendientes`, `Comprobar`, `Actualizar`), lista interactiva de grupos pendientes con autocompletado de personas de Immich y desglose técnico en `Adw.ExpanderRow` (ejecuciones con botón **Deshacer** y registro en vivo).
  - **Inspector Modal `VideoFaceGroupDialog(Adw.Dialog)`**: muestra todas las caras agrupadas (`Gtk.FlowBox`), tarjetas de vídeos con portada JPEG, metadatos y reproducción nativa mediante `Gtk.Video`, más confirmación directa en el pie.

## 2. Paridad Completa de ImmichVideoFace en Android y Android TV (`Compose`, `v2.4.0`)
- **`ApiService.kt`**: añadidos `buildAuthHeadersMap()` y `apiGetBytes()`.
- **`NativeVideoFaceViews.kt` + `NativeProgramsSystemViews.kt`**:
  - Caché thread-safe `VideoFaceBitmapCache` y componente `VideoFaceAuthImage`.
  - **`NativeVideoFaceSection`**: estado del modelo IA (`antelopev2`), aviso de recálculo de fotos, KPIs, botonera completa, tarjetas de grupos pendientes con botón `{videos} vídeos · {obs} apariciones`, campo `ImmichPersonAutocompleteField` con sugerencias de nombres completos de Immich y bloque técnico desplegable con **Deshacer** y registro en vivo.
  - **`VideoFaceGroupInspectorDialog`**: diálogo completo con todas las caras agrupadas, tarjetas de vídeos donde aparece la persona y reproductor `VideoView` + `MediaController` autenticado con cabeceras Zero-Trust.

## 3. Verificaciones Ejecutadas
| Comprobación | Resultado |
|---|---|
| `python3 -m py_compile` + AST `desktop_app/native_views.py` | OK (`dups=[]`, `unused_imports=[]`) |
| Paquete Debian `recursos-cockpit_2.4.0_amd64.deb` | Compilado, firmado GPG e instalado (`dpkg -l` -> `2.4.0`, `/usr/bin/recursos-cockpit --help` OK) |
| APK Android / TV `recursos-cockpit_2.4.0.apk` | Compilada (`assembleRelease` OK en 1m 18s), firmada e instalada vía ADB en `Xiaomi MiTV-AESP0` (`versionCode=20400`, `versionName=2.4.0`) |
| Servicio `system-dashboard.service` y descargas | `active`; `/api/version` -> `14.11.1` (`ubuntu_version: "2.4.0"`, `android_version: "2.4.0"`, `installed_deb_version: "2.4.0"`, `package_needs_install: false`); `/download/recursos-cockpit.deb` (`200`, `7,401,568` B) y `/download/recursos-cockpit.apk` (`200`, `13,780,652` B) |
