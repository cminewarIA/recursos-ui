# Walkthrough y Verificación — Recursos Cockpit v14.14.0 (Ubuntu v2.7.0 · Android v2.7.0)

## Resumen de Cambios Aplicados

### 1. Progreso en Tiempo Real y Consumo de Recursos de ImmichVideoFace (`scan_progress` + `resource_usage`)
- **Backend ([server.py](../server.py))**:
  - `_compute_videoface_scan_progress()`: combina el estado activo de `immich-videoface-scanner.service` / subproceso `ivf scan`, estadísticas de vídeos totales en Immich (`/api/assets/statistics?type=VIDEO` con fallback `/api/server/statistics`), base local SQLite de VideoFace, archivo en curso, velocidad media (`vid/min`, `s/vid`, `fps`), tiempo transcurrido y estimación de tiempo restante (ETA).
  - `_get_videoface_resource_usage()`: lee dinámicamente el cgroup v2 (`cpu.stat` con delta de `usage_usec`, `memory.current`, `memory.max`/`memory.high`, `pids.current`, hilos en `/proc/<pid>/status`), añade el subproceso de lote `ivf scan` si corre fuera del cgroup del servicio y filtra estrictamente el uso SM % de GPU y VRAM NVIDIA por los PIDs reales de ImmichVideoFace.
  - Ambos objetos se exponen dentro de `get_videoface_summary()` (`/api/videoface/status` y `/api/metrics`).
- **Web ([src/components/VideoFacePanel.tsx](../src/components/VideoFacePanel.tsx), [src/types/telemetry.ts](../src/types/telemetry.ts), [src/components/AppsMediaView.tsx](../src/components/AppsMediaView.tsx))**:
  - Tarjetas ejecutivas en vivo con anillo radial (`RadialKpiGauge`), barra de progreso, contador local sincronizado de 1 s para tiempo transcurrido, ETA restante, completados/faltantes/totales, velocidad y desglose de CPU, RAM, GPU, VRAM y tareas/PIDs activos; polling cada 3 s con `AbortController` mientras el escaneo está activo.
  - Reproductor modal autenticado con fallback `blob:` + botones traducidos y selección/borrado en grupo de caras erróneas.
- **Ubuntu Nativo GTK 4 + Libadwaita ([desktop_app/native_views.py](../desktop_app/native_views.py))**:
  - Tarjeta persistente nativa con progreso en tiempo real (`scan_progress`), ticker de 1 s, polling de 3 s y consumo por cgroup v2 (`resource_usage`: CPU %, RAM, GPU SM %, VRAM y tareas).
- **Android / Android TV Jetpack Compose ([NativeVideoFaceViews.kt](../android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeVideoFaceViews.kt))**:
  - Tarjeta Material 3 enfocable por D-Pad para progreso en tiempo real + recursos (`CPU`, `RAM`, `GPU`, `VRAM`, `pids/tasks`) con ticker de 1 s y sondeo `repeatOnLifecycle(Lifecycle.State.STARTED)` cada 3 s.

### 2. Saneamiento Integral y Cumplimiento de Normas (`GEMINI.md` §1–§8)
- **Seguridad y Concurrencia (`server.py`, `desktop_app/`, `android_app/`)**:
  - Resuelto interbloqueo AB-BA entre `METRICS_LOCK` y `CUSTOM_LOGOS_LOCK`.
  - Eliminada clave secundaria codificada, ajustado `get_auth_secret()`, protegidas escrituras `ui_appearance` y consola tee con `RLock`, temporizador de 55 s en CLI Speedtest, sesiones `requests` aisladas por hilo, archivo temporal `-A` para `net rpc shutdown` y bloqueo estricto de `/api/dex/*` fuera de loopback/cliente nativo Ubuntu (§5.4).
  - Desvinculados de Git (manteniéndose intactos en el disco local) los certificados/plantillas personales (`static/Asus_Router_CA.crt`, `static/visipics.rdp`, `static/visipics_externo.rdp`) y excluidos vía `.gitignore`.
  - Android: `android:allowBackup="false"`, recuperación de `EncryptedSharedPreferences` corrupto, `CancellationException` re-lanzada en corutinas de descubrimiento, `detectHorizontalDragGestures` en gráficas, límites de paneo en mapa GeoIP, soporte `#RRGGBBAA` y tokens `surfaceContainer*` en `Theme.kt`, ocultación de botón apagar en servidor/gateway y separación de fallbacks de versiones `.deb`/`.apk`.
- **UI, Enrutado y Manual**:
  - Añadidas subrutas SPA faltantes a `VALID_WEB_PREFIXES` y sincronización en `src/App.tsx`; corregido `scrollContain.ts` para no atrapar eventos de teclado ni controles `<video>`; normalización de rutas y políticas de color en `MoreView.tsx` y `src/themes/index.tsx`.
  - Actualizados `static/manual.html`, `docs/index.html` y `README.md` eliminando marcas fijas y versiones literales y documentando `scan_progress` + `resource_usage`.
- **Internacionalización (`./i18n/dictionary.csv`)**:
  - Purgadas 82 claves obsoletas de WebKit2 (`native_ubuntu.*`), añadidas 34 claves de progreso/vídeo/temas + 8 claves de consumo de recursos (`apps.videoface.res_*`) en los 31 idiomas oficiales (1330 filas × 33 columnas). Corregida la referencia `more.updating` → `more.updating_btn` en `desktop_app/native_core.py`.

## Verificaciones Ejecutadas
| Comprobación | Resultado |
| :--- | :--- |
| Auditoría `i18n/dictionary.csv` vs código (`src/`, `desktop_app/`, `android_app/`) | **OK** (`Cols=33`, `Rows=1330`, `BadCols=0`, `NonDefaultEmpties=0`, `MissingKeys=0`) |
| `python3 -m py_compile server.py i18n_catalog.py themes_catalog.py desktop_app/*.py packaging/sign_deb.py scripts/build_theme_pack.py` | **OK** (exit 0) |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | **OK** (exit 0) |
| `npm run build` (Vite 8.3.8) | **OK** (`2094 modules transformed`, build `1.52s`) |
| `bash packaging/build_deb.sh` + `sudo apt-get install -y --reinstall ./dist/recursos-cockpit_2.7.0_amd64.deb` + `py_compile /usr/lib/recursos-cockpit/*.py` | **OK** (`recursos-cockpit` `Version: 2.7.0`, `install ok installed`, firma GPG verificada) |
| `bash packaging/build_apk.sh` (`assembleRelease` + firma APK) | **OK** (`dist/recursos-cockpit_2.7.0.apk` generado en `1m 54s`) |

## Nota de Seguridad Pendiente (Opcional)
- Se mantiene `android_app/keystore/recursos-release.jks` en el repositorio para conservar la firma local automática de `build_apk.sh`; como mejora recomendada en un ciclo posterior de CI/CD, puede migrarse su contenido binario y credenciales exclusivamente a GitHub Secrets en `.github/workflows/*.yml`.
