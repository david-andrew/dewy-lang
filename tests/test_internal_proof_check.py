"""Exercise driver_cli, driver_compile, lower_group and proof_check through a native build."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_bounds_self_check(compiler, tmp_path, monkeypatch):  # noqa: F811
    program = tmp_path / 'bounds.dewy'
    program.write_text(
        'pick_value=(xs:array<int64> i:int64):>int64=>{\n'
        '    if i >=? 0 and i <? xs.length {return xs[i]}\n'
        '    -1\n}\n'
        'printl("{pick_value([int64(11) int64(12)] 1)}")\n'
    )
    report = tmp_path / 'sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    marker = f'proof violated at {program}:2: index bounds'.encode()
    for checked in (False, True):
        binary = tmp_path / f'bounds-{checked}'
        options = ['--internal-fact-policy=require-static', '--internal-proof-check'] if checked else []
        subprocess.run([compiler, *options, 'build', program, '-o', binary],
                       capture_output=True, check=True, timeout=patience(90))
        assert (marker in binary.read_bytes()) == checked
        assert report.exists() == checked
        run = subprocess.run([binary], capture_output=True, check=True, timeout=patience(15))
        assert (run.stdout, run.stderr) == (b'12\n', b'')
    assert f'index bounds\t{program}:2' in report.read_text().splitlines()


@pytest.mark.parametrize('options', [[], ['--release']])
def test_external_integer_contract_reports_the_call_site(compiler, tmp_path, options):  # noqa: F811
    # Supply a deliberately false numeric premise at an FFI boundary. The
    # program only prints an integer, so the failure path is safe to test.
    program = tmp_path / 'external.dewy'
    program.write_text(
        "$extern(name='abs')\n"
        'test_negative=(x:int32):>int32<(<? 0)>\n'
        'accept=(n:int32<(<=? 0)>):>void=>printl(n)\n'
        'main=():>void=>$unsafe {accept(test_negative(-17))}\n'
    )
    binary = tmp_path / 'external'
    subprocess.run([compiler, '--internal-proof-check', 'build', program, *options, '-o', binary],
                   check=True, capture_output=True, timeout=patience(90))
    run = subprocess.run([binary], capture_output=True, text=True, timeout=patience(15))
    assert (run.returncode, run.stdout) == (86, '')
    assert run.stderr == f'proof violated at {program}:4: refinement\n'


def test_generic_length_equality_and_failed_decode(compiler, tmp_path, monkeypatch):  # noqa: F811
    """refine_ops compares lengths, and the JSON reader publishes only decoded elements."""
    from pathlib import Path

    root = Path(__file__).resolve().parent / 'cases'
    report = tmp_path / 'checks'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    for name in ('decided_generic_lengths/functions', 'json_refined_elements/elements',
                 'json_refined_elements/whole'):
        binary = tmp_path / 'program'
        subprocess.run([compiler, '--internal-proof-check', 'build', root / (name + '.dewy'),
                        '-o', binary], capture_output=True, check=True, timeout=patience(90))
        run = subprocess.run([binary], capture_output=True, check=True, timeout=patience(15))
        assert run.stdout == (root / (name + '.out')).read_bytes()
    assert 'refinement' in {row.split('\t')[0] for row in report.read_text().splitlines()}


def test_scalar_corpus_rewrites_keep_the_original_value(compiler, tmp_path):  # noqa: F811
    from tools.compiler.proof_scalar_mutants import VARIANTS, execute, fragments

    original = 'square=(x:int64<x >=? 0 and x <=? 20>):>int64=>x*x+1\nprintl(square(8))\n'
    scalar, = fragments('square.dewy', original)
    assert execute(compiler, tmp_path, scalar.program()) == b'65\n'
    accepted = 0
    for variant in VARIANTS:
        assert scalar.program(variant) != scalar.program()
        output = execute(compiler, tmp_path, scalar.program(variant))
        # Rewriting a fixed-width expression can require a fresh static proof.
        assert output is None or output == b'65\n'
        accepted += output is not None
    assert accepted
