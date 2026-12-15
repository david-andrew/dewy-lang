"""Generic code is checked where it is instantiated, so `dewy check lib.dewy` warns once
per file naming the generic functions and members nothing in the check instantiates, and
suggests the `$test` that would check them (compiler/checks_program.dewy
uninstantiated_generic_warnings). A file whose test uses each, a non-generic function, and
a program that runs (its unused functions have their own warning) stay quiet."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

LIB = '''first = <T>(xs:array<T>):>T | none => if xs.length >? 0 { xs[0] } else { none }
plain = (x:int64):>int64 => x // 2
Box:type = <T>[v:T
    get = ():>T => v
]
'''

TESTED = LIB + '''
$test
test_box = () => {
    $expect Box<int64>[3].get =? 3
    $expect first([4 5]) =? 4
}
'''

MANY = ''.join(f'g{i} = <T>(x:T):>T => x\n' for i in range(7))


def check(compiler, tmp_path, text, verb='check', name='lib.dewy'):
    (tmp_path / name).write_text(text)
    return subprocess.run([compiler, verb, name], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_names_uninstantiated_generics(compiler, tmp_path):
    result = check(compiler, tmp_path, LIB)
    assert result.returncode == 0, result.stderr
    assert ("lib.dewy:1:9: warning: nothing in this file instantiates the generic functions `first` and `Box.get`, "
            "so `dewy check` did not check their bodies (generic code is checked where it is used): "
            "add a test to this file that uses each with a concrete type, as `$test` then `test_first = () => { first(...) }`") in result.stderr, result.stderr
    assert result.stderr.count('warning') == 1 and 'plain' not in result.stderr, result.stderr


def test_a_member_alone_suggests_a_method_call(compiler, tmp_path):
    result = check(compiler, tmp_path, 'Box:type = <T>[v:T\n    get = ():>T => v\n]\n')
    assert ("nothing in this file instantiates the generic function `Box.get`, so `dewy check` did not check its body "
            "(generic code is checked where it is used): add a test to this file that uses it with a concrete type, "
            "as `$test` then `test_get = () => { b.get(...) }`") in result.stderr, result.stderr


def test_long_lists_are_cut(compiler, tmp_path):
    result = check(compiler, tmp_path, MANY)
    assert "the generic functions `g0`, `g1`, `g2`, `g3` and 3 more, so" in result.stderr, result.stderr


def test_tested_file_is_quiet(compiler, tmp_path):
    result = check(compiler, tmp_path, TESTED)
    assert result.returncode == 0 and 'instantiates' not in result.stderr, result.stderr
    result = check(compiler, tmp_path, TESTED, 'test')
    assert result.returncode == 0 and '1 passed' in result.stdout + result.stderr, result.stdout + result.stderr


def test_running_program_keeps_its_own_warning(compiler, tmp_path):
    result = check(compiler, tmp_path, LIB + 'main = () => { printl(plain(1)) }\n', name='main.dewy')
    assert 'instantiates' not in result.stderr, result.stderr
