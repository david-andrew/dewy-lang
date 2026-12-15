"""Finalization, scalar-policy harness and erasure checks for the pilot goldens."""
import os
import re
import subprocess

import pytest

from tools.cases import match_patterns
from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience

CASES = ROOT / 'tests/cases/facts'


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_scalar_fact_erasure(compiler, tmp_path, release):
    source = tmp_path / 'erasure.dewy'
    original = (CASES / 'erasure.dewy').read_text()
    bodies = []
    for assertions in (True, False):
        source.write_text(original if assertions else re.sub(r'^.*\$assert.*$', '', original, flags=re.M))
        built = subprocess.run([compiler, 'build', source, '-o', tmp_path / 'program', '--ir',
                                *(['--release'] if release else [])],
                               text=True, capture_output=True, timeout=patience(30))
        assert built.returncode == 0, built.stdout + built.stderr
        body = re.search(r'^fn f_kernel_.*?\n(.*?)(?=^fn |\Z)', built.stdout, re.M | re.S)
        assert body, 'keep the kernel emitted for an instruction-for-instruction comparison'
        bodies.append(body[1])
    assert bodies[0] == bodies[1], 'symbolic assertions changed runtime IR'


@pytest.mark.parametrize('name', ['unknown_parameter', 'write_after_guard', 'later_operand',
                                  'shared_capture', 'nonlinear', 'erased_call', 'join_one_sided',
                                  'mutable_alias', 'match_arm', 'erased_message', 'budget'])
def test_scalar_fact_check_diagnostics(compiler, name):
    result = subprocess.run([compiler, 'check', CASES / f'{name}.dewy'],
                            text=True, capture_output=True, timeout=patience(30))
    assert result.returncode != 0
    patterns = (CASES / f'{name}.err').read_text().splitlines()
    assert not match_patterns(patterns, result.stdout + result.stderr), result.stdout + result.stderr


@pytest.mark.parametrize('command', ['check', 'build'])
@pytest.mark.parametrize('name,expected', [('guarded_division', None),
                                          ('policy_unknown', 'cannot prove precondition `d not=? 0` for call to `quotient`'),
                                          ('policy_refuted', 'divisor is zero'),
                                          ('policy_math_result', None),
                                          ('wrap_unknown', None)])
def test_scalar_fact_internal_policy(compiler, tmp_path, command, name, expected):
    # (the golden case runs under `$runtime_checks`; the policy decides without it)
    source = tmp_path / f'{name}.dewy'
    source.write_text((CASES / f'{name}.dewy').read_text().replace('$runtime_checks\n', ''))
    arguments = [compiler, command, source]
    if command == 'build':
        arguments += ['-o', tmp_path / 'program']
    result = subprocess.run(arguments,
                            text=True, capture_output=True, timeout=patience(30))
    if expected:
        assert result.returncode != 0
        assert expected in result.stdout + result.stderr, result.stdout + result.stderr
    else:
        assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_scalar_fact_erased_capture(compiler, tmp_path, release):
    built = subprocess.run([compiler, 'build', CASES / 'erased_capture.dewy',
                            '-o', tmp_path / 'program', '--ir',
                            *(['--release'] if release else [])],
                           text=True, capture_output=True, timeout=patience(30))
    assert built.returncode != 0
    assert 'erased operand would introduce a runtime capture' in built.stderr
    assert not re.search(r'^fn ', built.stdout, re.M), 'failed erasure proof reached lowering'
