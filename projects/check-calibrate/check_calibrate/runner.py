import os
import shutil
import signal
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import List

from .manifest import Control, Manifest
from .report import Result


def run(target: Path, manifest: Manifest) -> List[Result]:
    results = []
    for control in manifest.controls:
        results.append(run_control(target, control, manifest.timeout_seconds))
    return results


def run_control(target: Path, control: Control, timeout: int) -> Result:
    with tempfile.TemporaryDirectory(prefix='check-calibrate-') as temporary:
        copy = Path(temporary) / 'target'
        shutil.copytree(target, copy, symlinks=True)
        for path in control.delete:
            destination = copy / path
            if not os.path.lexists(destination):
                continue
            if destination.is_dir() and not destination.is_symlink():
                shutil.rmtree(destination)
            else:
                destination.unlink()
        if control.overlay is not None:
            # Remove symlinks at overlay destinations before copying through them.
            for root, dirs, files in os.walk(control.overlay):
                relative = Path(root).relative_to(control.overlay)
                for name in dirs + files:
                    dest = copy / relative / name
                    if dest.is_symlink():
                        dest.unlink()
            shutil.copytree(control.overlay, copy, dirs_exist_ok=True)
        env = {key: os.environ[key] for key in ('PATH', 'HOME', 'LANG', 'LC_ALL', 'TMPDIR') if key in os.environ}
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        process = subprocess.Popen(['bash', 'check'], cwd=copy, start_new_session=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        output_parts: List[bytes] = []

        def collect_output() -> None:
            try:
                output, _ = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                # The main thread kills the process group before joining us.
                output, _ = process.communicate()
            output_parts.append(output)

        reader = threading.Thread(target=collect_output)
        reader.start()
        try:
            try:
                process.wait(timeout=timeout)
                outcome = 'pass' if process.returncode == 0 else 'fail'
            except subprocess.TimeoutExpired:
                outcome = 'timeout'
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            reader.join()
        return Result(control.name, control.expect, outcome, output_parts[0].decode('utf-8', errors='replace'))
