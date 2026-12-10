#!/bin/bash
# Crea CoriTailor.app e l'installer CoriTailor-<nome>.pkg per l'architettura del Mac su cui gira.
# Uso:  packaging/build_mac.sh            (in locale)   oppure dalla compilazione GitHub.
set -euo pipefail
cd "$(dirname "$0")/.."
ARCH="$(uname -m)"                         # arm64 | x86_64
LABEL="${1:-$([ "$ARCH" = arm64 ] && echo AppleSilicon || echo Intel)}"
VERSION="$(python3 -c 'import coritailor;print(coritailor.__version__)')"
echo "== CoriTailor $VERSION per $ARCH ($LABEL)"

# 1) uv incluso nell'app: il motore IA si installa senza Python di sistema
UVARCH="$([ "$ARCH" = arm64 ] && echo aarch64 || echo x86_64)"
rm -rf build_assets && mkdir -p build_assets/bin
curl -fsSL "https://github.com/astral-sh/uv/releases/latest/download/uv-${UVARCH}-apple-darwin.tar.gz" \
  | tar -xz -C build_assets
cp build_assets/uv-*/uv build_assets/bin/uv && chmod 755 build_assets/bin/uv
build_assets/bin/uv --version

# 2) l'app
rm -rf build dist
python3 -m PyInstaller --noconfirm --clean CoriTailor.spec
APP=dist/CoriTailor.app
codesign --force --deep --sign - "$APP"          # firma "ad hoc" (gratuita)
codesign --verify --deep --strict "$APP"
du -sh "$APP"

# 3) l'installer .pkg (installa in /Applicazioni, non si sposta altrove)
rm -rf pkgroot pkgout && mkdir -p pkgroot/Applications pkgout
ditto "$APP" pkgroot/Applications/CoriTailor.app
pkgbuild --analyze --root pkgroot pkgout/component.plist
plutil -replace 0.BundleIsRelocatable -bool NO pkgout/component.plist
pkgbuild --root pkgroot --component-plist pkgout/component.plist --install-location / \
  --identifier com.coritailor.app --version "$VERSION" pkgout/CoriTailor-component.pkg
sed -e "s/@VERSION@/$VERSION/g" -e "s/@ARCH@/$ARCH/g" packaging/distribution.xml > pkgout/distribution.xml
mkdir -p release
productbuild --distribution pkgout/distribution.xml --resources packaging/resources \
  --package-path pkgout "release/CoriTailor-$LABEL.pkg"
# alternativa senza installer: l'app zippata
ditto -c -k --keepParent "$APP" "release/CoriTailor-$LABEL.zip"
ls -lh release
