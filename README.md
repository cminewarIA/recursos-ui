<div align="center">

<a href="./docs/index.html">
  <img src="./docs/assets/hero-banner.svg" alt="Recursos Cockpit - Manual Visual e Interactivo" width="100%" />
</a>

# Panel de Recursos · Manual Interactivo (`Recursos Cockpit`)

[![Versión](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2FcminewarIA%2Frecursos-ui%2Fmain%2FVERSION&search=%5B0-9.%5D%2B&prefix=v&label=Servidor&style=for-the-badge&color=1E6B38)](./VERSION)
[![Ubuntu](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2FcminewarIA%2Frecursos-ui%2Fmain%2FUBUNTU_VERSION&search=%5B0-9.%5D%2B&prefix=v&label=Ubuntu_.deb&style=for-the-badge&color=E95420&logo=ubuntu&logoColor=white)](./UBUNTU_VERSION)
[![Android](https://img.shields.io/badge/dynamic/regex?url=https%3A%2F%2Fraw.githubusercontent.com%2FcminewarIA%2Frecursos-ui%2Fmain%2FANDROID_VERSION&search=%5B0-9.%5D%2B&prefix=v&label=Android_.apk&style=for-the-badge&color=3DDC84&logo=android&logoColor=black)](./ANDROID_VERSION)
[![Manual HTML5 en Vivo](https://img.shields.io/badge/Manual_HTML5-Simuladores_%2B_API_en_Vivo-059669?style=for-the-badge&logo=readthedocs&logoColor=white)](./docs/index.html)
[![Frontend](https://img.shields.io/badge/Interfaz-React_19_%2B_Tailwind_v4-0EA5E9?style=for-the-badge&logo=react&logoColor=white)](#-cap%C3%ADtulo-1--tour-visual-e-interactivo-por-las-5-pantallas)
[![Seguridad](https://img.shields.io/badge/Seguridad-HMAC--256_%2B_AES--256--GCM-DC2626?style=for-the-badge&logo=shield&logoColor=white)](#-cap%C3%ADtulo-3--topolog%C3%ADa-aimesh-mapa-geoip-y-zero-trust)

<p align="center">
  <b>Guía visual e interactiva paso a paso de Recursos Cockpit</b>: abre cualquier tarjeta desplegable de este documento para aprender a usar cada gráfica, simulador, herramienta de red, endpoint REST y cliente nativo. Si prefieres probar simuladores en vivo sobre <code>&lt;canvas&gt;</code> y consultar tu propio servidor en directo, accede al <a href="./docs/index.html"><b>Manual HTML5 Interactivo</b></a> (o visita <code>/manual</code> desde el panel).
</p>

</div>

---

## 🧭 Índice Interactivo del Manual

<table>
  <tr>
    <td width="33%" valign="top">
      <b>📺 1. Tour por las 5 Pantallas</b><br/>
      Aprende a interpretar cada tarjeta Bento translúcida, curva HiDPI, tooltip flotante y control de <code>/inicio</code>, <code>/equipo</code>, <code>/red</code>, <code>/programas</code> y <code>/sistema</code>.<br/><br/>
      <a href="#-cap%C3%ADtulo-1--tour-visual-e-interactivo-por-las-5-pantallas">Ir al Capítulo 1 →</a>
    </td>
    <td width="33%" valign="top">
      <b>⚡ 2. Arquitectura y Caché ~17 ms</b><br/>
      Explora las 3 capas desacopladas, la comparativa visual de latencia, los 8 recolectores daemon y el acceso al kernel sin spam <code>sudo</code>.<br/><br/>
      <a href="#-cap%C3%ADtulo-2--motor-de-telemetr%C3%ADa-y-arquitectura-en-3-capas">Ir al Capítulo 2 →</a>
    </td>
    <td width="33%" valign="top">
      <b>🛡️ 3. Red Mesh y Zero-Trust</b><br/>
      Entiende el mapa GeoIP dinámico, la detección real <code>Cable LAN</code> / <code>5 GHz</code> / <code>2.4 GHz</code>, HMAC-SHA256 y la bóveda <code>AES-256-GCM</code>.<br/><br/>
      <a href="#-cap%C3%ADtulo-3--topolog%C3%ADa-aimesh-mapa-geoip-y-zero-trust">Ir al Capítulo 3 →</a>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <b>📱 4. Apps Nativas y DeX USB</b><br/>
      Domina la app nativa de Ubuntu (<code>.deb</code>) a pantalla completa sin barra superior, el panel desbloqueable <code>/sistema/ubuntu</code>, la conmutación automática <code>LAN ↔ WAN</code>, Android Zero-Config y <b>Pantalla móvil USB (DeX)</b>.<br/><br/>
      <a href="#-cap%C3%ADtulo-4--manual-de-aplicaciones-nativas-deb--apk-y-dex-usb">Ir al Capítulo 4 →</a>
    </td>
    <td width="33%" valign="top">
      <b>🔌 5. Explorador de API REST</b><br/>
      Despliega cada endpoint con su comando <code>curl</code> listo para probar y la estructura JSON exacta devuelta por el backend.<br/><br/>
      <a href="#-cap%C3%ADtulo-5--explorador-interactivo-de-endpoints-rest">Ir al Capítulo 5 →</a>
    </td>
    <td width="33%" valign="top">
      <b>📦 6. Descargas y Despliegue</b><br/>
      Descarga los instaladores oficiales publicados desde <a href="./VERSION"><code>./VERSION</code></a> (<code>releases/latest</code>), configura <code>systemd</code> con capacidades POSIX y consulta las diferencias clave de arquitectura.<br/><br/>
      <a href="#-cap%C3%ADtulo-6--descargas-oficiales-e-instalaci%C3%B3n-guiada">Ir al Capítulo 6 →</a>
    </td>
  </tr>
</table>

> [!TIP]
> **¿Buscas el manual interactivo con gráficos `<canvas>` ejecutándose en directo?**
> 1. **Desde tu servidor**: abre `http://<tu-nodo>:8085/manual` (o `/readme`), o entra dentro de la interfaz en **Sistema → Manual interactivo**.
> 2. **Offline o desde navegador**: abre [`./docs/index.html`](./docs/index.html) o el [**Manual Web en GitHub Pages**](https://cminewaria.github.io/recursos-ui/) con buscador instantáneo (`Ctrl+K`), simulador HiDPI de CPU/RAM/Disco, gráfico Donut interactivo y consola REST en vivo.

---

## 📺 Capítulo 1 · Tour Visual e Interactivo por las 5 Pantallas

<img src="./docs/assets/cockpit-ui-preview.svg" alt="Vista general interactiva de la interfaz Recursos Cockpit" width="100%" />

Toda la plataforma se organiza en **5 dominios funcionales sin duplicidades** sobre una **única interfaz web moderna de alta densidad** (claro/oscuro del sistema con `color-scheme: light dark`, tipografía tabular `tabular-nums`, sin skins heredados ni gradientes artificiales), **barra superior compacta con menús desplegables estructurados** (host/estado/`#seq`, hardware, red, programas, sistema y alertas), **buscador rápido global (`Ctrl+K`)** e **internacionalización automática según el idioma del sistema o navegador** (`navigator.languages`, `Locale` de Android 13+ y `LC_ALL`/`LC_MESSAGES`/`LANG` en Ubuntu, con fallback a inglés y **sin selector manual de idioma**). Además, **cada submenú es una página independiente con URL semántica propia** (deep-linking bidireccional con `History API` y soporte completo en `server.py` sin errores `404`), permitiendo abrir, compartir o recargar directamente rutas como `/red/testdevelocidad`, `/equipo/almacenamiento`, `/programas/procesos` o `/sistema/actualizaciones` (con alias compatibles `/mas/*`).

<details open>
<summary><b>🟢 Vista 1 · <code>/</code> (<code>/inicio</code>) — HUD Ejecutivo de Telemetría y Cargas Activas</b> <i>(Desplegado por defecto · Pulsa otras vistas para explorar)</i></summary>

1. **Barra Superior Compacta (`48 px`), Menús Desplegables y Resumen Canónico `v1.0`**: Navegación jerárquica sobria con menús desplegables por dominio (estado del host y `#seq`, Hardware, Red, Programas, Sistema/Alertas y preferencia `Auto/Claro/Oscuro`), disparador del **buscador global (`Ctrl+K` / `Cmd+K`)** y franja superior de resumen sincronizada con el contrato canónico `GET /api/v1/telemetry/snapshot` (`ETag`/`304 Not Modified`) y SSE `/api/v1/telemetry/stream` (`base_seq -> seq`).
2. **Medidores Angulares Ejecutivos (HUD)**: 4 cuadrantes angulares con valores en tipografía tabular (`tabular-nums`): **Procesador (CPU)**, **Memoria RAM + ZRAM**, **Almacenamiento Consolidado** y **Caudal de Red WAN/LAN**, permitiendo una evaluación ejecutiva del servidor en menos de 1 segundo.
3. **Curvas HiDPI Vivas de 5 Minutos**: Series temporales continuas con interpolación monótona Fritsch-Carlson, media anotada y pico directo, con ampliación instantánea mediante la **Pantalla de Inspección Táctil** hacia el historial SQLite completo (`recursos_history.db`).
4. **Banner Inteligente de Avisos con Asistencia IA**: Si se detectan alertas críticas o unidades systemd degradadas, el HUD muestra un aviso prioritario con clasificación de peligro (`critical`, `high`, `medium`, `low`) y acceso directo a la solución asistida por IA.
5. **Resumen de Cargas de Trabajo**: Visión sintética de procesos activos, contenedores Docker y descargas en curso, con enlace directo hacia `/programas/procesos`.

</details>

<details>
<summary><b>🔵 Vista 2 · <code>/equipo/*</code> — Silicio y Hardware Físico (4 páginas independientes)</b></summary>

1. **Descubrimiento Dinámico de Hardware (`Zero-Hardcoding`)**: Hilos lógicos de CPU, sensores térmicos (`/sys/class/hwmon`), GPUs dinámicas (`nvidia-smi` + `sysfs DRM`) y particiones físicas (`psutil.disk_partitions(all=True)`) detectados en tiempo de ejecución.
2. **Páginas Independientes de Silicio**:
   - **`/equipo/cpu`**: Gráfica dual de uso y temperatura (`°C` en eje derecho discontinuo), barra dinámica de sensores activos, **procedencia verificada por sensor** (`cpufreq/sysfs`, `hwmon · coretemp`, `powercap · intel-rapl:0`), frecuencia real min–máx de hardware y **6 widgets modulares adaptados al estilo GPU** (`Uso y Temperatura`, `Consumo RAPL / Temperatura`, `Frecuencia de Reloj`, `Desglose Usuario/Sistema/E/S`, `Cola de Carga 1m/5m` y `Sensores Térmicos por Sonda` listando todos los núcleos ordenados con inspección individual por sonda), carga por hilo y procesos activos de CPU.
   - **`/equipo/ram`**: Desglose de memoria física, caché recuperable, buffers del kernel y compresión ZRAM.
   - **`/equipo/gpu`**: Métricas de cómputo 3D con superposición de temperatura (`°C` en eje derecho discontinuo al estilo CPU), VRAM, codificador/decodificador de vídeo, consumo/temperatura, relojes, bus PCIe y etiqueta de procedencia real (`NVML · nvidia-smi` o `sysfs/drm`) — todos persistidos en `recursos_history.db` con historial completo (`En vivo · 20m · 1h · 6h · 24h · Todo`).
   - **`/equipo/almacenamiento`**: Tarjetas independientes por disco físico y partición montada, con transporte (`NVMe`, `SATA`, `USB`), tasa de lectura/escritura en tiempo real, registro térmico (`°C` en eje derecho para discos con sensor al estilo CPU) con procedencia real (`hwmon · nvme`, `hwmon · drivetemp`) e historial SQLite individual por disco.

</details>

<details>
<summary><b>🟠 Vista 3 · <code>/programas/*</code> — Cargas de Trabajo de Software (7 páginas independientes)</b></summary>

1. **Centralización Completa de Software**: Todo el software en ejecución reside exclusivamente en `/programas`, eliminando redundancias de procesos o bots repartidos por otras vistas.
2. **Páginas Independientes Especializadas**:
   - **`/programas/procesos`**: Gráfico de áreas apiladas de 24 horas (`ProcessHistoryStackedChart`) para CPU, RAM, VRAM y E/S junto al inspector de procesos en vivo con ordenación y filtrado rápido.
   - **`/programas/contenedores`**: Monitorización de contenedores Docker (estado `running`/`exited`, imagen, uso de CPU y memoria).
   - **`/programas/servicios`**: Unidades Systemd prioritarias con control de ciclo de vida (`start`, `restart`, `stop`) protegido por confirmación.
   - **`/programas/multimedia`**: Telemetría dedicada de clientes de descarga (`qBittorrent`) y servidores multimedia (`Emby`).
   - **`/programas/reconocimiento`**: Sub-apartado independiente para reconocimiento facial en vídeos (`ImmichVideoFace`) —con perfil CUDA, progreso en vivo, consumo cgroup v2, todas las caras pendientes sin límite, **sugerencias automáticas de nombre comparadas contra la galería combinada de Immich** (`face_search` + caras ya promovidas, con chips clicables `%` y botón *Rellenar sugeridos*) y nombrado masivo `promote_batch`—.
   - **`/programas/traductor`**: Sub-apartado independiente para **Traductor y Doblaje IA de Vídeos (`ImmichDubbing`)** (`faster-whisper large-v3` con `beam_size=5`, `Silero VAD`, `word_timestamps`, preprocesado vocal `FFmpeg`, detección multi-ventana y ejecución híbrida CUDA/CPU AVX2 en núcleos físicos reales + `Ollama` contextual por bloques + `Coqui XTTS-v2`) con control del servicio systemd y Ollama, lotes manuales (`process_batch`) y escaneo de biblioteca, barra de progreso y recursos cgroup v2 persistidos en `recursos_history.db`, galería filtrable con miniaturas Lazy, **reproductor multi-pista (audio doblado en español vs audio original intacto) con subtítulos WebVTT sincronizados**, **editor interactivo de líneas y tiempos de traducción** (guardado rápido de subtítulos en el MP4 vía `ffmpeg` o **re-doblaje neural XTTS-v2 bajo demanda**), restauración del archivo original desde copia de seguridad y registro en vivo.
   - **`/programas/bots`**: Estado del bot de Telegram de avisos del sistema, verificación de conectividad y registro de actividad en vivo.

</details>

<details>
<summary><b>🟣 Vista 4 · <code>/red/*</code> — Red y Ciberseguridad (6 páginas independientes)</b></summary>

1. **Páginas Independientes Reorganizadas por Dominio**:
   - **`/red/resumen`**: Interfaces de red físicas (NICs), inventario unificado de dispositivos LAN (`Cable LAN`, `5 GHz`, `2.4 GHz`, Wake-on-LAN y apagado remoto) y latencia ping persistida en SQLite.
   - **`/red/trafico`**: Historial analítico de 24 horas, caudal WAN/LAN por equipo y análisis de conexiones asistido por IA.
   - **`/red/mapa`**: Mapa Leaflet interactivo con geolocalización de IPs remotas, clustering dinámico y filtros por servicio/dispositivo.
   - **`/red/testdevelocidad`** *(alias `/red/speedtest`)*: Test de velocidad multi-flujo (`Speedtest.net`) con contraste físico `/proc/net/dev` e historial SQLite consultable.
   - **`/red/seguridad`**: Ciberseguridad consolidada con estadísticas de Fail2ban, bloqueos IPS y acceso seguro.
   - **`/red/dns`**: Gestión de DuckDNS, bloqueos y estadísticas de consultas DNS (Pi-hole).

</details>

<details>
<summary><b>⚙️ Vista 5 · <code>/sistema/*</code> — Sistema, Temas OTA, Consola 24h, Seguridad y Puente Nativo (6 páginas independientes)</b></summary>

1. **Páginas Independientes de Sistema y Configuración**:
   - **`/sistema/actualizaciones`**: Diagnóstico de salud (`journalctl` + asistencia IA), selector minimalista de esquema claro/oscuro/sistema (**idioma automático del sistema sin selector manual**), gestor de actualizaciones Web/Servidor OTA y **panel dinámico de compilaciones nativas en GitHub** (`Ubuntu .deb` y `Android .apk` con ciclo desacoplado en [`./UBUNTU_VERSION`](./UBUNTU_VERSION) y [`./ANDROID_VERSION`](./ANDROID_VERSION), comparando estrictamente la versión instalada de cada cliente frente a tags nativos `ubuntu-v*`/`android-v*`/`native-*` sin mezclarlos con la versión del servidor). En Ubuntu nativo permite descargar e instalar automáticamente el `.deb` y guardar el `.apk` directamente en `Descargas`. *(La antigua ruta `/sistema/temas` redirige automáticamente a `/sistema/actualizaciones` tras eliminar el catálogo de skins heredado).*
   - **`/sistema/consola`**: **Consola del servicio en tiempo real estrictamente de solo lectura** (sin entrada de comandos) que muestra trazas de ejecución, peticiones HTTP con **IP real del cliente y nombre del dispositivo certificado** (resolviendo cabeceras de proxy local confiable sin suplantación externa) y sincronizaciones persistidas en `recursos_history.db` (`service_console_logs`) con **retención máxima automática de 24 horas** y sanitización de secretos.
   - **`/sistema/logs-nativos`**: **Visor centralizado de logs subidos por las apps nativas** (**Ubuntu**, **Android** y **Android TV**) en `recursos_history.db` (`native_client_logs`, retención de 7 días y sanitización de secretos). Las aplicaciones capturan eventos, salida del proceso/logcat propio y crashes previos subiéndolos automáticamente en segundo plano al conectarse y bajo demanda con el botón *Subir logs ahora*, con filtros por plataforma, dispositivo, nivel, ventana temporal, búsqueda, exportación `.log` y limpieza por filtro.
   - **`/sistema/dispositivos`**: **Certificado único unificado por dispositivo físico**, emitido automáticamente al conectar desde la red local (LAN) y **soporte completo de autenticación mutua TLS (`mTLS X.509`, archivo `.p12`)** validado por **Caddy (`verify_if_given`)**. Permite emitir, renovar, ver contraseña/huella SHA-256, instalar (descarga directa en Web, guardado + importación NSS opcional en Ubuntu GTK 4 y `KeyChain.createInstallIntent()` en Android/TV) y revocar al instante un certificado cliente `.p12` por equipo para entrar directo desde cualquier navegador o red WAN sin mostrar la pantalla de contraseña maestra. Agrupa todos los navegadores y apps nativas del mismo equipo consolidando modelo, SO, arquitectura, MAC, IDs de instalación, IPs observadas, verificación LAN/mTLS y acceso root.
   - **`/sistema/manual`**: Manual interactivo completo con simuladores en vivo sobre `<canvas>` y explorador de API REST.
   - **`/sistema/dex`**: Conexión de pantalla móvil USB (DeX a 60 FPS) desbloqueada exclusivamente en el cliente nativo de Ubuntu Linux.
   - **`/sistema/ubuntu`**: Panel de control nativo de Ubuntu (conexión automática LAN/WAN, nodo local, controles de ventana sin barra superior y Acerca de) desbloqueado exclusivamente en la app nativa de Ubuntu Linux.

</details>

---

## ⚡ Capítulo 2 · Motor de Telemetría y Arquitectura en 3 Capas

<img src="./docs/assets/architecture-flow.svg" alt="Arquitectura en 3 capas de Recursos Cockpit" width="100%" />

Para evitar bloqueos cuando múltiples navegadores y aplicaciones consultan `/api/metrics` a la vez, [`server.py`](./server.py) separa completamente la **recolección en segundo plano** de la **respuesta HTTP**:

```mermaid
xychart-beta
    title "Comparativa de Latencia HTTP /api/metrics (ms · menor es mejor)"
    x-axis ["Sondeo bloqueante", "SQLite sin poda", "subprocess sudo repetido", "Cockpit Caché Byte-Splicing"]
    y-axis "Tiempo de respuesta (ms)" 0 --> 220
    bar [185, 110, 92, 17]
```

<details>
<summary><b>🔬 Inspeccionar los 3 mecanismos clave de optimización en <code>server.py</code></b></summary>

1. **Empalme Atómico de Bytes (`METRICS_CACHE_BYTES`)**:
   - El hilo recolector central `background_collector()` ensambla y serializa una única vez cada `1.5s` la instantánea completa de CPU, RAM, GPU, discos, red, Docker, `version_info`, `custom_logos` y `maps_engine`.
   - Cada petición `GET /api/metrics` responde en **~17 ms** inyectando únicamente el estado específico de sesión del cliente (*byte-splicing*) sin re-serializar todo el diccionario JSON.
2. **Erradicación del Spam `sudo` PAM mediante Capacidades POSIX**:
   - Al ejecutar `server.py` bajo `systemd` con `AmbientCapabilities=CAP_NET_ADMIN CAP_DAC_READ_SEARCH CAP_SYS_PTRACE`, el servidor lee sockets (`ss -tulpn -H`) y tabla de conexiones (`conntrack -L`) directamente a nivel kernel.
   - El uso de `sudo -n` queda estrictamente reservado como respaldo automático en entornos sin capacidades configuradas.
3. **Base de Datos Unificada SQLite WAL (`recursos_history.db`) + Persistencia Incremental**:
   - La base de datos `recursos_history.db` **se crea automáticamente al instalar** y **nunca se sobrescribe ni reinicia al actualizar**: cualquier actualización de código o del paquete `.deb` la mantiene intacta añadiendo únicamente nuevas filas en `geoip_locations`, `connection_history` y `telemetry_history` (y migrando sin pérdidas un `geoip_history.db` previo si existiera).
   - Opera en modo `WAL` con buffering de muestras y poda acotada cada `60s`, además de caché `/var/log/fail2ban.log` por par `(st_mtime, st_size)` y TTL de `18s` en consultas Pi-hole.

</details>

---

## 🛡️ Capítulo 3 · Topología AiMesh, Mapa GeoIP y Zero-Trust

<img src="./docs/assets/network-mesh-radar.svg" alt="Módulo de Red Mesh, GeoIP y Ciberdefensa Zero-Trust" width="100%" />

### Flujo Interactivo de Certificación Única `LAN ↔ WAN` (Zero-Trust Estricto)

```mermaid
stateDiagram-v2
    [*] --> PeticionEntrante: "Cliente solicita /, /api/metrics o /api/themes"
    PeticionEntrante --> EvaluarOrigen: "check_trust_status()"
    EvaluarOrigen --> AccesoLAN: "IP RFC1918 / Red Local verificada"
    EvaluarOrigen --> EvaluarTokenWAN: "IP Externa (Caddy TLS / DDNS)"

    AccesoLAN --> CertificadoUnico: "Unifica por MAC / hardware_id / IP LAN (navegadores + app nativa)"
    EvaluarTokenWAN --> CertificadoUnico: "Certificado emitido en LAN y firma HMAC-SHA256 válida"
    EvaluarTokenWAN --> BloqueoEstricto403: "Sin certificado LAN previo o revocado (0 datos expuestos)"
    BloqueoEstricto403 --> [*]
    CertificadoUnico --> [*]
```

```mermaid
sequenceDiagram
    autonumber
    participant C as Cliente (Navegadores Web / Ubuntu .deb / Android .apk)
    participant G as Guardián Zero-Trust (server.py)
    participant B as Bóveda de Certificados Unificados

    C->>G: GET /api/metrics (cabecera X-Device-Token o Bearer)
    alt Origen en Red Local (Wi-Fi / Cable LAN)
        G->>B: Resuelve dispositivo físico único (MAC / hardware_id / LAN) y fusiona metadatos sin pérdida
        G-->>C: 200 OK + Cookie HttpOnly + certificado unificado ZT-*
    else Origen desde Internet (WAN TLS)
        G->>B: Verifica firma HMAC-SHA256 (certificado LAN o clave maestra)
        alt Certificado vigente y no revocado
            G-->>C: 200 OK · Telemetría cifrada completa
        else Sin certificado previo o revocado
            G-->>C: 403 Forbidden · Bloqueo sin datos + solicitud de contraseña maestra
            C->>G: POST /api/auth/unlock (contraseña maestra con límite de intentos)
            G->>B: Emite o unifica el certificado del dispositivo físico
            G-->>C: 200 OK + Cookie HttpOnly + token unificado
        end
    end
```

<details>
<summary><b>🔐 Cómo se protegen tus credenciales del router, claves maestras y tokens sin texto plano</b></summary>

1. **Bóveda Cifrada Unificada `AES-256-GCM` y Bloqueo de Edición (`/sistema/credenciales`)**:
   - Las credenciales del **Router Asus (SSH)**, **Pi-hole** (`local_db` / `remote_api` / `hybrid`) y **servicios/IA** (`GEMINI_API_KEY`, Immich, DuckDNS, Telegram) se centralizan en **Ajustes → Credenciales** (`GET/POST /api/settings/credentials`), cifradas en `.system_credentials.vault` (`0600`, con migración automática desde `.router_credentials.json`) mediante `PBKDF2-HMAC-SHA256` (`200.000` iteraciones) ligada a `.admin_master_key` y `/etc/machine-id`. Los endpoints se validan estrictamente antes de guardarse o probarse.
   - Incluye **Bloqueo de Edición con confirmación explícita y reautenticación** (`POST /api/settings/credentials/lock`): activar el candado solicita confirmación explícita y bloquea toda escritura con **`HTTP 423 Locked`** (incluido el endpoint heredado `/api/network/router-credentials`) hasta desbloquear con la contraseña maestra.
   - **Centralización exclusiva y tolerancia a fallos parciales (`Asus + Pi-hole`)**: todas las gráficas WAN/LAN y el inventario de dispositivos provienen exclusivamente del **Router Asus (SSH)** y **Pi-hole** (conectores heredados `gateway_upnp`, `local_arp_neigh`, `host_nic_fallback` y `other_routers` desactivados). Si una de las dos fuentes falla temporalmente, el sistema conserva la última instantánea válida (`stale`, ventana de gracia de `300 s`) y expone estado individual por fuente (`healthy` / `stale` / `offline` / `unconfigured`) junto a `telemetry_health: "degraded"` sin interrumpir el resto del panel.
   - **Consulta sanitizada de errores en Google desde la simplificación por IA**: tanto los diagnósticos generados como los fallos de parseo, HTTP o ejecución en `/api/system/logs/ai-simplify` ofrecen un botón directo **«Buscar error en Google»** en Web, Ubuntu GTK 4 y Android/TV, sanitizando automáticamente tokens, cookies, claves API, URLs internas, IPs privadas, correos y direcciones MAC antes de abrir la búsqueda.
   - **Sincronización segura con GitHub (`scripts/github_sync_guard.sh`)**: automatiza `--pre` (fetch + rebase con `--autostash` y aborto limpio ante conflictos), `--post` (auditoría obligatoria anti-secretos y archivos sensibles antes de commit/push) y `--scan` (auditoría independiente del árbol de trabajo con registro en `planes/github_sync.log`).
2. **Clave Maestra Generada Localmente y Modo Dual**:
   - Si no existe una clave maestra previa, el nodo genera automáticamente `.admin_master_key` (`0600`) única por instalación, junto con una clave secundaria protegida mediante hash salado `PBKDF2-HMAC-SHA256`.
3. **Tokens Nunca Expuestos**:
   - Endpoints sensibles como DuckDNS nunca devuelven el token completo al frontend, exponiendo únicamente indicadores seguros (`token_set` y `token_masked`).

</details>

---

## 📱 Capítulo 4 · Manual de Aplicaciones Nativas (`.deb` / `.apk`) y DeX USB

<img src="./docs/assets/native-apps-bridge.svg" alt="Arquitectura contractual multiplataforma Ubuntu y Android" width="100%" />

Las aplicaciones de escritorio y móvil son ahora **100% nativas sin WebKit2 ni WebView**, con **paridad funcional completa** en todas las vistas, gráficas vectoriales nativas aceleradas por GPU/Cairo, mapa GeoIP cartográfico Web Mercator sobre teselas **OpenStreetMap 100 % libres (sin API Key, modo oscuro renderizado en servidor y respaldo offline)**, consola/terminal nativa y respeto estricto al estilo visual propio de cada sistema operativo (**GNOME / Libadwaita** en Ubuntu y **Material You / Material 3** en Android y Android TV).

| Característica | Interfaz Web SPA | App 100% Nativa Ubuntu (`.deb`) | App 100% Nativa Android &amp; Android TV (`.apk`) |
| :--- | :--- | :--- | :--- |
| **Motor Gráfico Nativo** | Navegador Web Moderno (`React 19`) | **`GTK 4` + `Libadwaita` + `Cairo` + `VTE 4`** (cero `WebKit2`) | **`Jetpack Compose` + `Material You (M3)` + `Canvas GPU`** (cero `WebView`) |
| **Gráficas, Mapa y Consola** | Canvas Web + Leaflet (OpenStreetMap libre + oscuro en servidor) + Consola REST | Gráficas en **Cairo** + mapa GeoIP Web Mercator (`GdkPixbuf` + OpenStreetMap libre, respaldo offline) + **terminal VTE nativa** + logs y manual offline | Gráficas táctiles en **Compose Canvas** + mapa GeoIP Web Mercator (`ImageBitmap` + OpenStreetMap libre, respaldo offline) + visor de logs con diagnóstico IA + manual offline |
| **Detección del Nodo** | Manual por URL / IP | **Autodescubrimiento automático** (`Avahi/mDNS` + escaneo paralelo `/24` LAN → `WAN` HTTPS) y puerta Zero-Trust con contraseña maestra | **Autoconexión y descubridor automático al iniciar** (`mDNS/NSD` + subred `Wi-Fi`/`Ethernet` → `WAN` HTTPS) y puerta Zero-Trust nativa |
| **Almacén de Credenciales** | `Cookie HttpOnly` + `localStorage` | Configuración local protegida + detección silenciosa de root | `Android KeyStore` + `EncryptedSharedPreferences` + detección silenciosa de root |
| **Control y Ergonomía** | Ratón / Táctil | Ratón / Teclado (`Ctrl+1..6`, `Ctrl+R`, `F11`) / GNOME Adwaita | Táctil móvil/tablet (`NavigationBar`) + **D-Pad / Mando Android TV** (`NavigationRail`) |
| **Ciclo de Versiones y Descargas GitHub** | [`./VERSION`](./VERSION) | [`./UBUNTU_VERSION`](./UBUNTU_VERSION) independiente (`ubuntu-v*`) | [`./ANDROID_VERSION`](./ANDROID_VERSION) independiente (`android-v*`, `PackageInstaller.Session` in-app) |
| **Pantalla Móvil USB (`DeX`)** | Oculto por arquitectura | **Desbloqueado en exclusiva** en la vista nativa `DeX` (`adb`, `scrcpy`, `/dev/uhid`) | Oculto por arquitectura |

<details>
<summary><b>🐧 Guía paso a paso · App 100% Nativa Ubuntu (<code>.deb</code>) con GTK 4 y Libadwaita</b></summary>

1. **Interfaz Ubuntu Yaru / GTK 4 nativa única**: Al abrir la aplicación de Ubuntu se muestra siempre el panel único `Adw.NavigationSplitView` con `Adw.HeaderBar` siguiendo estrictamente **Ubuntu Yaru / Libadwaita** (`Adw.StyleManager`), **idioma automático del sistema** (`LC_ALL`/`LC_MESSAGES`/`LANG` con fallback a inglés), cliente de sincronización canónico [`desktop_app/telemetry_sync.py`](./desktop_app/telemetry_sync.py) (`stale-while-revalidate`, `ETag`/`304`, estado `LIVE`/`STALE`/`OFFLINE` + `#seq`), autodescubrimiento LAN (`Avahi` + `/24`) o reconexión HTTPS WAN.
2. **Paridad funcional completa con gráficas Cairo y terminal VTE 4**: Incluye las 6 áreas nativas (**Inicio** con hero interactivo de dispositivos/velocidad global, anillos radiales clicables, 4 gráficas dual-axis con temperatura `°C` e inspector SQLite `20m/1h/6h/24h/Todo` y botón *Simplificar con IA*; **Equipo** con CPU modular + sondas térmicas clicables, RAM dual, GPU multigráfica y Almacenamiento `MB/s` deduplicado por pool; **Red** con tráfico NIC/Router 20m/Ping/24h, Speedtest WAN + Red Local directa, mapa GeoIP cartográfico Web Mercator (`GdkPixbuf` + teselas OpenStreetMap libres con modo oscuro en servidor, caché LRU 180 y respaldo offline) con zoom `Ctrl`+rueda, umbral anti micro-arrastre, clustering y firma IA, Fail2ban con selector de jail/historial, DuckDNS + Pi-hole y dispositivos LAN con WoL/Apagar/Router SSH; **Programas** con gráfica apilada de procesos 24h, Docker/Systemd, Emby/Torrents, **ImmichVideoFace** nativo con tarjeta de progreso en vivo (transcurrido, ETA, vídeos completados/restantes, velocidad) y consumo cgroup v2 (CPU, RAM, GPU, VRAM, tareas), **visualización completa sin límite de todas las caras pendientes**, **sugerencias automáticas de nombre comparadas contra Immich con chips clicables `%` y botón «Rellenar sugeridos»**, **modo «Nombrar varias» + botón «Aplicar nombres (N)» en lote (`promote_batch`)**, inspector modal de vídeos/todas las caras agrupadas con reproductor nativo `Gtk.MediaFile` + `Gtk.Picture` + `Gtk.MediaControls`, **selección y borrado en grupo de caras erróneas**, autocompletado de Immich, historial con deshacer y logs en vivo, **ImmichDubbing** nativo (`VideoDubbingDialog`) con control de servicio/Ollama/lotes, recursos cgroup v2, filtros/búsqueda, reproducción multi-pista doblada vs original con subtítulos sincronizados en vivo y editor de traducción con guardado rápido de subtítulos o re-doblaje IA XTTS-v2 y restauración del original, y Bot Telegram; **Sistema** con actualizaciones GitHub `.deb`/`.apk`, consola de **logs de apps nativas**, dispositivos certificados, consola 24h incremental + terminal local **VTE 4**, manual offline de 7 capítulos y ajustes; y **DeX USB**).
3. **Opciones CLI disponibles**:
   ```bash
   /usr/bin/recursos-cockpit --help
   /usr/bin/recursos-cockpit --dex
   ```

</details>

<details>
<summary><b>🤖 Guía paso a paso · App 100% Nativa Android y Android TV (<code>.apk</code>) con Jetpack Compose y Material You</b></summary>

1. **Lenguaje Nativo Adaptativo (One UI vs Material 3) sin TopAppBar heredada**: Detecta automáticamente dispositivos **Samsung / DeX** (aplicando estética **One UI** AMOLED con superficies redondeadas `24 dp` y acento `#0381FE`) frente al resto de Android/TV (**Material 3 / Material You** dinámico en Android 12+), sin barra superior fija heredada: la cabecera y acciones rápidas viven integradas en el contenido, junto con `NavigationBar` en móviles, `NavigationRail` + D-Pad en tablets/Android TV y `android:localeConfig` nativo de Android 13+ (**sin selector manual de idioma**).
2. **Paridad funcional completa en Canvas GPU**:
   - **Inicio y Equipo**: alertas `system_errors_summary` con diagnóstico IA, anillos clicables, gráficas dual-axis táctiles con temperatura `°C` e inspector histórico SQLite (`live` / `20m` / `1h` / `6h` / `24h` / `all`), sondas térmicas clicables en CPU, 6 submodos GPU y discos deduplicados por pool.
   - **Red, Programas y Sistema**: Speedtest WAN + test de Red Local directo desde el dispositivo, mapa GeoIP cartográfico Web Mercator (`ImageBitmap` + teselas OpenStreetMap libres con modo oscuro en servidor, caché LRU 96 y respaldo offline) con clustering, filtros de dirección e identificación IA, Fail2ban por jail, DuckDNS + Pi-hole, WoL/Apagar confirmado + SSH del router, gráfica apilada de procesos 24h (`cpu`/`ram`/`vram`/`io`), control Docker/Systemd, Emby + Torrents + **ImmichVideoFace** completo (tarjeta en vivo de progreso con transcurrido/ETA/vídeos/velocidad y consumo cgroup v2 CPU/RAM/GPU/VRAM/tareas, **visualización completa sin límite de caras pendientes**, **sugerencias automáticas de nombre comparadas contra Immich con chips clicables `%` y botón «Rellenar sugeridos»**, **modo «Nombrar varias» y «Aplicar nombres (N)» en lote (`promote_batch`)**, inspector de vídeos y caras agrupadas con reproductor nativo `TextureView` + `MediaPlayer` con controles Material 3, **selección y borrado en grupo de caras erróneas**, autocompletado Immich y deshacer ejecuciones) + **ImmichDubbing (`NativeDubbingSection`)** completo (control servicio/Ollama, progreso y cgroup v2, filtros/búsqueda, `VideoDubbingEditorDialog` con reproductor nativo `TextureView` + `MediaPlayer`, cambio de pista doblada/original, subtítulos en vivo, edición de frases/tiempos, re-doblaje IA XTTS-v2 y restauración del original) + Bot Telegram, logs de apps nativas, dispositivos certificados, consola con diagnóstico IA, diccionario OTA (`./i18n/dictionary.csv`) y manual offline con aviso contractual DeX (*«Esperando dispositivo para conectarse en su versión nativa»*).
3. **Widget adaptativo de pantalla de inicio y repositorio compartido (`TelemetrySyncRepository`)**: app y widget comparten caché persistente por `(schema_version, host_id, bucket_profile)` (`"1.0"`), deduplicación por host, *backoff* exponencial con *jitter*, `ETag`/`304 Not Modified`, política *stale-while-revalidate* y compuerta diferencial (`>= 1.5 %` o cambio de `connection_state`) antes de solicitar redibujado al `AppWidgetManager`.

</details>

<details>
<summary><b>📲 Guía paso a paso · Cómo usar Pantalla Móvil USB (Samsung DeX / Android Desktop) en Ubuntu</b></summary>

1. Conecta tu teléfono Android compatible mediante cable USB a tu equipo Ubuntu con **Depuración USB** activada y abre **Recursos Cockpit** desde el menú de aplicaciones (`.deb`).
2. Entra en **Más → Pantalla móvil USB (DeX)** *(este submenú permanece bloqueado en la versión web y Android por seguridad de acceso hardware)*.
3. Selecciona la resolución objetivo, activa si lo deseas **60 FPS**, **Auto-conexión USB** o **Pantalla completa** y pulsa **Iniciar**: `desktop_app/recursos_app.py` lanzará `scrcpy` en modo `--new-display` con entrada HID directa (`/dev/uhid`) encapsulada de forma segura.

</details>

---

## 🔌 Capítulo 5 · Explorador Interactivo de Endpoints REST

Despliega cualquiera de las rutas principales para ver su comando listo para ejecutar y la respuesta JSON de referencia:

<details>
<summary><b><code>GET /api/v1/telemetry/snapshot</code> y <code>GET /api/v1/telemetry/stream</code></b> — Contrato canónico versionado <code>v1.0</code> (<code>ETag</code>/<code>304</code> + SSE deltas RFC 7396)</summary>

Esquema formal disponible en [`docs/telemetry-contract-v1.schema.json`](./docs/telemetry-contract-v1.schema.json).

```bash
# Snapshot inicial con ETag y perfil full o widget
curl -i -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/v1/telemetry/snapshot?bucket_profile=full"
# Revalidación condicional (devuelve 304 Not Modified si no cambió la secuencia)
curl -i -H "X-Device-Token: $TOKEN" -H 'If-None-Match: "<etag>"' "http://127.0.0.1:8085/api/v1/telemetry/snapshot?bucket_profile=full"
# Flujo incremental SSE (emite event: delta RFC 7396 o event: snapshot si hay hueco de seq)
curl -N -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/v1/telemetry/stream?base_seq=0"
```

</details>

<details>
<summary><b><code>GET /api/metrics</code></b> — Telemetría detallada para vistas operativas (y <code>?scope=widget</code>)</summary>

```bash
curl -fsS -H "X-Device-Token: $TOKEN" http://127.0.0.1:8085/api/metrics | jq '{version_info, cpu: .cpu.usage_percent, ram: .ram.percent}'
curl -fsS -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/metrics?scope=widget" | jq '{scope, captured_epoch_ms, cpu: .cpu.usage_percent, lan_latency_ms: .net.lan_latency_ms}'
```
```json
{
  "version_info": {
    "current_version": "<versión de ./VERSION>",
    "display_version": "<versión de ./VERSION>",
    "local_commit": "HEAD",
    "update_available": false
  },
  "cpu": { "usage_percent": 14.2, "temp_c": 43.0 },
  "memory": { "percent": 46.5 }
}
```

</details>

<details>
<summary><b><code>GET /api/metrics/history</code> y <code>GET /api/metrics/entity-history?kind=disk|nic|cpu_sensor&amp;id=...</code></b> — Historial SQLite completo global y por entidad sin tope de 20 min</summary>

```bash
curl -fsS -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/metrics/history?window_sec=3600&limit=240" | jq '{ok, db_file, total_samples, returned_samples, has_older}'
curl -fsS -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/metrics/entity-history?kind=cpu_sensor&id=*&window_sec=all&limit=220" | jq '{ok, entity_kind, entity_id, total_samples, returned_samples}'
```
```json
{
  "ok": true,
  "db_file": "recursos_history.db",
  "total_samples": 18420,
  "returned_samples": 240,
  "has_older": true
}
```

</details>

<details>
<summary><b><code>GET /api/net/ping-history?window_sec=3600&amp;limit=240</code></b> — Historial persistente de latencia ping multi-destino</summary>

```bash
curl -fsS -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/net/ping-history?window_sec=3600&limit=240" | jq '{ok, total_samples, returned_samples, targets: (.series.targets | length)}'
```
```json
{
  "ok": true,
  "total_samples": 4200,
  "returned_samples": 240,
  "targets": 4
}
```

</details>

<details>
<summary><b><code>GET /api/net/history?hours=24&amp;service=&amp;device=&amp;direction=all&amp;limit=220</code> y <code>POST /api/net/ai-identify</code></b> — Historial GeoIP multi-filtro y simplificación IA servidor</summary>

```bash
curl -fsS -H "X-Device-Token: $TOKEN" \
  "http://127.0.0.1:8085/api/net/history?hours=24&direction=all&limit=50" | jq '{ok, summary, services: (.services_catalog | length), devices: (.devices_catalog | length)}'

curl -fsS -X POST -H "Content-Type: application/json" -H "X-Device-Token: $TOKEN" \
  -d '{"locale":"es","connections":[{"ip":"198.51.100.10","port":443,"direction":"outgoing"}]}' \
  http://127.0.0.1:8085/api/net/ai-identify | jq '{ok, model, provider, insights_count: (.insights | length)}'
```
- `GET /api/net/history` devuelve las sesiones GeoIP almacenadas en SQLite (`connection_history`), su conteo de impactos (`hit_count`), los catálogos dinámicos de dispositivos/servicios detectados y las traducciones IA previamente guardadas en `ai_connection_insights`.
- `POST /api/net/ai-identify` cruza en servidor el contexto dinámico de sockets (`ss`, `/proc/<pid>/cgroup`, `/proc/<pid>/cmdline`, `docker ps`) con Gemini AI (clave `GEMINI_API_KEY` estrictamente en entorno de servidor, con caché en memoria + tabla `ai_connection_insights` dentro de la base de datos única `recursos_history.db`) para identificar qué aplicación o servicio genera cada conexión en lenguaje sencillo.

</details>

<details>
<summary><b><code>GET /api/version</code></b> — Versión canónica desde <code>./VERSION</code>, commit Git y estado OTA</summary>

```bash
curl -fsS http://127.0.0.1:8085/api/version | jq .
```
```json
{
  "current_version": "<versión de ./VERSION>",
  "display_version": "<versión de ./VERSION>",
  "branch": "main",
  "local_commit": "HEAD",
  "update_available": false
}
```

</details>

<details>
<summary><b><code>GET /api/dictionary</code> · <code>/i18n/dictionary.csv</code></b> — Diccionario maestro en formato hoja de cálculo y normalización de hardware</summary>

```bash
curl -fsS http://127.0.0.1:8085/api/dictionary | jq '{meta, sample_keys: (.flat.es | keys[:5])}'
```
Expone en formato JSON y CSV directo el archivo [`./i18n/dictionary.csv`](./i18n/dictionary.csv) con **31 idiomas europeos completos** (24 idiomas oficiales de la UE + Noruego, Ucraniano, Ruso, Turco, Serbio, Albanés e Islandés) y metadatos de locale para React 19, Backend Python, App Ubuntu GTK3 y Android / Android TV.

</details>

<details>
<summary><b><code>GET /manual</code> · <code>/manual.html</code> · <code>/readme</code></b> — Manual Web Interactivo HTML5 con simuladores</summary>

```bash
curl -I http://127.0.0.1:8085/manual
```
Sirve [`static/manual.html`](./static/manual.html) (con respaldo [`docs/index.html`](./docs/index.html)) inyectando dinámicamente `window.__INITIAL_APP_VERSION__` desde [`./VERSION`](./VERSION), tanto desde `server.py` como desde el servidor puente nativo `LocalHtmlBridgeServer` de Ubuntu.

</details>

<details>
<summary><b><code>GET /api/system/logs?limit=10</code>, <code>POST /api/system/logs/ack</code> y <code>POST /api/system/logs/ai-simplify</code></b> — Agregador unificado, revisión y diagnóstico IA con nivel de peligro y deduplicación SQLite</summary>

```bash
curl -fsS -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/system/logs?limit=10" | jq .
curl -fsS -X POST -H "Content-Type: application/json" -H "X-Device-Token: $TOKEN" \
  -d '{"locale":"es"}' http://127.0.0.1:8085/api/system/logs/ai-simplify | jq '{ok, model, provider, cached_hits, new_queries}'
curl -fsS -X POST -H "Content-Type: application/json" -H "X-Device-Token: $TOKEN" \
  -d '{}' http://127.0.0.1:8085/api/system/logs/ack | jq .
```
```json
{
  "ok": true,
  "total_errors": 0,
  "failed_units_count": 0,
  "failed_units": [],
  "counts_by_category": { "service": 0, "docker": 0, "kernel": 0, "system": 0, "total": 0 },
  "entries": [],
  "ai_fault_insights": {},
  "ai_fault_history": []
}
```

</details>

<details>
<summary><b><code>GET /api/system/console-logs</code> y <code>GET /api/native/github-releases</code></b> — Consola de solo lectura 24 h y compilaciones nativas en GitHub</summary>

```bash
curl -fsS -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/system/console-logs?window=live&level=ALL&limit=100" | jq '{ok, read_only, retention_hours, total_24h, count: (.entries | length)}'
curl -fsS -H "X-Device-Token: $TOKEN" "http://127.0.0.1:8085/api/native/github-releases?refresh=1" | jq '{ok, local_ubuntu_version, local_android_version, deb: .deb.version, apk: .apk.version}'
```
- `GET /api/system/console-logs` expone únicamente lectura (sin entrada ni ejecución de comandos) de la tabla `service_console_logs` en `recursos_history.db`, con poda automática de entradas mayores a `24 h` y redacción de tokens/credenciales antes de guardar.
- `GET /api/native/github-releases` consulta dinámicamente las compilaciones `.deb` y `.apk` publicadas en GitHub frente a [`./UBUNTU_VERSION`](./UBUNTU_VERSION) y [`./ANDROID_VERSION`](./ANDROID_VERSION). En Ubuntu nativo se habilitan además `POST /api/native/download-deb` (descarga e instala automáticamente) y `POST /api/native/download-apk` (guarda el `.apk` en `Descargas`).

</details>

<details>
<summary><b><code>POST /api/wol/wake</code> y <code>POST /api/wol/shutdown</code></b> — Encendido y apagado remoto multicanal</summary>

```bash
# Encender equipo remoto por MAC
curl -fsS -X POST -H "Content-Type: application/json" -H "X-Device-Token: $TOKEN" \
  -d '{"mac":"AA:BB:CC:DD:EE:FF","ip":"192.168.1.50"}' \
  http://127.0.0.1:8085/api/wol/wake

# Enviar señal de apagado remoto seguro (Webhook / SSH / RPC / Sleep-on-LAN)
curl -fsS -X POST -H "Content-Type: application/json" -H "X-Device-Token: $TOKEN" \
  -d '{"ip":"192.168.1.50","mac":"AA:BB:CC:DD:EE:FF"}' \
  http://127.0.0.1:8085/api/wol/shutdown
```

</details>

<details>
<summary><b><code>GET /api/dex/status</code> · <code>POST /api/dex/start</code> · <code>POST /api/fail2ban/ban</code></b> — Control USB DeX e IPS</summary>

```bash
# Comprobar dispositivos USB ADB / scrcpy en la app Ubuntu
curl -fsS http://127.0.0.1:8085/api/dex/status | jq .

# Bloquear una IP abusiva desde el mapa o panel IPS
curl -fsS -X POST -H "Content-Type: application/json" -H "X-Device-Token: $TOKEN" \
  -d '{"ip":"203.0.113.10","jail":"sshd"}' \
  http://127.0.0.1:8085/api/fail2ban/ban
```

</details>

---

## 📦 Capítulo 6 · Descargas Oficiales e Instalación Guiada

| Paquete Oficial | Plataforma | Descarga Directa ([`./VERSION`](./VERSION) / `latest`) | Integridad y Firma |
| :--- | :--- | :--- | :--- |
| **🐧 Recursos Cockpit (`.deb`)** | Ubuntu / Debian `amd64` | [**`recursos-cockpit.deb` (`latest`)**](https://github.com/cminewarIA/recursos-ui/releases/latest/download/recursos-cockpit.deb) | Firma GPG (`_gpgorigin` + `.asc`) · [`SHA256SUMS.txt`](https://github.com/cminewarIA/recursos-ui/releases/latest/download/SHA256SUMS.txt) |
| **🤖 Recursos Cockpit (`.apk`)** | Android 8.0+ &amp; Android TV (Leanback) | [**`recursos-cockpit.apk` (`latest`)**](https://github.com/cminewarIA/recursos-ui/releases/latest/download/recursos-cockpit.apk) | Keystore Permanente (`v1/v2/v3`) |
| **⚡ Releases Oficiales** | Todas las versiones | [`GitHub Releases`](https://github.com/cminewarIA/recursos-ui/releases/latest) | Etiqueta sincronizada con [`./VERSION`](./VERSION) |

<details>
<summary><b>🛠️ Asistente Paso a Paso · Instalar Apps Nativas o Desplegar el Servidor desde Cero (Zero-Hardcoding)</b></summary>

#### Opción A · Instalar o actualizar simultáneamente en Ordenador (`.deb`) y Android TV (`.apk`)
```bash
# Instalación unificada recomendada: compila e instala en el ordenador (.deb),
# genera la APK firmada y la instala automáticamente en cualquier Android TV de la LAN vía ADB
bash packaging/install_all.sh

# O paso a paso manualmente tomando la versión canónica de cada cliente:
UBUNTU_VER="$(tr -d ' \r\n' < UBUNTU_VERSION)"
ANDROID_VER="$(tr -d ' \r\n' < ANDROID_VERSION)"
sudo apt-get install -y "./dist/recursos-cockpit_${UBUNTU_VER}_amd64.deb"
/usr/bin/recursos-cockpit --help
bash packaging/build_apk.sh
bash packaging/install_tv_apk.sh "./dist/recursos-cockpit_${ANDROID_VER}.apk"
```

#### Opción B · Desplegar tu propio Servidor en cualquier máquina Linux
```bash
git clone https://github.com/cminewarIA/recursos-ui.git /opt/recursos-cockpit
cd /opt/recursos-cockpit

pip3 install -r requirements.txt || pip3 install psutil
npm install --legacy-peer-deps && npm run build

# Generar el paquete .deb local desde ./VERSION e instalarlo (+ Android TV si hay ADB en LAN)
bash packaging/install_all.sh
```

#### Opción C · Unidad `systemd` sin spam `sudo` y Proxy TLS con `Caddy`
`/etc/systemd/system/system-dashboard.service`:
```ini
[Unit]
Description=Recursos Cockpit - Telemetría Linux y Ciberdefensa Zero-Trust
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=tu-usuario
WorkingDirectory=/opt/recursos-cockpit
AmbientCapabilities=CAP_NET_ADMIN CAP_DAC_READ_SEARCH CAP_SYS_PTRACE
CapabilityBoundingSet=CAP_NET_ADMIN CAP_DAC_READ_SEARCH CAP_SYS_PTRACE
ExecStart=/usr/bin/python3 /opt/recursos-cockpit/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

`/etc/caddy/Caddyfile`:
```caddy
tu-subdominio.duckdns.org {
    reverse_proxy 127.0.0.1:8085
}
```

</details>

---

## 📏 Capítulo 7 · Reglas de Ingeniería y Diferencias de Arquitectura

Todo el proyecto se rige por [`./GEMINI.md`](./GEMINI.md) manteniendo [`./VERSION`](./VERSION) como versión canónica del servidor/web y archivos independientes [`./UBUNTU_VERSION`](./UBUNTU_VERSION) y [`./ANDROID_VERSION`](./ANDROID_VERSION) para los clientes nativos:

* **`X.0.0` (`MAJOR`)**: Rediseño completo global de toda la aplicación.
* **`0.X.0` (`MINOR`)**: Adición, retiro o rediseño completo de una funcionalidad o vista concreta.
* **`0.0.X` (`PATCH`)**: Optimización interna, corrección de errores, reglas o mejoras documentales.
* **Excepciones sin incremento de versión principal**: las traducciones en `./i18n/dictionary.csv` y los ajustes o incorporaciones de temas visuales (`./themes/themes-pack.rcpack.gz`, `./themes/*.json`) **nunca** incrementan `./VERSION`, `./UBUNTU_VERSION` ni `./ANDROID_VERSION` (solo se actualiza `pack_version` del paquete y el campo `version` interno del tema modificado).
* **Paridad funcional obligatoria con interfaz 100% nativa**: cualquier función nueva o corrección incorporada en la versión web o el backend debe ajustarse en Ubuntu (`desktop_app/`) y Android/TV (`android_app/`) cuando impacte en capacidades o controles, consumiendo exclusivamente los datos y endpoints REST del servidor para completar su propia interfaz nativa (norma `5.5` de `./GEMINI.md`).

<details open>
<summary><b>🔄 Diferencias Clave de la Versión Vigente (<a href="./VERSION"><code>./VERSION</code></a>) frente a Arquitecturas Anteriores</b></summary>

| Ámbito | Arquitectura Anterior | Versión Vigente ([`./VERSION`](./VERSION)) |
| :--- | :--- | :--- |
| **Endurecimiento Zero-Trust, Concurrencia Multi-Capa y Fidelidad de Contratos Nativo/Web** | Rutas de mapas, certificados/RDP y `?refresh=1` carecían de verificación `is_trusted`, `resolve_request_domain` aceptaba cabeceras `Host` sin validación estricta, `do_HEAD` devolvía cuerpo HTTP, existían carreras sobre `HISTORY`/`TELEGRAM_WHITELIST_FILE`/`ROUTER_*` y desajustes de contrato REST en Android, Ubuntu y diagnóstico IA Web (`ai-simplify`). | **Auditoría y depuración integral en las 4 capas**: `is_trusted` reforzado en `/api/maps/*`, `/visipics*.rdp`, `/Asus_Router_CA.crt`, `/download/*`, `?refresh=1` y lista blanca + `realpath` en `/assets/*`; protección por locks y escrituras atómicas `0o600` (`HISTORY_LOCK`, `TELEGRAM_STORAGE_LOCK`, `RECENT_HTTP_CLIENTS_LOCK`, `ROUTER_CREDS_LOCK`, `_DEB_BUILD_LOCK`, `VERSION_LOCK`); limpieza determinista de subprocesos Speedtest, mDNS/Zeroconf y diálogos de vídeo; **`ai-simplify` Web (`{ faults, lang }`), cierre limpio Leaflet/AbortController, Ubuntu GTK 4 (`io_total_bps`/`vram_mb`/`dl_info_speed`/`packet_loss_pct` + `set_page_active`) y Android/TV (`ApkInstallStatusReceiver` explícito API 34+, `LruCache` 24 MB, foco D-Pad único y paridad REST exacta en Docker/Systemd, Dispositivos, Actualizaciones, Router SSH, Telegram, Ping y Torrents)**. |
| **Desacoplo de Versiones Nativas, Consola 24 h Solo Lectura, Descargas GitHub, Descubridor Android y Root Silencioso** | Los clientes Ubuntu (`.deb`) y Android (`.apk`) compartían la misma versión del servidor (`./VERSION`), publicando compilaciones innecesarias al modificar la interfaz web o temas; Android no abría automáticamente el buscador local al iniciar sin emparejar ni ofrecía autoinstalación inteligente; no existía una consola de solo lectura del servicio con retención 24 h; y el estado root no se detectaba en segundo plano. | **Ciclo desacoplado (`UBUNTU_VERSION` y `ANDROID_VERSION` independientes con CI filtrado por rutas nativas)** y política estricta de **versionado exclusivo por tema** (ajustar temas nunca sube la versión de servidor ni clientes); **Consola del servicio en tiempo real de solo lectura (`/sistema/consola`)** persistida en `recursos_history.db` (`service_console_logs`) con poda automática a 24 h y sanitización de secretos; **panel dinámico de compilaciones GitHub (`.deb` + `.apk`)** en **Sistema → Actualizaciones** y el **lanzador GTK de Ubuntu** (autoinstalación `.deb` y guardado de `.apk` en `Descargas`); **descubridor local automático al arranque en Android** (al iniciar sin emparejar o si falla el nodo guardado) junto a banner de actualización desde GitHub con autoinstalación inteligente (`root` → `FileProvider` → navegador); y **detección silenciosa de root en segundo plano** (sin interruptores en UI) reflejada únicamente dentro de la credencial del dispositivo en **Sistema → Dispositivos**. |
| **Gráfica Térmica de CPU, 6 Widgets CPU Dinámicos e Historial SQLite Universal en Todas las Gráficas** | La gráfica principal de CPU solo mostraba el porcentaje de uso sin temperatura (`°C`), `/equipo/cpu` carecía de sub-gráficas modulares con selector de sensores, las tarjetas individuales por disco/NIC carecían de persistencia granular y 5 sub-gráficas de GPU (`VRAM`, `Video`, `Energía/Temp`, `Relojes`, `PCIe`) estaban limitadas a una ventana local de 20 minutos en memoria. | **Serie térmica `°C` integrada como curva discontinua en el eje derecho de todas las gráficas de CPU (`/inicio`, `/equipo/cpu` e Inspección Táctil)** con lectura dinámica en `/sys/class/hwmon`, `/sys/class/thermal` y `psutil`; **panel `/equipo/cpu` reestructurado con 6 widgets adaptados al modelo GPU** (banda resumen de 4 sensores, selector dinámico de gráficas activas y rejilla adaptable con pie `Media · Pico · Actual` para `Uso y Temperatura`, `Consumo RAPL / Temperatura`, `Frecuencia de Reloj`, `Usuario/Sistema/E/S`, `Cola de Carga 1m/5m` y `Sensores Térmicos por Sonda` con inspección por sonda individual); y **persistencia universal en `recursos_history.db` (18 columnas extendidas en `telemetry_history` + tabla granular `device_series_history` con `GET /api/metrics/entity-history` para cada disco, NIC y sonda térmica)** desbloqueando el historial completo (`En vivo · 20m · 1h · 6h · 24h · Todo`) y el desplazamiento temporal en todas las gráficas de CPU, GPU, red y disco sin tope de 20 min. |
| **Autodescubrimiento LAN Robusto en Android 16/17 (`ConnectivityManager` + `mDNS/NSD` `_recursos._tcp`)** | `DiscoveryManager` tomaba la primera interfaz `NetworkInterface` activa (`10.*`/`172.*`/`192.168.*`), pudiendo quedar atrapado en `rmnet_data*` (5G/IMS) o túneles VPN; faltaba el permiso de red local en Android 16/17 (`ACCESS_LOCAL_NETWORK`), no se publicaba ni resolvía `_recursos._tcp` por mDNS/Avahi y `probeNode` recalculaba la telemetría completa en las 254 sondas `/24`. | **Selección prioritaria de subred `TRANSPORT_WIFI`/`TRANSPORT_ETHERNET` mediante `ConnectivityManager.LinkProperties`** (aislada de interfaces celulares/VPN, con filtro estricto RFC1918 y binding al `SocketFactory` Wi-Fi), **permiso en tiempo de ejecución `ACCESS_LOCAL_NETWORK` + `NEARBY_WIFI_DEVICES`** para Android 16/17 (`SDK 36+`), **descubrimiento paralelo mDNS/NSD (`_recursos._tcp`) respaldado por Avahi (`/etc/avahi/services/recursos-cockpit.service` + `start_mdns_service_advertiser()` en [`server.py`](./server.py))** y **sondas rápidas ligeras con caché de telemetría de 30 s**. |
| **Interfaz Única Multiplataforma (Ubuntu GTK 3 + Android/TV), Descarga Exacta de APK/DEB, Caché Blindada y Retiro de Firebase** | La app Android mostraba una barra superior nativa duplicada con colores heredados, mantenía 11 vistas Compose obsoletas, podía retener versiones antiguas de la UI en caché de WebView y `/download/recursos-cockpit.apk` (así como `install_tv_apk.sh`) servían APKs obsoletas en `dist/` renombradas con la versión nueva; la app Ubuntu carecía de CSS oscuro GTK, presentaba contraste roto en `.launcher-hero` y dependía de Firebase/Firestore. | **Interfaz única real de borde a borde en Web, Ubuntu (`.deb`) y Android/TV (`.apk`) bajo normativa `3.3` y `5.1–5.2` de [`./GEMINI.md`](./GEMINI.md)**: eliminación de los 11 componentes Compose obsoletos y de la cabecera nativa duplicada en Android, sincronización dinámica de tema Claro/Oscuro (`Web ↔ Android` y `Web ↔ Ubuntu GTK 3`), **entrega estricta por versión exacta en `/download/recursos-cockpit.apk` y `.deb`** (poda automática de APKs obsoletos en OTA + redirección directa a GitHub Releases sin caché + descarga oficial automática en `install_tv_apk.sh`), **Android WebView con `LOAD_NO_CACHE`, limpieza automática de caché al actualizar servidor, soporte nativo de descargas (`DownloadListener`) y aviso Alethia in-app cuando hay una APK superior**, y **retiro íntegro de Firebase/Firestore** consolidando toda la persistencia en `recursos_history.db`. |
| **Rediseño Total Ancho Completo, Dock Flotante, Buscador `Ctrl+K`, Páginas Independientes por Submenú y Arranque Local Blindado** | Barra lateral fija que restaba espacio horizontal, submenús acoplados en estado interno sin URL propia, dispersión de procesos/bots entre vistas y riesgo de pantalla en blanco en `python3 server.py` si faltaba soporte `/assets/*` o si el módulo inline se insertaba antes de `#root`. | **Interfaz integral de ancho completo con barra superior editorial, buscador rápido global (`Ctrl+K`) y dock flotante obsidiana centrado**; **submenús reorganizados por dominio natural y expuestos como páginas independientes con deep-linking bidireccional (`History API` + `popstate` + `server.py` sin 404)** como `/red/testdevelocidad`, `/equipo/almacenamiento`, `/programas/procesos` y `/mas/actualizaciones` (norma permanente `3.6` en [`./GEMINI.md`](./GEMINI.md)); y **blindaje del servidor local `python3 server.py`** con servicio `/assets/*` con MIME exacto, espejo limpio `static/assets/`, inyección segura `rsplit('</head>', 1)` y script inline tras `<div id="root"></div>`. |
| **Rediseño Integral Alethia × Smart Visual Data (Zeus Vision) y Estándar de Visualización** | Paleta fría azul-pizarra (`#0284c7`/`#f1f5f9`/`#020617`) con tipografía genérica, gráficas sin línea de media ni anotación directa de pico, sin anillos KPI ejecutivos ni narrativa resumida (`Media · Pico · Actual`), y normativa con apartados redundantes. | **Sistema de diseño global Alethia Botanical Telemetry × Zeus Vision (`Geist` + `Geist Mono`, alternancia de Hero Command Deck en obsidiana `#0F1F10` con acento lima botánico `#C6F19D` sobre lienzo mineral cálido `#F5F4F2` en claro u obsidiana `#0A140B` en oscuro)**, **anillos KPI radiales (`RadialKpiGauge`)**, **etiquetas técnicas lima (`AlethiaSectionTag`) y botones arquitectónicos con caja de icono lima (`AlethiaActionButton`)**, **gráficas `TelemetryChart` con línea discontinua de media/tendencia, píldora de pico global y pie narrativo `Media · Pico · Actual` (`ChartNarrativeFooter`)**, dock flotante obsidiana-lima, paridad total en Manual/Ubuntu GTK 3/Android Compose y **normativa depurada y ordenada por prioridad en [`./GEMINI.md`](./GEMINI.md)** (8 reglas sin redundancias incluyendo el estándar Zeus Vision). |
| **Estabilidad Visual Multi-Viewport, SQLite Submuestreado y Cumplimiento Estricto de Normas** | Tarjetas de red (`router-traffic-widget`, `NicHistoryCard`), cabecera de *Historial 24 h*, tarjetas con dominios largos en *Mapa de conexiones*, bloque de 3 versiones en *Más* y barra segmentada de *Programas en marcha* podían desbordar sus casillas en `360 px–1024 px`; las consultas SQLite `"all"` cargaban cientos de miles de filas en RAM y `postinst` omitía `ai_system_fault_insights`. | **Contención estricta `min-width: 0; max-width: 100%` en todas las tarjetas Bento/Subtiles y rejillas (`0` desbordamientos verificados en 17 vistas × 5 viewports `360–1920 px`)**, cabeceras fluidas en 2 filas para widgets de tráfico y actualizaciones, `flex-wrap` en selectores segmentados, truncado seguro en dominios largos, **submuestreo SQL directo (`GROUP BY`) + poda acotada en `ping_history`** para eliminar picos de RAM, paridad completa de las **8 tablas SQLite** en `postinst`, marcadores neutros `0.0.0` en `packaging/debian/control` y limpieza de imports/plantillas RDP. |
| **Diagnóstico IA de Fallos con Deduplicación SQLite, Speedtest Multi-Flujo Calibrado, Historial IA en Red y Gelatina solo en Topes de Scroll** | El avisador de fallos mostraba únicamente trazas crudas de `journalctl`/`systemd` sin nivel de peligro ni solución; `speedtest-cli` monohilo en Python subestimaba líneas de fibra de alta velocidad; el historial de identificaciones IA de red no tenía listado propio en *Historial de tráfico*; y el efecto gelatina se activaba también al pasar el ratón o pulsar botones. | **Simplificación y diagnóstico IA de fallos (`POST /api/system/logs/ai-simplify`) en el avisador de `/inicio` y `/mas`** con **nivel de peligro (`Crítico`, `Alto`, `Medio`, `Bajo`), explicación clara, solución recomendada y persistencia por firma normalizada en `ai_system_fault_insights` dentro de `recursos_history.db`** para no volver a consultar fallos recurrentes; **motor Speedtest local calibrado** (CLI nativo C++ de Ookla prioritario + motor paralelo Keep-Alive de 8 flujos DL / 6 flujos UL de 2 MB con descarte de *slow-start* TCP de 750 ms y contraste `/proc/net/dev`); **Historial consultable de identificaciones IA (`ai_connection_insights`)** en `/red` → *Historial de tráfico*; y **efecto gelatina restringido estrictamente a los topes de scroll (`edge`)**. |
| **Simplificación IA de Conexiones, Historial/Filtros del Mapa GeoIP y Barra Adaptativa** | El mapa GeoIP carecía de selector de modo En vivo / Historial y filtros por dispositivo/servicio; las tarjetas y popups mostraban datos técnicos en bruto (incluyendo caídas frecuentes a `Kernel Conntrack`); las pestañas superiores se recortaban en ventanas estrechas y la respuesta elástica se limitaba a modales. | **Identificación IA del lado servidor (`POST /api/net/ai-identify` con Gemini + correlación dinámica `ss`/`/proc`/`docker ps`)** que resume en lenguaje cotidiano cada conexión tanto en **popups del mapa** como en **Conexiones detalladas** con desplegable *Detalles técnicos* y caché SQLite/sesión; **restauración completa de Modo En vivo / Historial GeoIP (`1 h`–`Todo`), filtros dinámicos por Dispositivo, Servicio y Dirección**; **subnavegación adaptativa sin recortes horizontales**; y separación de **Router WAN** y **Tráfico LAN**. |
| **Cobertura Europea Total en 31 Idiomas, Speedtest.net y Widgets Compactos** | Diccionario limitado a pocos idiomas, sin test de velocidad ni gráfica de latencia ping ni historial apilado 24 h; tarjetas altas en Inicio y modales que encadenaban scroll al fondo. | **31 idiomas europeos completos en [`./i18n/dictionary.csv`](./i18n/dictionary.csv)** con selector buscable; **gráfica en vivo de latencia ping** y **Test de velocidad `Speedtest.net` con historial SQLite (`speedtest_history`)**; **historial 24 h apilado Top 6 + Otros** (`CPU`, `RAM`, `VRAM`, `E/S`); **widgets compactos legibles** ampliables en Inspección Táctil con **bloqueo de scroll en modales (`overscroll-contain` + `:has([aria-modal="true"])`)** y **favicon maximizado**. |
| **Sincronización OTA del Diccionario Multi-Idioma desde GitHub** | Añadir una nueva columna de idioma en `./i18n/dictionary.csv` solo se reflejaba en las apps nativas (`.deb`/`.apk`) o instancias desconectadas tras recompilar o desplegar paquete nuevo, y `i18n_t()` en Ubuntu no propagaba el idioma ni los parámetros `{clave}`. | **Actualización automática OTA de `./i18n/dictionary.csv` desde GitHub (`ETag` / `If-None-Match` + caché local segura) en las 4 capas (Backend Python, Web React, Ubuntu GTK 3 y Android/TV)** con botón de refresco instantáneo (**Más → Actualizar idiomas**) y corrección de `i18n_t()` en Ubuntu. Añadir nuevos idiomas en GitHub propaga traducciones al vuelo sin tocar código ni subir `./VERSION`. |
| **Código Visual Unificado en Paneles y Modales (`cockpit-*`)** | Algunos paneles, botones de reinicio/paginación, divisores (`border-slate-100`), etiquetas de filtros GeoIP, insignias de conexión, alertas y diálogos usaban clases manuales dispares o bordes anidados. | **Homogeneidad y simetría visual estricta en todas las vistas, submenús y modales**: cabeceras unificadas con divisor sutil (`border-slate-200/70 dark:border-slate-800`) e iconos en píldora semántica (`cockpit-pill-*`), sub-tarjetas y controles secundarios unificados sobre `cockpit-subtile`, modales con `cockpit-modal-enter` y cierre simétrico (`40×40 px`), eliminación de bordes duplicados dentro de sub-tarjetas (`AppsMediaView`, `NetworkSecurityView`, `MoreView`) y botones destructivos normalizados con `cockpit-btn-off`. |
| **Renderización Memoizada de Gráficas de Telemetría (`useMemo` + Umbral de Sensor)** | Cada tick de telemetría y frame 30 FPS recalculaba etiquetas, ejes, coordenadas y buckets de disco/red sin umbral de variación, re-renderizando gráficas ante ruido mínimo. | **Memoización completa de buckets, ejes y geometría vectorial (`useMemo` en `TelemetryChart`, `OverviewDiskCard`, `NicHistoryCard` y `ExpandedChartModal`) + `React.memo` con comparador estricto de umbral significativo del sensor** (re-renderizado únicamente ante cambios reales o saltos de ventana temporal). |
| **Cierre Determinista de Recursos, Paridad Dev e i18n Dinámica** | Algunos bloques SQLite/UPnP cerraban descriptores solo en la ruta feliz, `variants` gzip no tenía límite superior, el refresco periódico del modal reactivaba el spinner cada 5,5 s y quedaban etiquetas de marca estáticas y formatos `'es-ES'`. | **Saneamiento integral verificado en 3 ciclos consecutivos**: cierre incondicional en `finally` de todas las conexiones SQLite y sockets UDP UPnP en `server.py`, límite acotado de variantes serializadas gzip, guardas de desmontaje y polling silencioso en `NetworkDevicesModal`, fechas dinámicas según `locale` y eliminación de marcas fijas en diccionario y diagramas SVG. |
| **Banner Interactivo de Dispositivos y Velocidad Global del Router** | El contador de aparatos conectados y el indicador de velocidad del banner principal eran etiquetas estáticas que solo mostraban el tráfico local del servidor sin desglosar fuentes ni consumos por equipo. | **Widgets táctiles en el banner con modales estilo Inspección Táctil (`NetworkDevicesModal`)**: al pulsar en aparatos conectados consulta **Pi-hole · Router Mesh · Gateway (`GET /api/network/devices-db`)** con filtros por base de datos, fabricante y consultas DNS; la velocidad de Internet usa el **caudal global real del router** (`/proc/fcache/l2list` separado de LAN + UPnP IGD dinámico) y al pulsar lista todos los equipos ordenables al instante por **Descarga**, **Subida**, **Total WAN**, **Tráfico LAN** o **Nombre**. |
| **Eficiencia CPU/RAM, SQLite Acotado y HTTP Gzip** | Caché GeoIP cargaba miles de registros históricos en RAM sin límite ni poda en `geoip_locations`, duplicaba escaneos `net_connections`/`getpwuid`/`/proc/*/io` y serializaba JSON completo cada 1,5 s sin comprimir. | **Backend de bajísimo consumo y respuesta comprimida (`gzip`)**: índice `idx_geoip_updated_at` y poda automática (`<=12 000` en SQLite, `<=2 000` en RAM), instantánea compartida de sockets entre workers, caché UID y omisión de hilos sin RSS/CPU, GPU `pmon` bajo demanda, serialización perezosa + `Accept-Encoding: gzip` (**~83–89 % menos tráfico**), limpieza de timers Leaflet/React y Android Lint limpio. |
| **Fiabilidad Multimedia, Ejes Duales y Estabilidad Multi-Capa** | Filas vacías en multimedia Emby (`name` vs `title`), eje derecho dual fijo en `%`, secuencias `\x00` en registros DuckDNS, atributo `<svg height="auto">` no válido, avisos `__dirname` en Vite 8 ESM y riesgo de bloqueo de tuberías `scrcpy`. | **Normalización integral verificada extremo a extremo**: renderizado completo de Emby con claves minúsculas en `./i18n/dictionary.csv`, eje Y derecho dinámico (`°C`/`W`/`%`) autoajustado en anchura, saneamiento de bytes NUL en registros DDNS, enlaces WebKit2 `create` en Ubuntu, drenaje asíncrono seguro para `scrcpy`, iconos `AutoMirrored` en Compose y paridad `/api/system/logs` en Vite 8 (`ROOT_DIR` ESM) y App Ubuntu. |
| **Punto Único de Verdad (`./VERSION`)** | Cadena de versión repetida en `package.json`, componentes React, script Ubuntu, HTML estático, badges y documentación. | **Llamada única e inmutable a [`./VERSION`](./VERSION)**: propagada dinámicamente mediante [`i18n_catalog.py`](./i18n_catalog.py), [`vite.config.ts`](./vite.config.ts), [`src/utils/version.ts`](./src/utils/version.ts), `build.gradle.kts`, `/api/version`, `LocalHtmlBridgeServer`, badges Shields.io dinámicos y el hidratador de `manual.html`. |
| **Procesos por Recurso y Multi-Gráfica Reactiva GPU** | `/equipo` y las ventanas de inspección táctil únicamente mostraban gráficas aisladas (y una sola curva total de GPU), obligando a cambiar de pestaña para ver el Top global de procesos sin medición de E/S por PID. | **Panel simétrico de procesos consumidores activos (`%` + consumo real: núcleos, RAM privada, VRAM GPU, E/S `/proc/<pid>/io` en B/s y conexiones) debajo de cada gráfica en `/equipo` y en las ventanas de inspección táctil**, junto a **sub-gráficas GPU estilo monitor de sistema** (`Cómputo 3D`, `VRAM`, `Video Enc/Dec`, `Energía/Temp`, `Relojes`, `PCIe`) habilitadas dinámicamente según las capacidades reales detectadas en el hardware (`gpu.capabilities`). |
| **Diccionario en Hoja de Cálculo (`./i18n/dictionary.csv`) y Hardware** | Textos en español y etiquetas descriptivas de hardware incrustados en componentes `.tsx`, `.py` y `.kt`. | **Diccionario maestro compatible con Excel / Calc / Google Sheets ([`./i18n/dictionary.csv`](./i18n/dictionary.csv))** marcado con columna base `es` (`Español`, delimitador `;` o `,` con BOM UTF-8 auto-detectado) y normalización semántica de hardware (`transport_key`, `label_key`, `fstype`, `band_key`, `vendor`, `role_key`, procesos GPU y estados Emby/Systemd). Basta añadir una nueva columna de idioma en la hoja de cálculo para que aparezca automáticamente en **Más → Aspecto** sin tocar código. |
| **Layout Fluido Ancho Completo y Rejilla Paralela Automática** | Contenedor estrecho fijo (`max-w-6xl` = `1152px`) con márgenes laterales inmensos en monitores maximizados y widgets limitados a 2 columnas (`md:grid-cols-2`) o listas verticales largas. | **Contenedor simétrico de ancho completo (`.cockpit-shell`) y sistema de rejillas CSS Grid `auto-fit` (`.cockpit-auto-grid`, `.cockpit-auto-grid-cards`, `.cockpit-cores-grid`) que aprovecha toda la pantalla y distribuye widgets y tarjetas en paralelo automáticamente (`1` col en móvil, `2` en tablet/TV, `3` en portátil, `4` en Full HD `1920px` y más en QHD/Ultrawide) junto con modal de gráfica ampliado (`max-w-6xl`) y mapa GeoIP panorámico.** |
| **Identidad Visual, Transparencia RGBA y Banner Android TV** | Logotipo pequeño en barra superior dentro de cápsula opaca, iconos Android/Ubuntu con cajas blancas o recorte circular opaco y banner Leanback sin emblema CMineWar. | **Logotipo oficial CMineWar ampliado en la barra superior (`Web`, `Manual` y `Nativa`) con transparencia RGBA real directa sin cajas ni fondos opacos, iconos transparentes nativos en Ubuntu (`.desktop`/`hicolor`/`pixmaps`) y Android (`mipmap` + `drawable/app_logo.png`), y banner Leanback Android TV (`640×360` y `960×540`) transparente con el logotipo oficial y el nombre de la aplicación (`Recursos Cockpit · Panel del Servidor`)**. |
| **Widgets Independientes de Almacenamiento Plug-and-Play** | Almacenamiento consolidado en un único contenedor ancho (`md:col-span-2`) que mezclaba discos locales, USB y montajes de red. | **Cada unidad física y pool NAS único cuenta con su propio widget `1×1` completo e idéntico en estructura al principal (`%`, L/E reales vía `/proc/diskstats` y `/proc/fs/cifs/Stats`, barra spring y gráfica individual ampliable)**, apareciendo y desapareciendo dinámicamente con `AnimatePresence` al conectar o desconectar discos/memorias USB o montajes NAS sin duplicar capacidad compartida. |
| **Paquetes Mágicos Wake-on-LAN y Sleep-on-LAN Multivía** | El envío WoL retornaba éxito sin verificar sockets, saturaba interfaces virtuales Docker y ocultaba dispositivos LAN offline cuando expiraba la tabla ARP. | **Transmisión multivía verificada (`udp_broadcast` vinculado a cada NIC física real excluyendo Docker/túneles, `udp_unicast`, trama `L2 0x0842`, `wakeonlan` filtrado y refuerzo SSH `ether-wake` en el router)** con propagación real de errores HTTP (`400`/`500`) y **retención de equipos LAN recientes vía Pi-hole (24 h)** incluso tras expirar ARP. |
| **App Nativa Ubuntu (`.deb`), WebKit2 y Puente HTTP** | La vista de inicio mantenía animaciones WebKit2 pesadas en segundo plano (~98 % CPU), ejecutaba `lspci` en cada sondeo y ocultaba errores `4xx`/`5xx` tras `503`. | **Carga diferida WebKit2 + pausa de bucle cuando está en reposo (~0 % CPU), caché estática DMI/GPU, sustitución de `Gdk.Screen` obsoleto por `Gdk.Display`, limpieza del puente `LocalHtmlBridgeServer` (reenvío HTTP real + `404` + `/api/dex/devices` + `PUT/DELETE/PATCH`)** y sincronización web directa con reinicio limpio tras actualizar `.deb`. |
| **Android TV (Leanback / D-Pad) y Despliegue Simultáneo** | La APK Android estaba limitada al launcher táctil móvil, carecía de banner TV y requería instalación manual separada tras actualizar el PC. | **Compatibilidad universal móvil + Android TV (`LEANBACK_LAUNCHER`, banner transparente `640×360`/`960×540` con logotipo + nombre de la app, detección dinámica `UiModeManager`, overscan y navegación con mando D-Pad + anillo de foco en Compose y React 19)** junto con **`packaging/install_all.sh`**, que compila e instala `.deb` en el PC y descubre dinámicamente televisores Android vía ADB en la LAN para actualizarlos automáticamente al mismo tiempo. |
| **Estética SVG Unificada y Animaciones 60 FPS** | Estilos visuales heterogéneos entre Web, Ubuntu GTK 3 y Android Compose, transiciones CSS estáticas y sin motor coreografiado de layout compartido. | **Lenguaje visual 100 % unificado a los SVG oficiales** en las 4 interfaces (Web React 19, Ubuntu GTK 3, Android Jetpack Compose y Manual) con animaciones fluidas a **60 FPS** (`Motion v12` con `MorphPill`, `ViewStage`, tarjetas Bento con física de resorte, pulso radar GeoIP y barrido horizontal luminoso en gráficas). |
| **Banner de Red + Almacenamiento Separado y Deduplicación NAS** | El tráfico de red aparecía como tarjeta KPI compacta fuera de la cuadrícula principal; los almacenamientos extraíbles desmontados no se listaban y múltiples carpetas compartidas de un mismo NAS sumaban su capacidad varias veces (p. ej. 4× RAID). | **Gráfica principal dedicada de Red e Internet** (`5m` Rx/Tx) integrada en la cuadrícula `2x2` + detección física real mediante **`lsblk -J -b` y `/sys/class/hwmon`**: separa discos internos (NVMe/SATA), memorias extraíbles USB/SD (montadas o desmontadas) y **deduplica automáticamente por `pool_key` los montajes que comparten el mismo servidor/RAID NAS** evitando multiplicar el total de terabytes. |
| **Gráficas HiDPI, Trazado Limpio y Escalas** | Gráficas limitadas sin escalas claras o saturadas con decenas de puntos intermedios sobre la curva interpolada. | **Curva monótona `Fritsch–Carlson` sin saturación de puntos intermedios + marcador activo/inspección estrictamente sobre la línea en capa superior** + ventana exacta de **5 minutos en Inicio** (`20 min–Todo` en **Inspección Táctil** sobre `recursos_history.db`), ejes X/Y visibles con segundos en ventanas cortas y techo dinámico al pico máximo en red/disco. |
| **Actualización Triple y Sincronización Web Ubuntu** | La app de Ubuntu comprobaba únicamente GitHub frente al paquete `.deb` instalado y requería `git pull` en el servidor para actualizar la interfaz web. | **Detección Triple (`App Ubuntu · Servidor web local · GitHub`) en un solo botón**: detecta si la App Ubuntu y/o GitHub superan al servidor local y sincroniza la web local en caliente mediante `POST /api/system/sync-web` con SHA-256 sin tocar `recursos_history.db`. |
| **Persistencia Unificada en Base Única (`SQLite`), Exclusión de GitHub y Reglas de Coherencia/Depuración** | Base de datos dedicada únicamente a DNS/GeoIP (`geoip_history.db`) sin series temporales ni traducciones IA en historial, y sin norma explícita de ubicación lógica o depuración al añadir funciones. | Base de datos única compartida **`recursos_history.db` (SQLite WAL)** creada **exclusivamente al instalar/arrancar el servidor web y jamás descargada desde GitHub** (`.gitignore`, `build_deb.sh` y OTA): conserva todos los historiales captados (**consumos, latencia ping, procesos, Speedtest, conexiones GeoIP y traducciones IA**) consultables en sus respectivas vistas; además, [`./GEMINI.md`](./GEMINI.md) refuerza el **escalado fluido a ancho y alto**, la **coherencia lógica/estética al ubicar nuevas funciones** y la **depuración obligatoria del código en cada función nueva o actualización mayor**. |
| **Mapa Geoespacial GeoIP y Seguridad** | Dependencia de API Key o proveedores con marca de agua (`basemaps.cartocdn.com`), marcadores diminutos apilados que cerraban el popup cada 3 s, invocaciones periódicas de `sudo` y credenciales planas. | **Leaflet sobre OpenStreetMap + ArcGIS Canvas vía proxy cacheado `/api/maps/tile/`** (100 % libre y sin API Key) con **clusters dinámicos por coordenada, zona clicable ampliada (`>= 48 px`), insignia numérica, tooltips al pasar el ratón, actualización incremental sin cerrar popups y enfoque animado desde tarjetas inferiores**, radar, `CAP_NET_ADMIN`, bóveda **AES-256-GCM** y **HMAC-SHA256**. |
| **Consola de Depuración IDE (`debugpy` + Vite + Chrome)** | Sin configuraciones de depuración en `.vscode/`, fallo CORS/MIME en `vite dev` al importar `i18n/dictionary.csv?raw` y colisión de puerto con el servicio `8085`. | **Suite completa en [`.vscode/launch.json`](./.vscode/launch.json) y [`.vscode/tasks.json`](./.vscode/tasks.json)**: depuración Python con `debugpy` (`RECURSOS_PORT=8095`), app nativa GTK3 (`--test-mode` / GUI), Vite HMR (`5173`, preservando `?raw`/`?import`) y compuestos Full-Stack conectados a la Consola de Depuración interna del IDE. |
| **Documentación y Manual** | `README.md` extenso con listados acumulados de versiones pasadas. | **Manual Visual e Interactivo** en `README.md` y app web autocontenida (`/manual`, `/readme`, `docs/index.html`) enfocada únicamente en la versión vigente y sus diferencias arquitectónicas. |

</details>

---

<div align="center">
  Distribuido bajo licencia <b>MIT</b> · Consulta el <a href="./docs/index.html"><b>Manual HTML5 Interactivo</b></a> para probar simuladores HiDPI y la API REST en directo.
</div>
