"""Pending empty set[] inference (compiler/pending_sets.dewy): LSP hover and diagnostics."""
from tests.test_core_editor_features import Client, compiler_path


INFERRED = """seen = set[]
loop p in [[1 2] [3 4] [1 2]] {
    if p not in? seen seen.push(p)
}
printl(seen.length)
"""

UNSETTLED = """main = () => {
    let values = set[]
    return 0
}
"""

MISMATCH = """main = () => {
    seen = set[]
    seen = [1 2]
    printl(seen.length)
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


def test_pending_sets_lsp_hover_and_diagnostics(tmp_path):
    """Covers compiler/pending_sets.dewy, intrinsic_expressions, missing_member_checks,
    open_globals, checks_thin, checks_stmt_hooks, checker_call_services."""
    client = Client(compiler_path(), tmp_path)
    try:
        src = tmp_path / 'inferred.dewy'
        src.write_text(INFERRED)
        diags = client.set_text(src.as_uri(), INFERRED, 1)
        assert [d for d in diags if d['severity'] == 1] == [], diags
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': src.as_uri()},
            'position': _pos(INFERRED, 'seen.length'),
        })
        assert hover is not None and 'contents' in hover, hover
        text = hover['contents']['value']
        assert 'set<' in text and 'array<int>' in text, text

        for name, body, needle in [
            ('unsettled.dewy', UNSETTLED, 'cannot infer the type of an empty set'),
            ('mismatch.dewy', MISMATCH, 'cannot use an empty set as'),
        ]:
            path = tmp_path / name
            path.write_text(body)
            found = client.set_text(path.as_uri(), body, 1)
            errs = [d['message'] for d in found if d['severity'] == 1]
            assert any(needle in m for m in errs), (name, errs)
    finally:
        client.close()
