"""The call checker's queries (intrinsic_of, ctx_dependent, argument order, mutable overlap,
name families, habit names) match frozen Jo and expr.jo's answers."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_checker_resolve import DRIVER as RESOLVER, compare

pytestmark = pytest.mark.nightly

DRIVER = RESOLVER.split('main = ():')[0] + r'''
intrinsic_names: int[] = [0, 3, 0, 1]
set_name = 2
order_host = (n: int, given: int[], final: int[]): print("order:{n}:{given}:{final}")
overlap_host = (type_args: int[], mask: int, pos: int): print("overlap:{type_args}:{mask}:{pos}")
float_host = (n: int): print("float_key")
habit_host = (n: int, name: int, type_args: int[]): print("habit:{name}:{type_args.len()}")
habit_names: int[] = [30, 31, 32, 33, 34, 35, 36, 37, 38]
query_fns: FnInst[] = [FnInst()]
float_names: int[] = [20, 21, 22, 23]
query_host = CheckerCallQueryHost(order_host, overlap_host, float_host, habit_host)
# (name families: syms 1-3 functions, 4 a global; the prelude binds names 1 and `_p`, module
# 0 binds name 2 and module 1 names 2 and `__q`; module 2 binds name 2 to a global)
query_syms: Sym[] = [Sym(), Sym(kind = .fns), Sym(kind = .fns), Sym(kind = .fns), Sym(kind = .global)]
prelude_syms: int[] = [0, 1, 0]
name_first: int[] = [0, 0, 4]
name_mod: int[] = [0, 1, 1, 2]
name_sym: int[] = [2, 3, 1, 4]
name_next: int[] = [0, 1, 0, 2]
query_input = CheckerCallQueryInput(&nodes, &lists, &files, &intrinsic_names, &set_name, &query_fns, &float_names, &query_host, &query_syms, &names, &prelude_syms, &name_first, &name_mod, &name_sym, &name_next, &habit_names)
query_binding = checker_call_queries_bind(&query_input)
mk = (kind: NK, flags: int = 0, t: int = 0, children: int[] = []) -> int:
    n = node(kind, 0, 0, 0, children)
    nodes[n].flags = i32(flags); nodes[n].type = i32(t)
    n
ask = (label: str, n: int): print("{label}:{ctx_dependent(n)}")
main = ():
    prepare()
    loop name in [-1, 0, 1, 2, 3, 4, 99]: print("intrinsic:{name}:{intrinsic_of(name)}")
    # (oversized literals, negated or not)
    big = mk(.call); nodes[big].op_ext = node_with_aux2(nodes[big].op_ext, i32(-1))
    ask("big", big)
    neg = mk(.unary); nodes[neg].op_ext = node_with_op(nodes[neg].op_ext, i32(59)); nodes[neg].a = i32(big)
    ask("neg", neg)
    negneg = mk(.unary); nodes[negneg].op_ext = node_with_op(nodes[negneg].op_ext, i32(59)); nodes[negneg].a = i32(neg)
    ask("negneg", negneg)
    tilde = mk(.unary); nodes[tilde].op_ext = node_with_op(nodes[tilde].op_ext, i32(66)); nodes[tilde].a = i32(big)
    ask("tilde", tilde)
    small = mk(.int_lit)
    neg_small = mk(.unary); nodes[neg_small].op_ext = node_with_op(nodes[neg_small].op_ext, i32(59)); nodes[neg_small].a = i32(small)
    ask("neg_small", neg_small)
    # (calls: a set literal, `.v(args)`, anything else; typed ones are settled)
    set_callee = mk(.ident); nodes[set_callee].name = i32(2)
    set_call = mk(.call, 0, 0, [small]); nodes[set_call].a = i32(set_callee)
    ask("set", set_call)
    set_two = mk(.call, 0, 0, [small, small]); nodes[set_two].a = i32(set_callee)
    ask("set_two", set_two)
    other_callee = mk(.ident); nodes[other_callee].name = i32(1)
    other_call = mk(.call, 0, 0, [small]); nodes[other_call].a = i32(other_callee)
    ask("other_call", other_call)
    dot_callee = mk(.dotname)
    dot_call = mk(.call); nodes[dot_call].a = i32(dot_callee)
    ask("dot_call", dot_call)
    typed_call = mk(.call, 0, T_INT, [small]); nodes[typed_call].a = i32(set_callee)
    ask("typed_call", typed_call)
    # (names as function values, `.v`, and the kinds that always wait)
    ask("ident", mk(.ident))
    ask("fnref_ident", mk(.ident, 4096))
    ask("fnref_field", mk(.field, 4096))
    ask("fnref_apply", mk(.typeapply, 4096))
    ask("dotname", mk(.dotname))
    ask("dotname_typed", mk(.dotname, 0, T_INT))
    ask("lambda", mk(.lambda))
    ask("none", mk(.none_lit))
    ask("hole", mk(.hole))
    ask("record", mk(.record_lit))
    ask("tuple", mk(.tuple))
    # (comprehensions until checked)
    ask("block", mk(.block))
    ask("comprehension", mk(.block, 67108864))
    ask("comprehension_checked", mk(.block, 67108864 + 128))
    # (Dewy conditionals and literals until checked; Jo ones are not)
    loop dewy in [false, true]:
        files[0].is_dewy = dewy
        ask("if:{dewy}", mk(.if_))
        ask("if_checked:{dewy}", mk(.if_, 128))
        ask("match:{dewy}", mk(.match_))
        ask("map_empty:{dewy}", mk(.map_lit))
        ask("map:{dewy}", mk(.map_lit, 0, 0, [small]))
        ask("map_typed:{dewy}", mk(.map_lit, 0, T_INT, [small]))
        ask("map_checked:{dewy}", mk(.map_lit, 128, 0, [small]))
        empty = mk(.array)
        ask("array_empty:{dewy}", empty)
        nodes[empty].b = 1
        ask("array_empty_typed:{dewy}", empty)
        ask("array:{dewy}", mk(.array, 0, 0, [small, small]))
        ask("array_checked:{dewy}", mk(.array, 128, 0, [small, small]))
        ask("array_lambda:{dewy}", mk(.array, 128, 0, [small, mk(.lambda)]))
        nested = mk(.array, 128, 0, [small, mk(.array, 128, 0, [small, neg])])
        ask("array_nested:{dewy}", nested)
        ask("array_typed:{dewy}", mk(.array, 0, T_INT, [small, small]))
    # (argument order: only a Dewy call written out of parameter order reaches the host)
    p = mk(.ident); q = mk(.ident)
    named_q = mk(.namedarg); nodes[named_q].a = i32(q)
    loop dewy in [false, true]:
        files[0].is_dewy = dewy
        c = mk(.call)
        loop given in [[p, q], [p, named_q], [p], [], [q, p], [named_q, p], [p, q, small]]:
            print("call:{dewy}:{given}")
            save_call_order(c, given, [p, q])
    # (two or more mutable parameters are compared on the host)
    loop mask in [0, 1, 2, 4, 3, 5, 7]: check_mutable_arguments([p, q, small], mask, 9)
    # (float keys: names of the declaration (one argument) or of its parameter 1 (two or more))
    loop shape in [[0, 1, 0, 0], [0, 1, 1, 9], [20, 1, 1, 9], [21, 1, 2, 9], [5, 1, 1, 9], [5, 2, 2, 22], [5, 3, 3, 23], [5, 2, 2, 7], [5, 2, 1, 22], [5, 1, 2, 22]]:
        print("shape:{shape}")
        params: int[]
        loop i in [0..shape[2]):
            param = mk(.param); nodes[param].name = i32(if i == 1: shape[3] else: 9)
            params.push(param)
        decl = if shape[2] == 0 and shape[0] == 0: 0 else: mk(.fn_, 0, 0, params)
        if decl != 0: nodes[decl].name = i32(shape[0])
        query_fns.push(FnInst(decl = i32(decl)))
        type_args: int[]
        loop i in [0..shape[1]): type_args.push(small)
        site = mk(.call, 0, 0, type_args); nodes[site].sym = i32(query_fns.len() - 1)
        map_float_key(site)
    pn = intern_text("_p")
    qn = intern_text("__q")
    prelude_syms.resize(qn + 1); prelude_syms[pn] = 2
    name_first.resize(qn + 1); name_first[qn] = 3
    loop m in [-1, 0, 1, 2, 3]:
        loop name in [0, 1, 2, pn, qn, qn + 99]:
            label = "{name}"
            if name == pn: label = "_p"
            if name == qn: label = "__q"
            if name > qn: label = "far"
            print("family:{m}:{label}:{name_family(m, name, 0)}:{name_family(m, name, 1)}:{name_family(m, name, 2)}")
    # (habits: by name, only the argument counts that may be one reach the host)
    loop name in [29, 30, 31, 32, 33, 34, 35, 36, 37, 38]:
        loop na in [0, 1, 2, 3, 4, 5]:
            type_args: int[]
            loop i in [0..na): type_args.push(i)
            habit_call_check(7, name, type_args)
    print("ok")
'''

# expr.jo's answers before the move, for the cases above (host calls as the driver prints them).
EXPECTED = '''intrinsic:-1:-1
intrinsic:0:-1
intrinsic:1:2
intrinsic:2:-1
intrinsic:3:0
intrinsic:4:-1
intrinsic:99:-1
big:true
neg:true
negneg:true
tilde:false
neg_small:false
set:true
set_two:false
other_call:false
dot_call:true
typed_call:false
ident:false
fnref_ident:true
fnref_field:true
fnref_apply:true
dotname:true
dotname_typed:false
lambda:true
none:true
hole:true
record:true
tuple:false
block:false
comprehension:true
comprehension_checked:false
if:false:false
if_checked:false:false
match:false:false
map_empty:false:true
map:false:false
map_typed:false:false
map_checked:false:false
array_empty:false:true
array_empty_typed:false:false
array:false:false
array_checked:false:false
array_lambda:false:true
array_nested:false:true
array_typed:false:false
if:true:true
if_checked:true:false
match:true:true
map_empty:true:true
map:true:true
map_typed:true:false
map_checked:true:false
array_empty:true:true
array_empty_typed:true:false
array:true:true
array_checked:true:false
array_lambda:true:true
array_nested:true:true
array_typed:true:false
call:false:[60, 61]
call:false:[60, 62]
call:false:[60]
call:false:[]
call:false:[61, 60]
call:false:[62, 60]
call:false:[60, 61, 6]
call:true:[60, 61]
call:true:[60, 62]
call:true:[60]
call:true:[]
call:true:[61, 60]
order:64:[61, 60]:[60, 61]
call:true:[62, 60]
order:64:[62, 60]:[60, 61]
call:true:[60, 61, 6]
order:64:[60, 61, 6]:[60, 61]
overlap:[60, 61, 6]:3:9
overlap:[60, 61, 6]:5:9
overlap:[60, 61, 6]:7:9
shape:[0, 1, 0, 0]
shape:[0, 1, 1, 9]
shape:[20, 1, 1, 9]
float_key
shape:[21, 1, 2, 9]
float_key
shape:[5, 1, 1, 9]
shape:[5, 2, 2, 22]
float_key
shape:[5, 3, 3, 23]
float_key
shape:[5, 2, 2, 7]
shape:[5, 2, 1, 22]
shape:[5, 1, 2, 22]
family:-1:0:0:0:0
family:-1:1:1:1:1
family:-1:2:0:0:0
family:-1:_p:2:0:0
family:-1:__q:0:0:0
family:-1:far:0:0:0
family:0:0:0:0:0
family:0:1:0:0:0
family:0:2:2:2:2
family:0:_p:0:0:0
family:0:__q:0:0:0
family:0:far:0:0:0
family:1:0:0:0:0
family:1:1:0:0:0
family:1:2:3:3:3
family:1:_p:0:0:0
family:1:__q:1:0:1
family:1:far:0:0:0
family:2:0:0:0:0
family:2:1:0:0:0
family:2:2:0:0:0
family:2:_p:0:0:0
family:2:__q:0:0:0
family:2:far:0:0:0
family:3:0:0:0:0
family:3:1:0:0:0
family:3:2:0:0:0
family:3:_p:0:0:0
family:3:__q:0:0:0
family:3:far:0:0:0
habit:30:4
habit:30:5
habit:31:3
habit:31:4
habit:31:5
habit:32:1
habit:33:3
habit:33:4
habit:33:5
habit:34:0
habit:35:0
habit:36:5
habit:37:2
habit:38:1
ok
'''


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checker_call_queries_twins(compiler, tmp_path, release):  # noqa: F811
    out = compare(compiler, tmp_path, release, DRIVER, extra_stems=('checker_call_queries',))
    assert out.decode() == EXPECTED
