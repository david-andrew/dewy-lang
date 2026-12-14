"""Signature pages fill in explicit type arguments on every applicable generic form
(lsp_forms, lsp_requests)."""
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

BASE = '''pick = (<A>(x:A):>A => x)
    & (<A B>(x:A y:B):>B => y)
let main = () => {
    size = 3
    LINE
}
'''


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(BASE.replace('LINE', 'size'))
    client = Client(compiler_path(), tmp_path)
    try:
        client.set_text(path.as_uri(), BASE.replace('LINE', 'size'), 1)
        yield client, path, [1]
    finally:
        client.close()


def ask_sig(session, line, needle):
    client, path, version = session
    text = BASE.replace('LINE', line)
    version[0] += 1
    client.set_text(path.as_uri(), text, version[0])
    res = client.request('textDocument/signatureHelp', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(text, needle, len(needle)),
    })
    assert res is not None, f'no signatureHelp for {line!r}'
    return [s['label'] for s in res['signatures']]


def test_zeros_union_type_arg_fills_every_generic_form(session):
    labels = ask_sig(session, 'grid = zeros<0|1>(', 'zeros<0|1>(')
    assert labels == [
        'zeros=(n:int64):>array<0 | 1>',
        'zeros=(...dims:array<int64<(>=? 0)>>):>array<0 | 1 length=[…]>',
    ], labels

    labels = ask_sig(session, 'grid = zeros<0|1>(size size )', 'zeros<0|1>(size size ')
    assert labels == [
        'zeros=(n:int64):>array<0 | 1>',
        'zeros=(...dims:array<int64<(>=? 0)>>):>array<0 | 1 length=[…]>',
    ], labels


def test_zeros_plain_type_arg_fills_every_generic_form(session):
    labels = ask_sig(session, 'grid = zeros<int64>(', 'zeros<int64>(')
    assert labels == [
        'zeros=(n:int64):>array<int64>',
        'zeros=(...dims:array<int64<(>=? 0)>>):>array<int64 length=[…]>',
    ], labels


def test_multi_type_param_family_fills_applicable_forms(session):
    labels = ask_sig(session, 'v = pick<int64>(size)', 'pick<int64>(')
    assert labels == [
        'pick=(x:int64):>int64',
        'pick=<B>(x:int64 y:B):>B',
    ], labels

    labels = ask_sig(session, 'v = pick<int64 string>(size "a")', 'pick<int64 string>(')
    assert 'pick=(x:int64 y:string):>string' in labels, labels
