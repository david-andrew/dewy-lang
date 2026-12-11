"""The proof matrix (tools/compiler/proof_matrix.py): every fact source, write and use."""
from tests.support import compiler  # noqa: F401
from tools.compiler import proof_matrix as pmx
from tools.compiler import proof_mutants as pm


def test_every_scenario_and_style_is_generated():
    every = [name for name, _ in pmx.programs()]
    assert len(every) == len(set(every))
    names = [name for name in every if not name.startswith('precondition chain/')]
    sources = {name.split('/')[0] for name in names}
    assert sources == {s.source for s in pmx.SCENARIOS}
    styles = {name.split('/')[2] for name in names}
    assert styles == set(pmx.WRITE_STYLES)
    assert {name.rsplit('/', 1)[1].split('+')[0] for name in names} == {'straight', 'loop'}
    # padded combinations, and chains of every form and depth
    assert any(name.endswith('+padded') for name in names)
    chains = {name for name in every if name.startswith('precondition chain/')}
    assert {f'precondition chain/{form}/depth {depth}' for form in pmx.CHAIN_FORMS
            for depth in pmx.CHAIN_DEPTHS} <= chains
    padded = dict(pmx.programs())['if guard/index read/direct/k/straight+padded']
    assert padded.count('let __pd') == 250 and padded.count('if __pd') == 250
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
            if scenario.loop_only and not looped or scenario.straight_only and looped:
                continue
            source = scenario.program('', looped)
            status, detail = runner.check(pm.Program(f'base-{index}', source, None, 'base.dewy'), source)
            assert status == 'ok', (scenario.source, scenario.use, looped, detail, source)
            if scenario.source in pmx.PADDED:
                status, detail = runner.check(pm.Program(f'pad-{index}', source, None, 'pad.dewy'), pmx.padded(source))
                assert status == 'ok', (scenario.source, 'padded', looped, detail)


def test_safe_chains_build_and_run(compiler, tmp_path):  # noqa: F811
    # Called safely, a chain's inferred precondition holds. Function values, partial calls and
    # the library ask for none (b181492ce): there the helper must prove its own index, so even a
    # safe call is rejected, and a compiler that accepts the unsafe one has a hole.
    runner = pm.Runner(compiler, tmp_path)
    for name, source in pmx.chain_programs(far='1'):
        status, detail = runner.check(pm.Program(name, source, None, 'chain.dewy'), source)
        by_design = any(form in name for form in ('function value', 'partial', 'library'))
        assert status == ('rejected' if by_design else 'ok'), (name, detail)
