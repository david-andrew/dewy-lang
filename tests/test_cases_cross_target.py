"""Every golden case's native modes cross-built for arm64 Linux and for Windows, run in the
target's container (tools/cases.py --target): each must print its golden (x86-64) output.

The containers run as root, so a file's permission bits restrict nothing: that case is left out.
On Windows, so are cases calling C (their libraries are Linux's), testing the target itself, or
testing POSIX processes or the X display."""
import re
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401 (fixture)
from tools import cases
from tests.waiting import patience

pytestmark = pytest.mark.nightly

TARGET_SPECIFIC = re.compile(r'\$extern|\$supported_targets')
POSIX_ONLY = (
    'process/',
    'coverlib/process_capture_status',
    'game/headless_window',
    'target/unbraced_left_out_statements',
    'target/unbraced_left_out_values',
    'target/value_if',
)


def chosen(target: str) -> list[cases.Case]:
    every = [case for case in cases.discover() if case.name != 'path/file_permissions']
    if target != 'x86_64-windows':
        return every
    return [case for case in every if not case.name.startswith(POSIX_ONLY)
            and not TARGET_SPECIFIC.search(case.path.read_text())]


@pytest.mark.parametrize('target', list(cases.CROSS_IMAGES))
def test_golden_cases_on_target(compiler, target):
    podman = shutil.which('podman')
    image = cases.CROSS_IMAGES[target][0]
    try:
        missing = podman is None or subprocess.run([podman, 'image', 'exists', image], capture_output=True,
                                                   timeout=patience(60)).returncode != 0
    except subprocess.TimeoutExpired:
        missing = True  # (CI runners have podman but not these local images; the check can hang)
    if missing:
        pytest.skip(f'needs podman and {image}')
    assert cases.run(compiler, chosen(target), workers=2, target=target, verbose=False) == 0
