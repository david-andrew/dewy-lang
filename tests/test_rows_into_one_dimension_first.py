"""A literal with rows given a 1-D array type says it is 2-D before its values are checked as
elements (compiler/expr_rare.dewy, check_matrix).

Go's one-value-a-line table of `uint64` constants failed on a value's fit instead.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

BAD = """nanosecond:uint64 = 1
microsecond:uint64 = 1000 * nanosecond
millisecond:uint64 = 1000 * microsecond
main = () => {
    let rows:array<uint64> = [
        1 * millisecond 3 * millisecond
        2 * millisecond 4 * millisecond
    ]
    printl(rows.length)
}
"""
WANT = 'type mismatch: expected array<uint64>, but this literal has rows, so it is 2-D'


def test_rows_reported_before_element_fit(compiler, tmp_path):
    stderr = assert_error(compiler, tmp_path, 'bad.dewy', BAD, WANT, 'for one row, end line 6 with `\\`')
    assert 'fits in uint64' not in stderr
    fixed = 'main = () => {\n    let rows:array<uint64> = [\n        1 * 1000 3 * 1000 \\\n        2 * 1000 4 * 1000\n    ]\n    printl(rows)\n}\n'
    assert_runs(compiler, tmp_path, 'fixed.dewy', fixed, '[1000 3000 2000 4000]')


def test_one_value_rows_and_matrices_unchanged(compiler, tmp_path):
    assert_runs(compiler, tmp_path, 'column.dewy', 'main = () => {\n    let xs:array<int64> = [\n        1\n        2\n    ]\n    printl(xs)\n}\n', '[1 2]')
    assert_runs(compiler, tmp_path, 'grid.dewy', 'main = () => {\n    let g:array<array<int64>> = [\n        [1 2]\n        [3 4]\n    ]\n    printl(g)\n}\n', '[[1 2] [3 4]]')


def test_rows_into_one_dimension_hover(compiler, tmp_path, monkeypatch):
    assert_hover(compiler, tmp_path, monkeypatch, BAD, WANT)
