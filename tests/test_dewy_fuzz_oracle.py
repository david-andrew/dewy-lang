"""Oracle and generator fixes from the main fuzzer (tools/compiler/dewy_fuzz_programs.py)."""
from tools.compiler import dewy_fuzz_programs as gen

DICT_II = gen.Ty('dict', (gen.I, gen.I))
RANGE = gen.Range(gen.Ty('array', (gen.I,)), gen.Lit(gen.I, 1), gen.Lit(gen.I, 2), gen.Lit(gen.I, 3), True)


def comp(ty, value, key=None):
    return gen.Comp(ty, ('i1',), RANGE, None, value, key)


def times_max(name='i1'):
    return gen.Bin(gen.I, '*', gen.Var(gen.I, name), gen.Lit(gen.I, 2 ** 63 - 1))


def test_comprehension_elements_are_stored_checked():
    # Seed 7000118: the compiler panics storing an exact result past int64 into the element type.
    i1 = gen.Var(gen.I, 'i1')
    cases = [comp(gen.Ty('array', (gen.I,)), times_max()),
             comp(gen.Ty('set', (gen.I,)), times_max()),
             comp(DICT_II, times_max(), i1)]
    for c in cases:
        program = gen.Program((), (gen.Let('c', c.ty, c),))
        assert program.outcome() == ('', 101), c.render()


def test_comprehension_keys_are_stored_checked():
    c = comp(DICT_II, gen.Var(gen.I, 'i1'), times_max())
    assert gen.Program((), (gen.Let('c', DICT_II, c),)).outcome() == ('', 101)


def test_comprehension_in_range_still_runs():
    i1 = gen.Var(gen.I, 'i1')
    c = comp(DICT_II, i1, i1)
    program = gen.Program((), (gen.Let('c', DICT_II, c), gen.Print(gen.Var(DICT_II, 'c'))))
    assert program.outcome() == ('[1 -> 1 2 -> 2 3 -> 3]\n', 0)


def test_assertion_beyond_its_type_is_dropped():
    # Seed 7000644: `((uint64 + uint64) << 50) =? 4835703314487313717788672` cannot be written
    # as a uint64 literal, so the generator drops the assertion rather than emit it.
    big = gen.Bin(gen.U, '<<', gen.Lit(gen.U, 2 ** 32), gen.Lit(gen.U, 50))
    fits = gen.Bin(gen.U, '<<', gen.Lit(gen.U, 1), gen.Lit(gen.U, 3))
    filled = gen.fill_asserts(gen.Program((), (gen.Assert(1, big), gen.Assert(2, fits))))
    assert [s.tag for s in filled.body] == [2]
    assert filled.body[0].expected.value == 8


def test_call_by_value_argument_snapshots_before_later_mutation():
    # Seed 21600079: explicit arguments evaluate left-to-right; a by-value array
    # argument must snapshot before a later closure argument mutates it via `@xs`.
    xs = gen.Var(gen.AI, 'xs')
    p1 = gen.Var(gen.AI, 'p1')
    s = gen.Var(gen.I, 's')
    helper = gen.FuncDef(
        'h',
        (('p1', gen.AI, False), ('p2', gen.I, False)),
        gen.I,
        (gen.Return(gen.Length(gen.I, p1)),),
    )
    mut = gen.Lambda(
        gen.FN,
        (('s', gen.I),),
        gen.I,
        (gen.Do(gen.Method(gen.VOID, xs, 'push', (s,))), gen.Return(s)),
        captures=(('xs', True),),
    )
    body = (
        gen.Let('xs', gen.AI, gen.ArrayLit(gen.AI, (gen.Lit(gen.I, 12), gen.Lit(gen.I, 18), gen.Lit(gen.I, 9)))),
        gen.Let('fn', gen.FN, mut),
        gen.Print(gen.Call(gen.I, 'h', (xs, gen.Call(gen.I, 'fn', (gen.Lit(gen.I, -20),), closure=True)))),
        gen.Print(gen.Length(gen.I, xs)),
    )
    assert gen.Program((helper,), body).outcome() == ('3\n4\n', 0)


def test_nested_index_method_push_mutates_in_place():
    # Seed 21600074: `xs[0].push(v)` mutates the element place in place even when
    # `Index.eval` snapshots value reads.
    xs = gen.Var(gen.AAI, 'xs')
    row0 = gen.ArrayLit(gen.AI, (gen.Lit(gen.I, 1), gen.Lit(gen.I, 2)))
    row1 = gen.ArrayLit(gen.AI, (gen.Lit(gen.I, 3),))
    body = (
        gen.Let('xs', gen.AAI, gen.ArrayLit(gen.AAI, (row0, row1))),
        gen.Do(gen.Method(gen.VOID, gen.Index(gen.AI, xs, gen.Lit(gen.I, 0)), 'push', (gen.Lit(gen.I, 4),))),
        gen.Print(xs),
    )
    assert gen.Program((), body).outcome() == ('[[1 2 4] [3]]\n', 0)
