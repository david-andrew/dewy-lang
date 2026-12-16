"""witness_nodes gives a guard even when a matching prefix can be empty."""
from tests.test_core_cursor_repair import check_repair


def test_empty_prefix_repair(tmp_path):
    source = '''drop = (text:string sign:string):>string => {
    if not text.startswith(sign) return ""
    text[1..]
}
printl(drop("" ""))
'''
    check_repair(tmp_path, source, 'handle an empty string with `if text.is_empty`',
                 source.replace('if not text.startswith', 'if text.is_empty or not text.startswith'))
