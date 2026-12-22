"""checks_shaped, missing_member_checks: object patterns over several members, and a family's fields.

An object pattern over a union selects every member carrying the fields it names when each field
has one type across them (shape_record), as `e:error & [message:string]` does: `[message:"neg"]`
over a declared `int64 | error` takes any error whose message is "neg", and `[x:1]` over
`A | B | string` either record whose `x` is 1. Members giving a field different types are still
rejected. An `e:error` binding over the whole family is any error; reading `.message` from it
names the selector that takes the errors carrying one (missing_member_checks).
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience

FALLIBLE = 'f = (x:int64):>int64 | error => if x >? 0 {x} else if x =? 0 {error"zero"} else {error"neg"}\n'


def run(compiler, tmp_path, source):  # noqa: F811
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'run', path], capture_output=True, text=True, timeout=patience(60))
    assert result.returncode == 0, result.stderr + result.stdout
    return result.stdout.split('\n')[:-1]


def test_error_family_field_selector(compiler, tmp_path):  # noqa: F811
    assert run(compiler, tmp_path, FALLIBLE + '''main = () => {
    loop i in [int64(-1)..1] {
        match f(i) {
            [message:"neg"] => printl("neg")
            [message] => printl("other {message}")
            _ => printl("value")
        }
    }
}
''') == ['neg', 'other zero', 'value']


def test_record_members_share_field(compiler, tmp_path):  # noqa: F811
    assert run(compiler, tmp_path, '''A:type = [x:int64 y:int64]
B:type = [x:int64]
pick = (k:int64):>A | B | string => if k =? 0 {A[1 2]} else if k =? 1 {B[3]} else {"s"}
main = () => {
    loop k in [int64(0)..2] {
        let r = match pick(k) {
            [x:1] => "one"
            [x] => "x {x}"
            s:string => s
        }
        printl(r)
    }
}
''') == ['one', 'x 3', 's']


def test_selected_member_binding(compiler, tmp_path):  # noqa: F811
    assert run(compiler, tmp_path, FALLIBLE + '''g = (x:int64) => if x >? 0 {x} else {error"inferred"}
main = () => {
    match (f(1) f(-1)) {
        (a:int64 b:int64) => printl("both {a + b}")
        (_ e:error & [message:string]) => printl("second {e.message}")
        _ => printl("other")
    }
    match (g(1) g(-1)) {
        (a:int64 b:int64) => printl("both {a + b}")
        (e:error _) => printl("first {e.message}")
        (_ e:error) => printl("second {e.message}")
    }
}
''') == ['second neg', 'second inferred']


def test_field_types_differ(compiler, tmp_path):  # noqa: F811
    rejected(compiler, tmp_path, '''A:type = [x:int64]
B:type = [x:string]
pick = (k:int64):>A | B => if k =? 0 {A[1]} else {B["s"]}
main = () => {
    match pick(0) {
        [x:1] => printl("one")
        _ => printl("other")
    }
}
''', 'several members of A | B have the fields this pattern names, at different types')


HINT = ("error has no field 'message': not every error carries one; select those that do with "
        "`is? error & [message:string]`, or a `match` arm `e:error & [message:string] =>`")


@pytest.mark.parametrize('body', [
    'match f(-2) {\n        e:error => printl(e.message)\n        n:int64 => printl(n)\n    }',
    'match (f(1) f(-1)) {\n        (a:int64 b:int64) => printl(a + b)\n        (_ e:error) => printl(e.message)\n'
    '        (e:error _) => printl(e.message)\n    }',
    'let r = f(-2)\n    if r is? error { printl(r.message) }',
])
def test_family_field_names_selector(compiler, tmp_path, body):
    rejected(compiler, tmp_path, FALLIBLE + f'main = () => {{\n    {body}\n}}\n', HINT)
