import json
from typing import Dict, List, NamedTuple
from .load import Run


class TaskResult(NamedTuple):
    task_id: str
    verdict: str
    k: int
    n: int
    infra: int
    differing: List[str]


def analyze(runs: List[Run], min_runs: int) -> List[TaskResult]:
    groups = {}  # type: Dict[str, List[Run]]
    for run in runs:
        groups.setdefault(run.task_id, []).append(run)
    results = []  # type: List[TaskResult]
    for task_id in sorted(groups):
        group = groups[task_id]
        valid = [run for run in group if run.termination == "completed" and run.tool_calls != 0]
        n = len(valid)
        k = sum(run.passed for run in valid)
        keys = set()  # type: set
        for run in valid:
            keys.update(run.config)
        differing = sorted(key for key in keys if len({
            json.dumps(run.config[key], sort_keys=True, separators=(",", ":")) if key in run.config else None
            for run in valid
        }) > 1)
        if differing:
            verdict = "mixed-config"
        elif 0 < k < n:
            verdict = "varied"
        elif n < min_runs:
            verdict = "insufficient-runs"
        elif k == n:
            verdict = "stable-pass"
        else:
            verdict = "stable-fail"
        results.append(TaskResult(task_id, verdict, k, n, len(group) - n, differing))
    return results
