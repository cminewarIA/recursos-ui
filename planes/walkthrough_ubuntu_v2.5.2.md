# Verificación · Reproductor Interno de Vídeo Ubuntu (v2.5.2)

## Diagnóstico
1. **Decodificador CUDA sin dispositivo accesible**: GStreamer seleccionaba los decodificadores `nvcodec` (`nvh264dec`/`nvh265dec`, rango `257` > `avdec_h264` `256`), los cuales fallaban con `CUDA_ERROR_NO_DEVICE` en sesiones sin dispositivo CUDA accesible.
2. **Inhibición en `Gtk.Video` (GTK 4.22)**: En pruebas directas sobre clips reales de `/api/videoface/asset-video`, `Gtk.Video` con `set_autoplay(True)` + `set_filename(...)` quedaba en `prepared=False`, `playing=False`, `has_video=False` tanto sin padre como dentro de `Gtk.Window` realizada, mientras que `Gtk.MediaFile.new_for_filename(...)` + `Gtk.Picture.new_for_paintable(...)` + `Gtk.MediaControls.new(...)` preparaba y renderizaba fotogramas desde el primer segundo.
3. **Prioridad invertida de `sys.path`**: En [recursos_app.py](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/recursos_app.py), `sys.path.insert(0, _cand_dir)` en orden directo colocaba `/usr/lib/recursos-cockpit` por delante de `SCRIPT_DIR`, sombreando módulos locales al ejecutar desde el repositorio.

## Cambios Aplicados
- [UBUNTU_VERSION](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/UBUNTU_VERSION): `2.5.1` → `2.5.2` (solo cliente Ubuntu conforme a `GEMINI.md` §6.1).
- [recursos_app.py](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/recursos_app.py):
  - Fijado `GST_PLUGIN_FEATURE_RANK` al inicio despriorizando decodificadores `nvcodec` (`:NONE`) antes de inicializar GStreamer/GTK.
  - Corregido el orden de `sys.path` mediante `reversed(...)` para garantizar que `SCRIPT_DIR` preceda a `/usr/lib/recursos-cockpit`.
- [native_views.py](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/native_views.py):
  - Helper `_ensure_gstreamer_safe_decoders()` para forzar `Gst.Rank.NONE` en decodificadores `nvcodec` dentro de `Gst.Registry`.
  - Sustituido `Gtk.Video` en `VideoFaceGroupDialog._play_video` por `Gtk.MediaFile.new_for_filename(tmp_path)` (`set_loop(True)`, `notify::error`, `mf.play()`, referencia viva en `dlg._media_file`) acoplado a `Gtk.Picture.new_for_paintable(mf)` (`Gtk.ContentFit.CONTAIN`, `set_can_shrink(True)`, clic para pausar/reanudar con `Gtk.GestureClick`) y `Gtk.MediaControls.new(mf)`, manteniendo `"Abrir externo"` (`Gio.AppInfo.launch_default_for_uri`) y limpieza completa en `_cleanup`.
- [control](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/packaging/debian/control): añadido `Recommends: gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, gstreamer1.0-libav`.

## Resultados Verificados
- `python3 -m py_compile desktop_app/*.py`: Exit 0.
- Prueba en vivo contra clip real (`/api/videoface/asset-video?asset_id=83d91827-5765-4012-9251-41f1bb87a70a`, 11,1 MB, H.264/AAC):
  - `prepared=True`, `playing=True`, `has_video=True`, `has_audio=True`, resolución `832x1104`, `duration_us=10042000`, `timestamp_us=1933970`, `frames_invalidated=49`, `error=None` (`ALL_ASSERTIONS_PASSED`).
- Construcción, firma GPG e instalación local (`dpkg -s recursos-cockpit` → `Version: 2.5.2`, `Status: install ok installed`), y `sudo python3 -m py_compile /usr/lib/recursos-cockpit/*.py`: Exit 0 (`INSTALLED_DEB_VERIFIED`).
