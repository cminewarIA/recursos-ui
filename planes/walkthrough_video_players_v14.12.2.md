# Verificación Integral · Reproductores de Vídeo VideoFace (Web `v14.12.2` / Ubuntu `v2.5.2` / Android `v2.5.2`)

## Resumen de Diagnóstico y Correcciones por Plataforma

### 1. Backend (`/api/videoface/asset-video`) — [server.py](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/server.py#L19341-L19410)
- **Verificación en vivo** contra `http://127.0.0.1:8085`:
  - `GET` con cabecera `Range: bytes=0-65535`: devuelve `HTTP/1.0 206 Partial Content`, `Content-Type: video/mp4`, `Content-Range: bytes 0-65535/11128232` y `Accept-Ranges: bytes`.
  - `HEAD` devuelve `HTTP 200` con `Content-Type: video/mp4` y `Content-Length`.
  - `ffprobe` sobre clips reales confirma `h264 (yuv420p)` (`832x1104`) + `aac` en contenedor `mp4`.
  - CSP (`send_security_headers`) incluye `default-src 'self' ... data: blob:`, permitiendo tanto la URL directa como el fallback `blob:`. Sin cambios necesarios en `server.py`.

### 2. Cliente Nativo Android / Android TV (`v2.5.2`)
- **Problemas detectados**:
  - `VideoView` (`SurfaceView`) dentro de `Dialog` + `verticalScroll` con `.clip(RoundedCornerShape(10.dp))` provoca problemas de recorte/z-order y deformación de aspecto (especialmente en clips verticales `832x1104`).
  - `VideoView.setVideoURI(..., headers)` delega en el stack HTTP de `MediaPlayer`/Stagefright y omitía los timeouts/ajustes de `OkHttpClient`, sin indicador de carga, ni captura de errores (`OnErrorListener`), ni controles operables con D-Pad.
- **Correcciones aplicadas**:
  - [ANDROID_VERSION](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/ANDROID_VERSION): `2.5.1` → `2.5.2`.
  - [file_paths.xml](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/res/xml/file_paths.xml): añadido `<cache-path name="videoface_cache" path="videoface_cache/" />`.
  - [ApiService.kt](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/data/ApiService.kt): añadido `downloadAssetVideoToCache()` con descarga autenticada por `OkHttpClient`, escritura atómica `.part`, validación mínima de tamaño y rotación automática LRU (máx. 12 clips en `videoface_cache`).
  - [NativeVideoFaceViews.kt](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeVideoFaceViews.kt): reemplazado `VideoView` por `NativeVideoFacePlayer` (`TextureView` + `MediaPlayer` + transformación matricial `CONTAIN`, barra de control Compose Material 3 con Play/Pause, `Slider` de progreso, Silenciar/Sonido, botón `"Reintentar"`, `"Abrir externo"` con `FileProvider` y `"Ocultar reproductor"`).
- **Verificación**:
  - Eliminados `VideoView` y `MediaController` de `NativeVideoFaceViews.kt`.
  - `bash packaging/build_apk.sh`: `BUILD SUCCESSFUL in 1m 21s`, APK firmada generada en [recursos-cockpit_2.5.2.apk](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/dist/recursos-cockpit_2.5.2.apk) (14M). *(Sin dispositivos `adb` conectados físicamente en el host para instalación/prueba en dispositivo real).*

### 3. Cliente Nativo Ubuntu GTK 4 (`v2.5.2`)
- Despriorización de decodificadores CUDA `nvcodec`, prioridad corregida de `sys.path` en [recursos_app.py](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/recursos_app.py) y reemplazo de `Gtk.Video` por `Gtk.MediaFile` + `Gtk.Picture` + `Gtk.MediaControls` en [native_views.py](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/native_views.py) (ver [walkthrough_ubuntu_v2.5.2.md](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/planes/walkthrough_ubuntu_v2.5.2.md)).
- Verificado en vivo (`49` fotogramas decodificados, `832x1104`) y paquete `.deb` `2.5.2` instalado localmente.

### 4. Interfaz Web (`v14.12.2`)
- **Problemas detectados** en `AuthVideoPlayer` ([VideoFacePanel.tsx](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/VideoFacePanel.tsx)):
  - El fallback de error a `blob:` reutilizaba el `<video>` sin clave de remontaje (`key={src}`) ni `load()`/`play()` explícitos tras cambiar `src`, y no mostraba estado de carga ni error recuperable.
- **Correcciones aplicadas**:
  - [VERSION](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/VERSION): `14.12.1` → `14.12.2`.
  - [VideoFacePanel.tsx](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/VideoFacePanel.tsx): `AuthVideoPlayer` reconstruye el elemento mediante `key={src}` + `videoRef.current.load()`/`play()`, gestiona `loadingFallback`, `playbackError` y `retryNonce` con UI de carga, `"Reintentar"` y enlace directo `"Abrir vídeo"`.
- **Verificación**:
  - `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`: Exit 0.
  - `npm run build`: `✓ 2094 modules transformed`, `✓ built in 1.13s`.
  - Desplegado en `/home/servidor/servicios/dashboard/` y reiniciado `system-dashboard.service` (`active`, `/api/version` devuelve `"14.12.2"`).
  - *Nota de transparencia*: El subagente `browser` no pudo inspeccionar interactivamente el `<video>` en Chrome porque la depuración remota no estaba habilitada en el perfil del host (`/home/servidor/.config/google-chrome/DevToolsActivePort` inexistente).
