"""Exercise the optimizer table through growth, smaller masks and epoch reuse."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_opt_rewrite import build_run


DRIVER = r'''
main = ():
    o_cse = true
    loop n in [1, 17, 1025, 1, 1025, 4097]:
        ow_ht_setup(n)
        assert((int(ht_entries) & 63) == 0)
        assert(int(ht_entries) >= int(data(ht_storage)))
        assert(int(ht_entries) + (ht_mask + 1) * 64 <= int(data(ht_storage)) + ht_storage.len() * 64)
        loop i in [0, ht_mask]:
            assert(ow_ht_available(i, 2, 3, 4) == -1)
            ow_ht_insert(i, 11, 12, 13, 17, 2, 3, 4)
            assert(ow_ht_available(i, 2, 3, 4) == 17)
            assert(ow_ht_available(i, 2, 3, 5) == -1)
    print("ok")
'''


@pytest.mark.parametrize('release', [False, True])
def test_cse_table_storage(compiler, tmp_path, release):  # noqa: F811
    assert build_run(compiler, tmp_path, 'dewy', DRIVER, release) == 'ok\n'
