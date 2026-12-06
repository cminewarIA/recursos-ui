#!/usr/bin/env bash
set -e

# ==============================================================================
# Script de Construcción y Firma de Paquete Debian (.deb) para Recursos Cockpit
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

PKG_NAME="recursos-cockpit"
VERSION="$(cat "$PROJECT_ROOT/UBUNTU_VERSION" | tr -d '[:space:]')"
SERVER_VERSION="$(cat "$PROJECT_ROOT/VERSION" | tr -d '[:space:]')"
ARCH="amd64"
BUILD_DIR="$(mktemp -d "${TMPDIR:-/tmp}/${PKG_NAME}-deb.XXXXXX")"
trap 'rm -rf "$BUILD_DIR"' EXIT
OUTPUT_DIR="$PROJECT_ROOT/dist"
PKG_DIR="$BUILD_DIR/${PKG_NAME}_${VERSION}_${ARCH}"

echo "============================================================"
echo "📦 Construyendo paquete Debian (Ubuntu client): ${PKG_NAME}_${VERSION}_${ARCH}.deb (Web/Server: v${SERVER_VERSION})"
echo "============================================================"

# Limpiar paquetes .deb previos sin tocar otros artefactos (.apk)
mkdir -p "$OUTPUT_DIR"
rm -f "$OUTPUT_DIR"/*.deb "$OUTPUT_DIR"/*.deb.asc
mkdir -p "$PKG_DIR/DEBIAN"
mkdir -p "$PKG_DIR/usr/bin"
mkdir -p "$PKG_DIR/usr/lib/$PKG_NAME"
mkdir -p "$PKG_DIR/usr/lib/$PKG_NAME/assets"
mkdir -p "$PKG_DIR/usr/lib/$PKG_NAME/static"
mkdir -p "$PKG_DIR/usr/share/applications"
mkdir -p "$PKG_DIR/usr/share/icons/hicolor/scalable/apps"
mkdir -p "$PKG_DIR/usr/share/keyrings"

# 1. Copiar metadatos de DEBIAN
cp "$SCRIPT_DIR/debian/control" "$PKG_DIR/DEBIAN/control"
cp "$SCRIPT_DIR/debian/postinst" "$PKG_DIR/DEBIAN/postinst"
cp "$SCRIPT_DIR/debian/prerm" "$PKG_DIR/DEBIAN/prerm"
cp "$SCRIPT_DIR/debian/postrm" "$PKG_DIR/DEBIAN/postrm"
chmod 755 "$PKG_DIR/DEBIAN/postinst" "$PKG_DIR/DEBIAN/prerm" "$PKG_DIR/DEBIAN/postrm"

# Ajustar versión, Replaces y Description dinámico en DEBIAN/control desde ./VERSION
sed -i "s/^Version:.*/Version: $VERSION/" "$PKG_DIR/DEBIAN/control"
sed -i "s/^Replaces:.*/Replaces: $PKG_NAME (<< $VERSION)/" "$PKG_DIR/DEBIAN/control"
sed -i "s/^Description:.*/Description: Recursos Cockpit (v$VERSION) - Panel Unificado y Control DeX/" "$PKG_DIR/DEBIAN/control"

# 2. Copiar módulos 100% nativos GTK 4 / Libadwaita, diccionario CSV, catálogo i18n y VERSION
cp "$PROJECT_ROOT/desktop_app/recursos_app.py" "$PKG_DIR/usr/lib/$PKG_NAME/recursos_app.py"
cp "$PROJECT_ROOT/desktop_app/native_core.py" "$PKG_DIR/usr/lib/$PKG_NAME/native_core.py"
cp "$PROJECT_ROOT/desktop_app/native_theme.py" "$PKG_DIR/usr/lib/$PKG_NAME/native_theme.py"
cp "$PROJECT_ROOT/desktop_app/native_charts.py" "$PKG_DIR/usr/lib/$PKG_NAME/native_charts.py"
cp "$PROJECT_ROOT/desktop_app/native_views.py" "$PKG_DIR/usr/lib/$PKG_NAME/native_views.py"
cp "$PROJECT_ROOT/desktop_app/dex_controller.py" "$PKG_DIR/usr/lib/$PKG_NAME/dex_controller.py"
if [ -f "$PROJECT_ROOT/i18n_catalog.py" ]; then
    cp "$PROJECT_ROOT/i18n_catalog.py" "$PKG_DIR/usr/lib/$PKG_NAME/i18n_catalog.py"
fi
if [ -f "$PROJECT_ROOT/themes_catalog.py" ]; then
    cp "$PROJECT_ROOT/themes_catalog.py" "$PKG_DIR/usr/lib/$PKG_NAME/themes_catalog.py"
