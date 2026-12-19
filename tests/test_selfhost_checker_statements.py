"""Local constants, dropped values, `when` and `defer` match frozen Jo."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_checker_exprstmts import DRIVER as EXPRSTMTS
from tests.selfhost_expr_double import compare_leaf

pytestmark = pytest.mark.nightly

STEMS = ('checker_exprstmts', 'checker_statements')
DRIVER = EXPRSTMTS + r'''
globals: Global[] = [Global()]
ctxs: FnCtx[]
cx = -1
refine_active = false
st_truth_value = false
st_mutable = false
st_grow = false
resolve_type = (n: int) -> int:
    events.push("resolve:{n}")
    T_I32
clone = (n: int) -> int:
    events.push("clone:{n}")
    if st_grow:
        st_grow = false
        loop i in [0..256): nodes.push(Node()); globals.push(Global()); ctxs.push(FnCtx()); lists.push(0)
    nodes.push(nodes[n])
    nodes.len() - 1
st_check_host = (n: int, expected: int) -> int:
    events.push("check:{n}:{expected}")
    nodes.push(nodes[n])
    last_checked = nodes.len() - 1
    int(nodes[n].type)
coerce = (n: int, t: int) -> int:
    events.push("coerce:{n}:{t}")
    n
lit_default = (n: int) -> int:
    events.push("literal:{n}")
    T_INT
statement_bind = (name: int, g: int): events.push("bind:{name}:{g}")
const_eval_bool = (n: int) -> bool:
    events.push("truth:{n}")
    st_truth_value
statement_check = (n: int): events.push("statement:{n}:{int(nodes[n].kind)}")
statement_block = (n: int): events.push("block:{n}")
ref_mutable_result = (inst: int) -> bool:
    events.push("mutable:{inst}")
    st_mutable
statement_error = (n: int):
    print(events)
    print("error:{n}:1")
    exit(19)
show = (s: int):
    print("{s}:{int(nodes[s].kind)}:{nodes[s].list}:{nodes[s].nlist}:{nodes[s].aux}:{nodes[s].a}:{discarding}")
show_global = ():
    g = globals[globals.len() - 1]
    print("{g.name}:{g.type}:{g.decl}:{g.mod}:{g.is_const}:{g.state}:{g.init}")
const_of = (tn: int, value: int) -> int:
    s = node(.const_, tn); nodes[s].b = i32(value); nodes[s].name = 3; s
'''

MAIN = r'''
main = ():
    prepare()
    # Local constants: written types, literal defaults, inferred types; the module.
    s = const_of(node(.tname), typed(.int_lit, T_INT)); st_const(s); show(s); show_global()
    v = typed(.int_lit, T_INT); nodes[v].flags = i32(256)
    s = const_of(0, v); st_const(s); show(s); show_global()
    ctxs.push(FnCtx(inst = 1, mod = 7)); cx = 0
    st_grow = true
    s = const_of(0, typed(.ident, T_STR)); st_const(s); show(s); show_global()
    # `_ = value`: dropped on purpose, the flag restored.
    s = node(.assign, typed(.hole, 0)); nodes[s].b = i32(typed(.int_lit, T_INT)); st_drop(s); show(s)
    # `when`: the branch the condition picks, spliced in place; none.
    w = node(.when_, typed(.bool_lit, T_BOOL))
    nodes[w].b = i32(node(.block, 0, 0, 0, [stmt(typed(.ident, T_INT)), node(.return_)]))
    nodes[w].c = i32(node(.block, 0, 0, 0, [node(.break_)]))
    st_when(w); show(w)
    st_truth_value = true
    w = node(.when_, typed(.bool_lit, T_BOOL))
    nodes[w].b = i32(node(.block, 0, 0, 0, [stmt(typed(.ident, T_INT)), node(.return_)]))
    st_when(w); show(w)
    st_truth_value = false
    w = node(.when_, typed(.bool_lit, T_BOOL)); st_when(w); show(w)
    # `defer`: a block or a statement; refinement asks about mutable results.
    st_defer(node(.defer_, node(.block)))
    st_defer(node(.defer_, stmt(typed(.ident, T_INT))))
    refine_active = true
    st_defer(node(.defer_, node(.block)))
    print(events)
    print("ok")
'''


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checker_statements_twins(compiler, tmp_path, release):  # noqa: F811
    assert compare_leaf(compiler, tmp_path, release, DRIVER + MAIN, 'st_check_host', extra_stems=STEMS).endswith(b'ok\n')


def test_checker_statements_errors(compiler, tmp_path):  # noqa: F811
    main = '''
main = ():
    prepare()
    ctxs.push(FnCtx(inst = 1)); cx = 0
    refine_active = true; st_mutable = true
    st_defer(node(.defer_, node(.block)))
    print("unreachable")
'''
    output = compare_leaf(compiler, tmp_path, False, DRIVER + main, 'st_check_host', status=19, extra_stems=STEMS)
    assert output.rstrip().endswith(b':1')
