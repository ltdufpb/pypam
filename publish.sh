#!/bin/bash
# Builds PyPAM 2 on a server and publishes it. Run as root; see INSTALL.md.
#
# Only the account "pypam2", which has no password and no privileges, runs the build and downloads files.
# Root only copies the result, so nothing that was downloaded ever runs as root.
set -euo pipefail

ACCOUNT=pypam2
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VISUALIZER="$(dirname "$HERE")/python-program-visualizer"
WORK="/var/lib/$ACCOUNT"
PUBLISHED=/var/www/pypam2

[ "$(id -u)" -eq 0 ] || { echo "Run as root." >&2; exit 1; }
[ -d "$VISUALIZER" ] || { echo "Missing $VISUALIZER: see INSTALL.md." >&2; exit 1; }

as_account() { runuser -u "$ACCOUNT" -- env -i HOME="$WORK" PATH=/usr/bin:/bin LANG=C.UTF-8 "$@"; }

as_account mkdir -p "$WORK/pypam" "$WORK/python-program-visualizer"
as_account rsync -a --delete --exclude=/.git --exclude=/cert.conf --exclude=/cache --exclude='/site*' "$HERE/" "$WORK/pypam/"
as_account rsync -a --delete --exclude=/.git "$VISUALIZER/" "$WORK/python-program-visualizer/"
as_account python3 "$WORK/pypam/build.py"

# Links are not copied: they could lead outside the site.
mkdir -p "$PUBLISHED"
rsync -rt --no-links --delete --delay-updates --chown=root:root --chmod=D755,F644 "$WORK/pypam/site/" "$PUBLISHED/"
echo "Published in $PUBLISHED"
