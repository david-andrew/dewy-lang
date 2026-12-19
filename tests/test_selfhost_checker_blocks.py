"""Blocks and the statement dispatcher: sinks, value statements, `when`, sibling hooks, scopes and statement kinds match frozen Jo."""
import re

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_checker_assigns import ASSIGN_JO, DRIVER as ASSIGNS
from tests.test_selfhost_checker_conditionals import DRIVER as CONDITIONALS, CONDITIONAL_JO
from tests.test_selfhost_checker_literals import DRIVER as LITERALS, LITERAL_JO
from tests.test_selfhost_checker_loops import DRIVER as LOOPS
from tests.test_selfhost_checker_vardecls import DECL_JO, DRIVER as DECLS
from tests.selfhost_expr_double import compare_leaf, jo_doubles
from tests.test_selfhost_checker_resolve import DRIVER as RESOLVER

pytestmark = pytest.mark.nightly

STEMS = ('checker_loops', 'checker_vardecls', 'checker_assigns', 'checker_exprstmts', 'checker_statements',
         'checker_for_loops', 'checker_returns', 'checker_conditionals', 'checker_exact', 'checker_literals', 'checker_blocks')


def hosts(driver):
    """A leaf driver's state and services, without its helpers."""
    return driver[len(LOOPS):driver.index('DEWY = 1 << 40')]


def leaf_hosts(driver, end):
    """A resolver-based leaf driver's state and services (locals come from the declarations')."""
    prefix = RESOLVER.split('main = ():')[0]
    return driver[len(prefix):driver.index(end)].replace('locals: Local[] = [Local()]\n', '')


# (the declarations' sibling state is the compiler's, which blocks read directly)
SIBLING_STATE = {'sibling_block': 'sibling_block', 'sibling_index': 'sibling_index', 'sibling_flow_l': 'sibling_flow_l'}
LEAVES = LOOPS + re.sub(r'\b(' + '|'.join(SIBLING_STATE) + r')\b', lambda m: SIBLING_STATE[m.group(1)], hosts(DECLS)) + hosts(ASSIGNS) + leaf_hosts(CONDITIONALS, 'DEWY = 1 << 40').replace('check_scopes = CheckerScope()\n', '') + leaf_hosts(LITERALS, 'main = ():')
DRIVER = LEAVES + r'''
sink_body_mode = -1
sink_arm_next = 0
sink_bind_next = 0
discarding = true
exact_measure_on = false
db_mode = -1
db_final = -1
db_declares = false
# (mode >= 0: a sink opened; -1, -2 (wanting a value): a discarding block's mode, db_mode)
db_open = (b: int, mode: int) -> int:
    events.push("open:{b}:{mode}:{sink_body_mode}:{sink_arm_next}:{sink_bind_next}")
    if mode >= 0: return mode
    sink_body_mode = -1
    if db_mode >= 0: discarding = false
    sink_arm_next = 0; sink_bind_next = 0
    db_mode
db_expand = (b: int):
    events.push("expand:{b}")
    kept: int[]
    loop i in [0..int(nodes[b].nlist)):
        k = int(lists[int(nodes[b].list) + i])
        if nodes[k].kind != .when_: kept.push(k)
    node_set_list(mut nodes, mut lists, b, kept)
db_direct = (s: int): events.push("direct:{s}")
db_final_host = (b: int, i: int, expected: int, mode: int) -> int:
    events.push("final:{b}:{i}:{expected}:{mode}")
    db_final
db_sibling = (n: int, m: int, code: int):
    events.push("sibling:{n}:{m}:{code}")
    if code == 2: bk_stmt(n)
db_close = (b: int, result: int) -> int:
    events.push("close:{b}:{result}")
    result + 100
db_check = (n: int, expected: int) -> int:
    events.push("check:{n}:{expected}:{nodes[n].flags}")
    last_checked = n
    if nodes[n].ival != 0: last_checked = typed(.ident, int(nodes[n].type))
    int(nodes[n].type)
db_terminates = (s: int) -> bool:
    events.push("terminates:{s}")
    nodes[s].ival != 0
db_reset = (mark: int):
    events.push("reset:{mark}")
    check_scopes.entries.truncate(mark)
db_special = (s: int, code: int):
    events.push("special:{s}:{code}:{nodes[s].flags}")
    if code == 2: nodes[s].kind = .test_
    if code == 4: check_scopes.entries.push(ScopeEntry(name = i32(s)))
db_assign = (s: int) -> bool:
    events.push("declares:{s}")
    db_declares
db_error = (s: int, code: int):
    print(events)
    print("error:{s}:{code}")
    exit(19)
DEWY = 1 << 40
dewy_node = (k: NK, a: int = 0) -> int:
    n = node(k, a); nodes[n].pos = DEWY + n; n
block_of = (stmts: int[], flags: int = 0) -> int:
    b = dewy_node(.block)
    node_set_list(mut nodes, mut lists, b, stmts)
    nodes[b].flags = i32(flags)
    b
let_of = (name: int, t: int) -> int:
    s = dewy_node(.vardecl)
    nodes[s].b = i32(typed(.ident, t))
    nodes[s].name = i32(name)
    s
assign_of = (t: int, op: int = 47, lhs: NK = .ident) -> int:
    s = dewy_node(.assign, typed(lhs, t))
    nodes[int(nodes[s].a)].aux = 1
    nodes[s].b = i32(typed(.int_lit, t))
    nodes[s].op_ext = node_with_op(nodes[s].op_ext, i32(i32(op)))
    s
# A statement `if` on a condition with else-less (or else) bodies the conditional host checks.
if_of = (other: bool = false, flags: int = 0) -> int:
    n = dewy_node(.if_, typed(.ident, T_BOOL))
    nodes[n].b = i32(typed(.block, T_VOID))
    if other: nodes[n].c = i32(typed(.block, T_VOID))
    nodes[n].flags = i32(flags)
    n
run = (b: int, expected: int = 0, want: bool = false):
    r = bk_block(b, expected, want)
    print("{b}:{r}:{nodes[b].type}:{nodes[b].aux}:{nodes[b].nlist}:{sibling_block}:{sibling_index}:{sibling_flow_l}:{discarding}:{sink_arm_next}:{check_scopes.entries.len()}:{last_checked}:{check_scopes.entries.len()}")
    print("  {events}")
    events = []
prepare_blocks = ():
    prepare_loops()
    files.push(SrcFile(is_dewy = true))
'''

