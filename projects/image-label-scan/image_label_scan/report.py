from typing import List, Tuple

from image_label_scan.scan import Finding


def render(shape: str, findings: List[Finding]) -> Tuple[str, int]:
    out: List[str] = ["shape: " + shape]
    for item in findings:
        out.append("%s: %s: %s" % (item.where, item.rule, item.detail))
    out.append("summary: %d findings" % len(findings))
    return "\n".join(out) + "\n", 1 if findings else 0
