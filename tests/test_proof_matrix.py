"""The proof matrix (tools/compiler/proof_matrix.py): every fact source, write and use."""
from tests.support import compiler  # noqa: F401
from tools.compiler import proof_matrix as pmx
from tools.compiler import proof_mutants as pm


def test_every_scenario_and_style_is_generated():
    names = [name for name, _ in pmx.programs()]
    assert len(names) == len(set(names))
    sources = {name.split('/')[0] for name in names}
    assert sources == {s.source for s in pmx.SCENARIOS}
    styles = {name.split('/')[2] for name in names}
    assert styles == set(pmx.WRITE_STYLES)
    assert {name.rsplit('/', 1)[1].split('+')[0] for name in names} == {'straight', 'loop'}
    # a record broken one invariant at a time, relied on, then restored
    assert any(name.endswith('+tie') for name in names) and any(name.endswith('+positions') for name in names)
    lent = dict(pmx.programs())['lent record invariant/index read/direct/u/straight+tie']
    assert lent.index('u.parent.push(') < lent.index('s = u.last()') < lent.index('u.size.push(1)')


def test_unwritten_scenarios_build_and_run(compiler, tmp_path):  # noqa: F811
    # Without a write each program keeps its fact: the compiler accepts it and its checks hold,
    # so a mutant it rejects is rejected for the write.
    runner = pm.Runner(compiler, tmp_path)
    for index, scenario in enumerate(pmx.SCENARIOS):
        for looped in (False, True):
            source = scenario.program('', looped)
            status, detail = runner.check(pm.Program(f'base-{index}', source, None, 'base.dewy'), source)
            assert status == 'ok', (scenario.source, scenario.use, looped, detail, source)
