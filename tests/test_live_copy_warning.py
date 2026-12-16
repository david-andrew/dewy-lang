"""checks_loop_copies.dewy warns about unread writes to live array bindings."""
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_lsp_deadlock_channel_diagnostics import assert_same_as_cli, cli, client, hover_at, publish


SOURCE = (Path(__file__).parent / 'cases/live_copy_warning/weights.dewy').read_text()


def test_live_copy_warning(client, tmp_path):
    path, diags = publish(client, tmp_path, 'weights.dewy', SOURCE)
    [d] = assert_same_as_cli(path, diags, 'warning', 'copy of the element')
    assert d['range']['start']['line'] == 7
    assert 'loop @u in net.units' in hover_at(client, path, d)


@pytest.mark.parametrize('source', [
    SOURCE.replace('u in @net.units', '@u in net.units'),
    SOURCE.replace('u.bias -= gradient', 'u.bias -= gradient\n        if gradient >? 0 printl(u.bias)'),
    SOURCE.replace('let gradient', 'defer { printl(u) }\n        let gradient'),
    SOURCE.replace('u.bias -= gradient', 'u.bias -= gradient\n        if net.units.length <? 2 net.units.push(u)'),
])
def test_live_copy_observed(compiler, tmp_path, source):
    path = tmp_path / 'observed.dewy'
    path.write_text(source)
    assert not cli(path)
