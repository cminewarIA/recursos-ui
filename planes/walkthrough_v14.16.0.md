# Walkthrough de Verificación v14.16.0 — Visualización Completa y Nombrado Masivo en Lote (ImmichVideoFace)

- **Fecha**: 2026-12-06
- **Versiones publicadas**:
  - Web + Backend (`./VERSION`): `14.16.0`
  - Ubuntu Nativo GTK 4 + Libadwaita (`./UBUNTU_VERSION`): `2.9.0`
  - Android / Android TV Compose (`./ANDROID_VERSION`): `2.9.0`

## 1. Resumen de cambios implementados
1. **Backend (`server.py`)**:
   - Eliminado `LIMIT 24` y la consulta N+1 de `crop_row` en `get_videoface_full_status()`, sustituyéndolos por una consulta previa ordenada (`best_crop_by_group`) que devuelve la lista completa de grupos faciales pendientes sin truncamiento.
   - Ampliado `max_bytes` de `POST /api/videoface/action` de `16384` a `262144` bytes (256 KiB).
   - Añadida la acción `promote_batch` en `execute_videoface_action()`: valida y deduplica `assignments`, agrupa por persona existente o nueva (creando cada persona nueva una única vez vía `_create_immich_person`), ejecuta `ivf promote ... --into=<id>` y `ivf promote ...` para los grupos sin nombre marcados como nuevos, sincroniza `recursos_history.db`, registra el evento y devuelve `applied_groups`, `failed_groups`, `applied_count`, `failed_count` y `results`.
2. **Web (`src/components/VideoFacePanel.tsx`)**:
   - Añadida carga perezosa (`IntersectionObserver` con `rootMargin: '300px'`) en `AuthThumb`.
   - Añadido modo **"Nombrar varias"** (`bulkMode`), barra de relleno rápido para múltiples tarjetas seleccionadas (**"Rellenar (M)"**), indicador `"Lista"`, **Enter** secuencial entre inputs de grupo, y botones **"Aplicar nombres (N)"** + **"Limpiar"** en cabecera y barra inferior repetida.
3. **Ubuntu Nativo (`desktop_app/native_views.py`)**:
   - Pool acotado `_VF_IMG_POOL = ThreadPoolExecutor(max_workers=6)` y caché ampliada a `1000` miniaturas.
   - Eliminados los límites fijos `groups[:24]` y `vclusters[:10]` (usando `Gtk.FlowBox` responsive para todas las caras de cada vídeo).
   - Añadidos `Gtk.ToggleButton` ("Nombrar varias" / "Salir de lote"), panel de relleno rápido múltiple, checkboxes de selección, badges `"Lista"` sin pérdida de foco, botones superior e inferior **"Aplicar nombres (N)"** / **"Limpiar"**, y soporte `promote_batch` con `timeout=300.0`.
4. **Android / Android TV Nativo (`NativeVideoFaceViews.kt`)**:
   - Añadidos `bulkMode`, selección múltiple con borde/badge Material 3, tarjeta de relleno rápido (**"Rellenar (M)"**), envío en lote `runVfBatchPromote` (`timeoutMs = 300_000L`), y botones **"Aplicar nombres (N)"** + **"Limpiar"** superior e inferior.
5. **Internacionalización (`./i18n/dictionary.csv`) y documentación (`./README.md`)**:
   - Añadidas 13 claves `apps.videoface.bulk_*` en los 33 idiomas del diccionario (`1371` filas totales).

## 2. Verificaciones ejecutadas tras la edición final

| Verificación | Resultado | Detalle observado |
| :--- | :---: | :--- |
| TypeScript estricto (`npx tsc --noEmit --noUnusedLocals --noUnusedParameters`) | ✅ PASS | 0 errores |
| Compilación Python (`python3 -m py_compile server.py desktop_app/*.py`) | ✅ PASS | 0 errores |
| Integridad CSV `./i18n/dictionary.csv` | ✅ PASS | 1371 filas, 33 columnas exactas, 0 claves duplicadas |
| Test unitario aislado `execute_videoface_action("promote_batch", ...)` | ✅ PASS | Validados lote vacío rechazado, dedup por `group_no`, agrupación por persona (`uuid-ana`), creación única (`Bea` → `uuid-new-bea`), anónimos (`14`) y fallo parcial (`failed_groups=[99]`) |
| Build producción Vite (`npm run build`) | ✅ PASS | 2095 módulos en 4.80 s (`dist/index.html`, `dist/assets/index-*.js/.css`) |
| Paquete `.deb` (`bash ./packaging/build_deb.sh`) | ✅ PASS | `recursos-cockpit_2.9.0_amd64.deb` firmado con GPG |
| Instalación local `.deb` (`sudo dpkg -i`) | ✅ PASS | `recursos-cockpit 2.9.0 install ok installed` |
| Paquete `.apk` (`bash ./packaging/build_apk.sh`) | ✅ PASS | `recursos-cockpit_2.9.0.apk` firmado (`BUILD SUCCESSFUL`, 46 tareas) |
| Despliegue y servicios (`system-dashboard.service`, `recursos-cockpit-desktop.service`) | ✅ PASS | Ambos `active` sin errores en `journalctl` |
| Prueba HTTP en vivo (`curl http://127.0.0.1:8085/api/videoface/status`) | ✅ PASS | `HTTP_TIME=0.132067s`, `ok=True`, `installed=True`, `unmatched_groups=62`, `len(groups)=62` (sin recorte a 24), `people=88` |
