"""Check the Linux advice itself, regardless of whether huge pages are available."""
import platform
import select
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support import compiler
from tests.waiting import patience


pytestmark = pytest.mark.skipif(platform.system() != 'Linux', reason='Linux mapping flags')


def huge_hint(pid, address):
    inside = False
    with Path(f'/proc/{pid}/smaps').open() as regions:
        for line in regions:
            key = line.split()[0]
            if '-' in key:
                start, end = key.split('-')
                inside = int(start, 16) <= address < int(end, 16)
            elif inside and key == 'VmFlags:':
                return 'hg' in line.split()
    pytest.fail(f'no flags for mapping containing {address:#x}')


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_large_fresh_and_grown_hints_follow_slab_backoff(compiler, tmp_path, release):
    source = tmp_path / 'large.jo'
    source.write_text('''
report = (p: *u8):
    addr = p as int
    assert(syscall(1, 1, &addr, 8) == 8)
    assert(syscall(0, 0, &addr, 1) == 1)

main = () -> int:
    t = __ts()
    large = 4 << 20
    small = 1 << 20
    t[__TS_SLAB_MISSES] = 17
    a = __alloc_slow(large, true)
    report(a)
    b = __alloc_slow(small, true)
    b[0] = 71
    b = __grow_big(b, small, large)
    assert(b[0] == 71 and b[large - 1] == 0)
    report(b)
    assert(t[__TS_SLAB_MISSES] == 17)
    t[__TS_SLAB_MISSES] = 1
    c = __alloc_slow(large, true)
    report(c)
    a = __grow_big(a, large, large * 2)
    report(a)
    assert(t[__TS_SLAB_MISSES] == 1)

    # Grow an already advised mapping during backoff, then after recovery.
    # Check the old and new parts and make sure a second remap still works.
    c[large - 1] = 42
    t[__TS_SLAB_MISSES] = 17
    c = __grow_big(c, large, large * 2)
    assert(c[large - 1] == 42 and c[large * 2 - 1] == 0)
    report(c)
    report(c + large * 2 - 1)
    assert(t[__TS_SLAB_MISSES] == 17)
    c[large * 2 - 1] = 71
    t[__TS_SLAB_MISSES] = 0
    c = __grow_big(c, large * 2, large * 4)
    assert(c[large - 1] == 42 and c[large * 2 - 1] == 71)
    report(c)
    report(c + large * 4 - 1)
    assert(t[__TS_SLAB_MISSES] == 0)
    __free(a)
    __free(b)
    __free(c)
    return 0
''')
    binary = tmp_path / 'large'
    flags = ['--release'] if release else []
    built = subprocess.run([compiler, 'build', source, *flags, '-o', binary],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    hints = []
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as proc:
        try:
            for _ in range(8):
                assert select.select([proc.stdout], [], [], patience(10))[0]
                raw = proc.stdout.read(8)
                assert len(raw) == 8, proc.stderr.read()
                hints.append(huge_hint(proc.pid, int.from_bytes(raw, sys.byteorder)))
                proc.stdin.write(b'x')
                proc.stdin.flush()
            assert proc.wait(timeout=patience(10)) == 0, proc.stderr.read()
        finally:
            if proc.poll() is None:
                proc.kill()
    if not any(hints) and not Path('/sys/kernel/mm/transparent_hugepage').exists():
        pytest.skip('kernel lacks transparent huge pages')
    assert hints[:4] == [not release, not release, True, True]
    assert hints[4:6] == [not release, not release]
    assert hints[6:] == [True, True]
