"""The case runner's `# stdin:` header: escapes, and \\xNN for a raw byte (input that is not UTF-8)."""
from tools import cases


def test_case_stdin_bytes(tmp_path):
    assert cases.unescape_bytes(r'a\xffb\xe2\x82\n') == b'a\xffb\xe2\x82\n'
    assert cases.unescape_bytes(r'caf\xC3\xA9 é\t\\x') == 'café é\t\\x'.encode()
    assert cases.unescape_bytes(r'\x4') == b'\\x4'
    path = tmp_path / 'raw.dewy'
    path.write_text('# stdin: ok\\x80\\n\nmain=()=>0\n')
    assert cases.parse(path, tmp_path).stdin == b'ok\x80\n'
