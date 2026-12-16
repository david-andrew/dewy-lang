"""Exercise x64_baseline and the default callback inliner on real builds."""

from pathlib import Path
import platform
import re
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


CASES = Path(__file__).parent / 'cases' / 'callback_inlining'


@pytest.mark.parametrize('name, maps, filters', [('exact_map', 1, 0), ('typed_chain', 3, 1)])
def test_default_map_and_filter_inline_known_lambdas(compiler, tmp_path, name, maps, filters):
    objdump = shutil.which('objdump')
    if platform.system() != 'Linux' or platform.machine().lower() not in ('x86_64', 'amd64') or not objdump:
        pytest.skip('requires x86-64 Linux and objdump')
    binary = tmp_path / name
    # --ir bypasses the direct emitter, hiding missed inlining in a normal build.
    subprocess.run([compiler, 'build', CASES / f'{name}.dewy', '-o', binary],
                   check=True, timeout=patience(60))
    assert subprocess.check_output([binary], timeout=patience(10)) == (CASES / f'{name}.out').read_bytes()
    assembly = subprocess.check_output([objdump, '-d', binary], text=True, timeout=patience(30))
    # Several specializations may have the same symbol name. Check every body.
    loops = re.findall(r'^[0-9a-f]+ <(map|filter)_\d+_callback>:\n(.*?)(?=^[0-9a-f]+ <|\Z)',
                       assembly, re.M | re.S)
    assert sorted(k for k, _ in loops) == ['filter'] * filters + ['map'] * maps
    for _, body in loops:
        assert not re.search(r'\bcallq?\s+(?:\*|[^\n]*<lambda\b)', body), body
        assert '__panic_nofn' not in body, body
    assert any('imul' in body for kind, body in loops if kind == 'map')
