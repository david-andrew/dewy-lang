"""Checked evaluator: frozen whole-compiler outputs and private instruction ordinals."""
import os
import re
import subprocess

import pytest

from tests import whole_oracle
from tests.support import ROOT, compiler  # noqa: F401
from tests import leaf_oracle
from tests.waiting import patience

pytestmark = pytest.mark.nightly


def test_checked_eval_instruction_ordinals():
    owner = (ROOT / 'compiler/checked_eval.dewy').read_text()
    for original, private, table, source in [
        ('IN', 'CXIN', 'intrinsic_kind', 'expr'),
        ('CV', 'CXCV', 'conversion', 'expr'),
        ('Tok', 'Tok', 'token', None),
    ]:
        if source is None:
            expected = (ROOT / 'tests/fixtures/selfhost/token_ordinals.txt').read_text().split()
        else:
            numbered = re.findall(r'(?m)^const '+original+r'_(\w+)=(\d+)$', (ROOT / f'compiler/{source}.dewy').read_text())
            expected = [name for name, _ in sorted(numbered, key=lambda pair: int(pair[1]))]
            assert [int(value) for _, value in sorted(numbered, key=lambda pair: int(pair[1]))] == list(range(len(numbered)))
        entries = re.search(r'^(?:let|const) cx_'+table+r'_values:[^\n]*=\[([^\n]*)\]', owner, re.M)
        assert entries
        assert re.findall(private+r'\.(\w+)', entries[1]) == expected


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checked_eval_twins(compiler, tmp_path, release):  # noqa: F811
    sources = [ROOT / f'tests/cases/comptime/{name}.dewy' for name in
               ('arrays', 'functions', 'control', 'storage', 'semantics', 'interpolation',
                'reflection', 'divide_zero', 'host_effect', 'overflow', 'selfhost_growth', 'shared_writes')]
    env = {**os.environ, 'DEWY_CORE_LIB': str(ROOT / 'lib'), 'DEWY_EMIT_WORKERS': '1'}
    for source in sources:
        output = tmp_path / 'program'
        arguments = ['build', source, '-o', output, *(['--release'] if release else [])]
        built = subprocess.run([compiler, *arguments], env=env, capture_output=True, timeout=patience(90))
        leaf_oracle.check_entry(lambda: whole_oracle.build(
            arguments, built.returncode, built.stdout, built.stderr, [output] if built.returncode == 0 else [], tmp_path))
        if source.with_suffix('.err').exists():
            assert built.returncode != 0
        else:
            assert built.returncode == 0, built.stderr


def test_checked_evaluator_owns_execution(compiler):  # noqa: F811
    assert b'/compiler/checked_eval.dewy\0' in compiler.read_bytes()
    source = (ROOT / 'compiler/comptime.dewy').read_text()
    assert not re.search(r'^    (?:if |loop |return )', source, re.M)
