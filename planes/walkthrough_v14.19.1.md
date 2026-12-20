# Walkthrough · Corrección de Fallos de Interfaz y Autologin LAN (`v14.19.1`)

## 1. Resumen Ejecutivo
Se sincronizó el workspace con `origin/main` (`58baa24` / `v14.19.0`), se corrigieron los **3 fallos reales de unidades systemd** del servidor, se eliminaron los **19 falsos errores Docker** generados por `s6-overlay` en la consola de alertas y se resolvió el problema por el que la conexión desde red LAN pedía contraseña maestra al acceder mediante el dominio público (**NAT Hairpinning** + **Split-Horizon DNS** en Pi-hole).

---

## 2. Fallos Diagnosticados y Soluciones Aplicadas

### A. Unidades Systemd en estado `failed` (Host)
1. **`fail2ban.service`**: no arrancaba porque la jail `[nextcloud]` estaba habilitada (`enabled = true`) sin existir `/mnt/almacenamiento/logs/nextcloud/nextcloud.log`.
   - **Solución**: deshabilitada `[nextcloud]` en `/etc/fail2ban/jail.local`, validado con `fail2ban-client -t` y arrancado (`active` con 5 jails reales: `caddy-scan`, `emby`, `recidive`, `sshd`, `xrdp`).
2. **`logrotate.service`**: fallaba con permiso denegado sobre `emby_guardian/guardian.log` (propiedad de `root`, listado bajo `su servidor servidor`) e `iptv_server/error.log` (propiedad de `root`, cuando `iptv-http-server.service` corre como `servidor`), además del error secundario en el `postrotate` de fail2ban mientras estuvo caído.
   - **Solución**: movido `/mnt/almacenamiento/logs/emby_guardian/*.log` al bloque `su root root` en `/etc/logrotate.d/servicios-almacenamiento`, corregida la propiedad de `/mnt/almacenamiento/logs/iptv_server/*.log` a `servidor:servidor`, validado con `logrotate -d` y ejecutado `systemctl start logrotate.service` sin errores.
3. **`desktop-uninstall-injector.{service,path}`**: fallaban por `start-limit-hit` / `unit-start-limit-hit` ante ráfagas simultáneas de actualización de archivos `.desktop`.
   - **Solución**: añadido `StartLimitIntervalSec=0` en `desktop-uninstall-injector.service` y `TriggerLimitIntervalSec=5s` + `TriggerLimitBurst=2` en `desktop-uninstall-injector.path`, recargado daemon y reiniciada la unidad `.path`.

### B. Falsos Errores en la Interfaz (`server.py` · `v14.19.1`)
- `homeassistant` (imagen `s6-overlay`) emite líneas de ciclo de vida en `stderr` (`s6-rc: info:`, `services-up: info:`, `s6-overlay/libexec/preinit: info:`, `s6-rc-compile: warning:`, `successfully started/stopped`), que `journald` clasificaba como prioridad `3 (ERR)`.
- **Solución**: filtrado en `fetch_system_logs()` de [`server.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/server.py) exclusivamente para `category == "docker"` y `priority_max <= 3`, preservando cualquier error real (`error`, `fail`, `fatal`, `exception`, `panic`, `traceback`, `crit`).

### C. Inicio de Sesión Automático en Red LAN (`server.py` + Pi-hole Split-Horizon)
- Al abrir el dominio HTTPS público desde la red local, el router aplicaba **NAT Hairpinning** (no había registros Split-Horizon en Pi-hole para los subdominios de Caddy), por lo que las peticiones llegaban al backend con la IP pública WAN propia en `X-Forwarded-For` y `is_local_ip()` las clasificaba erróneamente como tráfico exterior (`verified_in_lan: false`).
- **Solución doble**:
  1. **Backend Zero-Hardcoding ([`server.py`](file:///home/servidor/almacenamiento/proyectos/panel%20de%20recursos/recursos-ui/server.py))**: añadida `_get_own_public_wan_ip()` (caché `120 s`, lectura dinámica desde `get_duckdns_ip_cache_file()` o resolución de `detect_system_dns_domain()`, sin IPs ni dominios hardcodeados) e integrada en `is_local_ip(ip_str)`. Si el cliente llega con la IP pública propia vía hairpinning (p. ej. usando DoH/DNS externos), se reconoce como LAN manteniendo Zero-Trust estricto para cualquier otra IP pública.
  2. **Split-Horizon DNS (Pi-hole `/etc/pihole/pihole.toml`)**: añadidos los `12` registros locales de Caddy apuntando directamente a `192.168.50.2` (evitando salir por el router en LAN) y recargado `pihole reloaddns`.

---

## 3. Verificaciones Ejecutadas
- `python3 -m py_compile server.py` y `npx tsc --noEmit --noUnusedLocals --noUnusedParameters`.
- Comprobación Zero-Hardcoding en `server.py` (`0` ocurrencias de `/home/servidor` ni de la IP pública).
- `npm run build` (`vite`) generando `static/index.html` y `static/assets/*` con `14.19.1`.
- Despliegue sincronizado en `/home/servidor/servicios/dashboard` (conservando `recursos_history.db`, `.admin_master_key` y dispositivos certificados) y limpieza del registro temporal de prueba en `trusted_devices.json`.
- `systemctl list-units --failed --no-pager`: **`0 loaded units listed`**.
- `GET http://127.0.0.1:8085/api/metrics`: `current_version = "14.19.1"`, `system_errors_summary.total = 0`.
- `GET /api/auth/status`: LAN directa (`192.168.50.14`) -> `is_local: true, is_trusted: true`; NAT Hairpinning (IP pública propia) -> `is_local: true, is_trusted: true`; WAN externa (`8.8.8.8`) -> `is_local: false, is_trusted: false`.
- `dig +short recursos.cminewar.duckdns.org @127.0.0.1` -> `192.168.50.2`.
