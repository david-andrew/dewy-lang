"""`loop {` then a new line is an error at the loop (compiler/dewy_reader.dewy).

The block reads as the loop's condition and the next line as its body, so the program
silently meant something else; the help's `loop true { ... }` runs and stops at `break`.
"""
import subprocess

from tests.support import compiler

SOURCE = 'main = () => {{\n    let i = 0\n    loop{head} {{\n        i += 1\n        if i >? 3 break\n    }}\n    printl(i)\n}}\n'


def test_block_condition_loop_is_an_error_at_the_loop(compiler, tmp_path):
    path = tmp_path / 'loop.dewy'
    path.write_text(SOURCE.format(head=''))
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode != 0
    assert "loop.dewy:3:5: error: this loop's block is its condition and the next line its body" in result.stderr, result.stderr
    assert '`loop true { ... }`' in result.stderr, result.stderr
    path.write_text(SOURCE.format(head=' true'))
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == '4\n', ran.stdout + ran.stderr
