#!/bin/bash
# Installs or updates PyPAM 2 on a server. Run with sudo; see INSTALL.md.
#   publish.sh               builds the site and publishes it
#   publish.sh certificate   used by certbot, when there is a new certificate
#
# Root only copies files and controls the service. The account "pypam2" does the rest: it downloads and builds, and nginx
# runs as it. So nothing that was downloaded by the build runs as root.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOME2="$(dirname "$HERE")"
BUILD="$HOME2/build"
CONFIG=/etc/pypam2
SITE=/var/www/pypam2

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo." >&2; exit 1; }

if [ "${1:-}" = certificate ]; then
    install -m 600 "$RENEWED_LINEAGE/fullchain.pem" "$RENEWED_LINEAGE/privkey.pem" "$CONFIG/"
    systemctl restart pypam2
    exit
fi

# Everything in the computer is read-only for this command, except the folder of the build.
as_pypam2() {
    systemd-run --quiet --pipe --wait --collect --uid=pypam2 --gid=pypam2 --setenv=HOME="$BUILD" --setenv=PYTHONUNBUFFERED=1 \
        -p WorkingDirectory="$BUILD" -p ReadWritePaths="$BUILD" -p ProtectSystem=strict -p ProtectHome=read-only \
        -p PrivateTmp=yes -p PrivateDevices=yes -p NoNewPrivileges=yes -p CapabilityBoundingSet= -p RestrictNamespaces=yes \
        -p RestrictSUIDSGID=yes -p ProtectKernelTunables=yes -p ProtectControlGroups=yes -p ProtectProc=invisible \
        -p SystemCallFilter=@system-service -p MemoryMax=1G "$@"
}

as_pypam2 rsync -a --delete --exclude=.git --exclude=/pypam/cache --exclude='/pypam/site*' "$HERE" "$HOME2/python-program-visualizer" "$BUILD/"
as_pypam2 python3 "$BUILD/$(basename "$HERE")/build.py"

# Links are not copied: they could lead outside the site.
mkdir -p "$SITE" /var/www/certbot
rsync -rt --no-links --delete --delay-updates --chown=root:root --chmod=D755,F644 "$BUILD/$(basename "$HERE")/site/" "$SITE/"

install -d -m 755 "$CONFIG"
install -m 644 "$HERE/nginx/pypam2.conf" "$CONFIG/nginx.conf"
install -m 644 "$HERE/nginx/pypam2.service" /etc/systemd/system/pypam2.service
if [ ! -f "$CONFIG/privkey.pem" ]; then     # nginx needs one to start; certbot brings the real one
    (umask 077; openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj /CN=temporary -keyout "$CONFIG/privkey.pem" -out "$CONFIG/fullchain.pem" 2> /dev/null)
fi
systemctl daemon-reload
systemctl enable --quiet pypam2
systemctl restart pypam2
sleep 1
systemctl is-active --quiet pypam2 || { echo "The service did not start: sudo journalctl -u pypam2 -n 30" >&2; exit 1; }
echo "Published. PyPAM 2 is active."
