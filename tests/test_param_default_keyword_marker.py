"""`...` after a parameter's default ends the positional run, as it does after a type
(compiler/dewy_reader.dewy, rd_dc_marker_after_default; compiler/dewy_parser.dewy, ParserFlags).

Python's `def f(a, b=2, *, c=3)` is `f = (a:int b:int=2 ... c:int=3)`. The default used to read
`2 ...` as a spread of `2` and fail with "spread is supported inside array or record literals".
"""
from __future__ import annotations

from tests.support import compiler  # noqa: F401
from tests.test_habit_warnings import check_source, run_source

SOURCE = '''f = (a:int b:int=2 ... c:int=3):>int => a + b + c
g = (a:int b:int=(2) ... c:int):>int => a * b * c
h = (a:int b:int=2 ...rest:array<int>):>int => a + b + rest.length
main = () => {
    printl(f(1))
    printl(f(1 5 c=4))
    printl(g(1 c=7))
    printl(h(1 2 3 4))
}
'''


def test_marker_after_default_ends_positional_run(compiler, tmp_path):
    res = run_source(compiler, tmp_path, 'marker.dewy', SOURCE)
    assert res.returncode == 0, res.stderr
    assert res.stdout.split() == ['6', '10', '14', '5'], res.stdout


def test_parameter_after_marker_takes_its_name(compiler, tmp_path):
    res = check_source(compiler, tmp_path, 'positional.dewy', 'f = (a:int b:int=2 ... c:int=3):>int => a + b + c\nmain = () => printl(f(1 5 4))\n')
    assert res.returncode != 0
    assert "'c' takes its name (`c=...`)" in res.stderr, res.stderr


def test_spread_default_elsewhere_still_rejected(compiler, tmp_path):
    res = check_source(compiler, tmp_path, 'twice.dewy', 'f = (a:int b:int=2 ... ... c:int=3):>int => a + b + c\nmain = () => printl(f(1))\n')
    assert res.returncode != 0
    res = check_source(compiler, tmp_path, 'value.dewy', 'main = () => {\n    let xs = [1 2]\n    let y = xs...\n    printl(y)\n}\n')
    assert res.returncode != 0
    assert 'spread is supported inside' in res.stderr, res.stderr
