from typing import Dict, List, NamedTuple
from .clips import Clip
from .frames import to_frames


class Finding(NamedTuple):
    row: int
    clip: str
    column: str
    rule: str
    detail: str


class Report(NamedTuple):
    lines: List[str]
    finding_count: int


def analyze(clips: List[Clip], rate: str) -> Report:
    lines = []  # type: List[str]
    first = {}  # type: Dict[str, int]
    count = 0
    for clip in clips:
        start, end = to_frames(clip.start, rate), to_frames(clip.end, rate)
        for column, cell in (("start", start), ("end", end)):
            if cell.separator is not None and cell.separator not in first:
                first[cell.separator] = clip.row
            for rule, detail in cell.findings:
                lines.append("row {}: {}: {}: {}: {}".format(clip.row, clip.clip, column, rule, detail))
                count += 1
        if start.frame is not None and end.frame is not None:
            if end.frame <= start.frame:
                lines.append("row {}: {}: end: end-not-after-start: end frame {} is not after start frame {}".format(clip.row, clip.clip, end.frame, start.frame))
                count += 1
            else:
                lines.append("row {}: {}: frames: {} {} {}".format(clip.row, clip.clip, start.frame, end.frame, end.frame - start.frame))
    if ":" in first and ";" in first:
        lines.append("file: mixed-separators: first ':' timecode on row {}, first ';' timecode on row {}".format(first[":"], first[";"]))
        count += 1
    return Report(lines, count)
