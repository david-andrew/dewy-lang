"""A dimension name a parameter's type binds, `length=[size size]`: typed once where it is
bound; hover on any mention says what binds it and that the others are the same value."""
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''let p1 = (grid:array<0|1 length=[size size]>) => {
    printl"size={size}"
}
let main = () => {
    p1(zeros<0|1>(2 2))
}
'''


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        client.set_text(path.as_uri(), SOURCE, 1)
        yield client, path
    finally:
        client.close()


def at(path, needle):
    return {'textDocument': {'uri': path.as_uri()}, 'position': position(SOURCE, needle)}


def test_hover_on_either_mention_says_what_binds_it(session):
    client, path = session
    for needle in ('size size]', 'size]>', 'size}"'):
        text = client.request('textDocument/hover', at(path, needle))['contents']['value']
        assert text.startswith('```dewy\n(parameter) size: int64\n```'), text
        assert "Bound by `grid`'s type: its length along axis 0." in text, text
        assert "The other `size` (`grid`'s axis 1) is this same value" in text, text


def test_the_binding_is_the_declaration(session):
    client, path = session
    binding = position(SOURCE, 'size size]')
    repeat = position(SOURCE, 'size]>')
    definition = client.request('textDocument/definition', at(path, 'size]>'))
    assert definition['range']['start'] == binding, definition
    highlights = client.request('textDocument/documentHighlight', at(path, 'size]>'))
    kinds = {(h['range']['start']['line'], h['range']['start']['character']): h['kind'] for h in highlights}
    assert kinds[(binding['line'], binding['character'])] == 3, kinds
    assert kinds[(repeat['line'], repeat['character'])] == 2, kinds
    # (its type is shown once, where it is bound)
    hints = client.request('textDocument/inlayHint', {'textDocument': {'uri': path.as_uri()},
                                                     'range': {'start': {'line': 0, 'character': 0}, 'end': {'line': 9, 'character': 0}}})
    on_line = [h for h in hints if h['position']['line'] == 0]
    assert [h['label'] for h in on_line] == [': int64'], on_line
    assert on_line[0]['position'] == {'line': 0, 'character': binding['character'] + 4}, on_line
