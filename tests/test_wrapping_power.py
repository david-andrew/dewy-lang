"""facts_numeric fact_power_call and facts_slice_prep fsp_is_special_name: a power with an
overflow policy (`int64<overflow='wrap'> ^ int64`, the library's __dewy_policy_power) fails only
for a negative exponent, so a guard proves it, an unproven exponent is an error, and the
checked build checks the proof."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

GUARDED = '''power = (b:int64<overflow='wrap'> k:int64):>int64<overflow='wrap'> => if k >=? 0 { b ^ k } else { 0 }
main = () => printl(power(3 4))
'''


@pytest.mark.parametrize('exponent', ['args.length - 2', 'args.length - 1', 'k'])
def test_an_unproven_exponent_is_an_error(compiler, tmp_path, exponent):  # noqa: F811
    source = ("power = (b:int64<overflow='saturate'> k:int64):>int64<overflow='saturate'> => b ^ k\n"
              f'main = () => {{\n    let k:int64 = -1\n    printl(power(3 {exponent}))\n}}\n')
    program = tmp_path / 'unproven.dewy'
    program.write_text(source)
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(60))
    assert result.returncode != 0
    assert 'cannot prove the exponent is >= 0' in result.stderr, result.stderr
    assert 'may panic' not in result.stderr


def test_a_guarded_exponent_is_a_checked_proof(compiler, tmp_path, monkeypatch):  # noqa: F811
    program = tmp_path / 'guarded.dewy'
    program.write_text(GUARDED)
    report = tmp_path / 'sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    binary = tmp_path / 'guarded'
    subprocess.run([compiler, '--internal-proof-check', 'build', program, '-o', binary], capture_output=True,
                   check=True, timeout=patience(120))
    run = subprocess.run([binary], capture_output=True, timeout=patience(15))
    assert (run.returncode, run.stdout) == (0, b'81\n'), run.stderr
    assert f'nonnegative exponent\t{program}:1' in report.read_text().splitlines()
