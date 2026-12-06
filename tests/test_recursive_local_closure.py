"""Local recursive closures: LSP hover and diagnostics."""
from tests.test_core_editor_features import Client, compiler_path


VALID = """main = () => {
    count = (n:int):>int => if n <=? 0 0 else 1 + count(n - 1)
    printl(count(3))
}
"""

MISSING_RET = """main = () => {
    count = (n:int) => if n <=? 0 0 else 1 + count(n - 1)
    printl(count(3))
}
"""

NESTED = """main = () => {
    f = (n:int):>int => {
        if n <=? 0 { return 0 }
        g = () => f(n - 1)
        g()
    }
    printl(f(3))
}
"""

ESCAPE = """main = () => {
    f = (n:int):>int => {
        if n <=? 0 { return 0 }
        let g = @f
        g(n - 1)
    }
    printl(f(3))
}
"""


def _pos(text: str, needle: str, nth: int = 0):
    idx = -1
    start = 0
    for _ in range(nth + 1):
        idx = text.index(needle, start)
        start = idx + 1
    line = text[:idx].count('\n')
    col = idx - (text.rfind('\n', 0, idx) + 1)
    return {'line': line, 'character': col}


def test_recursive_local_closure_lsp_hover_and_diagnostics(tmp_path):
    """Covers checker_lambda_body, checks_ident_hooks, checker_scope_symbols,
    checker_call_services, checker_vardecls, lower_group, effect_scan, facts_forgets."""
    client = Client(compiler_path(), tmp_path)
    try:
        src = tmp_path / 'valid.dewy'
        src.write_text(VALID)
        diags = client.set_text(src.as_uri(), VALID, 1)
        assert [d for d in diags if d['severity'] == 1] == [], diags
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': src.as_uri()},
            'position': _pos(VALID, 'count(n - 1)'),
        })
        assert hover is not None and 'contents' in hover, hover
        text = hover['contents']['value']
        assert 'count' in text and 'int' in text, text

        for name, body, needle in [
            ('missing_ret.dewy', MISSING_RET, 'explicit result type'),
            ('nested.dewy', NESTED, 'nested closure'),
            ('escape.dewy', ESCAPE, 'called directly'),
        ]:
            path = tmp_path / name
            path.write_text(body)
            found = client.set_text(path.as_uri(), body, 1)
            errs = [d['message'] for d in found if d['severity'] == 1]
            assert any(needle in m for m in errs), (name, errs)
    finally:
        client.close()
