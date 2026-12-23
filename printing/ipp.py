"""Talking to a network printer without any extra software.

Two ways, because the printers centers actually buy fall into two groups:

* IPP (port 631) — every modern network printer, and what AirPrint uses. The
  document goes as a real print job with a name and a format.
* RAW (port 9100) — the older JetDirect stream that cheap network printers and
  print-server boxes still use. The bytes go straight down the socket.

Both are plain sockets, so a printer that is switched off fails fast with a
readable reason instead of hanging the screen.
"""
from __future__ import annotations

import socket
import struct

TIMEOUT = 8

# IPP tags and operations, from RFC 8010.
OP_PRINT_JOB = 0x0002
OP_GET_ATTRIBUTES = 0x000B
TAG_OPERATION = 0x01
TAG_END = 0x03
TAG_CHARSET = 0x47
TAG_LANGUAGE = 0x48
TAG_URI = 0x45
TAG_NAME = 0x42
TAG_MIME = 0x49

STATUS_TEXT = {
    0x0000: "تم الطبع",
    0x0400: "الطابعة رفضت المستند",
    0x0401: "الطابعة مش بتعرف الصيغة دي",
    0x0402: "الطابعة مش عارفة المستند",
    0x0403: "الطابعة مش ممكن تطبع دلوقتي",
    0x0405: "الطابعة مش موجودة",
    0x0406: "الطابعة مش مسموح لها",
    0x0500: "الطابعة فيها مشكلة",
    0x0501: "الطابعة مش شغالة",
    0x0502: "الطابعة مش جاهزة",
}


class PrintError(Exception):
    """A print that did not happen, with the reason a manager can act on."""


def _attribute(tag, name, value):
    name_bytes = name.encode("utf-8")
    value_bytes = value.encode("utf-8")
    return struct.pack(">BH", tag, len(name_bytes)) + name_bytes + struct.pack(">H", len(value_bytes)) + value_bytes


def ipp_request(uri, title, document, user="center"):
    """The bytes of one Print-Job request carrying a PDF."""
    body = b"".join([
        _attribute(TAG_CHARSET, "attributes-charset", "utf-8"),
        _attribute(TAG_LANGUAGE, "attributes-natural-language", "ar"),
        _attribute(TAG_URI, "printer-uri", uri),
        _attribute(TAG_NAME, "requesting-user-name", user),
        _attribute(TAG_NAME, "job-name", title[:60] or "center"),
        _attribute(TAG_MIME, "document-format", "application/pdf"),
    ])
    header = struct.pack(">BBHI", 0x01, 0x01, OP_PRINT_JOB, 1)
    return header + bytes([TAG_OPERATION]) + body + bytes([TAG_END]) + document


def status_of(response):
    """The status code from an IPP response."""
    if len(response) < 4:
        return None
    return struct.unpack(">H", response[2:4])[0]


def _read_attributes(payload):
    """Every attribute in an IPP response, as name -> list of values."""
    found = {}
    position = 8                      # version (2) + status (2) + request id (4)
    name = ""
    while position < len(payload):
        tag = payload[position]
        position += 1
        if tag == TAG_END:
            break
        if tag < 0x10:                # a delimiter tag: attributes follow
            continue
        if position + 2 > len(payload):
            break
        name_length = struct.unpack(">H", payload[position:position + 2])[0]
        position += 2
        attribute = payload[position:position + name_length].decode("utf-8", "ignore") or name
        position += name_length
        if position + 2 > len(payload):
            break
        value_length = struct.unpack(">H", payload[position:position + 2])[0]
        position += 2
        value = payload[position:position + value_length]
        position += value_length
        name = attribute
        found.setdefault(attribute, []).append(value.decode("utf-8", "ignore"))
    return found


def get_attributes(host, port, path, wanted, timeout=TIMEOUT):
    """Ask the printer what it can do: the answer to Get-Printer-Attributes."""
    uri = "ipp://%s:%d%s" % (host, port, path or "/ipp/print")
    body = b"".join([
        _attribute(TAG_CHARSET, "attributes-charset", "utf-8"),
        _attribute(TAG_LANGUAGE, "attributes-natural-language", "ar"),
        _attribute(TAG_URI, "printer-uri", uri),
        _attribute(TAG_NAME, "requesting-user-name", "center"),
    ]) + b"".join(_attribute(TAG_NAME, "requested-attributes", item) for item in wanted)
    payload = struct.pack(">BBHI", 0x01, 0x01, OP_GET_ATTRIBUTES, 1) + bytes([TAG_OPERATION]) + body + bytes([TAG_END])
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.sendall(
                ("POST %s HTTP/1.1\r\nHost: %s:%d\r\nContent-Type: application/ipp\r\n"
                 "Content-Length: %d\r\nConnection: close\r\n\r\n"
                 % (path or "/ipp/print", host, port, len(payload))).encode("ascii") + payload
            )
            reply = sock.recv(65536)
    except OSError as problem:
        raise PrintError("مش قادر أوصل للطابعة %s:%d (%s)" % (host, port, problem))
    if not reply:
        raise PrintError("الطابعة %s:%d قفلت الاتصال من غير رد" % (host, port))
    return _read_attributes(reply)


def formats_supported(printer, timeout=TIMEOUT):
    """What this printer says it can print. Empty when it will not say."""
    attributes = get_attributes(
        printer.host, printer.port, printer.path, ["document-format-supported"], timeout
    )
    return attributes.get("document-format-supported", [])


def send_ipp(host, port, path, title, document, timeout=TIMEOUT):
    uri = "ipp://%s:%d%s" % (host, port, path or "/ipp/print")
    payload = ipp_request(uri, title, document)
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.sendall(
                ("POST %s HTTP/1.1\r\nHost: %s:%d\r\nContent-Type: application/ipp\r\n"
                 "Content-Length: %d\r\nConnection: close\r\n\r\n"
                 % (path or "/ipp/print", host, port, len(payload))).encode("ascii")
                + payload
            )
            reply = sock.recv(65536)
    except OSError as problem:
        raise PrintError("مش قادر أوصل للطابعة %s:%d (%s)" % (host, port, problem))
    if not reply:
        raise PrintError("الطابعة %s:%d قفلت الاتصال من غير رد" % (host, port))
    code = status_of(reply)
    if code is None:
        raise PrintError("رد الطابعة مش مفهوم")
    if code >= 0x0400:
        raise PrintError(STATUS_TEXT.get(code, "الطابعة رفضت المستند (كود 0x%04x)" % code))
    return True


def send_raw(host, port, title, document, timeout=TIMEOUT):
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.sendall(document)
    except OSError as problem:
        raise PrintError("مش قادر أوصل للطابعة %s:%d (%s)" % (host, port, problem))
    return True


def send(printer, title, document):
    """Send one document to one printer. Raises PrintError with a real reason.

    An IPP printer is asked what it accepts before anything is sent: a printer
    that does not take PDF must say so here rather than swallow the job.
    """
    if not document:
        raise PrintError("مفيش مستند للطبع")
    if printer.protocol == printer.PROTOCOL_RAW:
        return send_raw(printer.host, printer.port, title, document)
    try:
        formats = formats_supported(printer)
    except PrintError:
        formats = []                  # it did not answer; try the job anyway
    if formats and "application/pdf" not in formats:
        readable = ", ".join(item for item in formats[:6] if item) or "غير معروف"
        raise PrintError(
            "الطابعة دي مش بتقبل PDF. اللي بتقبله: %s. استخدم طابعة بتدعم PDF أو اضبط الطابعة على وضع IPP/PDF."
            % readable
        )
    return send_ipp(printer.host, printer.port, printer.path, title, document)
