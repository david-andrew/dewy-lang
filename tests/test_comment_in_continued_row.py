"""A line holding only a comment inside a `\\`-continued array row keeps the row going
(compiler/dewy_lexer.dewy, dx_after_continued_comments; compiler/expr_source_hints.dewy,
row_break_ends reads the same rows).

It used to end the row, making the literal 2-D, and the help asked to end the comment line
with `\\`.
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.hint_checks import assert_error, assert_hover, assert_runs

SOURCE = """main = () => {
    let rows:array<string> = ["a" "b" \\
        # a note
        "c" "d" \\
            # two notes
        # in a row
        "e"]
    printl(rows)
    let grid = [1 2
        # second row
        3 4]
    printl(grid.length)
}
"""


def test_comment_line_keeps_continued_row(compiler, tmp_path):
    assert_runs(compiler, tmp_path, 'rows.dewy', SOURCE, '["a" "b" "c" "d" "e"]\n[2 2]')


def test_row_break_help_skips_comment_lines(compiler, tmp_path):
    source = 'main = () => {\n    let xs:array<int64> = [1 2 \\\n        # a note\n        3 4\n        5 6]\n    printl(xs)\n}\n'
    assert_error(compiler, tmp_path, 'bad.dewy', source, 'for one row, end line 4 with `\\`')
