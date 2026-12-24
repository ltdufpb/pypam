"""Passwords, credential files and protection against repeated logins."""

from argon2 import PasswordHasher
from cachetools import TTLCache

from . import config

hasher = PasswordHasher()

# Wrong passwords of each address. Entries disappear after the cooldown, and the
# maximum size keeps forged addresses from filling the memory.
failed_logins = TTLCache(maxsize=1000, ttl=config.BRUTE_FORCE_COOLDOWN)


def verify_password(password, hashed):
    """Only Argon2 hashes are accepted, never plain text."""
    try:
        return hashed.startswith("$argon2") and hasher.verify(hashed, password)
    except Exception:
        return False


def get_password_hash(password):
    return hasher.hash(password)


def can_attempt(ip):
    return failed_logins.get(ip, 0) < config.MAX_FAILED_ATTEMPTS


def record_failure(ip):
    failed_logins[ip] = failed_logins.get(ip, 0) + 1


def read_credentials(path):
    """Lines of a file as {username: password_hash}."""
    if not path.exists():
        return {}
    users = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and ":" in line:
            username, hashed = line.split(":", 1)
            users[username.strip()] = hashed.strip()
    return users


def get_students():
    return read_credentials(config.STUDENTS_FILE)


def save_students(users):
    """Written apart and then renamed, so that a login never sees half a file."""
    new = config.STUDENTS_FILE.with_suffix(".new")
    new.touch(mode=0o600)
    new.write_text("".join(f"{name}:{hashed}\n" for name, hashed in users.items()), encoding="utf-8")
    new.replace(config.STUDENTS_FILE)


def get_admins():
    return read_credentials(config.ADMIN_FILE)
