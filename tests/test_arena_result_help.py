"""The array.get propagation repair in error_ops is available on hover."""

import pytest

from tests.support import ROOT
from tests.test_core_editor_features import Client, compiler_path


@pytest.mark.parametrize(('name', 'source', 'expected'), [
    ('arena', (ROOT / 'tests/cases/arena_result_help/plain.dewy').read_text(), True),
    ('custom', '''Box:type = [
    get = (id:int):>int? => if id =? 0 { 42 } else { none }
]
read = (box:Box id:int):>int | error => box.get(id) or_throw
printl(read(Box[] 0) or_throw)
''', False),
    ('optional_element', '''read = (xs:array<int?> id:int):>int | error => xs.get(id) or_throw
printl(read([42] 0) or_throw)
''', False),
])
def test_propagation_from_named_index(tmp_path, name, source, expected):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    client = Client(compiler_path(), tmp_path)
    try:
        diagnostics = client.set_text(path.as_uri(), source, 1)
        failure = next(d for d in diagnostics if 'or_throw cannot propagate none' in d['message'])
        hover = client.request('textDocument/hover', {
            'textDocument': {'uri': path.as_uri()}, 'position': failure['range']['start'],
        })
        for text in (failure['message'], hover['contents']['value']):
            assert ('addr<(<?' in text) == expected, text
            if expected:
                assert 'addr<(<? tree.nodes.length)>' in text
                assert 'tree.nodes[id]' in text
    finally:
        client.close()
