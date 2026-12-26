#!/usr/bin/env bash
# ==============================================================================
# github_sync_guard.sh — Sincronización segura con GitHub (inicio y fin)
# + Bloqueo automático ante detección de secretos o archivos sensibles.
# Uso:
#   bash scripts/github_sync_guard.sh --pre
#   bash scripts/github_sync_guard.sh --post "feat: mensaje de commit"
#   bash scripts/github_sync_guard.sh --scan
# ==============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
LOG_DIR="${BASE_DIR}/planes"
LOG_FILE="${LOG_DIR}/github_sync.log"
mkdir -p "${LOG_DIR}"

timestamp_utc() {
  date -u +"%Y-%m-%dT%H:%M:%SZ"
}

log_entry() {
  local level="$1"
  shift
  local msg="$*"
  local line="[$(timestamp_utc)] [${level}] ${msg}"
  echo "${line}"
  echo "${line}" >> "${LOG_FILE}"
}

# ==============================================================================
# Escáner de secretos y archivos sensibles (sin falsos positivos en regexes)
# ==============================================================================
run_secret_scan() {
  local mode="${1:-workspace}"
  local violations=0

  log_entry "SCAN" "Iniciando auditoría de secretos y archivos sensibles (modo=${mode})..."

  # 1. Comprobar archivos sensibles prohibidos en repositorio o staged
  local forbidden_re='(^|/)(\.vault|.*\.vault|\.router_credentials\.json|\.credentials_lock\.json|\.env|\.env\.local|\.env\.production|recursos_history\.db(-wal|-shm)?|.*_dev\.json|.*\.(pem|key|p12|jks|keystore)|id_rsa|id_ed25519)$'

  if [[ "${mode}" == "staged" ]] && [[ -d "${BASE_DIR}/.git" ]]; then
    while IFS= read -r f; do
      [[ -z "${f}" ]] && continue
      if [[ "${f}" =~ ${forbidden_re} ]]; then
        log_entry "BLOCK" "Archivo sensible en staging bloqueado: ${f}"
        violations=$((violations + 1))
      fi
    done < <(git -C "${BASE_DIR}" diff --cached --name-only --diff-filter=ACMR)
  else
    # En modo workspace ignorar archivos ya excluidos por .gitignore (ej. *_dev.json, *.jks locales),
    # pero en modo staged (antes de push) se bloquean incondicionalmente incluso con git add -f.
    local gitignore_local_re='(^|/)(.*_dev\.json|android_app/keystore/.*\.jks|.*\.db(-wal|-shm)?)$'
    while IFS= read -r f; do
      [[ -z "${f}" ]] && continue
      local rel="${f#${BASE_DIR}/}"
      [[ "${rel}" == ".env.example" ]] && continue
      if [[ "${rel}" =~ ${gitignore_local_re} ]]; then
        continue
      fi
      if [[ "${rel}" =~ ${forbidden_re} ]]; then
        log_entry "BLOCK" "Archivo sensible no ignorado presente en el árbol de trabajo: ${rel}"
        violations=$((violations + 1))
      fi
    done < <(find "${BASE_DIR}" \
      \( -path "${BASE_DIR}/node_modules" -o -path "${BASE_DIR}/.git" -o -path "${BASE_DIR}/dist" -o -path "${BASE_DIR}/static/assets" -o -path "${BASE_DIR}/android_app/app/build" -o -path "${BASE_DIR}/android_app/.gradle" \) -prune -o \
      -type f -print)
  fi

  # 2. Escaneo de patrones de credenciales/claves reales en contenido
  python3 - "${BASE_DIR}" "${mode}" <<'PYEOF'
import os, re, subprocess, sys

base_dir = sys.argv[1]
mode = sys.argv[2]

SKIP_DIRS = {
    ".git", "node_modules", "dist", "__pycache__", ".venv", "venv",
    "build", ".gradle", ".idea", "assets"
}
SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".woff", ".woff2",
    ".ttf", ".otf", ".deb", ".apk", ".jar", ".zip", ".gz", ".tar", ".pdf",
    ".mp4", ".webm", ".mp3", ".wav", ".pyc", ".so", ".a", ".db", ".db-wal", ".db-shm",
    ".jks", ".keystore"
}
SKIP_FILES = {
    "scripts/github_sync_guard.sh",
    "planes/github_sync.log",
    "package-lock.json",
    ".env.example",
}

