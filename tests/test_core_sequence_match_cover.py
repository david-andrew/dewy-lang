"""A match over several values is exhaustive when its arms cover every combination of members.

compiler/checks_shaped.dewy shape_product_covered enumerates the members of each value (at most
4096 combinations) and asks whether some arm covers each: `(a:int64 b:int64)`, `(e:error _)` and
`(_ e:error)` cover two `int64 | error` values, where before only arms matching all values but one
whole counted. A combination no arm covers is named in the message.

A family pattern (`e:error`) over a union takes the union's members of that family, as `is?` does
(shape_family_part): an `error"..."` value is an `error & [message:string]` member, which the
pattern's exact member test missed, so a match statement silently took no arm.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

FALLIBLE = 'f = (x:int64):>int64 | error => if x >? 0 {x} else {error"neg"}\n'


def run(compiler, tmp_path, source):  # noqa: F811
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, 'run', path], capture_output=True, text=True, timeout=patience(60))


def test_product_cover_is_exhaustive(compiler, tmp_path):  # noqa: F811
    result = run(compiler, tmp_path, FALLIBLE + '''main = () => {
    loop i in [int64(-1)..1] {
        loop j in [int64(-1)..1] {
            let r = match (f(i) f(j)) {
                (a:int64 b:int64) => a + b
                (_ e:error) => 10
                (e:error _) => 100
            }
            printl(r)
        }
    }
}
''')
    assert result.returncode == 0, result.stderr + result.stdout
    assert result.stdout.split() == ['10', '10', '100', '10', '10', '100', '10', '10', '2'], result.stdout


def test_three_values_with_optional(compiler, tmp_path):  # noqa: F811
    result = run(compiler, tmp_path, FALLIBLE + '''g = (x:int64):>int64? => if x >? 0 {x} else {none}
main = () => {
    loop i in [int64(-1)..1] {
        loop j in [int64(-1)..1] {
            let r = match (f(i) g(j) i) {
                (a:int64 b:int64 _) => a + b
                (a:int64 <none> _) => a * 10
                (e:error b:int64 _) => b * 100
                (e:error <none> k) => k
            }
            printl(r)
        }
    }
}
''')
    assert result.returncode == 0, result.stderr + result.stdout
    assert result.stdout.split() == ['-1', '-1', '100', '0', '0', '100', '10', '10', '2'], result.stdout


@pytest.mark.parametrize('arms, missing', [
    ('(a:int64 b:int64) => a + b\n        (e:error _) => 0', '(int64 error)'),
    ('(a:int64 _) => a\n        (_ e:error) => 0', '(error int64)'),
])
def test_uncovered_combination_named(compiler, tmp_path, arms, missing):  # noqa: F811
    path = tmp_path / 'main.dewy'
    path.write_text(FALLIBLE + f'''main = () => {{
    let r = match (f(1) f(-1)) {{
        {arms}
    }}
    printl(r)
}}
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    text = result.stderr + result.stdout
    assert result.returncode != 0, text
    assert f'main.dewy:3:13: error: this match has no arm for {missing}' in text, text


def test_family_arm_matches_in_statement(compiler, tmp_path):  # noqa: F811
    result = run(compiler, tmp_path, FALLIBLE + '''main = () => {
    match (f(1) f(-1)) {
        (a:int64 b:int64) => printl("both")
        (e:error _) => printl("first")
        (_ e:error) => printl("second")
    }
}
''')
    assert result.returncode == 0, result.stderr + result.stdout
    assert result.stdout.split() == ['second'], result.stdout
