# Plan de Implementación — Recursos Cockpit v14.14.0 (Ubuntu v2.7.0 · Android v2.7.0)

## Objetivos
1. **Pre-sincronización y saneamiento global del repositorio**: sincronizar `origin/main` (`7c81b7f`), auditar todo el código fuente (`server.py`, catálogos, frontend React/Vite, `manual.html`, cliente nativo Ubuntu GTK 4 + Libadwaita, cliente nativo Android/TV Jetpack Compose + Material 3, empaquetado `.deb`/`.apk` y CI/CD) aplicando estrictamente las normas de [`GEMINI.md`](../GEMINI.md).
2. **Progreso en tiempo real de ImmichVideoFace (`scan_progress`)**: mostrar porcentaje completado, vídeos procesados / pendientes / totales (consultados de la biblioteca de vídeos de Immich), tiempo transcurrido (con contador local de 1 s sincronizado), estimación restante (ETA) basada en la cadencia real y velocidad media (`vid/min`, `s/vid`, `fps` y archivo en curso) cuando el servicio/lote está activo.
3. **Consumo de recursos en vivo de ImmichVideoFace (`resource_usage`)**: medir exclusivamente el cgroup (`immich-videoface-scanner.service` v2) y sus subprocesos de escaneo/batch (`ivf scan`), exponiendo CPU normalizada/bruta, RAM usada frente al límite configurado, uso SM % de GPU NVIDIA y VRAM específica de sus PIDs, además de procesos e hilos activos (`pids_count`, `tasks_count`).
4. **Paridad funcional 100 % nativa (§5.5)**: replicar de forma nativa en Web (`React 19`), Ubuntu (`GTK 4 + Libadwaita`) y Android/TV (`Jetpack Compose + Material 3`) tanto el progreso y los recursos en vivo de ImmichVideoFace como las correcciones de interfaz, reproductor autenticado, mapas, temas/interfaces OTA y diccionario compartido `./i18n/dictionary.csv`.

## Alcance por Capas
- **Backend y empaquetado (`./VERSION = 14.14.0`)**:
  - `server.py`: funciones `_compute_videoface_scan_progress()` y `_get_videoface_resource_usage()` integradas en `get_videoface_summary()`; resolución de interbloqueo AB-BA entre `METRICS_LOCK` y `CUSTOM_LOGOS_LOCK`; eliminación de secretos y rutas hardcodeadas (`/visipics*.rdp`, `/Asus_Router_CA.crt`); bloqueo estricto de `/api/dex/*` para loopback/Ubuntu nativo (§5.4); registro completo de subrutas SPA en `VALID_WEB_PREFIXES`.
  - `.gitignore` + `packaging/*` + `scripts/build_theme_pack.py`: protección de bases `.db`/certificados personales, correcciones en instaladores `.deb`/`.apk` y firmas GPG/release.
- **Web y Manual Interactivo**:
  - `src/components/VideoFacePanel.tsx`, `src/types/telemetry.ts`, `src/components/AppsMediaView.tsx`: tarjetas en vivo de progreso (`RadialKpiGauge` + barra + métricas de tiempo/ETA/velocidad) y consumo de recursos (`CPU`, `RAM`, `GPU`, `VRAM`, tareas), polling cada 3 s mientras escanea, ticker de 1 s, reproductor con respaldo `blob:` autenticado y selector múltiple/borrado por grupo.
  - Saneamiento en `src/themes/index.tsx`, `src/utils/scrollContain.ts`, `src/utils/api.ts`, `src/components/NetworkSecurityView.tsx`, `src/components/TelemetryChart.tsx`, `src/components/ServiceConsoleView.tsx`, `src/components/MoreView.tsx`, `src/components/EquipmentView.tsx`, `src/components/GlobalSearchModal.tsx`, `src/components/MotionPrimitives.tsx`, `static/manual.html` y `docs/index.html`.
- **Cliente Nativo Ubuntu (`./UBUNTU_VERSION = 2.7.0`)**:
  - `desktop_app/*.py`: tarjeta persistente de progreso + consumo cgroup v2 en ImmichVideoFace, ajuste responsivo `Adw.Breakpoint`, observador `notify::dark`, terminal VTE 4 `"child-exited"` y corrección de claves `i18n`.
- **Cliente Nativo Android / TV (`./ANDROID_VERSION = 2.7.0`)**:
  - `android_app/*`: tarjeta nativa Compose Material 3 enfocable por D-Pad para `scan_progress` y `resource_usage`, reproductor `MediaPlayer` con controles táctiles/M3 sin captura errónea de `DirectionRight`, correcciones de hilos/corutinas (`CancellationException`, `repeatOnLifecycle`), soporte completo de paletas `#RRGGBBAA`/`surfaceContainer*`, interfaces adaptativas (`NavigationBar` en móvil cuando proceda, `NavigationRail` en pantallas anchas/TV) y claves `i18n` corregidas.
- **Internacionalización (`./i18n/dictionary.csv`)**:
  - Incorporación de 34 claves de progreso/vídeo/temas y 8 claves de consumo de recursos (`apps.videoface.res_*`) en los 31 idiomas oficiales (33 columnas exactas, sin duplicados).

## Verificación Planificada
- Compilación y tipos: `python3 -m py_compile ...`, `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`, `npm run build`.
- Auditoría tabular completa de `i18n/dictionary.csv` frente a todas las claves usadas en `src/`, `desktop_app/` y `android_app/`.
- Empaquetado e instalación real: `bash packaging/build_deb.sh`, `sudo apt-get install -y --reinstall ./dist/recursos-cockpit_2.7.0_amd64.deb` y `bash packaging/build_apk.sh`.
- Pruebas en producción (`/home/servidor/servicios/dashboard`): actualización limpia, reinicio de `system-dashboard.service` y verificación HTTP en vivo de `/api/version`, `/immich` y `/api/videoface/status`.
