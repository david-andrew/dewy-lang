"""Pin 10_hex_base64 release instruction count without let v:uint32 annotations."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parent.parent
COUNTER_SRC = ROOT / 'tools' / 'compiler' / 'count_instructions.c'

BASE64_TEMPLATE = """\
const B64_ALPHA = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

make_b64_dec_table = ():>array<int8 length=256> => {
    let t:array<int8 length=256> = []
    loop i in [0..256) { t[i] = int8(-1) }
    let ab = B64_ALPHA as array<uint8>
    loop i in [0..64) {
        if i <? ab.length {
            t[ab[i]] = int8(i)
        }
    }
    t
}

b64_encode = (src:array<uint8>):>array<uint8> => {
    let ab = B64_ALPHA as array<uint8>
    let out:array<uint8> = []
    let n = src.length
    let i:int64 = 0
    loop i + 3 <=? n {
        let v__V_TY__ = (uint32(src[i]) << 16) | (uint32(src[i + 1]) << 8) | uint32(src[i + 2])
        out.push(ab[(v >> 18) & uint32(63)])
        out.push(ab[(v >> 12) & uint32(63)])
        out.push(ab[(v >> 6) & uint32(63)])
        out.push(ab[v & uint32(63)])
        i += 3
    }
    let rem = n - i
    if rem =? 1 {
        let v__V_TY__ = uint32(src[i]) << 16
        out.push(ab[(v >> 18) & uint32(63)])
        out.push(ab[(v >> 12) & uint32(63)])
        out.push(uint8(61))
        out.push(uint8(61))
    } else if rem =? 2 {
        let v__V_TY__ = (uint32(src[i]) << 16) | (uint32(src[i + 1]) << 8)
        out.push(ab[(v >> 18) & uint32(63)])
        out.push(ab[(v >> 12) & uint32(63)])
        out.push(ab[(v >> 6) & uint32(63)])
        out.push(uint8(61))
    }
    out
}

b64_decode = (dec:array<int8 length=256> src:array<uint8>):>array<uint8>? => {
    let n = src.length
    if n % 4 not=? 0 { return none }
    let out:array<uint8> = []
    let i:int64 = 0
    loop i + 4 <=? n {
        let c0 = src[i]
        let c1 = src[i + 1]
        let c2 = src[i + 2]
        let c3 = src[i + 3]
        let v0 = dec[c0]
        let v1 = dec[c1]
        if v0 <? int8(0) or v1 <? int8(0) { return none }
        if c2 =? uint8(61) {
            if c3 not=? uint8(61) or i + 4 not=? n { return none }
            if (v1 & int8(15)) not=? int8(0) { return none }
            out.push(uint8<overflow='wrap'>((uint32(v0) << 2) | (uint32(v1) >> 4)))
        } else if c3 =? uint8(61) {
            if i + 4 not=? n { return none }
            let v2 = dec[c2]
            if v2 <? int8(0) or (v2 & int8(3)) not=? int8(0) { return none }
            out.push(uint8<overflow='wrap'>((uint32(v0) << 2) | (uint32(v1) >> 4)))
            out.push(uint8<overflow='wrap'>((uint32(v1) << 4) | (uint32(v2) >> 2)))
        } else {
            let v2 = dec[c2]
            let v3 = dec[c3]
            if v2 <? int8(0) or v3 <? int8(0) { return none }
            out.push(uint8<overflow='wrap'>((uint32(v0) << 2) | (uint32(v1) >> 4)))
            out.push(uint8<overflow='wrap'>((uint32(v1) << 4) | (uint32(v2) >> 2)))
            out.push(uint8<overflow='wrap'>((uint32(v2) << 6) | uint32(v3)))
        }
        i += 4
    }
    out
}

bytes_eq = (a:array<uint8> b:array<uint8>):>bool => {
    if a.length not=? b.length { return false }
    loop i in [0..a.length) {
        if a[i] not=? b[i] { return false }
    }
    true
}

main = ():>void => {
    let dec = make_b64_dec_table
    let big:array<uint8> = fill(uint8(0) 65536)
    loop i in [0..65536) { big[i] = uint8<overflow='wrap'>(i * 73 + 19) }
    let enc_big = b64_encode(big)
    let dec_big = b64_decode(dec enc_big)
    if dec_big is? none or not bytes_eq(big dec_big) { panic("big roundtrip failed") }
    printl"{enc_big.length} {dec_big.length}"
}
"""


def _build_release(compiler, tmp_path, name, source):
    src = tmp_path / f'{name}.dewy'
    exe = tmp_path / name
    src.write_text(source)
    r = subprocess.run([str(compiler), 'build', '--release', str(src), '-o', str(exe)],
                       capture_output=True, text=True, timeout=patience(60))
    assert r.returncode == 0, f'{name} build failed:\n{r.stdout}\n{r.stderr}'
    return exe


def _count_instructions(counter, exe):
    for _ in range(3):
        r = subprocess.run([str(counter), str(exe)], capture_output=True, text=True, timeout=patience(30))
        if r.returncode != 0:
            return None, r.stdout
        lines = [line for line in r.stderr.splitlines() if line.strip()]
        if not lines:
            return None, r.stdout
        try:
            data = json.loads(lines[-1])
        except json.JSONDecodeError:
            return None, r.stdout
        if data.get('enabled_ns') == data.get('running_ns') and data.get('instructions', 0) > 0:
            return int(data['instructions']), r.stdout
    return None, ''


def test_base64_bit_intermediates_near_uint32(compiler, tmp_path):
    u32_exe = _build_release(compiler, tmp_path, 'b64_u32', BASE64_TEMPLATE.replace('__V_TY__', ':uint32'))
    unann_exe = _build_release(compiler, tmp_path, 'b64_unann', BASE64_TEMPLATE.replace('__V_TY__', ''))
    for name, exe in (('u32', u32_exe), ('unann', unann_exe)):
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
        assert r.returncode == 0, f'{name} failed: {r.stderr}'
        assert r.stdout.strip() == '87384 65536'

    if sys.platform != 'linux' or not COUNTER_SRC.exists():
        return
    cc = shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
    if not cc:
        return
    counter = tmp_path / 'count-instructions'
    built = subprocess.run([cc, '-O2', str(COUNTER_SRC), '-o', str(counter)],
                           capture_output=True, text=True, timeout=patience(30))
    if built.returncode != 0:
        return
    u32_inst, _ = _count_instructions(counter, u32_exe)
    if u32_inst is None:
        pytest.skip('perf_event_open instruction counter unavailable on this host')
    unann_inst, _ = _count_instructions(counter, unann_exe)
    assert unann_inst is not None, 'could not read instruction count for unannotated base64'
    assert unann_inst <= u32_inst * 1.10, (
        f'unannotated base64 retired {unann_inst:,} instructions vs uint32 {u32_inst:,} '
        f'({unann_inst / u32_inst:.2f}x; expected <= 1.10x)'
    )