PATTERNS = [
    ("Google/Gemini API Key", re.compile(r"\bAIza[0-9A-Za-z\-_]{25,}\b")),
    ("GitHub Token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr|github_pat)_[0-9A-Za-z_]{20,}\b")),
    ("OpenAI/API Secret Key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
    ("Private Key Block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("Hardcoded Bearer Token", re.compile(r"Authorization\s*:\s*Bearer\s+[A-Za-z0-9._\-+/=]{20,}", re.I)),
    (
        "Hardcoded Env Secret",
        re.compile(
            r"^\s*(?:export\s+)?(?:GEMINI_API_KEY|TELEGRAM_BOT_TOKEN|DUCKDNS_TOKEN|IMMICH_API_KEY|ROUTER_PASS|PIHOLE_PASSWORD)\s*=\s*['\"](?!(?:MY_|your_|changeme|placeholder|example|dummy|test|<|\$|\s*$))[A-Za-z0-9_/+.:=-]{12,}['\"]",
            re.I,
        ),
    ),
]

findings = []

def scan_text(rel_path: str, text: str):
    if rel_path.replace("\\", "/") in SKIP_FILES:
        return
    for lineno, line in enumerate(text.splitlines(), start=1):
        # Ignorar líneas que definen expresiones regulares del sanitizador
        if "re.compile(" in line or "Regex(" in line or "new RegExp(" in line:
            continue
        for label, rx in PATTERNS:
            if rx.search(line):
                findings.append((rel_path, lineno, label))

if mode == "staged" and os.path.isdir(os.path.join(base_dir, ".git")):
    diff = subprocess.run(
        ["git", "-C", base_dir, "diff", "--cached", "--unified=0"],
        capture_output=True, text=True, check=False
    ).stdout
    cur_file = "<staged>"
    cur_line = 0
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip()
        elif line.startswith("@@ "):
            m = re.search(r"\+(\d+)", line)
            cur_line = int(m.group(1)) if m else 0
        elif line.startswith("+") and not line.startswith("+++"):
            content = line[1:]
            if cur_file.replace("\\", "/") not in SKIP_FILES and "re.compile(" not in content and "Regex(" not in content:
                for label, rx in PATTERNS:
                    if rx.search(content):
                        findings.append((cur_file, cur_line, label))
            cur_line += 1
else:
    for root, dirs, files in os.walk(base_dir):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rel_root = os.path.relpath(root, base_dir)
        if rel_root.startswith("static/assets"):
            continue
        for fn in files:
            ext = os.path.splitext(fn)[1].lower()
            if ext in SKIP_EXTS:
                continue
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, base_dir)
            if rel in SKIP_FILES:
                continue
            try:
                if os.path.getsize(full) > 2_000_000:
                    continue
                with open(full, "r", encoding="utf-8", errors="ignore") as fh:
                    scan_text(rel, fh.read())
            except OSError:
                continue

if findings:
    for rel, ln, label in findings[:40]:
        print(f"SECRET_VIOLATION|{rel}:{ln}|{label}")
    sys.exit(3)
print("SECRET_SCAN_CLEAN")
sys.exit(0)
PYEOF
  local py_rc=$?
  if [[ ${py_rc} -ne 0 ]]; then
    log_entry "BLOCK" "Se detectaron posibles secretos en el contenido; operación bloqueada."
    violations=$((violations + 1))
  fi

  if [[ ${violations} -gt 0 ]]; then
    log_entry "ERROR" "Auditoría fallida (${violations} bloqueo(s)). Revisa los hallazgos antes de hacer commit/push."
    return 3
  fi

  log_entry "OK" "Auditoría limpia: 0 secretos y 0 archivos sensibles detectados."
  return 0
}

# ==============================================================================
# Verificación de repositorio Git
# ==============================================================================
require_git_repo() {
  if [[ ! -d "${BASE_DIR}/.git" ]]; then
    log_entry "WARN" "No existe directorio .git en ${BASE_DIR}. Sincronización remota omitida sin alterar el árbol de trabajo."
    return 2
  fi
  if ! git -C "${BASE_DIR}" remote get-url origin >/dev/null 2>&1; then
    log_entry "WARN" "Remoto 'origin' no configurado en ${BASE_DIR}. Sincronización remota omitida."
    return 2
  fi
  return 0
}

