"""LSP diagnostics for syssweep systems-programming proof and witness fixes."""
# Covers compiler/facts_compare.dewy, compiler/facts_progress.dewy,
# compiler/facts_joins.dewy, compiler/facts_loops.dewy,
# compiler/witness_ops.dewy.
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


def test_syssweep_proofs_and_parens_in_lsp(client, tmp_path):
    source = (
        'S:type = [n:int64 = 0]\n'
        'bump = (@s:S v:int64):>void => { s.n = v }\n'
        'read_s = (s:S):>int64? => s.n\n'
        'tail_sum = (src:array<uint8>):>int64 => {\n'
        '    let n = src.length\n'
        '    let i:int64 = 0\n'
        '    loop i + 3 <=? n { i += 3 }\n'
        '    let rem = n - i\n'
        '    if rem =? 1 { return int64(src[i]) }\n'
        '    if rem =? 2 { return int64(src[i]) + int64(src[i + 1]) }\n'
        '    0\n'
        '}\n'
        'lz_scan = (src:array<uint8>):>int64 => {\n'
        '    let n = src.length\n'
        '    let pos:int64 = 0\n'
        '    loop pos <? n {\n'
        '        let best_len:int64 = 0\n'
        '        let j:int64 = 0\n'
        '        loop j <? pos {\n'
        '            let max_l = n - pos\n'
        '            if max_l >? 255 { max_l = 255 }\n'
        '            let l:int64 = 0\n'
        '            loop l <? max_l and src[j + l] =? src[pos + l] { l += 1 }\n'
        '            if l >? best_len { best_len = l }\n'
        '            j += 1\n'
        '        }\n'
        '        if best_len >=? 3 { pos += best_len } else { pos += 1 }\n'
        '    }\n'
        '    pos\n'
        '}\n'
        'rle_scan = (src:array<uint8> start0:int64):>int64 => {\n'
        '    let n = src.length\n'
        '    if start0 <? 0 or start0 >=? n { return 0 }\n'
        '    let i = start0\n'
        '    let start = i\n'
        '    let lit:int64 = 0\n'
        '    loop i <? n and lit <? 128 {\n'
        '        if src[i] =? uint8(0) { break }\n'
        '        i += 1\n'
        '        lit += 1\n'
        '    }\n'
        '    let acc:int64 = 0\n'
        '    loop t in [0..lit) { acc += int64(src[start + t]) }\n'
        '    acc\n'
        '}\n'
        'vm_step = (ops:array<uint8>):>int64<overflow=\'wrap\'> => {\n'
        '    let stack:array<int64<overflow=\'wrap\'> length=64> = []\n'
        '    let sp:int64 = 0\n'
        '    let ip:int64 = 0\n'
        '    loop ip <? ops.length {\n'
        '        let op = ops[ip]\n'
        '        ip += 1\n'
        '        if op =? uint8(1) {\n'
        '            if sp >=? 64 { break }\n'
        '            stack[sp] = int64<overflow=\'wrap\'>(ip)\n'
        '            sp += 1\n'
        '        } else if op =? uint8(2) {\n'
        '            if sp <? 2 { break }\n'
        '            sp -= 1\n'
        '            stack[sp - 1] = stack[sp - 1] + stack[sp]\n'
        '        } else { break }\n'
        '    }\n'
        '    if sp >? 0 { stack[sp - 1] } else { int64<overflow=\'wrap\'>(0) }\n'
        '}\n'
        'pool_sum = ():>int64 => {\n'
        '    let s = S[]\n'
        '    let acc:int64 = 0\n'
        '    loop idx in [0..16) {\n'
        '        bump(@s 1000 + idx)\n'
        '        let v = read_s(s)\n'
        '        if v is? none or v not=? 1000 + idx { panic("bad") }\n'
        '        acc += v\n'
        '    }\n'
        '    acc\n'
        '}\n'
        'align = (channels:uint16 bits:uint16):>uint16 => uint16(channels * (bits // 8))\n'
        'main = ():>void => {\n'
        '    printl(tail_sum([uint8(1)]))\n'
        '    printl(lz_scan([uint8(1)]))\n'
        '    printl(rle_scan([uint8(1)] 0))\n'
        '    printl(vm_step([uint8(1)]))\n'
        '    printl(pool_sum)\n'
        '    printl(align(uint16(2) uint16(16)))\n'
        '}\n'
    )
    msgs = messages(client, tmp_path, source, 'syssweep_lsp.dewy', later=True)
    assert len(msgs) == 1, msgs
    assert 'cannot prove `channels*(bits // 8)` fits in uint16' in msgs[0], msgs
