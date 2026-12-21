"""Exercise Linux slab advice without requiring a particular THP configuration."""
import platform
import subprocess

import pytest

from tests.support import compiler
from tests.waiting import patience


pytestmark = pytest.mark.skipif(platform.system() != 'Linux', reason='Linux slab policy')


def run(compiler, tmp_path, source, *, release=True):
    path = tmp_path / 'slab.jo'
    path.write_text(source)
    binary = tmp_path / 'slab'
    flags = ['--release'] if release else []
    built = subprocess.run([compiler, 'build', path, *flags, '-o', binary],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(20))
    assert ran.returncode == 0, ran.stdout + ran.stderr


def test_slab_misses_and_recovery(compiler, tmp_path):
    run(compiler, tmp_path, '''
main = () -> int:
    assert(__slab_retry(0, 1) == 1)
    assert(__slab_retry(1, 1) == 17)
    assert(__slab_retry(1, 257) == 0)
    assert(__slab_retry(0, 257) == 0)
    assert(__slab_retry(1, 0) == 0)
    # Only the low bit in each mincore byte is a residency flag.
    assert(__slab_retry(1, 0xfefd) == 17)
    assert(__slab_retry(1, 0xffff) == 0)
    t = __ts()
    t[__TS_SLAB_MISSES] = 17
    size = 4 << 20
    loop i in [0..16):
        p = __heap_slab(t, size)
        assert(t[__TS_SLAB_MISSES] == 16 - i)
        assert(p[0] == 0 and p[size - 1] == 0)
        p[0] = 51
        p[size - 1] = 23
        __os_free_pages(p, size)
    p = __heap_slab(t, size)
    wait = t[__TS_SLAB_MISSES]
    # A retry can succeed, miss, or leave the state alone on an unavailable probe.
    assert(wait == 0 or wait == 17 or wait == 1)
    assert(p[0] == 0 and p[size - 1] == 0)
    __os_free_pages(p, size)
    return 0
''')


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_slab_only_on_fresh_small_allocations(compiler, tmp_path, release):
    run(compiler, tmp_path, '''
main = () -> int:
    t = __ts()
    t[__TS_SLAB_MISSES] = 17
    big = __alloc_slow(4 << 20, true)
    assert(t[__TS_SLAB_MISSES] == 17)
    __free(big)
    before = alloc_count()
    slabs = 0
    loop i in [0..40):
        end = t[1]
        p = __alloc_slow(131056, true)
        if end != t[1]: slabs += 1
        assert(p[0] == 0 and p[131055] == 0)
        p[0] = 41
        __free(p)
    assert(slabs > 0 and alloc_count() == before)
    when DEBUG: assert(t[__TS_SLAB_MISSES] == 17)
    else: assert(t[__TS_SLAB_MISSES] == 17 - slabs)
    return 0
''', release=release)
