"""Null checks found by their fault: x64_module.dewy's handler stub and its frozen twin build the same program."""
import json
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.selfhost_expr_double import compare_leaf
from tests.selfhost_lower_double import modules_for
from tests.waiting import patience

pytestmark = pytest.mark.nightly


@pytest.mark.parametrize('flags', [(), ('--release',)], ids=['default', 'release'])
def test_x64_module_nullchk_twins(compiler, tmp_path, monkeypatch, flags):  # noqa: F811
    monkeypatch.setenv('DEWY_CORE_LIB', str(ROOT / 'lib'))
    source, output = tmp_path / 'input.dewy', tmp_path / 'program'
    source.write_text((ROOT / 'tests/cases/null_fault/param.dewy').read_text())
    driver = ("use 'main.jo'\nmain = ():\n    lower_test_cli()\n"
              f'    print(read_file({json.dumps(str(output))}) ?? "")\n')
    image = compare_leaf(compiler, tmp_path, False, driver, extra_stems=('x64_module',),
                         jo_doubles=modules_for(source, output, 'x64_module', flags=flags))
    assert image == output.read_bytes() + b'\n'
    ran = subprocess.run([output], capture_output=True, timeout=patience(30))
    assert ran.returncode == 101, ran.stderr
    assert b'index 3 out of bounds (length 0: it is empty)' in ran.stderr
