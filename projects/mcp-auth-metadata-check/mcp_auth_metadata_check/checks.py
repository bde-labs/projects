from typing import Any, Dict, List, NamedTuple, Tuple
from urllib.parse import urlsplit


class Finding(NamedTuple):
    check_id: str
    detail: str


def _url_status(value: Any) -> Tuple[bool, bool]:
    if not isinstance(value, str):
        return False, False
    try:
        parts = urlsplit(value)
        host = parts.hostname
        return parts.scheme == "https" and bool(host), parts.scheme == "http" and host in ("localhost", "127.0.0.1")
    except ValueError:
        return False, False


def check_bundle(bundle: Dict[str, Any]) -> List[Finding]:
    findings = []  # type: List[Finding]
    pr = bundle["protected_resource"]["document"]
    entries = bundle["authorization_servers"]
    resource = pr.get("resource")
    if not isinstance(resource, str) or resource != bundle["mcp_server_url"]:
        findings.append(Finding("resource-mismatch", "protected_resource.document.resource is missing or is not identical to mcp_server_url (RFC 9728 section 3.3)"))
    listed = pr.get("authorization_servers")
    if not isinstance(listed, list):
        listed = []
    for i, entry in enumerate(entries):
        issuer = entry["document"].get("issuer")
        if not isinstance(issuer, str) or issuer != entry["issuer_used"]:
            findings.append(Finding("issuer-mismatch", "authorization_servers[{}].document.issuer is missing or is not identical to issuer_used (RFC 8414 section 3.3)".format(i)))
        if not any(isinstance(item, str) and item == entry["issuer_used"] for item in listed):
            findings.append(Finding("issuer-mismatch", "authorization_servers[{}].issuer_used is not listed in protected_resource.document.authorization_servers (RFC 9728)".format(i)))
    for i, entry in enumerate(entries):
        methods = entry["document"].get("code_challenge_methods_supported")
        if not isinstance(methods, list) or not any(isinstance(item, str) and item == "S256" for item in methods):
            findings.append(Finding("pkce-missing", "authorization_servers[{}].document.code_challenge_methods_supported is missing or does not contain S256".format(i)))
    fields = [("mcp_server_url", bundle["mcp_server_url"])]
    for i, entry in enumerate(entries):
        doc = entry["document"]
        for key in ("issuer", "authorization_endpoint", "token_endpoint", "registration_endpoint", "jwks_uri"):
            if key in doc:
                fields.append(("authorization_servers[{}].document.{}".format(i, key), doc[key]))
    for name, value in fields:
        secure, loopback = _url_status(value)
        if not secure:
            findings.append(Finding("insecure-endpoint", name + " is not an https URL" + (" (loopback)" if loopback else "")))
    return findings
