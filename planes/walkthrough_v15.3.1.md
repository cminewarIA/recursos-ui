# Walkthrough v15.3.1 (u3.3.1 / a3.3.1) — Mapa GeoIP OpenStreetMap Libre (Sin API Key) y Cero Parpadeo

## 1. Hallazgo Crítico Corregido
Al inspeccionar visualmente las teselas PNG reales que devolvía `/api/maps/tile/`, se descubrió que **`basemaps.cartocdn.com` devolvía `HTTP 200 image/png` con una marca de agua `"API KEY REQUIRED — carto.com/basemaps/apikey"`** (`2513 B` en oscuro, `2049 B` en claro).

Se ha eliminado **por completo** cualquier dependencia de CARTO y se ha migrado el backend a **OpenStreetMap 100 % libre sin API Key** con generación de teselas oscuras en el propio servidor (`_render_dark_map_tile` con NumPy + Pillow, ~44 ms/tesela) y cache-bust `?v=3` en Web, Ubuntu y Android.

## 2. Resumen de Cambios
- **Backend (`server.py`)**:
  - Eliminado `basemaps.cartocdn.com` (`0` coincidencias en todo el repo).
  - Añadido `_render_dark_map_tile(raw_bytes)` (inversión vectorizada de luminosidad HLS manteniendo matiz y contraste para tema oscuro obsidiana-botánico).
  - `fetch_cached_map_tile()` con caché `v3:{style}:{zi}:{xi}:{yi}`: `tile.openstreetmap.de` prioritario en `z <= 2` (fronteras internacionales claras), `tile.openstreetmap.org` prioritario en `z >= 3` (topónimos locales nítidos), y respaldo automático `arcgis-streets` (`World_Street_Map`).
- **Web (`src/index.css`, `src/components/NetworkSecurityView.tsx`)**: teselas `?v=3`, sin `transform: scale(1.08)` en hover, popups con fondo sólido y deduplicación por firma estructural.
- **Ubuntu GTK 4 (`desktop_app/native_charts.py`, `desktop_app/native_views.py`)**: restaurada la versión Web Mercator + `GdkPixbuf.PixbufLoader` + caché LRU 180, actualizada a `?v=3`, umbral anti micro-arrastre `< 5 px` y deduplicación `_geo_last_sig`.
- **Android / Android TV (`android_app/.../NativeCharts.kt`, `NativeNetworkViews.kt`)**: Web Mercator + `ImageBitmap` LRU 96 actualizado a `?v=3` y selección táctil sin saltos de zoom.

## 3. Verificaciones Ejecutadas
| Comprobación | Resultado |
| --- | --- |
| Tamaño `server.py` (`> 1.2 MB`) | `1 276 063` bytes OK |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | 0 errores |
| `python3 -m py_compile server.py i18n_catalog.py desktop_app/*.py` | 0 errores |
| Zero-Hardcoding (`/home/servidor`) | 0 coincidencias |
| Zero-Carto (`cartocdn`) | 0 coincidencias |
| `npm run build` | `dist/assets/index-DCqLpCTa.js` / `index-BusJhX9t.css` en `1.57s` |
| `bash ./packaging/build_deb.sh` + `sudo dpkg -i` | `recursos-cockpit_3.3.1_amd64.deb` firmado con GPG e instalado (`3.3.1`) |
| `system-dashboard.service` | `active` |
| `GET /api/maps/tile/dark/2/2/1.png?v=3` | `HTTP 200`, `image/png`, `X-Tile-Provider: osm-de-dark` (`28 KB`), verificado visualmente (fronteras claras, sin marca de agua) |
| `GET /api/maps/tile/dark/5/15/12.png?v=3` | `HTTP 200`, `image/png`, `X-Tile-Provider: osm-dark` (`72 KB`), verificado visualmente (`España`, `Madrid`, `Portugal`, `Lisboa`, `Sevilla`, `Málaga`, sin marca de agua) |
| `GET /api/maps/tile/light/5/15/12.png?v=3` | `HTTP 200`, `image/png`, `X-Tile-Provider: osm` (`30 KB`), verificado visualmente (OpenStreetMap nítido, sin marca de agua) |
| `NativeGeoMapWidget` (`/usr/lib/recursos-cockpit`) | `GdkPixbuf OK: 256x256 (73105 bytes)` |
| `bash ./packaging/build_apk.sh` | `BUILD SUCCESSFUL in 1m 13s` · `recursos-cockpit_3.3.1.apk` (`14 MB`) firmada con `?v=3` |