fi
if [ -f "$PROJECT_ROOT/i18n/dictionary.csv" ]; then
    mkdir -p "$PKG_DIR/usr/lib/$PKG_NAME/i18n"
    cp "$PROJECT_ROOT/i18n/dictionary.csv" "$PKG_DIR/usr/lib/$PKG_NAME/i18n/dictionary.csv"
    chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME/i18n/dictionary.csv"
fi
if [ -d "$PROJECT_ROOT/themes" ]; then
    mkdir -p "$PKG_DIR/usr/lib/$PKG_NAME/themes"
    cp "$PROJECT_ROOT/themes/"*.json "$PKG_DIR/usr/lib/$PKG_NAME/themes/" 2>/dev/null || true
    cp "$PROJECT_ROOT/themes/"*.rcpack.gz "$PKG_DIR/usr/lib/$PKG_NAME/themes/" 2>/dev/null || true
    chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME/themes/"*.json "$PKG_DIR/usr/lib/$PKG_NAME/themes/"*.rcpack.gz 2>/dev/null || true
fi
if [ -f "$PROJECT_ROOT/static/index.html" ]; then
    cp "$PROJECT_ROOT/static/index.html" "$PKG_DIR/usr/lib/$PKG_NAME/static/index.html"
else
    cp "$PROJECT_ROOT/index.html" "$PKG_DIR/usr/lib/$PKG_NAME/static/index.html"
fi
if [ -f "$PROJECT_ROOT/static/manual.html" ]; then
    cp "$PROJECT_ROOT/static/manual.html" "$PKG_DIR/usr/lib/$PKG_NAME/static/manual.html"
elif [ -f "$PROJECT_ROOT/docs/index.html" ]; then
    cp "$PROJECT_ROOT/docs/index.html" "$PKG_DIR/usr/lib/$PKG_NAME/static/manual.html"
fi
cp "$PROJECT_ROOT/static/"*.png "$PROJECT_ROOT/static/favicon.ico" "$PKG_DIR/usr/lib/$PKG_NAME/static/" 2>/dev/null || true
cp "$PROJECT_ROOT/desktop_app/assets/"* "$PKG_DIR/usr/lib/$PKG_NAME/assets/"
cp "$PROJECT_ROOT/VERSION" "$PKG_DIR/usr/lib/$PKG_NAME/VERSION"
if [ -f "$PROJECT_ROOT/UBUNTU_VERSION" ]; then
    cp "$PROJECT_ROOT/UBUNTU_VERSION" "$PKG_DIR/usr/lib/$PKG_NAME/UBUNTU_VERSION"
    chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME/UBUNTU_VERSION"
fi
if [ -f "$PROJECT_ROOT/ANDROID_VERSION" ]; then
    cp "$PROJECT_ROOT/ANDROID_VERSION" "$PKG_DIR/usr/lib/$PKG_NAME/ANDROID_VERSION"
    chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME/ANDROID_VERSION"
fi
if [ -f "$PROJECT_ROOT/package.json" ]; then
    cp "$PROJECT_ROOT/package.json" "$PKG_DIR/usr/lib/$PKG_NAME/package.json"
    sed -i "s/\"version\": \"[^\"]*\"/\"version\": \"$VERSION\"/" "$PKG_DIR/usr/lib/$PKG_NAME/package.json"
    chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME/package.json"