MAIN = r'''
main = ():
    prepare_blocks()
    # Statements: declarations, assignments (declaring ones too), nested blocks, `if`, tests.
    sink_arm_next = 5
    run(block_of([let_of(11, T_INT), assign_of(T_INT), block_of([assign_of(T_I32)]), dewy_node(.if_), dewy_node(.test_), dewy_node(.build_)]))
    db_declares = true
    run(block_of([assign_of(T_INT)]))
    db_declares = false
    tuple_set = assign_of(T_INT); nodes[int(nodes[tuple_set].a)].kind = .tuple
    run(block_of([tuple_set]))
    run(block_of([assign_of(T_INT, 48), assign_of(T_INT, 47, .field)]))
    checked = let_of(12, T_INT); nodes[checked].flags = i32(128)
    shaped = let_of(12, T_INT); nodes[shaped].op_ext = node_with_aux2(nodes[shaped].op_ext, i32(1789))
    run(block_of([checked, shaped, dewy_node(.reflect_scope)]))
    exact_measure_on = true
    run(block_of([assign_of(T_INT, 48), assign_of(T_INT)]))
    exact_measure_on = false
    # Value blocks: sinks opened and closed, the final value, loop setups, transparency.
    db_mode = 1
    db_final = T_INT
    run(block_of([let_of(13, T_INT), dewy_node(.exprstmt)]), T_INT, true)
    db_final = -1
    run(block_of([let_of(13, T_INT), dewy_node(.if_)]), 0, true)
    db_mode = -1
    run(block_of([dewy_node(.if_)], 131072), 0, true)
    run(block_of([dewy_node(.if_)], 131072 | 1073741824), 0, true)
    run(block_of([]), 0, true)
    t = block_of([dewy_node(.if_)]); nodes[t].aux = 5
    run(t)
    t = block_of([dewy_node(.if_)]); nodes[t].aux = 5
    run(t, 0, true)
    sink_body_mode = 2; db_mode = 2; db_final = T_I32
    run(block_of([let_of(14, T_INT), dewy_node(.exprstmt)]), 0, true)
    db_mode = -1; db_final = -1
    run(block_of([dewy_node(.if_)], 8))
    # `when` expanded; sibling records followed and known.
    run(block_of([dewy_node(.when_), let_of(15, T_INT), dewy_node(.when_)]))
    statement_watch.sibling_flow = 1
    sibling_flow_next = 1
    run(block_of([let_of(16, T_INT), assign_of(T_INT)]))
    sibling_flow_next = 0
    statement_watch.sibling_flow = 0
    statement_watch.sibling_known = 1
    run(block_of([let_of(17, T_INT), dewy_node(.test_)]))
    # `if` statements: checked by the conditional leaf and published, once checked
    # again whole by the host; `$expect` tests asked about while there are any; `if let`.
    statement_watch.sibling_known = 0
    stmts = [if_of(), if_of(true), if_of(false, 128), if_of(false, 16), dewy_node(.iflet)]
    nodes[stmts[2]].type = i32(T_VOID)
    run(block_of(stmts))
    loop s in stmts: print("{s}:{nodes[s].type}:{nodes[s].flags}")
    statement_watch.expectations = 1
    exact_measure_on = true
    run(block_of([if_of(), let_of(18, T_INT), if_of(true)]))
    statement_watch.expectations = 0
    exact_measure_on = false
    # Value blocks' sinks and final values: bodies, Dewy places (comprehensions, arms,
    # bindings), discarding blocks; spawns, collected values, matches, void and never;
    # ends that terminate, solved variables.
    db_mode = -1; db_final = -1
    value = typed(.call, T_INT); nodes[value].ival = 1
    run(block_of([let_of(30, T_INT), dewy_node(.exprstmt, value)]), T_INT, true)
    run(block_of([dewy_node(.test_)]), 0, true)
    m = typed(.match_, T_VOID); nodes[m].flags = i32(16)
    run(block_of([dewy_node(.exprstmt, m)]), 0, true)
    run(block_of([dewy_node(.exprstmt, typed(.call, T_NEVER))]), 0, true)
    ends = dewy_node(.test_); nodes[ends].ival = 1
    run(block_of([ends]), 0, true)
    run(block_of([dewy_node(.exprstmt, typed(.call, T_INT))], 67108864), 0, true)
    run(block_of([dewy_node(.exprstmt, typed(.call, T_INT))], 1073741824), 0, true)
    db_final = T_I32
    loop b in [block_of([dewy_node(.exprstmt, typed(.call, T_INT))]), block_of([dewy_node(.exprstmt, typed(.call, T_INT))])]:
        sink_arm_next = b
        run(b, 0, true)
        sink_bind_next = b
        run(b, 0, true)
    sink_arm_next = 0; sink_bind_next = 0
    jo = block_of([node(.exprstmt, typed(.call, T_INT))]); nodes[jo].pos = 0
    run(jo, 0, true)
    loop mode in [2, 3, 6]:
        sink_body_mode = mode
        run(block_of([dewy_node(.exprstmt, typed(.call, T_INT))]), 0, true)
    sink_body_mode = -1
    db_final = -1
    db_mode = 0
    run(block_of([dewy_node(.exprstmt, typed(.call, T_INT))], 8), 0, true)
    run(block_of([dewy_node(.test_)], 8))
    db_mode = -1
    types.push(TypeInfo(kind = .var, flags = i32(1), ref = i32(T_INT))); solved = types.len() - 1
    run(block_of([dewy_node(.exprstmt, typed(.call, solved))]), 0, true)
    print("ok")
'''

