#!/bin/bash
# Builds the two images that run the students' programs: a light one, for the standard library,
# and a heavy one, with the packages of sandbox/requirements.txt. Do not run it as root.
#
# Usage: ./build-images.sh [light|heavy]
#
# An image in use is replaced only when the new one passes the checks.

set -euo pipefail
cd "$(dirname "$0")/sandbox"
which="${1:-both}"

if [ "$(podman info --format '{{.Host.Security.Rootless}}')" != true ]; then
    echo "Podman must run without root: use the account that runs PyPAM." >&2
    exit 1
fi

replace() {  # the checked image becomes the one in use, and the old one is deleted
    local old
    old="$(podman image inspect --format '{{.Id}}' "localhost/pypam-$1:latest" 2>/dev/null || true)"
    podman tag "localhost/pypam-$1:new" "localhost/pypam-$1:latest"
    podman untag "localhost/pypam-$1:new" "localhost/pypam-$1:new"
    if [ -n "$old" ] && [ "$old" != "$(podman image inspect --format '{{.Id}}' "localhost/pypam-$1:latest")" ]; then
        podman rmi "$old" > /dev/null 2>&1 || echo "The previous $1 image is still in use; later, run: podman image prune"
    fi
}

LIMITS=(--rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges)

if [ "$which" != heavy ]; then
    podman build --tag localhost/pypam-light:new --file Containerfile.light .
    podman run "${LIMITS[@]}" --memory 32m localhost/pypam-light:new \
        python3 -c "import os, socket, json, sqlite3; assert not os.path.exists('/bin/sh')"
    replace light
fi

if [ "$which" != light ]; then
    podman build --tag localhost/pypam-heavy:new --file Containerfile.heavy .
    podman run "${LIMITS[@]}" --tmpfs /tmp:size=32m --workdir /tmp --env MPLCONFIGDIR=/tmp --env OPENBLAS_NUM_THREADS=1 \
        --volume "$PWD:/check:ro" localhost/pypam-heavy:new python3 -B /check/check-heavy.py > heavy-modules.new
    mv heavy-modules.new heavy-modules.txt
    replace heavy
fi

podman images --filter reference='localhost/pypam-*'
