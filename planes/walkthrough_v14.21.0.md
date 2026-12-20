# Walkthrough v14.21.0 (Ubuntu v2.13.0 · Android v2.14.0)

## Resumen
Se han separado **Reconocimiento Facial (`ImmichVideoFace`)** y **Traductor / Doblaje IA (`ImmichDubbing`)** de la subpestaña **Multimedia (`/programas/multimedia`)** para que cada uno cuente con su propio sub-apartado independiente y deep-link propio en las tres plataformas (**Web**, **Ubuntu GTK 4** y **Android/TV Jetpack Compose**).

## Cambios Aplicados
### 1. Internacionalización (`./i18n/dictionary.csv`)
- Añadidas las claves `apps.subtabs.videoface` (`Reconocimiento facial` / `Face recognition`) y `apps.subtabs.dubbing` (`Traductor IA` / `AI translator`) en las 33 columnas (CRLF preservado, 1498 filas, 0 duplicados).

### 2. Web (`src/`) y Backend (`server.py`)
- [`src/components/AppsMediaView.tsx`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/AppsMediaView.tsx):
  - `AppsSubTab` ampliado a 7 sub-apartados (`processes`, `containers`, `services`, `media`, `videoface`, `dubbing`, `bots`).
  - Añadidas pestañas `videoface` (`ScanFace`) y `dubbing` (`Languages`); `<VideoFacePanel />` y `<VideoDubbingPanel />` renderizados en sus propias vistas, dejando Emby + qBittorrent en `media`.
  - Buscador superior limitado a `['processes', 'containers', 'services']`.
- [`src/utils/formatters.ts`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/utils/formatters.ts):
  - Rutas canónicas `videoface → reconocimiento` y `dubbing → traductor` en `CANONICAL_SUBTAB_SLUG.programas`.
  - Alias separados en `normalizeSubTabForView` y `resolveAppRoute`.
- [`src/components/GlobalSearchModal.tsx`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/src/components/GlobalSearchModal.tsx):
  - `nav-videoface` → `subTab: 'videoface'` y `nav-dubbing` → `subTab: 'dubbing'`.
- [`server.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/server.py):
  - Añadidos a `VALID_WEB_PREFIXES`: `/reconocimiento`, `/reconocimiento-facial`, `/facial`, `/traductor`, `/traduccion`, `/subtitulos`.

### 3. App Nativa Ubuntu (GTK 4 + Libadwaita)
- [`desktop_app/native_views.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/native_views.py):
  - `ProgramsView`: nuevas subpestañas `videoface` y `dubbing` con contenedores independientes `vf_box` y `dub_box`, dejando `media_box` únicamente con Emby y qBittorrent.
  - `_on_subtab` y `update_metrics` actualizados para refrescar `videoface` y `dubbing` solo cuando su propia subpestaña está activa.
- [`desktop_app/recursos_app.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/desktop_app/recursos_app.py):
  - Accesos rápidos del buscador global apuntando a `videoface` y `dubbing`.

### 4. App Nativa Android / Android TV (Jetpack Compose)
- [`android_app/.../NativeProgramsSystemViews.kt`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/NativeProgramsSystemViews.kt):
  - Nuevas pestañas `videoface` y `dubbing` en `NativeSubTabRow`; `NativeVideoFaceSection` y `NativeDubbingSection` movidas a sus propias ramas `when (selectedSubTab)`.
- [`android_app/.../CockpitDashboard.kt`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/android_app/app/src/main/java/com/cminewar/recursoscockpit/ui/CockpitDashboard.kt):
  - `quickViews` actualizadas para `videoface` y `dubbing`.

### 5. Versiones y Documentación
- `./VERSION`: `14.20.0` → `14.21.0`
- `./UBUNTU_VERSION`: `2.12.0` → `2.13.0`
- `./ANDROID_VERSION`: `2.13.0` → `2.14.0`
- [`README.md`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/README.md): Vista 3 actualizada de 5 a **7 páginas independientes**.

## Resultados de Verificación
- `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`: **OK (0 errores)**
- `python3 -m py_compile server.py desktop_app/recursos_app.py desktop_app/native_views.py`: **OK**
- Auditoría `i18n/dictionary.csv`: **1498 filas, 33 columnas exactas, 0 duplicados**
- Zero-Hardcoding (`/home/servidor`): **0 coincidencias en código fuente**
- Auditoría AST `ProgramsView`: **OK** (único atributo no asignado localmente: `self.append`, heredado de `Gtk.Box`)
- `npm run build`: **OK** (`dist/index.html`, `dist/assets/index-BlTsLOkE.js`)
- `packaging/build_deb.sh` + `sudo dpkg -i`: **`recursos-cockpit_2.13.0_amd64.deb` firmado GPG e instalado**
- `packaging/build_apk.sh`: **`recursos-cockpit_2.14.0.apk` compilado y firmado (`BUILD SUCCESSFUL`)**
- Producción (`system-dashboard.service`): **`active`**, `/api/version` devuelve `14.21.0` (`ubuntu_version: 2.13.0`, `android_version: 2.14.0`, `installed_deb_version: 2.13.0`)
- Pruebas HTTP `200` SPA en `http://127.0.0.1:8085`: `/programas/multimedia`, `/programas/reconocimiento`, `/programas/traductor`, `/programas/videoface`, `/programas/dubbing`, `/reconocimiento`, `/reconocimiento-facial`, `/facial`, `/traductor`, `/traduccion`, `/subtitulos`, `/videoface`, `/doblaje`, `/dubbing` — **todas 200 OK**
- Prueba de instanciación GTK 4 de `ProgramsView`: **7 pestañas**, `media_box` con exactamente 2 grupos (Emby y Torrents), `videoface_grp` en `videoface` y `dubbing_grp` en `dubbing` — **OK**
