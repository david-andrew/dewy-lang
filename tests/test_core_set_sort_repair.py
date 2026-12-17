"""checks_call_errors suggests the comparator-preserving array form in CLI and hover."""
from tests.test_core_cursor_repair import check_repair


def test_set_comparator(tmp_path):
    src = '''later = (a:int b:int) => a >? b
let values:set<int> = [3 4 2]
printl(values.sorted_with(@later))
'''
    fix = '[loop item in values item].sorted_with(@later)'
    check_repair(tmp_path, src, fix, src.replace('values.sorted_with(@later)', fix))
