"""Literal-only interpolations warn in .dewy files (checks_thin_expr, checks_call_hints)."""
import subprocess
from pathlib import Path
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


@pytest.mark.parametrize('expr', [
    '"[0-9]{4}"',
    '"[0-9]{ 4 }"',
    '"{3.14}"',
    '"{true}"',
    '"{false}"',
])
def test_literal_interpolation_warns_in_dewy(compiler, tmp_path, expr):  # noqa: F811
    source = tmp_path / 'lit_interp.dewy'
    text = f'main = () => printl({expr})\n'
    source.write_text(text)
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert 'with a literal in it puts that value in the text' in checked.stderr, checked.stderr
    assert r'\{4\}' in checked.stderr, checked.stderr
    assert 'r"[0-9]{4}"' in checked.stderr, checked.stderr


def test_literal_interpolation_warning_in_lsp_and_clean_forms_silent(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'regex.dewy'
    text = 'main = () => printl("[0-9]{4}")\n'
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
        '    let x = 4\n'
        '    printl(r"[0-9]{4}")\n'
        '    printl("[0-9]\\{4\\}")\n'
        '    printl("[0-9]{x}")\n'
        '    printl("{1 + 2}")\n'
        '    printl(4)\n'
        '}\n'
    )
    checked = subprocess.run([compiler, 'check', clean], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert 'with a literal in it' not in checked.stderr, checked.stderr
