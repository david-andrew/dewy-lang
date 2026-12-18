"""Shared checks for diagnostic hints: the message, a repair that compiles, and the hover."""
from __future__ import annotations

from tests.support import ROOT
from tests.test_core_editor import Client
from tests.test_habit_warnings import check_source, run_source


def assert_error(compiler, tmp_path, name: str, source: str, *wanted: str) -> str:
    res = check_source(compiler, tmp_path, name, source)
    assert res.returncode != 0, (name, res.stderr)
    for want in wanted:
        assert want in res.stderr, (name, want, res.stderr)
    return res.stderr


def assert_runs(compiler, tmp_path, name: str, source: str, stdout: str) -> None:
    res = run_source(compiler, tmp_path, name, source)
    assert res.returncode == 0, (name, res.stderr)
    assert res.stdout.strip() == stdout, (name, res.stdout)


def assert_hover(compiler, tmp_path, monkeypatch, source: str, want: str) -> None:
    monkeypatch.setenv('DEWY_CORE_LIB', str(ROOT / 'lib'))
    root = tmp_path / 'lsp'
    root.mkdir(exist_ok=True)
    client = Client(compiler, root)
    try:
        path = root / 'hover.dewy'
        path.write_text(source)
        diags = client.set_text(path.as_uri(), source, 1)
        matching = [d for d in diags if want in d.get('message', '')]
        assert matching, diags
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': matching[0]['range']['start'],
        })
        assert hover is not None
        assert want in hover.get('contents', {}).get('value', ''), hover
    finally:
        client.close()
