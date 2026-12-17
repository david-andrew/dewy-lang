"""witness_ops gives the caller condition for a table used as a second index."""
import subprocess

from tests.test_core_cursor_repair import check_repair
from tests.test_core_editor_features import compiler_path
from tests.waiting import patience


def test_offset_guard(tmp_path):
    source = '''matches = (at:int offsets:array<int> text:string) => {
    at + offsets[at] <? text.length and text[offsets[at]] =? text[at + offsets[at]]
}
printl(matches(1 [0 0] "aa"))
printl(matches(0 [] ""))
printl(matches(0 [-1] "a"))
'''
    guard = '0 <=? at <? offsets.length and offsets[at] >=? 0 and '
    check_repair(tmp_path, source, guard + '…', source.replace('    at +', '    ' + guard + 'at +'))


def test_other_length_does_not_justify_the_offset(tmp_path):
    path = tmp_path / 'other.dewy'
    path.write_text('''probe = (i:int a:array<int> s:string limit:string) => {
    i + a[i] <? limit.length and s[a[i]] =? s[i + a[i]]
}
printl(probe(1 [0 0] "" "abc"))
''')
    checked = subprocess.run([compiler_path(), 'check', path], capture_output=True, text=True,
                             timeout=patience(30))
    assert checked.returncode != 0 and 'i <? a.length' in checked.stderr
    assert 'starting the predicate' not in checked.stderr
