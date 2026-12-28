# Plan de Implementación v15.3.1 (u3.3.1 / a3.3.1) — Mapa GeoIP Cartográfico Libre (OpenStreetMap) y Cero Parpadeo

## 1. Diagnóstico y Causas Raíz

1. **Mapa tipo «silueta» gris y posterior marca de agua `"API KEY REQUIRED"` de CARTO**:
   - **Backend (`server.py`)**: inicialmente `fetch_cached_map_tile()` servía `World_Dark_Gray_Base` / `World_Light_Gray_Base` (siluetas grises sin etiquetas). Al probar `basemaps.cartocdn.com`, CARTO devolvía `HTTP 200 image/png` con una imagen de marca de agua **`"API KEY REQUIRED — carto.com/basemaps/apikey"`** (`2513 B` en oscuro / `2049 B` en claro).
   - **Ubuntu GTK 4 (`desktop_app/native_charts.py`)**: `NativeGeoMapWidget` solo dibujaba 6 polígonos estáticos en Cairo sin teselas Web Mercator reales.
   - **Android / Android TV (`android_app/.../NativeCharts.kt`)**: `NativeGeoMapCanvas` únicamente trazaba polígonos simplificados en `Canvas` sin descargar teselas raster.

2. **Parpadeo de mapa e información al hacer clic / hover**:
   - **Web (`src/index.css`)**: `.cockpit-map-hit-target:hover { transform: scale(1.08); }` desplazaba el origen del SVG en cada hover/clic provocando vibración y pérdida de foco.
   - **Web (`src/components/NetworkSecurityView.tsx`)**: `setPopupContent(...)` incondicional cada 1,5 s, campos volátiles en `signature`, limpieza continua de polilíneas, `setUrl()` redundante y ausencia de fondo sólido en popups Leaflet.
   - **Ubuntu (`desktop_app/native_views.py` y `native_charts.py`)**: `_apply_geo_data()` reconstruía sin deduplicar por firma estructural y faltaba umbral anti micro-arrastre (`< 5 px`).
   - **Android (`android_app/.../NativeCharts.kt`)**: toque en pines sin estabilidad de zoom/encuadre.

## 2. Solución Aplicada (100 % Libre, Sin API Key)

- **`server.py`**:
  - Eliminadas **todas** las referencias a `basemaps.cartocdn.com` / `carto-*` y a `World_Dark_Gray_Base` / `World_Light_Gray_Base`.
  - Añadido `_render_dark_map_tile(raw_bytes)` con **NumPy + Pillow** (inversión HLS vectorizada en ~44 ms preservando tonos y atenuando saturación para estética obsidiana-botánica).
  - `fetch_cached_map_tile()` con caché `v3:{style}:{zi}:{xi}:{yi}`:
    - Vista global (`z <= 2`): `osm-de` (`tile.openstreetmap.de`) → `arcgis-streets` (`World_Street_Map`) → `osm`.
    - Vista regional/ciudad (`z >= 3`): `osm` (`tile.openstreetmap.org`) → `osm-de` → `arcgis-streets`.
    - En modo `dark`: reutiliza la tesela base `v3:light:{zi}:{xi}:{yi}` si ya está en caché y almacena la versión oscura transformada (`osm-dark` / `osm-de-dark`).
- **Caché `?v=3` en los 3 clientes**:
  - `src/components/NetworkSecurityView.tsx`
  - `desktop_app/native_charts.py` (Web Mercator + `ThreadPoolExecutor(4)` + `GdkPixbuf.PixbufLoader` + caché LRU 180)
  - `android_app/.../NativeCharts.kt` (Web Mercator + `apiService.apiGetBytes` + caché LRU 96 `ImageBitmap`)
- **Estabilidad de clic / popups**: conservadas todas las correcciones de `src/index.css`, `NetworkSecurityView.tsx`, `native_views.py`, `native_charts.py` y `NativeCharts.kt`.

## 3. Verificación
1. `server.py` > 1,2 MB, `tsc`, `py_compile`, Zero-Hardcoding y **Zero-Carto** (0 referencias a `cartocdn`).
2. Recompilación web, `.deb` (`3.3.1` firmado e instalado) y `.apk` (`3.3.1` firmada).
3. Despliegue a `/home/servidor/servicios/dashboard` preservando estado local.
4. **Inspección visual directa** de las teselas descargadas en vivo desde `http://127.0.0.1:8085` (`dark/2/2/1.png?v=3`, `dark/5/15/12.png?v=3`, `light/5/15/12.png?v=3`) confirmando cartografía OpenStreetMap real sin marcas de agua.
