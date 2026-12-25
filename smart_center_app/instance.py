"""What belongs to this one install: its own secret key.

Every install signs its sessions and CSRF tokens with a key of its own, made
the first time it runs and kept in a file next to the program. The repository is
public, so the key written in the code is a placeholder that anyone can read: it
is never used to sign anything a browser or a phone depends on.
"""
import os
import secrets
from pathlib import Path

# The key printed in this public repository. It is here only so a developer can
# start the program on his own machine; serving anything with it is refused.
PUBLISHED_DEV_KEY = "dev-only-insecure-key-change-before-deploying"

KEY_FILE_NAME = "instance_secret.key"


def key_path(base_dir, override=None):
    """Where this install keeps its key: next to the program, or where he says."""
    chosen = override or os.environ.get("SM_KEY_FILE") or ""
    if chosen:
        return Path(chosen)
    return Path(base_dir) / KEY_FILE_NAME


def read_key(path):
    try:
        text = Path(path).read_text(encoding="utf-8").strip()
    except (FileNotFoundError, OSError):
        return ""
    return text


def write_key(path):
    """Make this install's key and keep it, readable by its owner only."""
    path = Path(path)
    key = secrets.token_urlsafe(50)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(key + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:  # pragma: no cover - Windows without POSIX modes
        pass
    return key


def secret_key(base_dir, override=None):
    """The key this install signs with: his own, from the file, never the published one.

    ``SM_SECRET_KEY`` wins when it is set (a server that keeps its key in the
    environment); otherwise the key file is read, and made on the first run.
    """
    from_env = os.environ.get("SM_SECRET_KEY", "").strip()
    if from_env:
        return from_env
    path = key_path(base_dir, override)
    return read_key(path) or write_key(path)


def refused(key):
    """Whether a key must not be used to serve anyone."""
    return not str(key or "").strip() or str(key).strip() == PUBLISHED_DEV_KEY
