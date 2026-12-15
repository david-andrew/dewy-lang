"""Rust-style `..=` ranges report an inclusive-range error instead of an iterator-place error (dewy_reader)."""
import subprocess
from pathlib import Path
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


@pytest.mark.parametrize('source_text', [
    'loop i in 0..=5 i\n',
    'loop i in 0..=5 { printl(i) }\n',
    'let xs = [loop i in 0..=5 i]\n',
    'let r = 0..=5\n',
    'let xs = [1 2 3 4 5]\nprintl(xs[0..=3])\n',
    'if 3 in? 0..=5 { printl"yes" }\n',
])
def test_dot_dot_eq_reports_inclusive_range_error(compiler, tmp_path, source_text):  # noqa: F811
    source = tmp_path / 'range_eq.dewy'
    source.write_text(source_text)
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode != 0
    assert 'ranges with `..` are already inclusive' in checked.stderr, checked.stderr
    assert 'bind the iterator first' not in checked.stderr, checked.stderr


def test_dot_dot_eq_shows_in_lsp_and_iterator_binding_still_hints(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'range_eq_lsp.dewy'
    text = 'loop i in 0..=5 i\n'
    source.write_text(text)
    client = Client(Path(compiler).resolve(strict=True), tmp_path)
    try:
        diags = client.set_text(source.as_uri(), text, 1)
        msgs = [d['message'] for d in diags]
        assert any('ranges with `..` are already inclusive' in m for m in msgs), msgs
        assert all('bind the iterator first' not in m for m in msgs), msgs
    finally:
        client.close()

    it_source = tmp_path / 'iter_bind.dewy'
    it_source.write_text('loop i in w=0..5 { printl(i) }\n')
    checked = subprocess.run([compiler, 'check', it_source], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode != 0
    assert 'bind the iterator first' in checked.stderr, checked.stderr
