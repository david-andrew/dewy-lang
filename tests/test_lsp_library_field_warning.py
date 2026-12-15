"""A library's own field (`p.__where`) in a program: the warning `dewy check` prints reaches the
editor too (compiler/checker_receivers.dewy asks compiler/checks_member_hooks.dewy field_private
in the editor as well). The name the editor completes stands in a member's place and is not one
(`a.__dewy_complete__` on shared storage would be refused)."""
import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, hover_at, publish


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


WRITE = ('f=()=>{let p:Pool<array<int64>>=[] let h=p.add([42]) let other=p.add([]) p.__where[0]=1 '
         'printl(p[h][0])}\nf()\n')
READ = 'main=()=>{let p:Pool<array<int64>>=[] let h=p.add([42]) printl(p.__where.length) printl(p[h][0])}\n'


def test_library_field_warning_beside_the_error(client, tmp_path):
    path, diags = publish(client, tmp_path, 'pool_slots_reject.dewy', WRITE)
    (w,) = assert_same_as_cli(path, diags, 'warning', "is Pool's own, inside the library")
    assert_same_as_cli(path, diags, 'error', 'is read-only outside the library')
    assert "Pool's own, inside the library" in hover_at(client, path, w)


def test_library_field_warning_alone(client, tmp_path):
    path, diags = publish(client, tmp_path, 'pool_read.dewy', READ)
    assert_same_as_cli(path, diags, 'warning', "is Pool's own, inside the library")
    assert not [d for d in diags if d['severity'] == 1], diags


@pytest.mark.parametrize('text', [
    'main=()=>{let p:Pool<array<int64>>=[] let h=p.add([42]) printl(p.§)}\n',
    'main=()=>{let a=atomic(0) printl(a.§)}\n',
])
def test_completing_a_member_is_not_a_library_field(client, tmp_path, text):
    before, after = text.split('§')
    path, diags = publish(client, tmp_path, 'complete.dewy', before + after)
    response = client.request('textDocument/completion', {
        'textDocument': {'uri': path.as_uri()},
        'position': {'line': before.count('\n'), 'character': len(before.rsplit('\n', 1)[-1])}})
    assert response['items'], response
    assert '__dewy_complete__' not in str(response), response
