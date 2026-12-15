"""JSON field order through checks_type_hooks, checker_expr, checker_vardecls,
checker_state, intrinsic_expressions, x64_baseline and lower_group."""

import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('flags', [(), ('--release',)])
def test_typed_json_record_order(compiler, tmp_path, flags):
    source = ROOT / 'tests/cases/json/source_order.dewy'
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', *flags, source, '-o', binary],
                           capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert (ran.returncode, ran.stdout, ran.stderr) == (0, source.with_suffix('.out').read_text(), '')
