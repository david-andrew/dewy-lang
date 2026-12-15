"""String-literal interpolations warn in .dewy files (checks_thin_expr, dewy_reader)."""
import subprocess
from pathlib import Path
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


@pytest.mark.parametrize('expr', [
    '"{"hello"}"',
    '"a {"b"} c"',
    '"{ "spaced" }"',
    '"{ \'hi\' }"',
])
def test_string_literal_interpolation_warns(compiler, tmp_path, expr):  # noqa: F811
    source = tmp_path / 'str_lit_interp.dewy'
    source.write_text(f'main = () => printl({expr})\n')
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert 'with a literal in it puts that value in the text' in checked.stderr, checked.stderr


def test_string_literal_interpolation_lsp_and_clean_forms(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'str_lit.dewy'
    text = 'main = () => printl("{"float"}64")\n'
    source.write_text(text)
    client = Client(Path(compiler).resolve(strict=True), tmp_path)
    try:
        diags = client.set_text(source.as_uri(), text, 1)
        msgs = [d['message'] for d in diags]
        assert any('with a literal in it puts that value in the text' in m for m in msgs), msgs
    finally:
        client.close()

    clean = tmp_path / 'clean.dewy'
    clean.write_text(
        'main = () => {\n'
        '    let x = "hi"\n'
        '    printl("hello {x}")\n'
        '    printl("{" ".repeat(3)}")\n'
        '    printl("nested {"{x}"}")\n'
        '}\n'
    )
    checked = subprocess.run([compiler, 'check', clean], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert 'with a literal in it' not in checked.stderr, checked.stderr
