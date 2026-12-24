"""Settings and limits. Those read from the environment can be changed without editing this file."""

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SANDBOX = ROOT / "sandbox"
WEB = Path(__file__).resolve().parent / "web"

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", 8000))
# "true" behind an HTTPS proxy such as nginx: cookies are then sent only over HTTPS.
HTTPS_ENABLED = os.getenv("HTTPS_ENABLED", "false").lower() == "true"
# Signs the session cookies. When it is not set, a restart ends every session.
SECRET_KEY = os.getenv("SESSION_SECRET") or secrets.token_hex(32)

# Folder with the credential files.
DATA = Path(os.getenv("PYPAM_DATA", ROOT))
STUDENTS_FILE = DATA / "students.txt"  # username:password_hash
ADMIN_FILE = DATA / "admin.txt"  # username:password_hash

# Socket of the rootless Podman of the user that runs PyPAM.
PODMAN_SOCKET = os.getenv(
    "PODMAN_SOCKET",
    os.path.join(os.getenv("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "podman/podman.sock"),
)


@dataclass(frozen=True)
class Image:
    """An image and the limits of the containers created from it."""

    name: str
    run_memory: str
    replay_memory: str
    cpus: float
    processes: int
    scratch: str  # temporary folder, which counts as memory


LIGHT = Image("localhost/pypam-light:latest", run_memory="32m", replay_memory="64m", cpus=0.2, processes=15, scratch="10m")
HEAVY = Image("localhost/pypam-heavy:latest", run_memory="256m", replay_memory="256m", cpus=0.5, processes=64, scratch="32m")
# Names that programs can import only in the heavy image. Written by build-images.sh.
HEAVY_MODULES = SANDBOX / "heavy-modules.txt"

# Students running or replaying programs at the same time.
MAX_CONCURRENT_USERS = int(os.getenv("MAX_CONCURRENT_USERS", 10))
# Seconds a program can run. It includes the time that the student takes to type.
EXECUTION_TIMEOUT = int(os.getenv("EXECUTION_TIMEOUT", 300))
REPLAY_TIMEOUT = int(os.getenv("REPLAY_TIMEOUT", 90))
REPLAY_STEPS = int(os.getenv("REPLAY_STEPS", 1500))
# In a replay, pictures follow every step up to this number, and then are taken at intervals.
REPLAY_PICTURES = int(os.getenv("REPLAY_PICTURES", 300))
MAX_REPLAY_BYTES = 16 * 2**20

# Seconds between two pictures of a drawing while the program runs.
PICTURE_INTERVAL = float(os.getenv("PICTURE_INTERVAL", 0.2))
MAX_PICTURES = 300
MAX_PICTURE_BYTES = 4 * 2**20

# Files of the student, sent with each run or saved by the program.
MAX_FILES = 100
MAX_FILES_BYTES = 5 * 2**20
# What the browser can send in one request: the files in base64 and the rest.
MAX_REQUEST_BYTES = 20 * 2**20

# Wrong passwords accepted from an address, and seconds to wait after them.
MAX_FAILED_ATTEMPTS = int(os.getenv("MAX_FAILED_ATTEMPTS", 5))
BRUTE_FORCE_COOLDOWN = int(os.getenv("BRUTE_FORCE_COOLDOWN", 600))
