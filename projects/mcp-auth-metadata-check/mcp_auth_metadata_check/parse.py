import json
from typing import Any, Callable, Dict, Optional, TextIO


class BundleError(Exception):
    """The saved bundle is invalid."""


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as source:
        return source.read(1048577)


def read_input(path: str, stdin: TextIO, read_bytes: Optional[Callable[[str], bytes]] = None) -> str:
    if path == "-":
        text = stdin.read()
        try:
            if len(text.encode("utf-8")) > 1048576:
                raise BundleError("input is too large")
        except UnicodeEncodeError:
            raise BundleError("input is not UTF-8") from None
        return text
    data = (read_bytes or _read_bytes)(path)
    if len(data) > 1048576:
        raise BundleError("input is too large")
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise BundleError("input is not UTF-8") from None


def _reject_constant(value: str) -> None:
    raise ValueError("invalid constant")


def parse_bundle(text: str) -> Dict[str, Any]:
    try:
        bundle = json.loads(text, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError, RecursionError):
        raise BundleError("invalid JSON") from None
    if not isinstance(bundle, dict) or not isinstance(bundle.get("mcp_server_url"), str):
        raise BundleError("invalid bundle shape")
    pr = bundle.get("protected_resource")
    if not isinstance(pr, dict) or not isinstance(pr.get("document"), dict):
        raise BundleError("invalid bundle shape")
    entries = bundle.get("authorization_servers")
    if not isinstance(entries, list):
        raise BundleError("invalid bundle shape")
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("issuer_used"), str) or not isinstance(entry.get("document"), dict):
            raise BundleError("invalid bundle shape")
    return bundle