# ==============================================================================
# Modo --pre: sincronización segura al inicio
# ==============================================================================
run_pre_sync() {
  require_git_repo || return $?
  local branch
  branch="$(git -C "${BASE_DIR}" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "main")"
  local dirty
  dirty="$(git -C "${BASE_DIR}" status --porcelain)"
  log_entry "PRE" "Rama activa=${branch} | cambios_locales=$(echo -n "${dirty}" | grep -c '^' || true)"

  if ! git -C "${BASE_DIR}" fetch origin --prune 2>>"${LOG_FILE}"; then
    log_entry "ERROR" "Fallo de red o autenticación durante 'git fetch origin'. Repositorio intacto."
    return 4
  fi

  local counts
  counts="$(git -C "${BASE_DIR}" rev-list --left-right --count "origin/${branch}...HEAD" 2>/dev/null || echo "0 0")"
  local behind ahead
  read -r behind ahead <<< "${counts}"
  log_entry "PRE" "Estado respecto a origin/${branch}: behind=${behind:-0} ahead=${ahead:-0}"

  if [[ "${behind:-0}" -gt 0 ]]; then
    log_entry "PRE" "Aplicando rebase seguro con --autostash desde origin/${branch}..."
    if ! git -C "${BASE_DIR}" pull --rebase --autostash origin "${branch}" 2>>"${LOG_FILE}"; then
      log_entry "ERROR" "Conflicto detectado durante rebase contra origin/${branch}. Abortando rebase para mantener el repositorio limpio."
      git -C "${BASE_DIR}" rebase --abort >/dev/null 2>&1 || true
      return 5
    fi
  fi

  log_entry "OK" "Sincronización inicial completada limpiamente en rama ${branch}."
  return 0
}

# ==============================================================================
# Modo --post: auditoría anti-secretos, commit y push seguro al final
# ==============================================================================
run_post_sync() {
  local commit_msg="${1:-}"
  require_git_repo || return $?

  # Bloquear siempre si el árbol contiene archivos sensibles no ignorados o secretos
  run_secret_scan "workspace" || return $?

  local branch
  branch="$(git -C "${BASE_DIR}" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "main")"

  if [[ -n "$(git -C "${BASE_DIR}" status --porcelain)" ]]; then
    git -C "${BASE_DIR}" add -A
    # Re-escanear exactamente lo que quedó en staging
    if ! run_secret_scan "staged"; then
      git -C "${BASE_DIR}" reset >/dev/null 2>&1 || true
      log_entry "BLOCK" "Push abortado: se deshizo el staging por detección de secretos."
      return 3
    fi
    if [[ -z "${commit_msg}" ]]; then
      local ver="0.0.0"
      [[ -f "${BASE_DIR}/VERSION" ]] && ver="$(tr -d '[:space:]' < "${BASE_DIR}/VERSION")"
      commit_msg="chore: sync recursos v${ver}"
    fi
    if ! git -C "${BASE_DIR}" commit -m "${commit_msg}" 2>>"${LOG_FILE}"; then
      log_entry "ERROR" "No se pudo crear el commit en ${branch}."
      return 6
    fi
  else
    log_entry "POST" "Sin cambios pendientes por confirmar en ${branch}."
  fi

  # Verificar divergencia antes del push
  if ! git -C "${BASE_DIR}" fetch origin "${branch}" 2>>"${LOG_FILE}"; then
    log_entry "ERROR" "Fallo de red durante verificación previa al push. Commit preservado localmente."
    return 4
  fi

  local counts behind ahead
  counts="$(git -C "${BASE_DIR}" rev-list --left-right --count "origin/${branch}...HEAD" 2>/dev/null || echo "0 0")"
  read -r behind ahead <<< "${counts}"
  if [[ "${behind:-0}" -gt 0 ]]; then
    log_entry "POST" "Rama remota avanzó (${behind} commit(s)). Rebase seguro previo al push..."
    if ! git -C "${BASE_DIR}" rebase "origin/${branch}" 2>>"${LOG_FILE}"; then
      log_entry "ERROR" "Conflicto al integrar origin/${branch} antes del push. Abortando rebase para proteger el repositorio."
      git -C "${BASE_DIR}" rebase --abort >/dev/null 2>&1 || true
      return 5
    fi
  fi

  if [[ "${ahead:-0}" -gt 0 ]]; then
    if ! git -C "${BASE_DIR}" push origin "${branch}" 2>>"${LOG_FILE}"; then
      log_entry "ERROR" "Fallo al hacer push a origin/${branch}. Commit local intacto."
      return 7
    fi
    local head_sha
    head_sha="$(git -C "${BASE_DIR}" rev-parse --short HEAD 2>/dev/null || echo "unknown")"
    log_entry "OK" "Push completado en origin/${branch} (commit ${head_sha})."
  else
    log_entry "OK" "Rama ${branch} ya sincronizada con origin/${branch}."
  fi
  return 0
}

case "${1:-}" in
  --pre)
    run_pre_sync
    ;;
  --post)
    run_post_sync "${2:-}"
    ;;
  --scan)
    run_secret_scan "workspace"
    ;;
  *)
    echo "Uso: $0 {--pre | --post \"mensaje\" | --scan}" >&2
    exit 1
    ;;
esac
