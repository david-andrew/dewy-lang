"""Match arms separated by `;` or `,` report at the separator, show on hover,
and offer an LSP quick fix that replaces the separator with a space."""
# Covers compiler/dewy_reader.dewy, compiler/lsp_fixes.dewy, and compiler/lsp_text.dewy.
from tests.test_core_editor_features import Client, compiler_path
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def _apply_edit(text: str, edit: dict) -> str:
    lines = text.splitlines(keepends=True)

    def offset_of(pos: dict) -> int:
        return sum(len(lines[i]) for i in range(pos['line'])) + pos['character']

    start = offset_of(edit['range']['start'])
    end = offset_of(edit['range']['end'])
    return text[:start] + edit['newText'] + text[end:]


@pytest.mark.parametrize('sep,line,col', [
    (';', "    '0' => 0; '1' => 1\n", 12),
    (',', "    '0' => 0, '1' => 1\n", 12),
    (';', "    '0' => 0;'1' => 1\n", 12),
    (',', "    '0' => 0,'1' => 1\n", 12),
    (',', "    '0' => { a = 1; a + 2 }, '1' => 1\n", 27),
])
def test_match_arm_separator_diagnostic_hover_and_quickfix(client, tmp_path, sep, line, col):
    source = (
        "hex_val = (c:char):>int => match c {\n"
        f"{line}"
        "    _ => 0\n"
        "}\n"
        "main = () => printl(hex_val('1'))\n"
    )
    path = tmp_path / 'match_sep.dewy'
    path.write_text(source)
    uri = path.as_uri()
    diags = client.set_text(uri, source, 1)
    expected_msg = f"unexpected `{sep}` in `match` arms: arms on one line are separated by spaces"
    hits = [d for d in diags if expected_msg in d['message']]
    assert len(hits) == 1, diags
    start = hits[0]['range']['start']
    assert start == {'line': 1, 'character': col}, hits

    hover = client.request('textDocument/hover', {
        'textDocument': {'uri': uri},
        'position': start,
    })
    assert hover is not None and expected_msg in hover['contents']['value'], hover

    actions = client.request('textDocument/codeAction', {
        'textDocument': {'uri': uri},
        'range': hits[0]['range'],
        'context': {'diagnostics': hits},
    })
    assert len(actions) == 1, actions
    assert actions[0]['kind'] == 'quickfix', actions[0]
    assert actions[0]['isPreferred'] is True, actions[0]
    edits = actions[0]['edit']['changes'][uri]
    assert edits == [{
        'range': {
            'start': {'line': 1, 'character': col},
            'end': {'line': 1, 'character': col + 1},
        },
        'newText': ' ',
    }], edits

    fixed = _apply_edit(source, edits[0])
    after = client.set_text(uri, fixed, 2)
    assert not [d for d in after if d['severity'] == 1], after
