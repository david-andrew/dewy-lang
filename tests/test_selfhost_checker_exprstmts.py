"""Expression statements: checking, sinks, spawns and dropped-value warnings match frozen Jo."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.selfhost_expr_double import compare_leaf
from tests.test_selfhost_checker_resolve import DRIVER as RESOLVER

pytestmark = pytest.mark.nightly

DRIVER = RESOLVER.split('main = ():')[0] + r'''
fns: FnInst[] = [FnInst()]
sinks: Sink[]
repl_sig_query = false
discarding = false
sink_pack_site = 0
sink_pack_hit = 0
last_checked = 0
es_hit_next = false
es_rewrite = false
es_check_host = (n: int, expected: int) -> int:
    events.push("check:{n}:{expected}:{sink_pack_site}")
    if es_hit_next:
        es_hit_next = false
        sink_pack_hit = n
    last_checked = n
    if es_rewrite:
        es_rewrite = false
        loop i in [0..256): nodes.push(Node()); types.push(TypeInfo()); fns.push(FnInst()); sinks.push(Sink())
        loop i in [0..256): sinks.pop()
        nodes.push(nodes[n])
        last_checked = nodes.len() - 1
    int(nodes[n].type)
exprstmt_repl = (n: int):
    events.push("repl:{n}")
    nodes[n].kind = .int_lit
exprstmt_express = (s: int, t: int, pack: bool): events.push("express:{s}:{t}:{pack}")
unused_result = (n: int, pos: int): events.push("unused-result:{n}:{pos}")
exprstmt_unused_value = (code: int, op: int, a: int, pos: int, t: int): events.push("unused-value:{code}:{op}:{a}:{pos}:{t}")
spawn_value_error = (pos: int):
    print(events)
    print("error:{pos}:1")
    exit(19)
exprstmt_error = (n: int):
    print(events)
    print("error:{n}:2")
    exit(19)
typed = (k: NK, t: int, a: int = 0) -> int:
    n = node(k, a); nodes[n].type = i32(t); n
stmt = (e: int) -> int: node(.exprstmt, e)
run = (s: int):
    es_statement(s)
    e = int(nodes[s].a)
    print("{s}:{e}:{int(nodes[e].kind)}:{int(nodes[e].flags)}:{sink_pack_site}:{sink_pack_hit}")
# A resolved call of function f (direct: callee 0) with one argument.
call_of = (f: int, t: int) -> int:
    c = node(.call, 0, 0, 0, [typed(.ident, t)]); nodes[c].type = i32(t); nodes[c].sym = i32(f); c
library_fn = (ret: int, params: int[], flags: int = 0) -> int:
    d = node(.fn_, 0, 0, 0, params); nodes[d].flags = i32(flags)
    fns.push(FnInst(decl = i32(d), ret = i32(ret), ptypes = params))
    fns.len() - 1
'''

MAIN = r'''
main = ():
    prepare()
    # Dropped values: kinds that change nothing, void and never, `_ =` (discarding).
    run(stmt(typed(.ident, T_INT)))
    b = typed(.binary, T_BOOL, typed(.ident, T_INT)); nodes[b].op_ext = node_with_op(nodes[b].op_ext, i32(69))
    run(stmt(b))
    kinds: NK[] = [.and_, .or_, .not_, .bool_lit, .int_lit, .float_lit, .none_lit, .unary, .call]
    loop k in kinds: run(stmt(typed(k, T_INT)))
    run(stmt(typed(.ident, T_VOID)))
    run(stmt(typed(.ident, T_NEVER)))
    discarding = true
    run(stmt(typed(.int_lit, T_INT)))
    discarding = false
    # Checked already; matches become statements; the REPL's signature query.
    s = stmt(typed(.ident, T_INT)); nodes[s].flags = i32(128); run(s)
    run(stmt(typed(.match_, T_VOID)))
    repl_sig_query = true
    run(stmt(typed(.ident, T_INT)))
    run(stmt(typed(.field, T_INT)))
    repl_sig_query = false
    # Library results dropped: the host decides; void, never and narrow kinds do not ask.
    arr = int(tb_mk_array(T_INT))
    f = library_fn(arr, [arr])
    run(stmt(call_of(f, arr)))
    run(stmt(call_of(library_fn(T_INT, [T_INT]), T_INT)))
    run(stmt(call_of(library_fn(T_VOID, [arr]), T_VOID)))
    run(stmt(call_of(library_fn(arr, [arr], 4), arr)))
    run(stmt(call_of(library_fn(arr, [arr, arr]), arr)))
    run(stmt(call_of(library_fn(arr, []), arr)))
    c = call_of(f, arr); nodes[c].a = i32(typed(.ident, arr)); run(stmt(c))
    run(stmt(call_of(0, arr)))
    # Sinks: values expressed, packs, spawns; void and never values are not.
    sinks.push(Sink(mode = 1))
    es_hit_next = true
    run(stmt(typed(.ident, T_INT)))
    run(stmt(typed(.ident, T_VOID)))
    run(stmt(typed(.ident, T_NEVER)))
    sp = typed(.call, T_VOID); nodes[sp].op_ext = node_with_aux2(nodes[sp].op_ext, i32(17)); run(stmt(sp))
    sp = typed(.call, T_INT); nodes[sp].op_ext = node_with_aux2(nodes[sp].op_ext, i32(17)); run(stmt(sp))
    discarding = true
    run(stmt(typed(.ident, T_INT)))
    discarding = false
    sinks[0].mode = 0
    run(stmt(typed(.ident, T_INT)))
    sinks[0].mode = 4
    es_rewrite = true
    run(stmt(typed(.ident, T_STR)))
    discarding = true
    sp = typed(.call, T_INT); nodes[sp].op_ext = node_with_aux2(nodes[sp].op_ext, i32(17)); run(stmt(sp))
    print(events)
    print("ok")
'''


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checker_exprstmts_twins(compiler, tmp_path, release):  # noqa: F811
    assert compare_leaf(compiler, tmp_path, release, DRIVER + MAIN, 'es_check_host',
                   extra_stems=('checker_exprstmts',)).endswith(b'ok\n')


@pytest.mark.parametrize('case,code', [
    pytest.param('sinks.push(Sink(mode = 4)); sp = typed(.call, T_INT); nodes[sp].op_ext = node_with_aux2(nodes[sp].op_ext, i32(17)); run(stmt(sp))', 1, id='sinks.push(Sink(mode = 4)); sp = typed(.call, T_INT); nodes[sp].aux2 = 17; run(stmt(sp))-1'),
    ('run(stmt(typed(.ident, int(tb_mk_fn([T_INT], T_INT, 0, 0, 0, false)))))', 2),
    ('run(stmt(typed(.field, int(tb_mk_cfn([T_INT], T_INT)))))', 2),
])
def test_checker_exprstmts_errors(compiler, tmp_path, case, code):  # noqa: F811
    main = f'''
main = ():
    prepare()
    {case}
    print("unreachable")
'''
    output = compare_leaf(compiler, tmp_path, False, DRIVER + main, 'es_check_host', status=19, extra_stems=('checker_exprstmts',))
    assert output.rstrip().endswith(f':{code}'.encode())
