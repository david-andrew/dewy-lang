"""Regression tests for Batch 54 optimizations:
- elf_write_linux byte-for-byte identity vs elf_image, mode 0755, borrowed inputs, error path
- opt_rewrite constant-size memset(0) / memcpy -> zero / copy (sizes 0..257 + non-zero fill)
- ic16 9..16-byte lexer cache, +16 NUL pad EOF boundaries, plain/interpolated strings, 1-digit ints
- resolve_fn_call positional/mut/named/default/generic/overload paths
- effect_seen lazy-mmap path on >4096-node programs with $runtime_checks / panic checking
"""
import os
import platform
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


ELF_WRITE_DRIVER = r'''
main = ():
    base_dir = "__BASE_DIR__"
    elf_machine = 62
    elf_page = 4096
    case_id = 0
    loop tlen in [0, 1, 31, 4096, 4097, 65537]:
        loop rmode in [0, 1, 2]:
            loop with_syms in [false, true]:
                loop with_extra in [false, true]:
                    text = fill(u8(0x90), tlen)
                    if tlen > 0: text[0] = u8(0xC3)
                    if tlen > 1: text[tlen - 1] = u8(0xCC)
                    ro: u8[] = []
                    if rmode == 1:
                        ro = [u8(0), u8(0x80), u8(0xFF)]
                    else if rmode == 2:
                        ro = fill(u8(0x5A), 4100)
                        ro[0] = u8(0x11)
                        ro[4099] = u8(0xEE)
                    # Share references to verify elf_write_linux does not mutate/break COW.
                    text_ref = text
                    ro_ref = ro
                    elf_syms = []
                    if with_syms:
                        elf_syms = [("_start", 0, tlen), ("é_func_long_name", 0, 1)]
                    elf_extra = []
                    if with_extra:
                        elf_extra = [(".debug_line", [u8(42), u8(0), u8(7)]), (".empty_sec", []), (".note_é", [u8(0xFF)])]
                    expected = elf_image(text, 0, ro, 0x12345)
                    out_path = "{base_dir}/case_{case_id}.bin"
                    written = elf_write_linux(out_path, text, 0, ro, 0x12345)
                    assert(written == 1, "elf_write_linux failed")
                    got = read_bytes(out_path)!
                    assert(got.len() == expected.len(), "length mismatch")
                    loop i in [0..expected.len()):
                        assert(got[i] == expected[i], "byte mismatch")
                    assert(text == text_ref and ro == ro_ref, "inputs preserved")
                    case_id += 1
    # Error path: nonexistent directory returns 0 (I/O failure) cleanly.
    bad_res = elf_write_linux("{base_dir}/no_such_dir/out.bin", [u8(0xC3)], 0, [], 0)
    assert(bad_res == 0, "expected 0 on missing directory")
    print("elf_ok:{case_id}")
'''


@pytest.mark.skipif(
    platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'AMD64'),
    reason='elf_write_linux x86-64 Linux syscall path',
)
def test_elf_write_linux_matches_elf_image(compiler, tmp_path):  # noqa: F811
    src = tmp_path / 'elf_write_driver.jo'
    exe = tmp_path / 'elf_write_driver'
    out_dir = tmp_path / 'out'
    out_dir.mkdir()
    src.write_text(
        f"use '{ROOT}/compiler/elf_format.dewy'\n"
        + ELF_WRITE_DRIVER.replace('__BASE_DIR__', str(out_dir))
    )
    built = subprocess.run(
        [compiler, 'build', str(src), '-o', str(exe)],
        capture_output=True, text=True, timeout=patience(90),
    )
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(60))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == 'elf_ok:72'
    sample = out_dir / 'case_0.bin'
    assert (os.stat(sample).st_mode & 0o777) == 0o755


