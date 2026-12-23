"""A function whose WebAssembly code is longer than engines accept is a build error.

Exercises compiler/wasm_module.dewy and compiler/wasm_output.dewy: such a page used to be
written without a word, and no browser loaded it."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

LIMIT = 'one function may take at most 7,654,321 bytes'


def body(count):
    # Each early return runs every defer before it, so the code grows with the square of the count.
    return [f'if k =? {i + 100} {{return {i}}}; let s{i}="d{{k}}{i}"; defer {{printl(s{i})}}' for i in range(count)]


def build(compiler, tmp_path, lines):
    source = tmp_path / 'program.dewy'
    source.write_text('\n'.join(lines) + '\n')
    page = tmp_path / 'program.html'
    return page, subprocess.run([compiler, 'build', source, '--target', 'wasm32', '-o', page],
                                capture_output=True, text=True, timeout=patience(120))


@pytest.mark.parametrize('count,fits', [(100, True), (400, False)])
def test_named_function(compiler, tmp_path, count, fits):  # noqa: F811
    page, built = build(compiler, tmp_path, ['long_one=(k:int64):>int64=>{', *body(count), 'k}', 'main=()=>{printl(long_one(1))}'])
    assert page.exists() == fits
    assert built.returncode == (0 if fits else 1), built.stdout + built.stderr
    if not fits:
        assert "program.dewy:1:" in built.stderr
        assert "the code of 'long_one' is too long for WebAssembly" in built.stderr
        assert LIMIT in built.stderr


def test_unnamed_function(compiler, tmp_path):  # noqa: F811
    page, built = build(compiler, tmp_path, ['main=()=>{let f=(k:int64):>int64=>{', *body(400), 'k}', 'printl(f(1))}'])
    assert not page.exists()
    assert built.returncode == 1, built.stdout + built.stderr
    assert 'the code of this function is too long for WebAssembly' in built.stderr
    assert LIMIT in built.stderr
