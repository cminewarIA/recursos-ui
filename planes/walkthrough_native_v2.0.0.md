# Walkthrough · Aplicaciones 100% Nativas (Ubuntu v2.0.0 & Android v2.0.0) + Tema Web Google Material Design 3

## 1. App 100% Nativa de Ubuntu (`UBUNTU_VERSION = 2.0.0`)
- **Stack**: Python 3 + **GTK 4 + Libadwaita** (`Adw.Application`, `Adw.NavigationSplitView`, `Adw.StyleManager`), gráficas y mapa GeoIP vectoriales en **Cairo** (`Gtk.DrawingArea`) y terminal local nativa **VTE 4** (`Vte 3.91`).
- **Cero GTK 3 / Cero WebKit2**: Eliminadas por completo las dependencias `gir1.2-gtk-3.0`, `gir1.2-webkit2-*` y `LocalHtmlBridgeServer`.
- **Módulos creados/reescritos**:
  - `desktop_app/native_core.py`: Cliente Zero-Trust (`ServerConnectionManager`), autodescubrimiento Avahi + `/24` LAN + WAN HTTPS, desbloqueo por contraseña maestra (`/api/auth/unlock`), llamadas REST directas y actualizador `.deb` GitHub.
  - `desktop_app/native_charts.py`: `RadialGaugeWidget`, `AreaChartWidget` (media discontinua, pico y hover crosshair), `HorizontalBarListWidget` y `NativeGeoMapWidget` (mapa mundial vectorial offline interactivo con zoom, pan y pines clicables).
  - `desktop_app/native_views.py`: Paridad funcional completa en las 6 vistas (`OverviewView`, `EquipmentView`, `NetworkView`, `ProgramsView`, `SystemView` con terminal VTE + logs + manual offline, y `DexView` exclusivo en Ubuntu).
  - `desktop_app/recursos_app.py`: Ventana principal `Adw.ApplicationWindow` con puerta Zero-Trust bloqueante, atajos (`Ctrl+1..6`, `Ctrl+R`, `F11`) y refresco de telemetría cada 3 s.
- **Empaquetado Debian**: `packaging/debian/control` actualizado a `gir1.2-gtk-4.0, gir1.2-adw-1, gir1.2-vte-3.91` y `packaging/build_deb.sh` actualizado para empaquetar todos los módulos `native_*.py`.

## 2. App 100% Nativa de Android y Android TV (`ANDROID_VERSION = 2.0.0`)
- **Stack**: Kotlin + **Jetpack Compose + Material 3 / Material You** (`dynamicDarkColorScheme` / `dynamicLightColorScheme` en Android 12+ con fallback Material 3).
- **Cero WebView**: Eliminados `android.webkit.*`, `AndroidView` y `RecursosAndroidBridge`.
- **Archivos actualizados/creados**:
  - `theme/Theme.kt`: Colores dinámicos Material You (Android 12+) + esquema Material 3 claro/oscuro.
  - `data/ApiService.kt`: API REST genérica (`apiGetJson`, `apiPostJson`, `fetchRawMetrics`) y User-Agent `ComposeNative`.
  - `ui/NativeCharts.kt`: `NativeRadialGauge`, `NativeAreaChart`, `NativeHorizontalBarRow` y `NativeGeoMapCanvas` interactivo con gestos táctiles y controles para TV.
  - `ui/NativeViews.kt`: Paridad completa para Inicio, Equipo, Red (Tráfico, Speedtest, Mapa GeoIP, Fail2ban, DuckDNS/Pi-hole, LAN/WoL), Programas (Procesos, Docker, Systemd, Emby/Torrents, Telegram) y Sistema (OTA APK/Servidor, Certificados, Consola + IA, Manual offline, Preferencias).
  - `ui/CockpitDashboard.kt` y `MainActivity.kt`: Navegación adaptativa (`NavigationBar` móvil / `NavigationRail` tablet & Android TV con soporte D-Pad) y puerta Zero-Trust nativa.

## 3. Tema Web Google Material Design 3 · Material UI (`material-you`)
- Creado `themes/material-you.json` (Schema v2, modo dual claro/oscuro, jerarquía tonal opaca oficial de Google M3 sin blur, `#0B57D0` / `#A8C7FA`, indicador píldora `#C2E7FF` / `#004A77`, navegación `left-sidebar` estilo Navigation Rail/Drawer, tipografía `Roboto` + `Plus Jakarta Sans` + `Roboto Mono`).
- Integrado en `scripts/build_theme_pack.py` (`pack_version = 2.1.0`), regenerado `themes/themes-pack.rcpack.gz` y `themes/themes.json` sin incrementar `./VERSION`.
- Añadido paquete base en `src/themes/index.tsx` y estilos fieles a M3 en `src/index.css` bajo `html[data-cockpit-theme-id="material-you"]`.
