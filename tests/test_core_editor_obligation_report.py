"""Other obligation reports reach the editor whole: headline, witness and repairs."""
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest

TAKE = '''take = (@xs:array<int64> empty:bool):>int64 => {
    if empty xs.truncate(0)
    xs.pop()
}
main = () => {
    let xs:array<int64> = [1]
    printl(take(@xs false))
}
'''

TOTAL = '''total = (xs:array<int>):>int64 => {
    let sum:int = 0
    loop x in xs {sum += x}
    int64(sum)
}
printl(total([1 2]))
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def lines_of(client, tmp_path, source):
    found = messages(client, tmp_path, source, later=True)
    return found, [line for message in found for line in message.split('\n')]


def test_pop_report_reaches_the_editor(client, tmp_path):
    found, lines = lines_of(client, tmp_path, TAKE)
    text = '\n'.join(lines)
    assert 'cannot prove pop() has an element to remove: `xs.pop()` needs `xs.length >? 0`' in text, found
    assert 'note: `xs.length` could be 0 here' in lines, lines
    assert 'help: check it first (`if xs.length >? 0 …`)' in lines, lines
    assert 'help: or stop the program when it fails: `$runtime_assert xs.length >? 0`' in lines, lines


def test_conversion_report_reaches_the_editor(client, tmp_path):
    found, lines = lines_of(client, tmp_path, TOTAL)
    text = '\n'.join(lines)
    assert "cannot prove `sum` fits in int64: it could be outside int64's range" in text, found
    assert 'help: check it first (`if int64.min <=? sum and sum <=? int64.max …`)' in lines, lines
    assert "help: or use `int` for the destination (and the result of `total` too), or convert with `int64<overflow='wrap'>(sum)` " \
        "or `int64<overflow='saturate'>(sum)` to wrap or saturate it" in lines, lines
    assert not any('9223372036854775807' in line for line in lines), lines


def test_exact_integer_destination_help_reaches_hover(client, tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(TOTAL)
    diagnostics = client.set_text(path.as_uri(), TOTAL, 1)
    if not diagnostics:
        while True:
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                diagnostics = message['params']['diagnostics']
                break
    exact = next(d for d in diagnostics if 'use `int` for the destination' in d['message'])
    hover = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': exact['range']['start'],
    })
    assert hover is not None
    assert 'use `int` for the destination' in hover['contents']['value'], hover
