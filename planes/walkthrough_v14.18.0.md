# Walkthrough — Verificación Integral `v14.18.0` / Nativas `v2.11.0`

## 1. Cambios Verificados
- **Kernel y Sensores (`servidor`):**
  - Módulo `drivetemp` activado y persistido en `/etc/modules-load.d/drivetemp.conf` → `/dev/sda` (`TOSHIBA DT01ACA1`) en `/sys/class/hwmon/hwmon4` (`37.0 °C`–`38.0 °C`, coincidente con `smartctl`).
  - `_read_cpu_rapl_watts()` lee `/sys/class/powercap/intel-rapl:0/energy_uj` respetando `CAP_DAC_READ_SEARCH` → `22.1 W`–`56.7 W` con procedencia `powercap · intel-rapl:0 (package-0)`.
  - `_read_cpu_temp_and_sensors()` devuelve **15 sondas térmicas ordenadas** (`Package id 0`, `Core 0..6`, `Core 8..14`) con procedencia `hwmon · coretemp (hwmon2)`.
  - `get_cpu_info()` expone límites reales de hardware (`1200.0 - 3300.0 MHz`, `cpufreq/sysfs`).
  - GPU expone `telemetry_source: NVML · nvidia-smi` (y `sysfs/drm · <driver>` en GPUs no NVIDIA).
  - Discos exponen `temp_source` (`hwmon · nvme` en `/` y `hwmon · drivetemp` en `/mnt/almacenamiento`).
  - Red expone `router_traffic_source`, `wan_traffic_source` y `lan_traffic_source` fieles a la fuente activa (`SSH fcache · RT-AX56U` / `SSH · RT-AX56U` / `NIC local`).
  - `/api/auth/devices`: corregido `lan_verified_at` falso en sesiones WAN sin verificación LAN, normalización canónica de navegadores (`Antigravity`, `Chrome`, `Firefox`, `Edge`), deduplicación de `clients`, eliminación de contaminación cruzada (`Android WebView` en Ubuntu escritorio), corrección de ABI (`arm64-v8a` / `armeabi-v7a`) en Android, eliminación de baterías fantasma en desktop/servidor y Android TV, sincronización de kernel/SO vivos del servidor local (`Linux 7.0.0-57-generic`) y objeto explícito `provenance`.

## 2. Diseño con Plugins de Antigravity
- **Stitch MCP:** proyecto `Recursos Cockpit - Dispositivos y Procedencia` (`projects/17808333949595927136`) con `DESIGN.md` (*Alethia × Zeus Vision*, datos ficticios genéricos) y 2 pantallas desktop (`DispositivosCertificados.html` y `ProcedenciaHardware.html`).
- **Modern Web Guidance:** aplicadas container queries (`.cockpit-device-card`), chips de procedencia con ajuste de línea limpio (`.cockpit-provenance-chip`) y divulgación progresiva nativa (`details.cockpit-disclosure` con animación de `::details-content`).

## 3. Compilación, Empaquetado y Despliegue
- `python3 -m py_compile` → `rc=0`.
- `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` → `rc=0`.
- `npm run build` → `rc=0` (tras ajuste responsivo de `862 px`).
- `i18n/dictionary.csv` → `1.463` filas, `33` columnas exactas, `0` errores.
- `static/manual.html` y `docs/index.html` → SHA-256 idéntico, `node --check` → `rc=0`.
- `dist/recursos-cockpit_2.11.0_amd64.deb` (firmado GPG) compilado e instalado en `servidor` (`ii recursos-cockpit 2.11.0 amd64`).
- `dist/recursos-cockpit_2.11.0.apk` (release firmado + `lintVitalRelease`) compilado con `BUILD SUCCESSFUL`.
- Symlinks `dist/recursos-cockpit.deb` y `dist/recursos-cockpit.apk` apuntando a `2.11.0`.
- `system-dashboard.service` reiniciado: HTTP `200` en `/api/version` (`14.18.0`, `ubuntu_version: 2.11.0`, `android_version: 2.11.0`), `/`, `/manual`, `/readme`, `/sistema/dispositivos`, `/equipo/cpu`.

## 4. Verificación Visual en Navegador Real (`127.0.0.1:8085`)
- `0` errores de consola JavaScript en `/sistema/dispositivos`, `/equipo/cpu` y `/equipo/almacenamiento`.
- En `862×738` se detectó recorte del chip RAPL y desbordamiento en la subrejilla de 3 columnas de sondas térmicas: ambos corregidos con `overflow-wrap: anywhere` en `.cockpit-provenance-chip`, `grid-cols-[repeat(auto-fit,minmax(min(100%,148px),1fr))]` en sondas CPU y transición instantánea en filtros de `/sistema/dispositivos`.
