"""opt_rewrite may follow equal pointer offsets only through an exact round trip."""
import re
import subprocess

import pytest

from tests.support import compiler
from tests.waiting import patience


PROGRAM = """$runtime_checks
W:type=int64<overflow='wrap'>
let xs:array<W>=[]
read_back=(i:W):>W=>$unsafe {
    if i <? 0 {return read_back(0)}
    let h=(xs.ptr as ptr<int64>) - 3
    let p=((h as ptr<uint8>) + 24) as ptr<W>
    p[i]
}
observed=(i:W):>uint64=>$unsafe {
    if i <? 0 {return observed(0)}
    let h=(xs.ptr as ptr<int64>) - 3
    let p=((h as ptr<uint8>) + 24) as ptr<W>
    p as uint64
}
different=(i:W):>int64=>$unsafe {
    if i <? 0 {return different(0)}
    let h=(xs.ptr as ptr<int64>) - 3
    let p=((h as ptr<uint8>) + 8) as ptr<int64>
    p[0]
}
main=(args:array<string>)=>$unsafe {
    let n=W(int(args[1]) ?? 0)
    printl(observed(n) >? 24)
    printl(different(n))
    let literal:array<W>=[]
    printl((literal.ptr as uint64) >? 24)
    xs.push(91)
    printl(read_back(n))
    xs.clear()
    printl(observed(n) >? 24)
    xs.push(42)
    printl(xs.pop())
    printl(observed(n) >? 24)
    let outer:array<array<W>>=[[]]
    let moved=outer.pop()
    printl((outer.ptr as uint64) >? 24 and (moved.ptr as uint64) >? 24)
    xs=[n]
    xs=[]
    printl(observed(n) >? 24)
}
"""


@pytest.fixture(params=[False, True], ids=['default', 'release'], scope='module')
def results(compiler, tmp_path_factory, request):
    directory = tmp_path_factory.mktemp('array_ptr_roundtrip')
    source = directory / 'roundtrip.dewy'
    source.write_text(PROGRAM)
    binary = directory / 'roundtrip'
    built = subprocess.run([compiler, 'build', source, '--ir', '-o', binary,
                            *(['--release'] if request.param else [])],
                           capture_output=True, text=True, timeout=patience(90))
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([binary, '0'], capture_output=True, text=True, timeout=patience(10))
    assert ran.returncode == 0, ran.stderr
    return request.param, re.split(r'(?m)^fn ', built.stdout), ran.stdout.splitlines()


def test_unconditional_payload_read(results):
    release, functions, lines = results
    assert lines[3] == '91'
    if release:
        read = next(f for f in functions if f.startswith('f_read_back_'))
        assert ' = select ' not in read, read
        observe = next(f for f in functions if f.startswith('f_observed_'))
        assert ' = select ' in observe, observe


def test_unequal_offsets_preserve_empty_header(results):
    # This reads length, eight bytes into the empty header, not the payload.
    assert results[2][1] == '0'


@pytest.mark.parametrize(('path', 'line'), [
    ('empty global', 0), ('literal', 2), ('clear', 4),
    ('pop to empty', 6), ('move out', 7), ('reassignment', 8),
])
def test_empty_ptr_stays_observable(results, path, line):
    assert results[2][line] == 'true', path