fi
chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME"/*.py
chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME"/VERSION
chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME/static/"*
chmod 644 "$PKG_DIR/usr/lib/$PKG_NAME/assets"/*

# Incluir clave pública GPG si existe en packaging/keys o generar keyring antes de empacar
if [ -f "$SCRIPT_DIR/keys/recursos-cockpit-signing-key.asc" ] && command -v gpg >/dev/null 2>&1; then
    gpg --dearmor < "$SCRIPT_DIR/keys/recursos-cockpit-signing-key.asc" > "$PKG_DIR/usr/share/keyrings/recursos-cockpit-archive-keyring.gpg" 2>/dev/null || true
    chmod 644 "$PKG_DIR/usr/share/keyrings/recursos-cockpit-archive-keyring.gpg" 2>/dev/null || true
fi

# 3. Crear lanzador en /usr/bin/recursos-cockpit
cat << 'EOF' > "$PKG_DIR/usr/bin/recursos-cockpit"
#!/usr/bin/env bash
export PYTHONUNBUFFERED=1
APP_DIR="/usr/lib/recursos-cockpit"
if [ ! -d "$APP_DIR" ]; then
    APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../lib/recursos-cockpit" && pwd)"
fi
exec python3 "$APP_DIR/recursos_app.py" "$@"
EOF
chmod 755 "$PKG_DIR/usr/bin/recursos-cockpit"

# 4. Copiar entrada de escritorio (.desktop) e iconos oficiales multirresolución
cp "$PROJECT_ROOT/desktop_app/recursos-cockpit.desktop" "$PKG_DIR/usr/share/applications/recursos-cockpit.desktop"
chmod 644 "$PKG_DIR/usr/share/applications/recursos-cockpit.desktop"

mkdir -p "$PKG_DIR/usr/share/pixmaps"
cp "$PROJECT_ROOT/desktop_app/assets/recursos-cockpit.png" "$PKG_DIR/usr/share/pixmaps/recursos-cockpit.png"
chmod 644 "$PKG_DIR/usr/share/pixmaps/recursos-cockpit.png"

for S in 16 32 48 64 128 256 512; do
    mkdir -p "$PKG_DIR/usr/share/icons/hicolor/${S}x${S}/apps"
    if [ -f "$PROJECT_ROOT/desktop_app/assets/recursos-cockpit-${S}.png" ]; then
        cp "$PROJECT_ROOT/desktop_app/assets/recursos-cockpit-${S}.png" "$PKG_DIR/usr/share/icons/hicolor/${S}x${S}/apps/recursos-cockpit.png"
    else
        cp "$PROJECT_ROOT/desktop_app/assets/recursos-cockpit.png" "$PKG_DIR/usr/share/icons/hicolor/${S}x${S}/apps/recursos-cockpit.png"
    fi
    chmod 644 "$PKG_DIR/usr/share/icons/hicolor/${S}x${S}/apps/recursos-cockpit.png"
done

cp "$PROJECT_ROOT/desktop_app/assets/recursos-cockpit.svg" "$PKG_DIR/usr/share/icons/hicolor/scalable/apps/recursos-cockpit.svg"
chmod 644 "$PKG_DIR/usr/share/icons/hicolor/scalable/apps/recursos-cockpit.svg"

# Garantizar que el paquete .deb nunca incluya archivos de base de datos ni caches locales que sobrescriban datos al actualizar
find "$PKG_DIR" -type f \( -name "*.db" -o -name "*.db-wal" -o -name "*.db-shm" -o -name "*_dev.json" -o -name "nic_history_2h.json" -o -name "*.vault" -o -name ".env*" -o -name ".auth_secret" -o -name ".admin_master_key" -o -name ".router_credentials.json" -o -name "trusted_devices.json" -o -name "*.key" -o -name "*.pem" \) -delete

# Calcular Installed-Size exacto para compatibilidad con Snap Store / App Center / PackageKit
INSTALLED_SIZE=$(du -sk "$PKG_DIR" | awk '{print $1}')
if ! grep -q "^Installed-Size:" "$PKG_DIR/DEBIAN/control"; then
    sed -i "/^Architecture:/a Installed-Size: $INSTALLED_SIZE" "$PKG_DIR/DEBIAN/control"
else
    sed -i "s/^Installed-Size:.*/Installed-Size: $INSTALLED_SIZE/" "$PKG_DIR/DEBIAN/control"
fi

# 5. Generar paquete .deb con compresión xz (compatible universalmente con snap-store / apt / dpkg)
DEB_OUT="$OUTPUT_DIR/${PKG_NAME}_${VERSION}_${ARCH}.deb"
dpkg-deb -Zxz --build --root-owner-group "$PKG_DIR" "$DEB_OUT"

# 6. Firmar el paquete .deb (_gpgorigin + .deb.asc) y calcular sumas SHA256 firmadas
cd "$OUTPUT_DIR"
if command -v python3 >/dev/null 2>&1 && command -v gpg >/dev/null 2>&1 && [ -f "$SCRIPT_DIR/sign_deb.py" ]; then
    python3 "$SCRIPT_DIR/sign_deb.py" "$DEB_OUT"
fi
SHA_TARGETS=()
for f in ${PKG_NAME}_*_amd64.deb ${PKG_NAME}_*.apk; do
    [ -f "$f" ] && SHA_TARGETS+=("$f")
done
if [ "${#SHA_TARGETS[@]}" -gt 0 ]; then
    sha256sum "${SHA_TARGETS[@]}" > "SHA256SUMS.txt"
fi
if command -v python3 >/dev/null 2>&1 && command -v gpg >/dev/null 2>&1 && [ -f "$SCRIPT_DIR/sign_deb.py" ]; then
    python3 "$SCRIPT_DIR/sign_deb.py" --sha-only "$OUTPUT_DIR/SHA256SUMS.txt"
fi
ln -sf "${PKG_NAME}_${VERSION}_${ARCH}.deb" "${PKG_NAME}.deb"
if [ -f "${DEB_OUT}.asc" ]; then
    ln -sf "${PKG_NAME}_${VERSION}_${ARCH}.deb.asc" "${PKG_NAME}.deb.asc"
fi

rm -rf "$BUILD_DIR"

echo "============================================================"
echo "✅ Paquete generado y firmado exitosamente:"
echo "   -> $DEB_OUT"
echo "   -> $OUTPUT_DIR/${PKG_NAME}.deb (symlink canónico)"
echo "   -> $OUTPUT_DIR/SHA256SUMS.txt"
echo "============================================================"