# The Jo services checker_blocks calls, routed to the driver.
BLOCK_JO = {
    'check.jo': {
        'block_open': 'block_open = (b: int, mode: int) -> int: db_open(b, mode)',
        'block_expand': 'block_expand = (b: int): db_expand(b)',
        'block_direct': 'block_direct = (s: int): db_direct(s)',
        'block_final': 'block_final = (b: int, i: int, expected: int, sink_mode: int) -> int: db_final_host(b, i, expected, sink_mode)',
        'block_sibling': 'block_sibling = (n: int, m: int, code: int): db_sibling(n, m, code)',
        'sink_close': 'sink_close = (b: int, result: int) -> int: db_close(b, result)',
        'scope_reset': 'scope_reset = (mark: int): db_reset(mark)',
        'stmt_special': 'stmt_special = (s: int, code: int): db_special(s, code)',
        'stmt_assign': 'stmt_assign = (s: int) -> bool: db_assign(s)',
        'stmt_error': 'stmt_error = (s: int, code: int): db_error(s, code)',
        'stmt_terminates': 'stmt_terminates = (s: int) -> bool: db_terminates(s)',
    },
}
JO_DOUBLES = jo_doubles(BLOCK_JO, ASSIGN_JO, DECL_JO, LITERAL_JO, CONDITIONAL_JO)


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checker_blocks_twins(compiler, tmp_path, release):  # noqa: F811
    assert compare_leaf(compiler, tmp_path, release, DRIVER + MAIN, 'db_check', extra_stems=STEMS, jo_doubles=JO_DOUBLES).endswith(b'ok\n')


