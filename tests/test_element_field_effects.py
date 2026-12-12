"""Field and element footprints in place_routes, effect_scan, and facts_forgets."""

import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401


MUTATIONS = ROOT / 'tests/cases/aggregate_call_effects'
WRITES = sorted(
    path.with_suffix('.dewy') for path in MUTATIONS.glob('*.err')
    if path.read_text().strip() == 'cannot prove assertion'
)


@pytest.mark.parametrize('case', WRITES, ids=lambda p: p.stem)
def test_set_elements_keep_all_evaluated_writes(compiler, tmp_path, case):
    # The footprint includes an element-only write and a whole-array write.
    # The latter runs while evaluating the fresh set's element.
    source = case.read_text()
    old = 'build = ():>Tree => Tree["root" [leaf()]]'
    assert old in source
    source = source.replace(old, '''build = ():>set<string> => {
    if values.length >? 0 values[0] = 3
    return set[leaf().label]
}''').replace('printl(root.label)', 'printl(root)')
    path = tmp_path / case.name
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode == 1
    assert 'cannot prove assertion: `values.length =? 1`' in result.stderr


def test_hash_initialization_is_a_nonlocal_write(compiler, tmp_path):
    # The toolchain may explicitly observe the hash seed. effect_costs and
    # effect_graph must include it even for primitive keys. checker_state and
    # storage_place_checks distinguish the runtime's CAS address from escapes.
    path = tmp_path / 'seed.dewy'
    path.write_text('''from p"@lib/core/map.jo" import __hash_key
build = ():>bool => { let seen = set[3]; return 3 in? seen }
main = () => {
    if __hash_key =? 0 {
        printl(build())
        $assert __hash_key =? 0
    }
}
''')
    result = subprocess.run([compiler, '--internal-library-names', 'check', path],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert 'cannot prove assertion: `__hash_key =? 0`' in result.stderr


def test_external_hash_lock_address_keeps_aliases_conservative(compiler, tmp_path):
    # Native interop may take the same address as the runtime. An unrelated
    # mutable argument can then no longer be proved disjoint by type alone.
    (tmp_path / 'observe.jo').write_text('''observe = () -> int:
    p = &__hash_key_lock
    p[0]
''')
    path = tmp_path / 'lock.dewy'
    path.write_text('''from p"observe.jo" import observe
build = (n:int64):>bool => { let s = set[n]; return n in? s }
take = (@xs:array<int64>):>void => {
    if xs.length >? 0 {
        printl(build(9))
        printl(xs[0])
    }
}
main = () => { printl(observe()); let xs:array<int64> = [1]; take(@xs) }
''')
    result = subprocess.run([compiler, '--internal-library-names', 'check', path],
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert 'cannot prove index is in bounds: `xs[0]`' in result.stderr
