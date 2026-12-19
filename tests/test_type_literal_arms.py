"""A match arm joins types in brackets to literals, as patterns are types (docs/design/match.md):
`<string> | <7>` and `<string | 7>` against a `string | int` are the pattern `<string>` and the
value `7`, each its own pattern in the arm, and cover as any arm of those does
(compiler/dewy_reader.dewy rd_dc_or_literals_at, rd_dc_or_literals). Bare, `string | 7`, the
`string` would be a name: the reader says to bracket it (its token in dewy_reader_state.dewy
dc_or_name_at). In a match the shaped checks take (checks_shaped.dewy), a type such an arm
names that is unknown says so first.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path

SOURCE = '''apart = (v:string|int):>string => match v {
    <string> | <7> => "s7"
    n:int => "int {n}"
}
together = (v:string|int):>string => match v {
    <string | 7> => "s7"
    n:int => "int {n}"
}
half = (v:string|int):>string => match v {
    <int> | "a" => "ia"
    s:string => "str {s}"
}
main = () => {
    loop v in [@apart @together] {printl("{v("x")} {v(7)} {v(8)}")}
    printl("{half("a")} {half(3)} {half("z")}")
}
'''

BARE = '''f = (v:string|int):>string => match v {
    string | 7 => "s7"
    n:int => "int"
}
printl(f(7))
'''


def run(compiler, tmp_path, source):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True, cwd=tmp_path)


def test_types_join_literals_in_either_bracket_form(compiler, tmp_path):
    result = run(compiler, tmp_path, SOURCE)
    assert result.returncode == 0, result.stderr
    assert result.stdout == 's7 s7 int 8\ns7 s7 int 8\nia ia str z\n'


@pytest.mark.parametrize('pattern, missing', [('<string> | <7>', 'int'), ('<string | 7>', 'int'), ('<int> | "a"', 'string')])
def test_a_literal_covers_only_its_value(compiler, tmp_path, pattern, missing):
    source = f'f = (v:string|int):>string => match v {{\n    {pattern} => "x"\n}}\nprintl(f(7))\n'
    result = run(compiler, tmp_path, source)
    assert result.returncode != 0
    assert f'this match has no arm for {missing}' in result.stderr, result.stderr


def test_bare_name_joined_to_a_literal_says_to_bracket_it(compiler, tmp_path):
    result = run(compiler, tmp_path, BARE)
    assert result.returncode != 0
    assert ('main.dewy:2:5: error: `string` here would be a name, not the type: '
            'write `<string> | 7` (or `<string | 7>`)') in result.stderr, result.stderr


def test_bare_name_help_follows_the_arm(compiler, tmp_path):
    result = run(compiler, tmp_path, BARE.replace('string | 7', '"a" | 7 | string'))
    assert result.returncode != 0
    assert 'write `"a" | 7 | <string>` (or `<"a" | 7 | string>`)' in result.stderr, result.stderr


def test_bare_name_message_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        found = messages(client, tmp_path, BARE)
    finally:
        client.close()
    assert any('`string` here would be a name, not the type' in m for m in found), found
