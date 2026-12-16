"""dewy_reader.dewy locates the indexed element in a rejected unpacking."""
import pytest

from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, client, hover_at, publish


@pytest.mark.parametrize('target', ['[xs[0] xs[1]]', '(a xs[1])'])
def test_unpack_index_hint(client, tmp_path, target):
    text = f'let xs = [1 2]\nlet a = 0\n{target} = [2 1]\nprintl(xs)\n'
    path, diags = publish(client, tmp_path, 'swap.dewy', text)
    [d] = assert_same_as_cli(path, diags, 'error', 'unpack into names')
    assert d['range']['start']['character'] == target.index('xs')
    assert 'xs.swap(i j)' in hover_at(client, path, d)
