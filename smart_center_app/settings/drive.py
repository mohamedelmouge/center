"""Google Drive: the one place the program is allowed to upload to.

A center's logo is kept on Drive so the phones and the website read one link
instead of a file on this machine. The server needs its own key to do that, and
the key is never written in the code: it comes from the machine's environment,
or from a file the owner drops next to the program. Nothing here is hard-coded,
so a laptop, a server and a test run can each point at a different account.
"""
import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# The file the owner drops next to the program when he does not set SM_DRIVE_CREDENTIALS.
DEFAULT_DRIVE_KEY_FILE = BASE_DIR / "drive-service-account.json"

CENTER_DRIVE = {
    # Path to the service account's JSON key, or the JSON itself, or empty.
    "credentials": os.environ.get("SM_DRIVE_CREDENTIALS", ""),
    # The Drive folder shared with the service account's email.
    "folder_id": os.environ.get("SM_DRIVE_FOLDER_ID", ""),
    # A logo has to be readable by whoever draws the screen: anyone with the link.
    "share": os.environ.get("SM_DRIVE_SHARE", "1") != "0",
    # Seconds to wait on Drive before giving up and keeping the file on the server.
    "timeout": int(os.environ.get("SM_DRIVE_TIMEOUT", "30") or 30),
}
