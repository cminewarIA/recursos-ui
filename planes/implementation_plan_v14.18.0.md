# Plan de Implementación — Recursos Cockpit (Servidor/Web `VERSION` + Clientes Nativos `UBUNTU_VERSION`/`ANDROID_VERSION`)

## Objetivo
Sincronizar el repositorio y clientes nativos, rediseñar la interfaz de **`/sistema/dispositivos`** y la visualización de **procedencia de lecturas en `/equipo` y `/inicio`** utilizando los plugins de Antigravity (**Stitch MCP**, **Modern Web Guidance**, **Recursos Cockpit**), y garantizar exactitud total entre las lecturas mostradas y su procedencia real en el sistema operativo.

## Alcance Técnico
1. **Sensores del kernel y Backend (`server.py`):**
   - Habilitar persistentemente `drivetemp` (`/etc/modules-load.d/drivetemp.conf`) para temperaturas SATA/HDD vía `/sys/class/hwmon`.
   - `_read_cpu_rapl_watts()`: leer `energy_uj` respetando capacidades POSIX (`CAP_DAC_READ_SEARCH`) sin bloquearse en `os.access`, devolviendo `(watts, power_source)`.
   - `_read_cpu_temp_and_sensors()`: orden numérico natural de sondas, `Package/Tctl/Tdie` primero seguido de `Core 0..N`, sin recorte `[:8]`, con `source` por sonda y `temp_source`.
   - `get_cpu_info()`: exponer límites reales de hardware (`cpuinfo_min_freq` / `cpuinfo_max_freq`), `scaling_min_mhz`, `scaling_max_mhz` y `freq_source`.
   - GPU y Discos: exponer `telemetry_source` (`NVML · nvidia-smi` / `sysfs/drm`) y `temp_source` (`hwmon · nvme` / `hwmon · drivetemp`).
   - Red: `router_traffic_source`, `wan_traffic_source` y `lan_traffic_source` reflejando únicamente la fuente real de los contadores activos.
   - `/api/auth/devices`: corregir `lan_verified_at` cuando `verified_in_lan` es falso, añadir `master_verified_at`, normalizar navegadores (`Antigravity`, `Chrome`, `Firefox`, `Edge`), deduplicar `clients`, evitar contaminación cruzada móvil ↔ escritorio, corregir ABI `arch` en Android, sanear baterías fantasma en escritorio/TV, sincronizar kernel/SO del host local y exponer objeto `provenance`.
2. **Clientes Web, Ubuntu y Android (paridad `GEMINI.md` §5.5):**
   - `src/utils/api.ts`: detección canónica de `Antigravity` / navegadores, `telemetry_source`, `ram_is_browser_estimate`, `screen_dpr` y `screen_physical_resolution`.
   - `desktop_app/native_core.py` y `native_views.py`: lectura real de batería de sistema (`type == "Battery"` y `scope != "Device"`), `telemetry_source`, y metadatos de verificación/procedencia.
   - `android_app/.../ApiService.kt`, `Models.kt`, `NativeProgramsSystemViews.kt`: comprobar `EXTRA_PRESENT` y excluir batería en Android TV, añadir `telemetry_source` y mostrar verificación/procedencia real.
3. **Diseño e Interfaz (`Stitch MCP` + `Modern Web Guidance`):**
   - Proyecto Stitch: `Recursos Cockpit - Dispositivos y Procedencia` (`DESIGN.md` + `DispositivosCertificados.html` + `ProcedenciaHardware.html`).
   - `i18n/dictionary.csv`: 31 nuevas claves (33 columnas validadas).
   - `src/index.css`: container queries `.cockpit-device-card`, chips `.cockpit-provenance-chip` y divulgación progresiva `details.cockpit-disclosure`.
   - `src/components/MoreView.tsx`, `EquipmentView.tsx`, `OverviewView.tsx`, `src/types/telemetry.ts`.
