"""Proof failures published for the user's source document."""
from tests.test_core_editor_diagnostic_help import client, messages  # noqa: F401


def test_refuted_shape_shows_the_written_operands(client, tmp_path):
    text = 'main=()=>printl(row(reshape([1 2 3 4 5 6] 2 3) 2))\n'
    found = messages(client, tmp_path, text, later=True)
    assert any('`reshape([1 2 3 4 5 6] 2 3).row(2)` needs `reshape([1 2 3 4 5 6] 2 3).length[0] >? 2`' in msg
               and 'note: `reshape([1 2 3 4 5 6] 2 3).length[0]` is 2' in msg for msg in found), found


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


def test_forbidden_callback_read_names_both_formals(client, tmp_path):
    text = '''get=(@x:int64):>int64 & reads<x>=>x
main=():>void=>{
    let f:(@value:int64:>int64 & no_effects)=@get
}
'''
    found = messages(client, tmp_path, text)
    assert any('callback `get` may read `x`, which `no_effects` does not permit' in msg
               and 'replace `no_effects` in the callback type with `reads<value>`' in msg
               for msg in found), found


def test_unordered_sort_key_is_reported_at_the_call(client, tmp_path):
    text = '''Badge:type=[rank:int]
Entry:type=[badge:Badge]
main=()=>{
    let xs=[Entry[Badge[2]] Entry[Badge[1]]]
    printl(xs.sorted(key=(x) => x.badge reverse=true))
}
'''
    found = messages(client, tmp_path, text, later=True)
    assert any('`key=(x) => x.badge` returns Badge' in msg and
               'to sort by `rank`, write `key=(x) => x.badge.rank`' in msg for msg in found), found
