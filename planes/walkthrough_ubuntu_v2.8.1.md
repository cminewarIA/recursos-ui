# Walkthrough — App Nativa Ubuntu v2.8.1 (`recursos-cockpit`)

## Causa Raíz Detectada (vía `/api/native-logs`)
Al analizar los registros subidos en vivo por la app nativa local de Ubuntu `v2.8.0` en `http://127.0.0.1:8085/api/native-logs` (`8 894` entradas), se identificó un `NameError: name 'time' is not defined` en [`desktop_app/recursos_app.py`](../desktop_app/recursos_app.py) (`_on_appearance_change()` y `_apply_remote_appearance_if_newer()`), que se repetía en cada ciclo de 3 s.

## Correcciones Aplicadas
1. [`desktop_app/recursos_app.py`](../desktop_app/recursos_app.py): añadido `import time`.
2. [`desktop_app/native_core.py`](../desktop_app/native_core.py): añadida deduplicación por ráfaga (`_last_dedup_map` acotado a 64 claves, ventana 10 s) en `NativeClientLogBuffer._append_unlocked()` para evitar inundación en `recursos_history.db` ante errores repetidos idénticos.
3. [`UBUNTU_VERSION`](../UBUNTU_VERSION): incrementada a `2.8.1` (sin modificar `./VERSION` ni `./ANDROID_VERSION`).

## Verificaciones y Despliegue
- `python3 -m py_compile desktop_app/*.py` y `/usr/lib/recursos-cockpit/*.py`: OK.
- `bash packaging/build_deb.sh` + `sudo apt-get install -y --reinstall ./dist/recursos-cockpit_2.8.1_amd64.deb`: OK (`Version: 2.8.1`, firma GPG verificada).
- Limpieza de registros del crash anterior en `native_client_logs`, reinicio de `system-dashboard.service` y relanzamiento de `/usr/bin/recursos-cockpit` v2.8.1 verificando ausencia de errores tras el arranque.
