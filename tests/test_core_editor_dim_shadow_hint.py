"""A dimension name that hides a prelude function (`length=[size size]`) gives a hint (not a
warning) in the LSP when the body calls `size(...)` (juxtapose, ide_ops, checks_place_updates)."""
import subprocess
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor_features import Client, compiler_path
from tests.waiting import patience


@pytest.fixture
def client(tmp_path):
    c = Client(compiler_path(), tmp_path)
    try:
        yield c
    finally:
        c.close()


def test_dimension_hiding_prelude_call_emits_lsp_hint_not_warning(client, compiler, tmp_path):  # noqa: F811
    source = (
        'count = (g:array<int64 length=[size size]>) => printl(size(g))\n'
        'main = () => count(zeros<int64>(3 3))\n'
    )
    path = tmp_path / 'dim_call.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    hints = [d for d in diags if d['severity'] == 3]
    warnings = [d for d in diags if d['severity'] == 2]
    assert not warnings, diags
    assert len(hints) == 1, diags
    msg = hints[0]['message']
    assert '`size` here is a dimension of `g`' in msg and 'hides the prelude function `size`' in msg, msg
    assert hints[0]['range']['start'] == {'line': 0, 'character': source.index('size(g)')}, hints[0]

    checked = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert 'warning:' not in checked.stderr, checked.stderr


def test_dimension_hiding_prelude_call_with_error_still_shows_hint(client, tmp_path):
    source = (
        'count = (g:array<0|1 length=[size size]>) => printl(size(g))\n'
        'main = () => count(zeros<0|1>(3 3))\n'
    )
    path = tmp_path / 'dim_err.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    hints = [d for d in diags if d['severity'] == 3]
    warnings = [d for d in diags if d['severity'] == 2]
    errors = [d for d in diags if d['severity'] == 1]
    assert not warnings, diags
    assert len(hints) == 1 and 'hides the prelude function `size`' in hints[0]['message'], diags
    assert len(errors) >= 1, diags


def test_dimension_without_call_emits_no_hint(client, tmp_path):
    source = (
        'show = (g:array<0|1 length=[size size]>) => printl"size={size}"\n'
        'main = () => show(zeros<0|1>(3 3))\n'
    )
    path = tmp_path / 'dim_clean.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    assert not diags, diags


def test_ordinary_local_hiding_prelude_still_warns(client, tmp_path):
    source = (
        'main = () => {\n'
        '    let size:int64 = 3\n'
        '    let g = zeros<int64>(2 2)\n'
        '    printl(size(g))\n'
        '}\n'
    )
    path = tmp_path / 'local_shadow.dewy'
    path.write_text(source)
    diags = client.set_text(path.as_uri(), source, 1)
    warnings = [d for d in diags if d['severity'] == 2]
    assert any('hides the function `size`' in w['message'] for w in warnings), diags
