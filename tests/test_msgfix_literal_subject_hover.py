"""A refused literal is shown as written in the diagnostic and in its LSP hover, not as "the value"."""
# Covers compiler/witness_nodes.dewy and compiler/expr_source_hints.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path

PRELUDE = '''Grid:type = array<int64 length=[2 2]>

Stack:type = [items:array<int>
  length = ():>int64 => items.length ]

peek = (s:Stack<s.length >? 0>):>int => s.items[0]

'''

CASES = [
    ('let g:Grid = [[1 2 3] [4 5 6]]\n    printl(g)', '[[1 2 3] [4 5 6]]'),
    ('let c:char = "aé"', '"aé"'),
    ('printl(peek(Stack[[]]))', 'Stack[[]]'),
]


@pytest.mark.parametrize('statement, shown', CASES)
def test_hover_shows_the_refused_literal(tmp_path, statement, shown):
    source = PRELUDE + 'main = ():>void => {\n    ' + statement + '\n}\n'
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), source, 1)
        # (the proof's errors may come in a later publish than the checker's)
        for _ in range(8):
            if any(d['severity'] == 1 for d in diags):
                break
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                diags = message['params']['diagnostics']
        errors = [d['message'] for d in diags if d['severity'] == 1]
        assert any(f'refinement refuted: {shown} violates' in message for message in errors), errors
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()},
            'position': next(d for d in diags if d['severity'] == 1)['range']['start'],
        })
        assert hover is not None, 'missing hover'
        text = hover['contents']['value']
        assert f'refinement refuted: {shown} violates' in text and 'the value' not in text, text
    finally:
        client.close()

