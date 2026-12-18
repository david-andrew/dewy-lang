"""A raw string ending at an escaped quote, `r"a\\"b"`, is reported where it opened
(compiler/dewy_fast_lex.dewy), not at the string that is unterminated lines below; the
named repair, the other quote, compiles and runs."""
import subprocess

from tests.support import compiler

SOURCE = 'main = () => {{\n    let pattern = {raw}\n    printl(pattern)\n    let x = 1\n    printl(x)\n    let y = "two"\n    printl(y)\n}}\n'


def test_raw_string_escaped_quote_points_at_its_start(compiler, tmp_path):
    path = tmp_path / 'r.dewy'
    path.write_text(SOURCE.format(raw='r"a\\"b"'))
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert 'r.dewy:2:19: error: this raw string ends at its `\\"`' in result.stderr, result.stderr
    assert "use the other quote, `r'a\\\"b'`" in result.stderr, result.stderr
    path.write_text(SOURCE.format(raw="r'a\\\"b'"))
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == 'a\\"b\n1\ntwo\n', ran.stdout + ran.stderr


def test_raw_string_ending_in_backslash_is_not_blamed(compiler, tmp_path):
    path = tmp_path / 'r.dewy'
    path.write_text('main = () => {\n    let p = r"C:\\"\n    printl(p)\n    let y = "two\n}\n')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert 'this raw string ends' not in result.stderr and 'unterminated string' in result.stderr, result.stderr
