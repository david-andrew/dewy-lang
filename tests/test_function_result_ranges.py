"""Caller obligations consume the all-exit relation from facts_summaries and facts_capture."""
import subprocess

from tests.support import ROOT, compiler  # noqa: F401


def test_identity_discharges_narrowing_and_slice_obligations(compiler):
    case = ROOT / 'tests/cases/function_result_ranges/word_and_slice.dewy'
    checked = subprocess.run([compiler, 'check', '--obligations', case], capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr
    assert 'runtime check:' not in checked.stdout


def test_specialized_intervals_are_isolated(compiler):
    # fact_result_ranges keys the facts_guards cache by instance and argument intervals.
    case = ROOT / 'tests/cases/function_result_ranges/arithmetic.dewy'
    checked = subprocess.run([compiler, 'check', case], capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr


def test_pointwise_call_bounds_a_counted_sum(compiler):
    # facts_ranges and facts_pushes consume the fact_result_elements loop plan.
    case = ROOT / 'tests/cases/function_result_ranges/pointwise_sum.dewy'
    checked = subprocess.run([compiler, 'check', case], capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr


def test_many_distinct_intervals(compiler, tmp_path):
    # facts_slice_prep retains scalar inputs whenever the caller needs a result.
    source = tmp_path / 'many.dewy'
    source.write_text('succ=(x:int):>int=>x+1\n'
                      'same=(a:int b:int<(=? a)>):>void=>{printl(b)}\n'
                      'main=()=>{\n' + ''.join(
                          f'    same({i + 1} succ({i}))\n' for i in range(16)) + '}\n')
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True)
    assert checked.returncode == 0, checked.stderr
