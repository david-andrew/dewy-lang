"""Exercise mapping-local Linux backoff and thread-local allocation paths."""
import platform
import select
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_heap_large_advice import huge_hint
from tests.waiting import patience

requires_linux_thp = pytest.mark.skipif(
    sys.platform != 'linux' or platform.machine() != 'x86_64'
    or not Path('/sys/kernel/mm/transparent_hugepage').exists(),
    reason='Linux x64 THP advice and child-only prctl',
)


DRIVER = r'''
report = (p: *u8):
    addr = p as int
    assert(syscall(1, 1, &addr, 8) == 8)
    assert(syscall(0, 0, &addr, 1) == 1)

main = () -> int:
    # Force a real missed fault without changing the host policy.
    if syscall(157, 41, 1, 0, 0, 0) != 0: return 77
    unit = 2 << 20
    big = 4 * unit
    t = __ts()
    t[__TS_SLAB_MISSES] = 0

    # Use an aligned interior range so the probe cases do not depend on ASLR.
    raw = syscall(9, 0, big + unit, 3, 0x22, -1, 0)
    assert(raw > 0)
    base = ((raw + unit - 1) & ~(unit - 1)) as *u8
    assert(syscall(28, base, big, 14) == 0)
    base[0] = 27
    __huge_probe(base, big, unit)
    assert(base[0] == 27)
    report(base)
    report(base + big - 1)

    # A resident neighbor keeps the hint. An unaligned tail is not probed.
    assert(syscall(28, base, big, 14) == 0)
    base[unit + 4096] = 33
    __huge_probe(base, big, unit)
    assert(base[unit + 4096] == 33)
    report(base)
    base[8192] = 41
    __huge_probe(base, big, 8192)
    assert(base[8192] == 41)
    report(base)
    assert(syscall(11, raw, big + unit) == 0)

    # Exercise the allocator, including two consecutive whole-block remaps.
    a = __alloc_slow(big - 16, true)
    report(a - 16)
    a[0] = 53
    a[big - 17] = 55
    a = __grow_big(a, big - 16, 2 * big - 16)
    assert(a[0] == 53 and a[big - 17] == 55)
    assert(a[big - 16] == 0)
    report(a - 16)
    report(a + 2 * big - 17)

    # A sparse reserve retries the hint without touching the new tail.
    a = __grow_big(a, big - 16, 4 * big - 16)
    resident = 0
    assert(syscall(27, a - 16 + 2 * big, 4096, &resident) == 0 and (resident & 1) == 0)
    assert(a[0] == 53 and a[big - 17] == 55 and a[4 * big - 17] == 0)
    report(a - 16)
    assert(t[__TS_SLAB_MISSES] == 0)
    __free(a)
    return 0
'''


@requires_linux_thp
@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_large_probe_and_retry(compiler, tmp_path, release):  # noqa: F811
    source = tmp_path / 'growth.jo'
    source.write_text(DRIVER)
    binary = tmp_path / 'growth'
    cmd = [compiler, 'build', source, '-o', binary]
    if release:
        cmd.append('--release')
    subprocess.run(cmd, check=True, timeout=patience(60))
    addresses, hints = [], []
    with subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            for _ in range(8):
                assert select.select([proc.stdout], [], [], patience(10))[0]
                raw = proc.stdout.read(8)
                if not raw and proc.wait(timeout=patience(10)) == 77:
                    pytest.skip('child cannot disable transparent huge pages')
                assert len(raw) == 8
                addresses.append(int.from_bytes(raw, sys.byteorder))
                hints.append(huge_hint(proc.pid, addresses[-1]))
                proc.stdin.write(b'x')
                proc.stdin.flush()
            assert proc.wait(timeout=patience(10)) == 0
        finally:
            if proc.poll() is None:
                proc.kill()
    assert hints[:4] == [False, False, True, True]
    # A remap can move the block off a huge-page boundary.
    assert hints[4] == bool(addresses[4] % (2 << 20))
    assert hints[5:7] == [bool(addresses[5] % (2 << 20))] * 2
    assert hints[7]


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_worker_and_foreign_heap_reuse(compiler, tmp_path, release):  # noqa: F811
    source = tmp_path / 'heap.jo'
    source.write_text('''
check_heap = (t: *int):
    assert(__ts() == t)
    count = t[2]
    p = __alloc_raw(96)
    assert(t[2] == count + 1 and __ts_lock == 0)
    p[0] = 63
    p[95] = 23
    __free(p)
    assert(t[2] == count and __ts_lock == 0)
    q = __alloc(96)
    assert(q == p and q[0] == 0 and q[95] == 0)
    assert(t[2] == count + 1 and __ts_lock == 0)
    __free(q)
    b = __alloc(1 << 20)
    assert(t[2] == count + 1 and __ts_lock == 0)
    __free(b)
    assert(t[2] == count and __ts_lock == 0)

main = () -> int:
    t = __ts()
    # Enter stack-based lookup, then put this stack outside the main range.
    saved = __main_sp
    __main_sp = (__stack_ptr() as int) + 4096
    __ts_main = 1
    check_heap(t)
    __main_sp = 0
    check_heap(__ts_foreign)
    __main_sp = saved
    return 0
''')
    binary = tmp_path / 'heap'
    flags = ['--release'] if release else []
    subprocess.run([compiler, 'build', source, '-o', binary, *flags],
                   check=True, timeout=patience(60))
    subprocess.run([binary], check=True, timeout=patience(20))
