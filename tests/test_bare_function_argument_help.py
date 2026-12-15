"""A bare function name passed where a function is expected stays an error (a bare name
calls; `@f` is the handle), and its help shows the call as the program wrote it with the
`@` in place (compiler/checks_thin_expr.dewy bare_fn_error, bare_fn_call_text)."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

HEAD = '''Parser:type = <T>((src:string at:int64):>T | none)
digit = (src:string at:int64):>int64 | none => if at <? (src as array<uint8>).length { at + 1 } else { none }
many1 = <T>(p:Parser<T>):>Parser<array<T>> => (src at) => none
sep_by = <T>(p:Parser<T> q:Parser<T>):>Parser<array<T>> => (src at) => none
text_of = <T>(p:Parser<T>):>Parser<string> => (src at) => none
'''


def check(compiler, tmp_path, line):
    (tmp_path / 'main.dewy').write_text(HEAD + 'main = () => {\n    let q = ' + line + '\n    printl("x")\n}\n')
    return subprocess.run([compiler, 'check', 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_shows_the_call_with_the_handle(compiler, tmp_path):
    result = check(compiler, tmp_path, 'many1(digit)')
    assert result.returncode != 0
    assert "error: 'digit' is a function: write `@digit` for the function itself, as `many1(@digit)`" in result.stderr, result.stderr


def test_later_argument_and_nested_call(compiler, tmp_path):
    result = check(compiler, tmp_path, 'sep_by(@digit digit)')
    assert "as `sep_by(@digit @digit)`" in result.stderr, result.stderr
    result = check(compiler, tmp_path, 'text_of(many1(digit))')
    assert "as `many1(@digit)`" in result.stderr, result.stderr


def test_handle_compiles(compiler, tmp_path):
    result = check(compiler, tmp_path, 'many1(@digit)')
    assert result.returncode == 0, result.stderr
