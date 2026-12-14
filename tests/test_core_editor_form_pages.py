"""A function family in the editor: signature help pages through the forms that fit the call as
typed so far, hover lists only those, and help opens while the call is still being written."""
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

BASE = '''let main = () => {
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


def ask(session, method, line, needle, offset=None):
    client, path, version = session
    text = BASE.replace('LINE', line)
    version[0] += 1
    client.set_text(path.as_uri(), text, version[0])
    at = len(needle) if offset is None else offset
    return client.request(method, {'textDocument': {'uri': path.as_uri()}, 'position': position(text, needle, at)})


def pages(result):
    return [s['label'] for s in result['signatures']], result['activeSignature'], result['activeParameter']


def test_server_triggers_on_open_paren_and_space(session):
    client, _, _ = session
    triggers = client.capabilities['signatureHelpProvider']['triggerCharacters']
    assert '(' in triggers and ' ' in triggers, triggers


def test_type_arguments_leave_only_generic_forms(session):
    # (zeros<0|1>(: the forms that take a type argument, while the call is still open)
    labels, active, parameter = pages(ask(session, 'textDocument/signatureHelp', 'grid = zeros<0|1>(', 'zeros<0|1>('))
    assert len(labels) == 2 and all('<0 | 1' in label or '<T>' in label for label in labels), labels
    assert '...dims' in labels[active] and parameter == 0, (labels, active)
    labels, active, parameter = pages(ask(session, 'textDocument/signatureHelp', 'grid = zeros<0|1>(size size )', 'zeros<0|1>(size size '))
    assert len(labels) == 2 and '...dims' in labels[active], (labels, active)
    # (a rest parameter stays the active one past its first argument)
    assert parameter == 0, parameter


def test_arguments_typed_choose_the_form(session):
    labels, active, _ = pages(ask(session, 'textDocument/signatureHelp', 'g = zeros(size size ', 'zeros(size size '))
    assert len(labels) == 4 and '...dims' in labels[active], (labels, active)
    labels, active, _ = pages(ask(session, 'textDocument/signatureHelp', 'g = zeros(size)', 'zeros('))
    assert labels[active] == 'zeros=(n:int64):>array<float64>', (labels, active)


def test_the_annotation_assigned_to_chooses_the_form(session):
    line = 'let g:array<float64 length=[size size]> = zeros('
    labels, active, _ = pages(ask(session, 'textDocument/signatureHelp', line, 'zeros('))
    assert labels[active] == 'zeros=(...dims:array<int64<(>=? 0)>>):>array<float64 length=[…]>', (labels, active)
    line = 'let g:array<int64 length=[size size]> = zeros()'
    labels, active, _ = pages(ask(session, 'textDocument/signatureHelp', line, 'zeros('))
    assert 'int64 length' in labels[active] and 'float64' not in labels[active], (labels, active)
    line = 'let g:array<float64> = zeros('
    labels, active, _ = pages(ask(session, 'textDocument/signatureHelp', line, 'zeros('))
    assert labels[active] == 'zeros=(n:int64):>array<float64>', (labels, active)


def test_hover_lists_only_the_forms_that_fit(session):
    hover = ask(session, 'textDocument/hover', 'grid = zeros<0|1>(size size)', 'zeros<', 1)['contents']['value']
    assert hover.startswith('```dewy\nzeros=(...dims:array<int64<(>=? 0)>>):>array<0 | 1 length=[…]>\n```'), hover
    assert 'Form 4 of 4, the only one that fits this call.' in hover, hover
    assert 'zeros=(n:int64):>array<float64>' not in hover, hover
    hover = ask(session, 'textDocument/hover', 'g = zeros(size size)', 'zeros(', 1)['contents']['value']
    assert 'Form 2 of 4; the others that fit this call:' in hover, hover
    assert 'zeros=<T>(...dims' in hover and 'zeros=(n:int64)' not in hover, hover
    assert "(2 other forms don't fit this call)" in hover, hover
    # (one argument: every form could take it)
    hover = ask(session, 'textDocument/hover', 'g = zeros(size)', 'zeros(', 1)['contents']['value']
    assert 'Form 1 of 4; the others:' in hover, hover
