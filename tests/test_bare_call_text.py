"""expr_source_hints written_bare and witness_ops wit_call_text: a call with no arguments written
as its bare name (`args`) is shown in messages as written, so a suggested repair
(`let items = args`) does not bring back the `()` a style hint then asks to drop."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def check(compiler, tmp_path, source):  # noqa: F811
    program = tmp_path / 'bare.dewy'
    program.write_text(source)
    return subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(60))


def test_a_bare_call_is_shown_bare(compiler, tmp_path):  # noqa: F811
    result = check(compiler, tmp_path, 'main = () => {\n    let which = args[1]\n    printl(which)\n}\n')
    assert result.returncode != 0
    assert '`args[1]` needs `args.length >? 1`' in result.stderr, result.stderr
    assert 'note: `args.length` could be 0 here' in result.stderr
    assert '`let items = args`' in result.stderr
    assert 'args()' not in result.stderr


def test_the_suggested_repair_compiles_without_a_style_hint(compiler, tmp_path):  # noqa: F811
    result = check(compiler, tmp_path, 'main = () => {\n    let items = args\n    let pos = 1\n'
                                       '    if 0 <=? pos <? items.length { printl(items[pos]) }\n}\n')
    assert result.returncode == 0, result.stderr
    assert 'drop the `()`' not in result.stderr and 'warning' not in result.stderr


def test_a_call_written_with_parentheses_is_shown_with_them(compiler, tmp_path):  # noqa: F811
    result = check(compiler, tmp_path, 'main = () => {\n    let which = args()[1]\n    printl(which)\n}\n')
    assert '`args()[1]` needs `args().length >? 1`' in result.stderr, result.stderr
