"""An index bounds report reaches the editor whole: its headline, witness and repairs."""
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest

SETTING = '''setting = (line:string) => {
    parts = line.split("=")
    "{parts[0]} is {parts[1]}"
}
printl(setting("volume=11"))
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_index_bounds_report_reaches_the_editor(client, tmp_path):
    found = messages(client, tmp_path, SETTING, later=True)
    lines = [line for message in found for line in message.split('\n')]
    text = '\n'.join(lines)
    assert 'cannot prove index is in bounds: `parts[1]` needs `parts.length >? 1`' in text, found
    assert 'note: `parts.length` could be 1 here' in lines, lines
    assert 'help: check the length first (`if parts.length >? 1 …`), or use `parts.get(1)`, ' \
        'which gives `none` instead' in lines, lines
    assert 'help: or stop the program when it fails: `$runtime_assert parts.length >? 1`' in lines, lines
