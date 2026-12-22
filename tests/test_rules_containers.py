"""Rules about containers that once claimed too much. Each section holds programs the prover
must reject (`!`), because they go out of bounds or miss a key, and near ones it must accept
(`=`, with what they print)."""
import re
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAMS = ''

# A dictionary key under a wrapping conversion is not the key it converts.
PROGRAMS += r'''
### convkey-wrap !
f = (x:int64) => {
    let d:dict<int64 int64> = []
    d[x] = 1
    printl(d[int64(int8<overflow='wrap'>(x))])
}
main = () => f(300)
### convkey-wrap2 !
f = (x:int64) => {
    let d:dict<int8<overflow='wrap'> int64> = []
    d[int8<overflow='wrap'>(x)] = 1
    let e:dict<int64 int64> = []
    e[int64(int8<overflow='wrap'>(x))] = 1
    printl(e[x])
}
main = () => f(300)
### convkey-if !
f = (x:int64) => {
    let d = [44 -> 1]
    if x in? d {printl("in")}
    if int64(int8<overflow='wrap'>(x)) in? d {printl(d[x])}
}
main = () => f(300)
### convkey-ensure !
main = () => {
    let d:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop x in xs { d[int64(int8<overflow='wrap'>(x))] = 1 }
    loop x in xs { printl(d[x]) }
}
### kk-conv !
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[int64(int8<overflow='wrap'>(x))] = 1 dst[x] = 1 }
    loop k in src.keys { printl(dst[k]) }
}
### kk-conv2 !
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[x] = 1 dst[int64(int8<overflow='wrap'>(x))] = 1 }
    loop k in src.keys { printl(dst[k]) }
}
### vk-conv !
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[x] = int64(int8<overflow='wrap'>(x)) dst[x] = 1 }
    loop [k v] in src { printl(dst[v]) }
}
### kk-ok = 1/1
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[x] = 1 dst[x] = 1 }
    loop k in src.keys { printl(dst[k]) }
}
### vk-ok = 1
main = () => {
    let src:dict<int64 int64> = []
    let dst:dict<int64 int64> = []
    let xs:array<int64> = [300 301]
    loop y in xs { let x = y src[1] = x dst[x] = 1 }
    loop [k v] in src { printl(dst[v]) }
}
'''

# A range loop's stores cover its range only when neither the position nor the offset changes in the loop.
PROGRAMS += r'''
### rc-shiftvar2 !
main = () => {
    let d:dict<int64 int64> = []
    loop x in [0..5) { x += 5 d[x] = 1 }
    loop i in [0..5) { printl(d[i]) }
}
### rc-j !
main = () => {
    let d:dict<int64 int64> = []
    let j:int64 = 0
    loop x in [0..5) { d[x+j] = 1 j += 1 }
    loop i in [0..5) { printl(d[i+j]) }
}
### rc-j2 !
main = () => {
    let d:dict<int64 int64> = []
    let j:int64 = 0
    loop x in [0..5) { d[x+j] = 1 j = 7 }
    loop i in [0..5) { printl(d[i+j]) }
}
### rc-nestedy !
main = () => {
    let d:dict<int64 int64> = []
    loop y in [0..5) { y += 3 loop x in [y..y+3] { d[x] = 1 } }
    loop i in [0..7] { printl(d[i]) }
}
### rc-ok2 = 1/1/1/1/1
main = () => {
    let d:dict<int64 int64> = []
    loop x in [0..5) { d[x] = 1 }
    loop i in [0..5) { printl(d[i]) }
}
### rc-nested = 1/1/1/1/1/1/1/1
main = () => {
    let d:dict<int64 int64> = []
    loop y in [0..5) { loop x in [y..y+3] { d[x] = 1 } }
    loop i in [0..7] { printl(d[i]) }
}
'''


PARTS = re.split(r'^### (.*)$', PROGRAMS, flags=re.M)[1:]
CASES = {head.split()[0]: (head.split()[1], head.split(maxsplit=2)[2:], source)
         for head, source in zip(PARTS[::2], PARTS[1::2])}
assert len(CASES) * 2 == len(PARTS)


@pytest.mark.parametrize('name', CASES)
def test_container_rule(compiler, tmp_path, name):
    kind, expected, source = CASES[name]
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    result = subprocess.run([str(compiler), '--internal-proof-check', 'build', str(path), '-o', str(tmp_path / name)],
                            capture_output=True, text=True, timeout=patience(60))
    if kind == '!':
        assert result.returncode != 0
        assert 'cannot prove' in result.stderr, result.stderr
        return
    assert result.returncode == 0, result.stderr
    ran = subprocess.run([str(tmp_path / name)], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout.split()) == (0, ''.join(expected).split('/')), ran.stderr
