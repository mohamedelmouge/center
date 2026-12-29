"""Which address a phone should use to reach this computer on the Wi-Fi.

A Windows machine with WSL, Hyper-V, VirtualBox or Docker installed has several
IPv4 addresses, and the virtual ones (172.18.128.1 and friends) are printed in
the same list as the real one but are not reachable from a phone. The order here
is the order a person would use: a home router address first (192.168.x), then a
10.x network, then the private 172.16-31 range that virtual adapters also use.
"""
from __future__ import annotations

import socket

# What a virtual adapter looks like: it is not on the Wi-Fi the phone is on.
SKIP_PREFIXES = ("127.", "169.254.", "0.")


def _usable(address):
    address = str(address or "").strip()
    if not address or address in ("0.0.0.0", "::1"):
        return False
    return not any(address.startswith(prefix) for prefix in SKIP_PREFIXES)


def _rank(address):
    """Lower is better. A home router address beats a 10.x network, which beats 172.16-31."""
    if address.startswith("192.168."):
        return 0
    if address.startswith("10."):
        return 1
    if address.startswith("172."):
        parts = address.split(".")
        try:
            second = int(parts[1])
        except (IndexError, ValueError):
            return 9
        if 16 <= second <= 31:
            return 2
        return 9
    return 3


def choose(addresses):
    """The address to tell a phone, or "" when there is nothing usable."""
    usable = [str(address).strip() for address in addresses if _usable(address)]
    if not usable:
        return ""
    return sorted(usable, key=lambda address: (_rank(address), usable.index(address)))[0]


def own_addresses():
    """This machine's IPv4 addresses, without sending a packet anywhere."""
    found = []
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("192.0.2.1", 9))  # TEST-NET-1: nothing leaves the box
            found.append(probe.getsockname()[0])
        finally:
            probe.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.append(info[4][0])
    except OSError:
        pass
    seen = []
    for address in found:
        if address not in seen:
            seen.append(address)
    return seen


def best():
    """The one address to print for the phone, or "" when none was found."""
    return choose(own_addresses())
