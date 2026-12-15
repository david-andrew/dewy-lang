"""proof_check, lower_group, lower_generators and math_ops check, in the proof-check build, the
proofs the strict policy demands of library contracts, ranges and GPU buffers: each library
panic or runtime check such a proof covers becomes a failed proof naming the site, and a normal
build keeps the plain panic (facts_index_proofs gives the open-range bounds)."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

SHAPES = '''main = () => {
    let r = reshape([1 2 3 4 5 6] 2 3)
    printl(r.length)
    let m = [1.0 2.0; 3.0 4.0]
    let p = m * m
    printl(p[1 1])
    let a = [1 2 3]
    let c = [a ; a]
    printl(c.length)
}
'''
STEPS = '''count = (k:int64):>int64 => {
    let s:int64 = 0
    if k not=? 0 {
        loop i in 0,k..10 { s += 1 }
    }
    s
}
exact = (k:int):>int => {
    let s:int = 0
    if k not=? 0 {
        loop i in int(0),k..int(10) { s += 1 }
    }
    s
}
evens = (k:int64<(not=? 0)>):>generator<int64> => lazy loop i in 0,k..10 { i }
main = () => {
    printl(count(3))
    printl(exact(3))
    loop v in evens(5) printl(v)
}
'''
TRUNCATE = '''main = () => {
    let xs:array<int64> = [1 2 3 4 5]
    let n:int64 = 2
    xs.truncate(n)
    printl(xs.length)
}
'''
GPU = '''P:type=[src:GpuBuffer<int32> dst:GpuBuffer<int32>]
shift=(id:int64 u:P):>void=>{
    if id >=? 0 and id <? u.dst.length and id + 1 <? u.src.length { u.dst[id]=u.src[id+1] }
}
pick=(b:GpuBuffer<int32> i:int64):>int32=>{
    if i >=? 0 and i <? b.length { return b[i] }
    0
}
main=()=>{
    let a=gpu_buffer([int32(1) 2 3 -5])
    let b=gpu_buffer<int32>(3)
    dispatch(compute(@shift) 5 P(a b))
    printl(cpu(b))
    printl(pick(a 2))
    let n:int64 = 4
    let c = gpu_buffer<int32>(n)
    c[1] = 7
    printl(cpu(c 1 2))
    upload(c [int32(9) 8] 2)
    printl(cpu(c))
}
'''
REMOVALS = '''put = (@xs:array<int64> i:int64):>void => {
    if i >=? 0 and i <=? xs.length { xs.insert(8 i) }
}
take = (@xs:array<int64> i:int64):>int64 => if i >=? 0 and i <? xs.length { xs.pop(i) } else { 0 }
main = () => {
    let a:array<int64> = [1 2 3]
    put(@a 1)
    printl(take(@a 2))
    printl(a)
}
'''
BYTES = '''whole = (s:string):>string => s.byte_slice(0 (s as array<uint8>).length)
rest = (s:string):>string => s.byte_slice(0)
word = (b:array<uint8> i:int64):>uint32 => if i >=? 0 and i + 4 <=? b.length { b.read<uint32>(i) } else { 0 }
after = (s:string i:int64):>int64 => if i >=? 0 and i <=? s.length { s.find("b" i) ?? 0 } else { 0 }
pick = (xs:array<int64> ms:array<bool>):>array<int64> => if ms.length =? xs.length { xs[ms] } else { [] }
main = () => {
    printl(whole("abc"))
    printl(rest("abc"))
    printl(word([uint8(1) 2 3 4 5] 1))
    printl(after("abc" 0))
    printl(pick([1 2] [true false]))
}
'''
OPEN_RANGES = '''up = ():>int64 => {
    let count:int64 = 0
    loop i in int8(120),int8(125).. and i <=? int8(127) { count += 1 }
    count
}
down = ():>int64 => {
    let count:int64 = 0
    loop i in int8(-120),int8(-125).. and i >=? int8(-128) { count += 1 }
    count
}
strict = (n:int8):>int64 => {
    let count:int64 = 0
    loop i in int8(100).. and i <? n { count += 1 }
    count
}
main = () => printl("{up()} {down()} {strict(int8(120))}")
'''


def build(compiler, source, tmp_path, name, *, checked, monkeypatch):  # noqa: F811
    monkeypatch.setenv('DEWY_SOFTWARE', '1')
    program = tmp_path / f'{name}.dewy'
    program.write_text(source)
    binary = tmp_path / f'{name}-{checked}'
    report = tmp_path / f'{name}-{checked}.sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    subprocess.run([compiler, *(['--internal-proof-check'] if checked else []), 'build', program, '-o', binary],
                   capture_output=True, check=True, timeout=patience(120))
    run = subprocess.run([binary], capture_output=True, timeout=patience(15))
    return program, binary, run, (report.read_text().splitlines() if report.exists() else [])


@pytest.mark.parametrize('name, source, kinds', [
    ('shapes', SHAPES, {'shape contract'}),
    ('steps', STEPS, {'range step'}),
    ('truncate', TRUNCATE, {'truncate count'}),
    ('removals', REMOVALS, {'insert position', 'index bounds'}),
    ('bytes', BYTES, {'byte slice', 'byte read', 'find start', 'shape contract'}),
    ('gpu', GPU, {'GPU buffer index', 'GPU buffer range'}),
])
def test_library_contracts_ranges_and_buffers_are_checked_proofs(compiler, tmp_path, monkeypatch, name, source, kinds):  # noqa: F811
    program, binary, run, report = build(compiler, source, tmp_path, name, checked=True, monkeypatch=monkeypatch)
    assert run.returncode == 0, run.stderr
    plain = build(compiler, source, tmp_path, name, checked=False, monkeypatch=monkeypatch)
    assert plain[2].stdout == run.stdout
    text = binary.read_bytes()
    for kind in sorted(kinds):
        # the site is reported as compiled, and its failure path names the proof, in the checked build only
        assert any(row.startswith(f'{kind}\t{program}:') for row in report), (kind, report)
        assert f'proof violated at {program}:'.encode() in text and f': {kind}'.encode() in text
        assert f': {kind}'.encode() not in plain[1].read_bytes()


def test_a_bound_at_the_types_end_is_how_a_range_finishes_not_a_failed_proof(compiler, tmp_path, monkeypatch):  # noqa: F811
    # `i <=? int8(127)` bounds nothing below the end of int8: reaching it is the loop's end, as in a normal build
    program, binary, run, _ = build(compiler, OPEN_RANGES, tmp_path, 'ranges', checked=True, monkeypatch=monkeypatch)
    assert (run.returncode, run.stdout) == (0, b'2 2 20\n'), run.stderr
    # while a strict bound (`i <? n`) ends the loop before the counter can pass the end, so that end is a proof
    text = binary.read_bytes()
    assert f'proof violated at {program}:13: open range end'.encode() in text
    assert f'proof violated at {program}:3: open range end'.encode() not in text
    assert f'proof violated at {program}:8: open range end'.encode() not in text
