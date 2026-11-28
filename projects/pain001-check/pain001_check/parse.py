import xml.etree.ElementTree as ET

from .load import InputError


def escape(value: str) -> str:
    return value[:40].encode("unicode_escape").decode("ascii") + ("..." if len(value) > 40 else "")


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_pain(data: bytes) -> ET.Element:
    if not data:
        raise InputError("input is empty")
    if len(data) > 1048576:
        raise InputError("input is too large")
    # XML parsers also accept UTF-16, where ASCII characters contain NUL bytes.
    declaration_bytes = data.replace(b"\x00", b"")
    if b"<!DOCTYPE" in declaration_bytes or b"<!ENTITY" in declaration_bytes:
        raise InputError("DOCTYPE is not allowed")
    try:
        root = ET.fromstring(data)
        for element in root.iter():
            if local_name(element.tag) == "CstmrCdtTrfInitn":
                return element
    except (ET.ParseError, ValueError, RecursionError):
        raise InputError("not valid XML")
    raise InputError("not a pain.001 file")
