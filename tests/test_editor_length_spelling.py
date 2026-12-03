"""Container length is a field in Dewy completions."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client


@pytest.mark.parametrize('binding', [
    'xs:array<int64 length=2> = [20 22]',
    'xs = [20 22]',
    'xs = "text"',
    'xs = ["red"->20]',
    'xs = set[20 22]',
])
def test_length_completion(compiler, tmp_path, binding):
    source = tmp_path / 'main.dewy'
    before = f'main=()=>{{let {binding}\n    xs.'
    source.write_text(before + 'length}')
    client = Client(compiler, tmp_path)
    try:
        client.set_text(source.as_uri(), source.read_text(), 1)
        response = client.request('textDocument/completion', {
            'textDocument': {'uri': source.as_uri()},
            'position': {'line': 1, 'character': len('    xs.')},
        })
        items = {item['label']: item for item in response['items']}
        assert 'len' not in items
        assert items['length']['detail'] == 'int64'
    finally:
        client.close()


def test_builtin_length_is_absent_from_free_function_completions(compiler, tmp_path):
    source = tmp_path / 'main.dewy'
    source.write_text('main=()=>{printl(42)}')
    client = Client(compiler, tmp_path)
    try:
        client.set_text(source.as_uri(), source.read_text(), 1)
        response = client.request('textDocument/completion', {
            'textDocument': {'uri': source.as_uri()},
            'position': {'line': 0, 'character': len('main=()=>{')},
        })
        labels = {item['label'] for item in response['items']}
        assert 'printl' in labels
        assert 'len' not in labels
    finally:
        client.close()
