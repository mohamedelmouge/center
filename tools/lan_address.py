"""Print the address a phone should use to reach this computer.

Called by run_lan_windows.bat, so the line the manager copies is the address
that was actually detected, never a constant written in the file.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smart_center_app import lan_address  # noqa: E402


def main():
    print(lan_address.best())
    return 0


if __name__ == "__main__":
    sys.exit(main())
