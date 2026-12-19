"""`loop @outer cond`, another language's label spelling, says how Dewy labels a loop
(compiler/dewy_reader.dewy, rd_dc_guessed_label) instead of a type mismatch against the
library's `outer` function.
"""
import subprocess

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path

GUESS = 'main = () => {\n    let i = 0\n    loop @outer i <? 3 {\n        i += 1\n    }\n    printl(i)\n}\n'
HINT = ('`@outer` is the function or place `outer`, not a label: a label goes before its loop, '
        '`$outer loop condition { ... }`, and `break $outer` or `continue $outer` names it')


def test_guessed_label_names_the_spelling(compiler, tmp_path):
    path = tmp_path / 'p.dewy'
    path.write_text(GUESS)
    result = subprocess.run([compiler, path], capture_output=True, text=True)
    assert f'p.dewy:3:10: error: {HINT}' in result.stderr, result.stderr
    assert 'type mismatch' not in result.stderr, result.stderr
    path.write_text(GUESS.replace('loop @outer i', '$outer loop i').replace('i += 1', 'i += 1\n        if i =? 2 {break $outer}'))
    fixed = subprocess.run([compiler, path], capture_output=True, text=True)
    assert fixed.returncode == 0 and fixed.stdout.strip() == '2', fixed.stderr


def test_hint_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        found = messages(client, tmp_path, GUESS, name='label.dewy')
        assert any('not a label' in m for m in found), found
    finally:
        client.close()


def test_guessed_label_before_the_body(compiler, tmp_path):
    path = tmp_path / 'p.dewy'
    path.write_text('main = () => {\n    let i = 0\n    loop @outer {\n        i += 1\n        break\n    }\n    printl(i)\n}\n')
    result = subprocess.run([compiler, path], capture_output=True, text=True)
    assert f'p.dewy:3:10: error: {HINT}' in result.stderr, result.stderr
    assert 'type mismatch' not in result.stderr, result.stderr
