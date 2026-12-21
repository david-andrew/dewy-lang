"""A byte search of a string's byte view for a constant needle, `(line as array<uint8>).find([b'='])`,
finds char boundaries: the match start when the needle's first byte starts a character, and the
match end when its last byte is ASCII, since no continuation byte follows an ASCII byte in UTF-8
(compiler/facts_text.dewy fact_byte_find_boundaries, read by fact_char_boundary). So
`line.byte_slice(eq + 1)` needs no check, and the help after a text `find` offers that route
(compiler/witness_nodes.dewy wit_found_guard). A non-ASCII needle, a position past the match, another
text's bytes, a fallback position and a written copy of the bytes keep the check.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401

PROVEN = {
    'after': ("(line as array<uint8>).find([b'='])", 'line.byte_slice(eq + 1)', 'vé\n'),
    'before': ("(line as array<uint8>).find([b'='])", 'line.byte_slice(0 eq)', 'ké\n'),
    'text needle': ('(line as array<uint8>).find("=" as array<uint8>)', 'line.byte_slice(eq + 1)', 'vé\n'),
    'pair': ("(line as array<uint8>).find([b'=' b'v'])", 'line.byte_slice(eq + 2)', 'é\n'),
}

GUARDED = '''value_of = (line:string):>string => {
BIND
    if eq + K <=? (line as array<uint8>).length {return line.byte_slice(eq + K)}
    ""
}
main = () => printl(value_of("ké=vé"))
'''

KEPT = {
    'past the match': ('    let eq = (line as array<uint8>).find([b\'=\']) ?? return ""', 2),
    'non-ASCII needle': ('    let eq = (line as array<uint8>).find("é" as array<uint8>) ?? return ""', 1),
    'other text': ('    let other = "a=b"\n    let eq = (other as array<uint8>).find([b\'=\']) ?? return ""', 1),
    'fallback': ('    let eq = (line as array<uint8>).find([b\'=\']) ?? 0', 1),
    'written copy': ('    let bs = line as array<uint8>\n    if bs.length >? 0 {bs[0] = 0x3d}\n    let eq = bs.find([b\'=\']) ?? return ""', 1),
}


def run(compiler, tmp_path, source, *arguments):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, *arguments, path], capture_output=True, text=True, cwd=tmp_path)


@pytest.mark.parametrize('case', list(PROVEN))
def test_a_byte_match_of_ascii_ends_on_a_boundary(compiler, tmp_path, case):
    search, take, output = PROVEN[case]
    source = f'value_of = (line:string):>string => {{\n    let eq = {search} ?? return ""\n    return {take}\n}}\nmain = () => printl(value_of("ké=vé"))\n'
    listed = run(compiler, tmp_path, '$runtime_checks\n' + source, 'check', '--obligations')
    assert listed.returncode == 0 and listed.stdout == '', listed.stdout + listed.stderr
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == output


@pytest.mark.parametrize('case', list(KEPT))
def test_other_byte_positions_keep_the_boundary_check(compiler, tmp_path, case):
    bind, k = KEPT[case]
    result = run(compiler, tmp_path, GUARDED.replace('BIND', bind).replace('K', str(k)), 'check')
    assert result.returncode != 0
    assert f"cannot prove byte_slice's start `eq + {k}` is a char boundary" in result.stderr, result.stderr


def test_the_find_help_offers_the_byte_route(compiler, tmp_path):
    source = 'value_of = (line:string):>string | Missing => {\n    let eq = line.find("=") or_throw\n    return line[eq + 1..]\n}\nmain = () => printl(value_of("key=value") ?? "")\n'
    result = run(compiler, tmp_path, source, 'check')
    assert result.returncode != 0
    assert 'help: or search the bytes, `eq = (line as array<uint8>).find("=" as array<uint8>)`, and take `line.byte_slice(eq + 1)`' in result.stderr, result.stderr


def test_no_byte_route_for_a_non_ascii_needle(compiler, tmp_path):
    source = 'value_of = (line:string):>string | Missing => {\n    let eq = line.find("é") or_throw\n    return line[eq + 1..]\n}\nmain = () => printl(value_of("ké=vé") ?? "")\n'
    result = run(compiler, tmp_path, source, 'check')
    assert result.returncode != 0
    assert 'check the position first' in result.stderr and 'search the bytes' not in result.stderr, result.stderr
