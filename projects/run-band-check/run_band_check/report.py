from typing import Dict, List, Tuple
from .analyze import TaskResult


def percent(a: int, b: int) -> str:
    if b == 0:
        return "n/a"
    x = (a * 2000 + b) // (2 * b)
    return "%d.%d%%" % (x // 10, x % 10)


def render(results: List[TaskResult]) -> Tuple[str, int]:
    verdicts = ("stable-pass", "stable-fail", "varied", "insufficient-runs", "mixed-config")
    counts = {verdict: 0 for verdict in verdicts}  # type: Dict[str, int]
    lines = []  # type: List[str]
    for result in results:
        counts[result.verdict] += 1
        if result.verdict == "mixed-config":
            keys = ",".join(key.encode("unicode_escape").decode("ascii") for key in result.differing)
            lines.append("%s: mixed-config differing=%s infra=%d\n" % (result.task_id, keys, result.infra))
        else:
            lines.append("%s: %s %d/%d infra=%d\n" % (result.task_id, result.verdict, result.k, result.n, result.infra))
    eligible = [result for result in results if result.verdict != "mixed-config"]
    rate = percent(sum(result.k for result in eligible), sum(result.n for result in eligible))
    passed = percent(sum(result.n >= 1 and result.k == result.n for result in eligible), len(results))
    lines.append("summary: %d tasks; %s; mean single-run pass rate %s; all-valid-runs-passed %s\n" % (
        len(results), " ".join("%s=%d" % (verdict, counts[verdict]) for verdict in verdicts), rate, passed))
    return "".join(lines), int(any(counts[v] for v in ("varied", "insufficient-runs", "mixed-config")))
