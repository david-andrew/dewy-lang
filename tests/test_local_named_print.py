"""A local named `print` or `printl` says why it cannot be read (compiler/checks_ident_hooks.dewy,
builtin_value_error).

The reader renames `print` and `printl` to the library functions, but not declarations, so a
local `print` read as a value reached the library function and the error said only
"'print' must be called". The error now names the local and the rename that fixes it; a
plain library `print` used as a value keeps the old message. Both show in the editor's hover.
"""
from __future__ import annotations

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.test_habit_warnings import check_source, run_source

LOCAL = 'main = () => {\n    let print = 3\n    printl(print + 1)\n}\n'
PARAM = 'show = (print:int64):>void => printl(print * 2)\nmain = () => show(4)\n'
PRINTL = 'main = () => {\n    let printl = 3\n    printl(printl + 1)\n}\n'
FIXED = {
    'local': 'main = () => {\n    let print_ = 3\n    printl(print_ + 1)\n}\n',
    'param': 'show = (print_:int64):>void => printl(print_ * 2)\nmain = () => show(4)\n',
    'printl': 'main = () => {\n    let printl_ = 3\n    printl(printl_ + 1)\n}\n',
}
VALUE = 'main = () => {\n    let f = print\n}\n'


def test_local_named_print_says_rename(compiler, tmp_path):
    for name, source, shown in [('local', LOCAL, 'print'), ('param', PARAM, 'print'), ('printl', PRINTL, 'printl')]:
        res = check_source(compiler, tmp_path, f'{name}.dewy', source)
        assert res.returncode != 0, (name, res.stderr)
        want = f"'{shown}' here is the library's {shown} function, so the local '{shown}' cannot be read"
        assert want in res.stderr and f'as `{shown}_`' in res.stderr, (name, res.stderr)
        fixed = run_source(compiler, tmp_path, f'{name}_fixed.dewy', FIXED[name])
        assert fixed.returncode == 0, (name, fixed.stderr)
        assert fixed.stdout.strip() in ('4', '8'), (name, fixed.stdout)


def test_library_print_as_value_must_be_called(compiler, tmp_path):
    res = check_source(compiler, tmp_path, 'value.dewy', VALUE)
    assert res.returncode != 0
    assert "'print' must be called" in res.stderr, res.stderr
    assert 'cannot be read' not in res.stderr, res.stderr


def test_local_named_print_in_hover(compiler, tmp_path, monkeypatch):
    monkeypatch.setenv('DEWY_CORE_LIB', str(ROOT / 'lib'))
    root = tmp_path / 'lsp'
    root.mkdir()
    client = Client(compiler, root)
    try:
        path = root / 'local.dewy'
        path.write_text(LOCAL)
        diags = client.set_text(path.as_uri(), LOCAL, 1)
        matching = [d for d in diags if 'cannot be read' in d.get('message', '')]
        assert matching, diags
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': matching[0]['range']['start'],
        })
        assert hover is not None
        assert "the local 'print' cannot be read" in hover.get('contents', {}).get('value', ''), hover
    finally:
        client.close()
