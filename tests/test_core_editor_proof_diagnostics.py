"""Proof failures published for the user's source document."""
from tests.test_core_editor_diagnostic_help import client, messages  # noqa: F401


def test_refuted_shape_shows_the_written_operands(client, tmp_path):
    text = 'main=()=>printl(row(reshape([1 2 3 4 5 6] 2 3) 2))\n'
    found = messages(client, tmp_path, text, later=True)
    assert any('2 <? reshape([1 2 3 4 5 6] 2 3).length[0]' in msg
               and 'the operands give `2 <? 2`' in msg
               and 'pass a row index smaller than' in msg for msg in found), found
