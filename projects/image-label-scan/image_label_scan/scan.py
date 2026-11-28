import json
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

from image_label_scan.load import InputError

CHECKPOINT_KEY = "io.podman.annotations.checkpoint.runtime.name"
AUTOUPDATE_KEYS = ("io.containers.autoupdate", "io.containers.autoupdate.authfile", "PODMAN_SYSTEMD_UNIT")
COMPOSE_KEYS = ("com.docker.compose.file", "com.docker.compose.envfile")


class Finding(NamedTuple):
    where: str
    rule: str
    detail: str


class MapRef(NamedTuple):
    where: str
    kind: str
    data: Dict[str, str]


def show(text: str) -> str:
    cleaned = "".join(ch if " " <= ch <= "~" else "?" for ch in text)
    return cleaned if len(cleaned) <= 40 else cleaned[:40] + "..."


def unrecognized(reason: str) -> InputError:
    return InputError("unrecognized-input: " + reason)


def no_duplicates(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise unrecognized("duplicate key")
        result[key] = value
    return result


def no_constant(name: str) -> Any:
    raise unrecognized("invalid JSON")


def parse_json(text: str) -> Any:
    try:
        return json.loads(text, object_pairs_hook=no_duplicates, parse_constant=no_constant)
    except InputError:
        raise
    except (ValueError, RecursionError):
        raise unrecognized("invalid JSON")


def get_map(parent: Dict[str, Any], key: str, where: str, kind: str, out: List[MapRef]) -> None:
    if key not in parent or parent[key] is None:
        return
    value = parent[key]
    if not isinstance(value, dict):
        raise unrecognized("not an object at " + where)
    for item in value.values():
        if not isinstance(item, str):
            raise unrecognized("non-string value at " + where)
    out.append(MapRef(where, kind, value))


def get_object(parent: Dict[str, Any], key: str, where: str, required: bool) -> Optional[Dict[str, Any]]:
    if key not in parent or parent[key] is None:
        if required:
            raise unrecognized("unknown shape")
        return None
    value = parent[key]
    if not isinstance(value, dict):
        raise unrecognized("not an object at " + where)
    return value


def get_list(parent: Dict[str, Any], key: str, where: str) -> List[Dict[str, Any]]:
    value = parent[key]
    if not isinstance(value, list):
        raise unrecognized("not a list at " + where)
    for item in value:
        if not isinstance(item, dict):
            raise unrecognized("not an object at " + where)
    return value


def collect(data: Any) -> Tuple[str, List[MapRef]]:
    maps: List[MapRef] = []
    if isinstance(data, list):
        if len(data) == 0:
            raise unrecognized("unknown shape")
        for index, item in enumerate(data):
            if not isinstance(item, dict) or not isinstance(item.get("Config"), dict):
                raise unrecognized("unknown shape")
        for index, item in enumerate(data):
            prefix = "[%d]" % index
            get_map(item["Config"], "Labels", prefix + ".Config.Labels", "label", maps)
            get_map(item, "Annotations", prefix + ".Annotations", "annotation", maps)
        return "inspect-array", maps
    if not isinstance(data, dict):
        raise unrecognized("unknown shape")
    if "manifests" in data and "layers" not in data:
        entries = get_list(data, "manifests", "manifests")
        get_map(data, "annotations", "annotations", "annotation", maps)
        for index, entry in enumerate(entries):
            get_map(entry, "annotations", "manifests[%d].annotations" % index, "annotation", maps)
        return "oci-index", maps
    if "layers" in data and "manifests" not in data:
        entries = get_list(data, "layers", "layers")
        get_map(data, "annotations", "annotations", "annotation", maps)
        config = get_object(data, "config", "config", False)
        if config is not None:
            get_map(config, "annotations", "config.annotations", "annotation", maps)
        for index, entry in enumerate(entries):
            get_map(entry, "annotations", "layers[%d].annotations" % index, "annotation", maps)
        return "oci-manifest", maps
    if "config" in data and "layers" not in data and "manifests" not in data:
        config = get_object(data, "config", "config", True)
        assert config is not None
        get_map(config, "Labels", "config.Labels", "label", maps)
        return "oci-config", maps
    raise unrecognized("unknown shape")


def bad_compose_value(value: str) -> bool:
    return value in ("", ".", "..") or "/" in value or "\\" in value or "\x00" in value


def find(maps: List[MapRef]) -> List[Finding]:
    findings: List[Finding] = []
    for ref in maps:
        for key, value in ref.data.items():
            if key == CHECKPOINT_KEY:
                findings.append(Finding(ref.where, "checkpoint-annotation", "key %s (value %s)" % (key, show(value))))
            elif key in AUTOUPDATE_KEYS:
                findings.append(Finding(ref.where, "autoupdate-label", "key %s (value %s)" % (key, show(value))))
            elif key in COMPOSE_KEYS and ref.kind == "annotation" and bad_compose_value(value):
                findings.append(Finding(ref.where, "compose-file-annotation", "key %s (value %s)" % (key, show(value))))
    return findings


def scan_text(text: str) -> Tuple[str, List[Finding]]:
    shape, maps = collect(parse_json(text))
    return shape, find(maps)
