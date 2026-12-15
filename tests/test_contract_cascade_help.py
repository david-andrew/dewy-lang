"""A plain parameter passed into a field contract (the chess cascade of the midsize
sweep): the help puts the contract on the parameter (witness_ops wit_param_contract)."""
import subprocess

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


def test_parameter_contract_help(compiler):  # noqa: F811
    case = ROOT / 'tests/cases/contract_cascade/param_into_field.dewy'
    result = subprocess.run([compiler, 'check', str(case)], capture_output=True, text=True, timeout=patience(120), check=False)
    assert result.returncode != 0
    assert 'state it where the parameter is declared, `sq:0..63`' in result.stderr


def test_join_note_kept_where_the_join_loses_the_bound(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'join.dewy'
    source.write_text('pick = (c:bool xs:array<int length=4>):>int => {\n'
                      '    let i = 0\n'
                      '    if c { i = 9 }\n'
                      '    xs[i]\n'
                      '}\n'
                      'main = () => printl(pick(false [1 2 3 4]))\n')
    result = subprocess.run([compiler, 'check', str(source)], capture_output=True, text=True, timeout=patience(120), check=False)
    assert result.returncode != 0
    assert 'cannot prove index' in result.stderr or 'index is not in bounds' in result.stderr
