"""A program naming the library's own `__` names gets its error, with the public spelling, in the editor too."""
from tests.test_core_editor_features import Client, compiler_path
import pytest

SOURCE = '''main=()=>{
    let m=__array2([1 2 3 4] 2 2)
    printl(m[1 1])
}
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_internal_name_reaches_the_editor(client, tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    found = client.set_text(path.as_uri(), SOURCE, 1)
    errors = [d for d in found if '`__array2` is internal to the library' in d['message']]
    assert len(errors) == 1, found
    error = errors[0]
    assert error['severity'] == 1, error
    assert error['range']['start']['line'] == 1 and error['range']['start']['character'] == 10, error
    assert 'reshape(data dims...)' in error['message'], error
