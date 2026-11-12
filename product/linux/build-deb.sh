#!/bin/bash
# Baut das Debian-Paket enaf-server_<VERSION>_all.deb nach dist/ (Ubuntu/Debian, braucht nur dpkg-deb)
#   bash product/linux/build-deb.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
VER=$(tr -d '[:space:]' < product/VERSION)
PKG=enaf-server_${VER}_all
B=$(mktemp -d)/$PKG
mkdir -p "$B/DEBIAN" "$B/opt/enaf" "$B/usr/bin" "$B/lib/systemd/system" "$B/usr/share/doc/enaf-server" dist

sed "s/@VERSION@/$VER/" product/linux/debian/control.in > "$B/DEBIAN/control"
for f in postinst prerm postrm; do install -m 0755 "product/linux/debian/$f" "$B/DEBIAN/$f"; done
install -m 0644 product/stack/docker-compose.yml product/stack/bootstrap.yml "$B/opt/enaf/"
install -m 0755 product/linux/enaf "$B/usr/bin/enaf"
install -m 0644 product/linux/enaf-server.service "$B/lib/systemd/system/enaf-server.service"
install -m 0644 docs/ENAF_Produkt.md "$B/usr/share/doc/enaf-server/README.md"
cat > "$B/usr/share/doc/enaf-server/copyright" <<'EOF'
ENAF-Server - Diplomarbeit ENAF, HTL Rennweg 2026/27.
Enthaelt keine Fremdsoftware; Semaphore UI (MIT-Lizenz) wird zur Laufzeit als Docker-Image
semaphoreui/semaphore geladen (https://github.com/semaphoreui/semaphore).
EOF
# Zeilenenden sicherstellen (Repo kann unter Windows mit CRLF ausgecheckt sein)
find "$B" -type f \( -name '*.yml' -o -name '*.service' -o -name 'enaf' -o -name 'post*' -o -name 'pre*' -o -name control \) \
  -exec sed -i 's/\r$//' {} +

dpkg-deb --root-owner-group --build "$B" "dist/$PKG.deb" >/dev/null
echo "dist/$PKG.deb"
dpkg-deb --info "dist/$PKG.deb" | sed -n '1,12p'