@pytest.mark.parametrize('case,code', [
    ('run(block_of([dewy_node(.fn_)]))', 1),
    ('run(block_of([dewy_node(.import_)]))', 1),
    ('run(block_of([dewy_node(.int_lit)]))', 2),
    ('run(block_of([if_of(), dewy_node(.struct_)]))', 1),
    pytest.param('s = assign_of(T_INT, 48); spawned = typed(.call, T_INT); nodes[spawned].op_ext = node_with_aux2(nodes[spawned].op_ext, i32(17)); nodes[s].b = i32(spawned); run(block_of([s]))', 3, id='s = assign_of(T_INT, 48); spawned = typed(.call, T_INT); nodes[spawned].aux2 = 17; nodes[s].b = i32(spawned); run(block_of([s]))-3'),
])
def test_checker_blocks_errors(compiler, tmp_path, case, code):  # noqa: F811
    main = f'''
main = ():
    prepare_blocks()
    {case}
    print("unreachable")
'''
    output = compare_leaf(compiler, tmp_path, False, DRIVER + main, 'db_check', status=19, extra_stems=STEMS, jo_doubles=JO_DOUBLES)
    assert output.rstrip().endswith(f':{code}'.encode())

from tests.selfhost_expr_double import isolate_sinks
isolate_sinks(JO_DOUBLES)

from tests.selfhost_expr_double import isolate_hooks
isolate_hooks(JO_DOUBLES)

from tests.test_selfhost_checker_returns import RETURN_JO
from tests.test_selfhost_checker_for_loops import FOR_JO
def jo_tables(*tables):
    result = {}
    for table in tables:
        for module, definitions in table.items():
            for name, definition in definitions.items():
                result.setdefault(module, {}).setdefault(name, definition)
    return result
for _module, _definitions in jo_tables(RETURN_JO, FOR_JO).items():
    _missing = {}
    for _name, _definition in _definitions.items():
        if (_name + ' = ') in JO_DOUBLES.get(_module, ''):
            continue
        if _definition.startswith('use '):
            if _definition not in JO_DOUBLES.get(_module, ''):
                _missing[_name] = _definition
            continue
        _head, _body = _definition.rsplit(': ', 1)
        _result = ''
        if ' -> bool' in _head: _result = '; false'
        elif ' -> int' in _head: _result = '; 0'
        _missing[_name] = _head + ': assert(false)' + _result
    JO_DOUBLES[_module] = JO_DOUBLES.get(_module, '') + jo_doubles({_module: _missing}).get(_module, '')
