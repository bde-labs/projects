"""Check the structure and values of a film-tag document."""
from decimal import Decimal
import re
from typing import Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET


NUMBER = re.compile(r"[0-9]+(\.[0-9]+)?\Z")
NEGATIVE = re.compile(r"-[0-9]+(\.[0-9]+)?\Z")


def check_document(root: ET.Element) -> Tuple[List[str], int]:
    if root.tag != "file":
        return (["file: root element is <{}>, expected <file>".format(root.tag)], 0)
    containers = [child for child in root if child.tag == "ALL_INSTANCES"]
    if not containers:
        return (["file: missing ALL_INSTANCES"], 0)
    if len(containers) > 1:
        return (["file: more than one ALL_INSTANCES"], 0)
    instances = [child for child in containers[0] if child.tag == "instance"]
    problems: List[str] = []
    seen: Dict[str, int] = {}
    for position, instance in enumerate(instances, 1):
        values: Dict[str, Optional[str]] = {}
        for field in ("ID", "start", "end", "code"):
            children = [child for child in instance if child.tag == field]
            value: Optional[str] = None
            if not children:
                problems.append("instance {}: missing {}".format(position, field))
            elif len(children) > 1:
                problems.append("instance {}: more than one {}".format(position, field))
            else:
                value = (children[0].text or "").strip()
                if not value:
                    problems.append("instance {}: empty {}".format(position, field))
                    value = None
            values[field] = value
        identifier = values["ID"]
        if identifier is not None:
            if identifier in seen:
                problems.append('instance {}: duplicate ID "{}" (first at instance {})'.format(position, identifier, seen[identifier]))
            else:
                seen[identifier] = position
        times: Dict[str, Optional[Decimal]] = {"start": None, "end": None}
        for field in ("start", "end"):
            value = values[field]
            if value is not None:
                if NEGATIVE.fullmatch(value):
                    problems.append("instance {}: {} is negative".format(position, field))
                elif not NUMBER.fullmatch(value):
                    problems.append("instance {}: {} is not a number".format(position, field))
                else:
                    times[field] = Decimal(value)
        start, end = times["start"], times["end"]
        if start is not None and end is not None and start >= end:
            problems.append("instance {}: start is not less than end".format(position))
        labels = [child for child in instance if child.tag == "label"]
        for label_position, label in enumerate(labels, 1):
            for field in ("group", "text"):
                children = [child for child in label if child.tag == field]
                if not children:
                    problems.append("instance {} label {}: missing {}".format(position, label_position, field))
                elif len(children) > 1:
                    problems.append("instance {} label {}: more than one {}".format(position, label_position, field))
    return problems, len(instances)
