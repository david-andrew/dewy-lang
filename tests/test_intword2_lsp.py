"""LSP diagnostics for bit-op int intermediates and int transmute suggestions."""
# Covers compiler/checks_cast_hooks.dewy, compiler/exact_count_bounds.dewy,
# compiler/exact_fact_transfer.dewy, compiler/exact_finalization.dewy,
# compiler/exact_preparation.dewy, compiler/facts_numeric.dewy,
# compiler/lower_group.dewy, compiler/math_ops.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_intword2_bitops_and_transmute_in_lsp(client, tmp_path):
    clean_source = (
        "I32:type = int32<overflow='wrap'>\n"
        'pack_ok = (src:array<uint8> a:int32 k:uint8 u:uint64):>I32 => {\n'
        '    if src.length <? 4 { return I32(0) }\n'
        '    let v = (uint32(src[0]) << 16) | (uint32(src[1]) << 8) | uint32(src[2])\n'
        '    let s = (a << 16) | int32(src[0])\n'
        '    let g = if k <=? uint8(24) { uint32(src[0]) << k } else { 0 }\n'
        '    let m = (u >> 32) | (u & uint64(0xffffffff))\n'
        '    let w:uint32 = uint32(src[0]) | (uint32(src[1]) << 8) | (uint32(src[2]) << 16) | (uint32(src[3]) << 24)\n'
        '    let _ = v + s + g + m\n'
        '    w transmute I32\n'
        '}\n'
        'bad_narrow = (x:int):>uint32 => uint32(x)\n'
        'main = ():>void => {\n'
        '    printl(pack_ok([uint8(1) uint8(2) uint8(3) uint8(4)] int32(-3) uint8(8) uint64(9)))\n'
        '    printl(bad_narrow(1 << 40))\n'
        '}\n'
    )
    clean_msgs = messages(client, tmp_path, clean_source, 'intword2_clean.dewy', later=True)
    assert len(clean_msgs) == 1, clean_msgs
    assert 'cannot prove `x` fits in uint32' in clean_msgs[0], clean_msgs

    bad_source = (
        "I32:type = int32<overflow='wrap'>\n"
        'decode_i32 = (code:array<uint8>):>I32 => {\n'
        '    if code.length <? 4 { return I32(0) }\n'
        '    let u = uint32(code[0])\n'
        '        | (uint32(code[1]) << 8)\n'
        '        | (uint32(code[2]) << 16)\n'
        '        | (uint32(code[3]) << 24)\n'
        '    u transmute I32\n'
        '}\n'
        'main = ():>void => {\n'
        '    printl(decode_i32([uint8(1) uint8(2) uint8(3) uint8(4)]))\n'
        '}\n'
    )
    bad_msgs = messages(client, tmp_path, bad_source, 'intword2_bad.dewy')
    assert len(bad_msgs) == 1, bad_msgs
    assert 'transmute requires an explicit fixed-width type' in bad_msgs[0], bad_msgs
    assert 'let w:uint32 = ...' in bad_msgs[0], bad_msgs
    assert "uint32<overflow='wrap'>" in bad_msgs[0], bad_msgs
