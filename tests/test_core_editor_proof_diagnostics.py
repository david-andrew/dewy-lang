"""Proof failures published for the user's source document."""
from tests.test_core_editor_diagnostic_help import client, messages  # noqa: F401


def test_refuted_shape_shows_the_written_operands(client, tmp_path):
    text = 'main=()=>printl(row(reshape([1 2 3 4 5 6] 2 3) 2))\n'
    found = messages(client, tmp_path, text, later=True)
    assert any('2 <? reshape([1 2 3 4 5 6] 2 3).length[0]' in msg
               and 'the operands give `2 <? 2`' in msg
               and 'pass a row index smaller than' in msg for msg in found), found


def test_guard_and_write_lines_reach_the_editor(client, tmp_path):
    text = '''use=(x:int64)=>{
    if x >? 0 {
        x=0
        $assert x >? 0
    }
}
main=()=>use(2)
'''
    found = messages(client, tmp_path, text, later=True)
    assert any('guard on line 2 established `x >? 0` before the assignment on line 3' in msg
               and 're-check `if x >? 0` after the assignment on line 3' in msg for msg in found), found
