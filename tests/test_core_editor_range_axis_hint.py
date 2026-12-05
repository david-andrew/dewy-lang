"""`t[i ..]` on an array of more than one axis warns that it is the range `i..`, in the editor too."""
from tests.test_core_editor_features import Client, compiler_path
import pytest

SOURCE = '''main=()=>{
    let t=zeros<int>(2 2 2)
    let i=1
    printl(t[i ..])
    let xs=[1 2 3]
    printl(xs[1 ..])
}
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_range_axis_hint_reaches_the_editor(client, tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    found = client.set_text(path.as_uri(), SOURCE, 1)
    hints = [d for d in found if 'is the range `i..` on axis 0' in d['message']]
    assert len(hints) == 1, found
    hint = hints[0]
    assert '`t[i [..]]`' in hint['message'] and '`t[i..]`' in hint['message'], hint
    assert hint['severity'] == 2, hint
    assert hint['range']['start']['line'] == 3, hint
    # (a 1-D array has one axis: `xs[1 ..]` is only ever the range)
    assert not any('`1..`' in d['message'] for d in found), found
