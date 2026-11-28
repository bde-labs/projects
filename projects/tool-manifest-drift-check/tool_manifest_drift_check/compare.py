import json
import re
from typing import Any, Dict, List, NamedTuple, Tuple


class Result(NamedTuple):
    findings: List[str]
    warnings: List[str]


HINTS = (('readOnlyHint', False), ('destructiveHint', True),
         ('idempotentHint', False), ('openWorldHint', True))
FIELDS = ('title', 'description', 'inputSchema', 'outputSchema')


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def index(tools: List[Dict[str, Any]], label: str) -> Tuple[List[str], List[str], Dict[str, Dict[str, Any]], set]:
    bad = []  # type: List[str]
    names = {}  # type: Dict[str, List[Dict[str, Any]]]
    for i, tool in enumerate(tools, 1):
        name = tool.get('name')
        if not isinstance(name, str) or not re.match(r'^[A-Za-z0-9_.-]{1,128}\Z', name):
            bad.append(f'bad-name: {label} tool {i}')
        else:
            names.setdefault(name, []).append(tool)
    duplicates = [f'duplicate-name: {label} {name}' for name in sorted(names) if len(names[name]) > 1]
    good = {name: entries[0] for name, entries in names.items() if len(entries) == 1}
    return bad, duplicates, good, set(names)


def compare(pinned: List[Dict[str, Any]], current: List[Dict[str, Any]], strict: bool) -> Result:
    pb, pd, pg, pk = index(pinned, 'pinned')
    cb, cd, cg, ck = index(current, 'current')
    findings = pb + cb + pd + cd
    findings += ['removed: ' + name for name in sorted(pg.keys() - ck)]
    findings += ['added: ' + name for name in sorted(cg.keys() - pk)]
    changed = []  # type: List[str]
    annotations = []  # type: List[str]
    for name in sorted(pg.keys() & cg.keys()):
        old, new = pg[name], cg[name]
        fields = [field for field in FIELDS if (field in old) != (field in new) or
                  (field in old and field in new and canonical(old[field]) != canonical(new[field]))]
        excluded = set(FIELDS) | {'name', 'annotations'}
        if canonical({k: v for k, v in old.items() if k not in excluded}) != canonical({k: v for k, v in new.items() if k not in excluded}):
            fields.append('other')
        if fields:
            changed.append(f"changed: {name} fields={','.join(fields)}")
        oa, na = old.get('annotations', {}), new.get('annotations', {})
        for hint, default in HINTS:
            a, b = oa.get(hint, default), na.get(hint, default)
            if a != b:
                annotations.append(f'annotation-changed: {name} {hint}: {str(a).lower()} -> {str(b).lower()}')
        hint_names = {hint for hint, _ in HINTS}
        if canonical({k: v for k, v in oa.items() if k not in hint_names}) != canonical({k: v for k, v in na.items() if k not in hint_names}):
            annotations.append(f'annotation-changed: {name} other annotations changed')
    findings += changed + annotations
    warnings = []  # type: List[str]
    for name in sorted(cg):
        schema = cg[name].get('inputSchema')
        if isinstance(schema, dict) and schema.get('type') == 'object' and schema.get('additionalProperties') is not False:
            if strict:
                findings.append('open-schema: ' + name)
            else:
                warnings.append('warning: open-schema: ' + name)
    return Result(findings, warnings)
