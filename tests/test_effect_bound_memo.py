"""Bounds in compiler/effect_costs.dewy require a live stamp, even after growth."""
import subprocess

import pytest

from tests.compiler_modules import compiler_modules
from tests.driver_cache import build_driver
from tests.support import compiler, patience  # noqa: F401


DRIVER = r"""
use 'main.jo'
use 'ast.dewy'
use 'node_store.dewy'
use 'effect_costs.dewy'

check_bound = (n: int, expected: bool, value: int):
    b = ec_eval_bound(n, 0)
    assert(b.0 == expected and int(b.1) == value and int(b.2) == value)

main = ():
    nodes.resize(4)
    nodes[1] = Node(kind=.int_lit, ival=42)
    nodes[2] = Node(kind=.ident)
    nodes[3] = Node(kind=.int_lit, ival=-9)
    effect_loop_bound_reset()
    check_bound(1, true, 42)

    # Unstamped payloads can contain arbitrary stale values. A false hit
    # would turn an unknown identifier into a proof of an exact bound.
    ec_memo_ok[2] = i8(1)
    ec_memo_lo[2] = 7
    ec_memo_hi[2] = 7
    check_bound(2, false, 0)
    check_bound(2, false, 0)

    # Force reallocation and then wrap the generation back to the first stamp.
    nodes.resize(70001)
    nodes[70000] = Node(kind=.int_lit, ival=17)
    check_bound(70000, true, 17)
    check_bound(1, true, 42)
    check_bound(3, true, -9)
    nodes[1].ival = 11
    ec_memo_gen = i32(-1)
    effect_loop_bound_reset()
    check_bound(1, true, 11)
"""


@pytest.mark.nightly
@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_effect_bound_memo(compiler, release):
    modules = compiler_modules()
    modules['driver.jo'] = DRIVER
    driver = build_driver(compiler, modules, release)
    ran = subprocess.run([driver], capture_output=True, timeout=patience(60))
    assert ran.returncode == 0, ran.stdout + ran.stderr
