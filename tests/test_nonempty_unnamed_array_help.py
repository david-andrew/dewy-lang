"""`max([loop c in row c.length])` that may be empty names what to check
(compiler/facts_library.dewy): bind the written array, then check its length,
instead of a bare "check it first". The repair compiles and runs."""
import subprocess

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

BAD = 'widest = (row:array<array<string>>):>int => max([loop cal in row cal.length])\nmain = () => printl(widest([["a"] ["bb" "c"]]))\n'
GOOD = '''widest = (row:array<array<string>>):>int => {
    let values = [loop cal in row cal.length]
    if values.length >? 0 {max(values)} else {0}
}
main = () => printl(widest([["a"] ["bb" "c"]]))
'''
HELP = 'help: bind it first, `let values = [loop cal in row cal.length]`, then check `if values.length >? 0 …` and use `values` inside'


def test_unnamed_array_help_names_it(compiler, tmp_path):
    path = tmp_path / 'w.dewy'
    path.write_text(BAD)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode != 0 and HELP in result.stderr, result.stderr
    assert 'help: check it first\n' not in result.stderr, result.stderr
    path.write_text(GOOD)
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == '2\n', ran.stdout + ran.stderr


def test_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        found = messages(client, tmp_path, BAD, name='w.dewy', later=True)
        assert any(HELP[len('help: '):] in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'w.dewy').as_uri()},
            'position': position(BAD, 'max(', 0),
        })
        assert res is not None and HELP[len('help: '):] in res['contents']['value'], res
    finally:
        client.close()