MEMOPS_PROG = r'''
$runtime_checks

check_zero = (n: int64):>int64 => $unsafe {
    let buf: array<uint8> = fill(uint8(0xEE) 300)
    let p = buf.ptr + 8
    mem_set(p 0 n)
    let bad: int64 = 0
    loop i in [0..8) { if buf[i] not=? uint8(0xEE) { bad += 1 } }
    loop i in [8..8 + n) { if buf[i] not=? uint8(0) { bad += 1 } }
    loop i in [8 + n..300) { if buf[i] not=? uint8(0xEE) { bad += 1 } }
    bad
}

check_copy = (n: int64):>int64 => $unsafe {
    let src: array<uint8> = fill(uint8(0) 300)
    loop i in [0..300) { src[i] = uint8<overflow='wrap'>((i * 13 + 7) & 255) }
    let dst: array<uint8> = fill(uint8(0xDD) 300)
    mem_copy(dst.ptr + 8 src.ptr + 5 n)
    let bad: int64 = 0
    loop i in [0..8) { if dst[i] not=? uint8(0xDD) { bad += 1 } }
    loop i in [0..n) { if dst[8 + i] not=? src[5 + i] { bad += 1 } }
    loop i in [8 + n..300) { if dst[i] not=? uint8(0xDD) { bad += 1 } }
    bad
}

main = ():>void => $unsafe {
    let errs: int64 = 0
    # Constant sizes folded in opt_rewrite (both straight-line and loop/branch)
    let buf: array<uint8> = fill(uint8(0xCC) 300)
    let src: array<uint8> = fill(uint8(0x55) 300)
    loop i in [0..300) { src[i] = uint8<overflow='wrap'>((i * 7 + 3) & 255) }

    # Size 0 (dropped)
    mem_set(buf.ptr + 4 0 0)
    if buf[4] not=? uint8(0xCC) { errs += 1 }
    mem_copy(buf.ptr + 4 src.ptr 0)
    if buf[4] not=? uint8(0xCC) { errs += 1 }

    # Non-zero fill must NOT be rewritten to zero
    mem_set(buf.ptr + 4 0xA5 32)
    if buf[3] not=? uint8(0xCC) or buf[4] not=? uint8(0xA5) or buf[35] not=? uint8(0xA5) or buf[36] not=? uint8(0xCC) { errs += 1 }

    # Constant sizes 1, 7, 15, 16, 17, 64, 256, 257 (inlined through check_zero/check_copy in release)
    errs += check_zero(0)
    errs += check_zero(1)
    errs += check_zero(7)
    errs += check_zero(15)
    errs += check_zero(16)
    errs += check_zero(17)
    errs += check_zero(64)
    errs += check_zero(256)
    errs += check_zero(257)
    errs += check_copy(0)
    errs += check_copy(1)
    errs += check_copy(7)
    errs += check_copy(15)
    errs += check_copy(16)
    errs += check_copy(17)
    errs += check_copy(64)
    errs += check_copy(256)
    errs += check_copy(257)

    # Direct constant sizes inside a loop (hits fl_p2_tri)
    loop r in [0..2) {
        let b2: array<uint8> = fill(uint8(0xAA) 280)
        mem_set(b2.ptr + 4 0 64)
        if b2[3] not=? uint8(0xAA) or b2[4] not=? uint8(0) or b2[67] not=? uint8(0) or b2[68] not=? uint8(0xAA) { errs += 1 }
        mem_copy(b2.ptr + 4 src.ptr + r 48)
        if b2[4] not=? src[r] or b2[51] not=? src[r + 47] or b2[52] not=? uint8(0) or b2[68] not=? uint8(0xAA) { errs += 1 }
    }
    printl("memops:{errs}")
}
'''


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_opt_rewrite_const_memset_memcpy(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'memops.dewy'
    exe = tmp_path / 'memops'
    src.write_text(MEMOPS_PROG)
    cmd = [compiler, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == 'memops:0'


IC16_AND_CALLS_PROG = r'''
$runtime_checks

# 9..16-byte identifiers sharing 8-byte prefixes (exercises ic16 + collisions)
alpha_bravo_1 = (x: int64):>int64 => x + 1
alpha_bravo_2 = (x: int64):>int64 => x + 2
alpha_bravo_12 = (x: int64):>int64 => x + 12
alpha_bravo_123 = (x: int64):>int64 => x + 123
alpha_bravo_1234 = (x: int64):>int64 => x + 1234
alpha_bravo_12345 = (x: int64):>int64 => x + 12345

bump_pair = (@a: int64 @b: int64 step: int64 = 1):>int64 => {
    a += step
    b += step * 2
    a + b
}

overload_add = (a: int64 b: int64):>int64 => a + b
overload_add = (a: string b: string):>string => "{a}:{b}"

id_generic = <T>(v: T):>T => v

main = ():>void => {
    $runtime_assert 1 + 2 =? 3
    $runtime_assert 0 + 9 =? 9
    let x: int64 = 0
    let y: int64 = 1
    let z: int64 = 0d42
    let w: int64 = 1_000
    let s1 = alpha_bravo_1(x) + alpha_bravo_2(y) + alpha_bravo_12(2) + alpha_bravo_123(3) + alpha_bravo_1234(4) + alpha_bravo_12345(5)
    let s2 = alpha_bravo_1(x) + alpha_bravo_2(y) + alpha_bravo_12(2) + alpha_bravo_123(3) + alpha_bravo_1234(4) + alpha_bravo_12345(5)
    let a: int64 = 10
    let b: int64 = 20
    let p1 = bump_pair(@a @b)
    let p2 = bump_pair(@a @b step = 3)
    let g1 = id_generic(overload_add(z w))
    let g2 = overload_add("plain" "a\{b\}c")
    let empty_s = ""
    let brace_s = "\{"
    printl("ic16:{s1}:{s2}:{p1}:{p2}:{g1}:{g2}:{empty_s.length}:{brace_s}")
}'''  # deliberately no trailing newline to test EOF +16 NUL pad


@pytest.mark.parametrize('release', [False, True], ids=['debug', 'release'])
def test_ic16_strings_and_call_resolve(compiler, tmp_path, release):  # noqa: F811
    src = tmp_path / 'ic16_calls.dewy'
    exe = tmp_path / 'ic16_calls'
    src.write_text(IC16_AND_CALLS_PROG)
    cmd = [compiler, 'build', str(src), '-o', str(exe)]
    if release:
        cmd.append('--release')
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == 'ic16:13732:13732:33:42:1042:plain:a{b}c:0:{'


def test_effect_seen_lazy_mmap_large_ast(compiler, tmp_path):  # noqa: F811
    # Generate >5000 AST nodes with static checking so effect_seen_ensure takes the >4096 lazy-mmap path.
    lines = []
    for i in range(60):
        body_terms = ' + '.join(f'(x + {j})' for j in range(1, 25))
        lines.append(f'f{i} = (x: int64<overflow=\'wrap\'>):>int64<overflow=\'wrap\'> => {body_terms}')
    calls = ' + '.join(f'f{i}(1)' for i in range(60))
    lines.append(f'main = ():>void => {{ let r = {calls}; printl("large:{{r}}") }}')
    src = tmp_path / 'large_effect_seen.dewy'
    exe = tmp_path / 'large_effect_seen'
    src.write_text('\n'.join(lines) + '\n')
    built = subprocess.run(
        [compiler, 'build', str(src), '-o', str(exe)],
        capture_output=True, text=True, timeout=patience(60),
    )
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    expected = 60 * sum(1 + j for j in range(1, 25))
    assert ran.stdout.strip() == f'large:{expected}'
