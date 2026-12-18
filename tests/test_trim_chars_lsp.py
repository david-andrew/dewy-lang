"""Hover and signature help for `trim_start(chars)` and `trim_end(chars)`."""
from tests.test_core_editor_features import Client, compiler_path, position
import pytest

SOURCE = '''let main = () => {
    let a = "--x--".trim_start("-")
    let b = "--x--".trim_end("-")
    printl"{a} {b}"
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


def request(client, path, method, needle, offset):
    params = {'textDocument': {'uri': path.as_uri()}, 'position': position(SOURCE, needle, offset)}
    return client.request(method, params)


def test_hover_shows_the_chars_forms(session):
    client, path = session
    start = request(client, path, 'textDocument/hover', 'trim_start', 2)['contents']['value']
    assert 'chars:string' in start and 'from the start' in start, start
    end = request(client, path, 'textDocument/hover', 'trim_end', 2)['contents']['value']
    assert 'chars:string' in end and 'from the end' in end, end


def test_signature_help_names_chars(session):
    client, path = session
    result = request(client, path, 'textDocument/signatureHelp', 'trim_end("-")', len('trim_end('))
    labels = [s['label'] for s in result['signatures']]
    assert any('chars:string' in label for label in labels), labels
