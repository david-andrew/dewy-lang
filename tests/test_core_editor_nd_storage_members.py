"""An n-dimensional array's storage fields are the library's: the editor shows the Dewy spellings."""
from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_shape_member_points_to_length(client, tmp_path):
    found = messages(client, tmp_path, 'let grid = zeros<int64>(2 3)\nprintl(grid.shape[0])\n')
    assert any('an array has no `.shape` member: its dimensions are `grid.length` '
               '(`grid.length[0]` is the first)' in m for m in found), found


def test_data_member_points_to_flatten(client, tmp_path):
    found = messages(client, tmp_path, 'let m = reshape([1 2 3 4] 2 2)\nprintl(transpose(m).data)\n')
    assert any('an array has no `.data` member: `flatten(transpose(m))` gives its elements in row-major order' in m
               for m in found), found


def test_rank_need_names_the_access(client, tmp_path):
    source = ('make = (dims:array<int64>) => {\n    $runtime_checks\n    reshape(fill(0 4) dims...)\n}\n'
              'main = () => {\n    let dims = [loop w in (console.read_line() ?? "2 2").split int64(w) ?? 1]\n'
              '    let g = make(dims)\n    printl(g[0 0])\n}\n')
    found = messages(client, tmp_path, source, later=True)
    lines = [line for message in found for line in message.split('\n')]
    assert any('cannot prove index is in bounds: `g[0 0]` needs `g.length.length =? 2`' in m for m in found), found
    assert 'help: check its rank first (`if g.length.length =? 2 …`)' in lines, lines


def test_slice_selector_says_what_it_needs(client, tmp_path):
    source = 'main = () => {\n    let m = zeros<int64>(3 3)\n    let picks = [int64(console.read_line() ?? "0") ?? 0]\n    printl(flatten(m[picks [..]]))\n}\n'
    found = messages(client, tmp_path, source, later=True)
    text = '\n'.join(found)
    assert 'cannot prove index is in bounds: `m[picks [..]]` needs every index on axis 0 to be at least 0' in text, found
    assert 'contract' not in text, found
