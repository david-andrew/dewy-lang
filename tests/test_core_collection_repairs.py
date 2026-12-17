"""Actionable checks_compare_hints, checks_call_errors and checks_place_updates diagnostics."""
import pytest

from tests.test_core_cursor_repair import check_repair


@pytest.mark.parametrize('comparison,test', [
    ('pos not=? none', 'pos is? int64'),
    ('none =? pos', 'pos is? Missing'),
])
def test_search_failure(tmp_path, comparison, test):
    source = f'''let keys = [1 2]
let pos = keys.index_of(1)
if {comparison} {{ printl(pos) }}
'''
    check_repair(tmp_path, source, 'if ' + test, source.replace(comparison, test))


def test_sort_set(tmp_path):
    source = '''let d = [3 -> 4 1 -> 2]
let keys = d.keys
keys.sort()
'''
    check_repair(tmp_path, source, 'let ordered = keys.sorted',
                 source.replace('keys.sort()', 'let ordered = keys.sorted\nprintl(ordered)'))


def test_nested_place(tmp_path):
    source = '''Rows:type = [rows:array<array<int>>]
edit = (@row:array<int>) => row.push(3)
test = () => {
    let r = Rows[[[1 2]]]
    let i = 0
    let row = @r.rows[i]
    row.push(3)
    printl(r)
}
test()
'''
    check_repair(tmp_path, source, 'edit(@r.rows[i])', source.replace(
        'let row = @r.rows[i]\n    row.push(3)', 'edit(@r.rows[i])'))
