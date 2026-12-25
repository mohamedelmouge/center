"""Refuse to serve the network with the key that is printed in this repository.

The local launchers are meant to stay on this machine, where the placeholder key
in the code costs nothing. The moment someone starts the server on the network -
`runserver 0.0.0.0:8000` - that key would sign sessions any device on the wifi
could forge, so it is a startup error instead of a quiet mistake. The network
launchers avoid it by running `smart_center_app.settings.lan`, which makes its
own key.
"""
import sys

from django.conf import settings
from django.core import checks

from smart_center_app import instance

LOOPBACK = {"127.0.0.1", "localhost", "::1", "[::1]", ""}


def runserver_address(argv):
    """The address `runserver` was asked to bind, or None when it is not running."""
    if "runserver" not in argv:
        return None
    index = argv.index("runserver")
    for item in argv[index + 1:]:
        if not item.startswith("-"):
            return item
    return "127.0.0.1:8000"


def check_network_with_public_key(app_configs=None, **kwargs):
    address = runserver_address(sys.argv)
    if address is None:
        return []
    host = address.rsplit(":", 1)[0] if ":" in address else address
    if host in LOOPBACK:
        return []
    if not instance.refused(settings.SECRET_KEY):
        return []
    return [
        checks.Error(
            "السيرفر بيتفتح على الشبكة بمفتاح التشفير اللي في الكود، وأي جهاز على الواي فاي "
            "يقدر يزوّر جلسة. شغّل run_lan_windows.bat أو run_lan.sh، أو حط مفتاحك في "
            "SM_SECRET_KEY.",
            id="center.E001",
        )
    ]
