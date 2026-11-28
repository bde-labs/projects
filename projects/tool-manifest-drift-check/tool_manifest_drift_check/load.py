import json
from typing import Any, Callable, Dict, List, Optional, Tuple


class InputError(Exception):
    pass


def read_text(path: str, read_bytes: Optional[Callable[[str, int], bytes]] = None) -> str:
    def default_read(file_path: str, limit: int) -> bytes:
        with open(file_path, 'rb') as source:
            return source.read(limit)

    try:
        data = (read_bytes or default_read)(path, 4194305)
    except OSError:
        raise InputError('cannot read file')
    if len(data) > 4194304:
        raise InputError('file is too large')
    if data.startswith(b'\xef\xbb\xbf'):
        data = data[3:]
    try:
        return data.decode('utf-8')
    except UnicodeDecodeError:
        raise InputError('file is not valid UTF-8')


def load_snapshot(text: str, label: str) -> List[Dict[str, Any]]:
    def pairs(items: List[Tuple[str, Any]]) -> Dict[str, Any]:
        result = {}  # type: Dict[str, Any]
        for key, value in items:
            if key in result:
                raise InputError(label + ' duplicate JSON key')
            result[key] = value
        return result

    def reject_constant(value: str) -> None:
        raise ValueError(value)

    try:
        data = json.loads(text, object_pairs_hook=pairs, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        raise InputError(label + ' not valid JSON')
    if not isinstance(data, dict) or not isinstance(data.get('tools'), list):
        raise InputError(label + ' not a tools/list result')
    for i, tool in enumerate(data['tools'], 1):
        if not isinstance(tool, dict):
            raise InputError(f'{label} tool {i} is not an object')
        if 'annotations' in tool:
            annotations = tool['annotations']
            if not isinstance(annotations, dict):
                raise InputError(f'{label} tool {i}: annotations is not an object')
            for hint in ('readOnlyHint', 'destructiveHint', 'idempotentHint', 'openWorldHint'):
                if hint in annotations and not isinstance(annotations[hint], bool):
                    raise InputError(f'{label} tool {i}: invalid hint value')
    return data['tools']
