"""Read and safely parse XML input."""
import re
from typing import BinaryIO
import xml.etree.ElementTree as ET


class InputError(Exception):
    """An input cannot be read or parsed."""


def read_document(path: str, stdin: BinaryIO) -> ET.Element:
    try:
        if path == "-":
            data = stdin.read()
        else:
            with open(path, "rb") as source:
                data = source.read()
    except OSError:
        raise InputError("cannot read " + path)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("input is not valid UTF-8")
    if text.startswith("\ufeff"):
        text = text[1:]
    if not text.strip():
        raise InputError("empty input")
    declaration = re.match(r'''<\?xml[^>]*?encoding[ \t\r\n]*=[ \t\r\n]*["']([A-Za-z0-9._-]+)["']''', text)
    if declaration and declaration.group(1).lower() not in ("utf-8", "utf8"):
        raise InputError("only UTF-8 input is supported")
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise InputError("DOCTYPE and entity declarations are not allowed")
    try:
        return ET.fromstring(text)
    except ET.ParseError as error:
        raise InputError("malformed XML: " + str(error))
