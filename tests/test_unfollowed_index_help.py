"""An index bound from an operation the checker cannot follow names the check to write.

`let at = int64(q * (n - 1))` is not followed, but a check on `at` itself is:
the help names `if 0 <=? at <? xs.length` instead of `$runtime_checks`, and the
repaired index checks (compiler/witness_ops.dewy). From tests/cases/dogfood/25_checkout.dewy.
"""
import subprocess

from tests.support import compiler

BODY = '''percentile = (sorted_values:array<float64> q:float64):>float64 => {{
    if sorted_values.is_empty return 0.0
    let at = int64(q * (sorted_values.length - 1))
{use}
}}
main = () => printl(percentile([1.0 2.0] 0.5))
'''
RELATION = '0 <=? at <? sorted_values.length'


def check(compiler, tmp_path, name, use):
    path = tmp_path / f'{name}.dewy'
    path.write_text(BODY.format(use=use))
    return subprocess.run([compiler, 'check', path], capture_output=True, text=True)


def test_unfollowed_index_names_its_check(compiler, tmp_path):
    result = check(compiler, tmp_path, 'plain', '    sorted_values[at]')
    assert f'`sorted_values[at]` needs `{RELATION}`' in result.stderr, result.stderr
    assert f'help: check it first (`if {RELATION} …`)' in result.stderr, result.stderr
    assert '$runtime_checks' not in result.stderr, result.stderr


def test_named_check_proves_the_index(compiler, tmp_path):
    for name, use in [('guard', f'    if {RELATION} {{return sorted_values[at]}}\n    0.0'),
                      ('assert', f'    $runtime_assert {RELATION}\n    sorted_values[at]')]:
        result = check(compiler, tmp_path, name, use)
        assert 'index is in bounds' not in result.stderr, result.stderr


def test_operation_in_the_relation_keeps_runtime_checks(compiler, tmp_path):
    # (`size*size` wraps and is not followed: a check would evaluate it again, unfollowed)
    path = tmp_path / 'product.dewy'
    path.write_text("W:type=int32<overflow='wrap'>\nfetch=(xs:array<int> size:W):>int=>xs[size*size]\nprintl(fetch([1] 0))\n")
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert 'help: use `$runtime_checks` in this block' in result.stderr, result.stderr
    assert 'help: check it first' not in result.stderr, result.stderr
