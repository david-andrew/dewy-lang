"""An error's notes with places reach the editor with the command line's text, each also as related
information at its place: the generic call or instance a body was checked for
(compiler/diagnostic_exit.dewy, compiler/error_display.dewy), and a proof's notes (the contract it
needs). compiler/ide_index.dewy ide_error writes them as N lines."""
import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_lsp_after_error_rounds import lowered
from tests.test_lsp_deadlock_channel_diagnostics import cli

TRAIL = '''Box:type = <T>[
    value:T

    bad = (other:T):>void => {
        value = other + "nope"
    }
]

main = ():>void => {
    let b = Box<int64>[1]
    b.bad(2)
}
'''

CONTRACT = '''pick = (xs:array<int64> i:int64):>addr<(<? xs.length)> => {
    if i <? xs.length return i
    return 0
}
main = ():>void => printl(pick([1 2 3] -1))
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def related_of(diag):
    return [(r['location']['range']['start']['line'], r['location']['range']['start']['character'], r['message'])
            for r in diag.get('relatedInformation', [])]


@pytest.mark.parametrize('name,text,lower', [('trail.dewy', TRAIL, False), ('contract.dewy', CONTRACT, True)])
def test_placed_notes_as_related_information(client, tmp_path, name, text, lower):
    path = tmp_path / name
    path.write_text(text)
    found = cli(path)
    errors = [d for d in found if d[0] == 'error']
    notes = [d for d in found if d[0] == 'note']
    assert len(errors) == 1 and notes, found
    diags = lowered(client, path, text) if lower else client.set_text(path.as_uri(), text, 1)
    [err] = [d for d in diags if d['severity'] == 1]
    assert err['message'].split('\n')[0] == errors[0][3]
    lines = err['message'].split('\n')
    for _, line, ch, msg in notes:
        assert f'note: {msg}' in lines, (msg, lines)
        assert (line, ch, msg) in related_of(err), (notes, err)
    assert all(r['location']['uri'] == path.as_uri() for r in err['relatedInformation'])
