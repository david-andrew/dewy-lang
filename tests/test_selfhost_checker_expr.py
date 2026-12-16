"""The expression dispatcher: checked nodes, name lookup and kind routing match frozen Jo."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_checker_idents import DRIVER as IDENTS, IDENT_JO
from tests.test_selfhost_checker_resolve import DRIVER as RESOLVER, compare
from tests.test_selfhost_checker_conditionals import DRIVER as CONDITIONALS, CONDITIONAL_JO
from tests.test_selfhost_checker_literals import LITERAL_JO
from tests.selfhost_expr_double import jo_doubles

STEMS = ('checker_exact', 'checker_literals', 'checker_idents', 'checker_conditionals', 'checker_members',
         'checker_indexes', 'checker_receivers', 'checker_variants', 'checker_type_apply',
         'checker_unary', 'checker_logic', 'checker_type_tests', 'checker_optional',
         'checker_aggregates', 'checker_collections', 'checker_cast', 'checker_places',
         'checker_in_range', 'checker_numeric', 'checker_call_queries', 'checker_expr')

# Bind the conditional leaf too: its direct services share the expression driver's
# arenas, while keeping the conditional differential's own scope and narrowing log.
CONDITIONAL_SERVICES = CONDITIONALS[len(RESOLVER.split('main = ():')[0]):CONDITIONALS.index('DEWY = 1 << 40')]
CONDITIONAL_SERVICES = CONDITIONAL_SERVICES.replace('locals: Local[] = [Local()]\n', '')
DRIVER = IDENTS + CONDITIONAL_SERVICES + r'''
syms: Sym[] = [Sym()]
xe_scope = CheckerScope()
xe_at: int[]
xe_mods: int[]
xe_found: int[]
xe_ticks: int[]
xe_struct = 1
xe_sentinel_name = 0
xe_temperature_on = false
xe_values_on = false
xe_watch_counts = StatementWatch()
xe_checked = 0
xe_module_result = 0
xe_grow = false
xe_complete_host = (): events.push("complete")
xe_unknown_host = (n: int, expected: int, name: int):
    print(events)
    print("unknown:{n}:{expected}:{name}")
    exit(19)
xe_module_host = (m: int, name: int) -> int:
    events.push("module:{m}:{name}")
    xe_module_result
xe_temperature_host = (n: int, t: int) -> int:
    events.push("temperature:{n}:{t}")
    T_FLOAT
xe_values_host = (n: int, t: int): events.push("values:{n}:{t}")
xe_set_answer = false
xe_context_answer = false
xe_dotted_host = (n: int, expected: int) -> int:
    events.push("dotted:{n}:{expected}")
    T_FLOAT
xe_juxt_host = (n: int): events.push("juxt:{n}")
xe_char_host = (n: int): events.push("char:{n}")
xe_member_host = (n: int, expected: int) -> int:
    events.push("member:{n}:{expected}")
    T_BOOL
xe_quantity_hint_host = (t: int) -> int:
    events.push("quantity-hint:{t}")
    T_F32
xe_decimal_host = (e: int): events.push("decimal:{e}")
xe_set_host = (e: int) -> bool:
    events.push("set:{e}")
    xe_set_answer
xe_context_host = (e: int, t: int, op: int) -> bool:
    events.push("context:{e}:{t}:{op}")
    xe_context_answer
xe_nd_host = (n: int, t: int, h: int) -> int:
    events.push("nd:{n}:{t}:{h}")
    T_U8
xe_secret_host = (n: int, a: int, b: int) -> int:
    events.push("secret:{n}:{a}:{b}")
    T_BOOL
xe_rest_host = (n: int, expected: int, a: int, b: int, ta: int, tb: int, hint: int, flags: int) -> int:
    events.push("rest:{n}:{expected}:{a}:{b}:{ta}:{tb}:{hint}:{flags}")
    if xe_grow:
        xe_grow = false
        loop i in [0..256): nodes.push(Node()); types.push(TypeInfo()); syms.push(Sym())
        check_expr(node(.int_lit), 0)
    T_FLOAT
xe_num_coerce = (n: int, t: int) -> int:
    events.push("coerce:{n}:{t}")
    nodes[n].type = i32(t)
    n
xe_num_potential = (n: int) -> bool:
    events.push("potential:{n}")
    false
xe_num_numjoin = (a: int, b: int) -> int: 0
xe_num_join = (a: int, b: int, pos: int) -> int:
    events.push("join:{a}:{b}")
    int(nodes[a].type)
xe_num_exact = (n: int) -> int: T_MATH_INT
xe_num_library = (pos: int) -> bool: false
xe_num_nan = (v: f64) -> f64: v
xe_num_division = (n: int, x: int, y: int): events.push("division:{n}")
xe_num_percent = (n: int, a: int): events.push("percent:{n}")
xe_num_error = (n: int, code: int):
    print(events)
    print("numeric-error:{n}:{code}")
    exit(19)
xe_num_inputs = CheckerNumericInput(&nodes, &types, &files, &T_INT, &T_MATH_INT, &T_U64, &T_FLOAT, &T_BOOL, &T_NEVER)
xe_num_binding = checker_numeric_bind(&xe_num_inputs)
xe_right_at = 0
zc_rekind = false
xe_call_host = (n: int, expected: int) -> int:
    events.push("call:{n}:{expected}")
    if zc_rekind: nodes[n].kind = .int_lit
    T_STR
xe_sibling_host = (n: int, t: int) -> int:
    events.push("sibling:{n}:{t}")
    t
xe_literal_host = (n: int, expected: int, ex: int) -> int:
    events.push("literal:{n}:{expected}:{ex}")
    ex
xe_other_host = (n: int, expected: int) -> int:
    events.push("other:{n}:{int(nodes[n].kind)}:{expected}")
    T_BOOL
xe_arg_host = (a: int, pt: int, is_mut: bool): events.push("arg:{a}:{pt}:{is_mut}:{nodes[a].type}")
# check_call_expr's Jo services answer what a call differential sets here.
zc_literal = -1
zc_unchecked = false
zc_numeric = false
zc_values = -1
zc_nd = false
zc_base = 0
zc_head = -1
zc_special = -1
zc_index = -1
zc_module = -1
zc_lib = true
# call_by_name's Jo services answer what these say (-1: go on).
zn_early = -1
zn_hidden = false
zn_array = -1
zn_sym = -1
zn_collect = -1
zn_builtin = false
zn_decls = true
zn_fatal = false
zn_module_sym = 0
zc_members = 0
zc_set = 9
zc_marks: bool[]
zc_members_host = (n: int): events.push("members:{n}")
zc_spread_host = (n: int): events.push("spread:{n}")
zc_host = CheckerCallHost(zc_members_host, zc_spread_host)
zc_input = CheckerCallInput(&lists, &locals, &zc_members, &zc_set, &zc_host, &names, &zc_marks, &zc_marks, &fns)
zc_binding = checker_call_bind(&zc_input)
# The call queries (intrinsic names, families) call_by_name reads.
cq_names: int[] = [0]
cq_set = 9
cq_order_host = (n: int, given: int[], final: int[]): events.push("order:{n}")
cq_overlap_host = (args: int[], mask: int, pos: int): events.push("overlap:{mask}")
cq_float_host = (n: int): events.push("float:{n}")
cq_float_names: int[] = [0, 0, 0, 0]
cq_habit_host = (n: int, name: int, args: int[]): events.push("habit:{n}")
cq_host = CheckerCallQueryHost(cq_order_host, cq_overlap_host, cq_float_host, cq_habit_host)
cq_family: int[]
cq_input = CheckerCallQueryInput(&nodes, &lists, &files, &cq_names, &cq_set, &fns, &cq_float_names, &cq_host, &syms, &names, &cq_family, &cq_family, &cq_family, &cq_family, &cq_family, &cq_family)
cq_binding = checker_call_queries_bind(&cq_input)
xe_inputs = CheckerExprInput(&nodes, &types, &files, &syms, &xe_scope, &ctxs, &cx, &xe_at, &xe_mods, &xe_found, &xe_ticks, &xe_struct, &xe_sentinel_name, &xe_temperature_on, &xe_values_on, &xe_watch_counts, &xe_checked, &T_BOOL, &T_INT, &T_U64, &T_MATH_INT, &xe_right_at)
xe_binding = checker_expr_bind(&xe_inputs)
sym_of = (kind: SK, ref: int) -> int:
    syms.push(Sym(name = 2, kind = kind, ref = i32(ref)))
    syms.len() - 1
# Name 2 bound in scope at index i, to symbol s.
scoped = (s: int, at: int):
    loop xe_scope.entries.len() <= at: xe_scope.entries.push(ScopeEntry())
    xe_scope.entries[at].sym = i32(s)
    loop xe_scope.top.len() <= 2: xe_scope.top.push(-1)
    xe_scope.top[2] = (at << 32) | s
cached = (m: int, s: int, stamp: int):
    loop xe_at.len() <= 2: xe_at.push(0); xe_mods.push(0); xe_found.push(0)
    xe_at[2] = stamp; xe_mods[2] = m; xe_found[2] = s
show = (n: int, expected: int = 0):
    t = check_expr(n, expected)
    print("{n}:{t}:{xe_checked}:{int(nodes[n].kind)}:{nodes[n].type}:{nodes[n].aux}:{nodes[n].sym}:{int(nodes[n].flags)}")
# Binary operators: rare heads on the host, operands here, plain numbers in the numeric leaf.
binaries = ():
    show(binop(.dotop, done(T_INT), done(T_INT)), T_INT)
    j = binop(.star, done(T_INT), done(T_INT)); nodes[j].flags = i32(536870912); show(j)
    show(binop(.kw_xor, done(T_BOOL), done(T_BOOL)))
    show(binop(.kw_xor, done(T_INT), done(T_INT)))
    show(binop(.eq, done(T_STR, .str_lit, 512), done(T_INT)))
    show(binop(.eq, done(T_STR, .str_lit, 512), done(T_STR)))
    show(binop(.eq, done(T_STR, .str_lit, 512), done(T_STR, .str_lit, 512)))
    show(binop(.kw_in, done(T_INT), done(T_INT)))
    # Plain numbers, hints from the expected type, literals, comparisons.
    show(binop(.amp, done(T_INT), done(T_INT)), T_INT)
    loop op in [Tok.plus, Tok.minus, Tok.star, Tok.lt, Tok.eq, Tok.shl, Tok.percent]:
        show(binop(op, done(T_INT), done(T_INT)), T_INT)
        show(binop(op, done(T_FLOAT), done(T_FLOAT)))
        show(binop(op, done(T_INT, .int_lit, 256), done(T_INT, .int_lit, 256)))
        show(binop(op, done(T_INT), done(T_STR)), T_FLOAT)
    q = types.len(); types.push(TypeInfo(kind = .quantity))
    show(binop(.plus, done(T_INT), done(T_INT)), q)
    show(binop(.lt, done(T_INT), done(T_INT)), q)
    show(binop(.plus, done(T_INT), done(T_INT)), T_VEC2)
    show(binop(.eq, done(T_FLOAT), done(T_FLOAT)))
    show(binop(.lt, done(T_INT, .binary), fresh(.int_lit)))
    show(binop(.lt, done(T_INT, .binary), fresh(.int_lit, 2097152)))
    show(binop(.plus, done(T_FLOAT, .float_lit), done(T_FLOAT)))
    show(binop(.plus, done(T_INT), done(T_INT), false))
    # Decimal reads compared, quantity syntax, characters.
    xe_watch_counts.decimal_adapted = 1
    show(binop(.eq, done(T_INT), done(T_INT)))
    show(binop(.lt, done(T_INT), done(T_INT)))
    xe_watch_counts.decimal_adapted = 0
    lit2 = fresh(.int_lit)
    m = name_node(); nodes[m].pos = (1 << 40) + m
    scaled = binop(.star, lit2, m); nodes[scaled].flags = i32(536870912)
    show(binop(.plus, scaled, done(T_INT)), T_INT)
    m2 = name_node()
    show(binop(.star, fresh(.int_lit), m2), T_INT)
    right = done(T_INT)
    xe_right_at = right
    show(binop(.minus, done(T_INT), right))
    xe_right_at = 0
    show(binop(.star, done(T_STR, .str_lit, 512), done(T_INT)))
    show(binop(.plus, done(T_STR, .str_lit, 512 | 8), done(T_INT)))
    show(binop(.plus, done(T_STR, .str_lit, 512 | 8), done(T_STR, .str_lit, 512)))
    show(binop(.plus, done(T_INT), done(T_STR, .str_lit, 512)))
    # Literal operands take the other side's type; set literals ask the host.
    show(binop(.eq, done(T_INT, .array), done(T_INT)))
    xe_context_answer = true
    show(binop(.eq, done(T_INT, .array), done(int(tb_mk_opt(T_INT)))))
    show(binop(.ne, done(T_INT), done(T_INT, .record_lit)))
    show(binop(.minus, done(T_INT, .map_lit), done(T_INT, .map_lit)))
    show(binop(.eq, done(T_INT, .array), done(T_INT), false))
    callee = done(T_INT)
    c = done(0, .call); nodes[c].flags = 0; nodes[c].a = i32(callee); node_set_list(mut nodes, mut lists, c, [done(T_INT)])
    xe_set_answer = true
    show(binop(.amp, c, done(T_INT)))
    xe_context_answer = false
    xe_set_answer = false
    # Arrays written out against n-dimensional values; secrets; exact word operands.
    st = types.len(); types.push(TypeInfo(kind = .struct_))
    show(binop(.star, done(st), done(T_INT, .array)))
    show(binop(.lt, done(st), done(T_INT, .array)))
    sec = int(tb_mk_secret(T_INT))
    show(binop(.lt, done(sec), done(T_INT)))
    show(binop(.lt, done(T_INT), done(sec)))
    word = done(T_INT)
    wrap = done(T_MATH_INT, .conv); nodes[wrap].aux = 1; nodes[wrap].a = i32(word)
    show(binop(.plus, wrap, done(T_INT)))
    show(binop(.plus, wrap, done(T_INT), false))
    show(binop(.lt, done(T_MATH_INT, .int_lit, 256), done(T_INT)))
    show(binop(.plus, done(T_MATH_INT), done(T_MATH_INT)))
    show(binop(.shl, done(T_INT), done(T_INT)))
prepare_expr = ():
    prepare_idents()
    files.push(SrcFile(is_dewy = true))
# An operand already checked as t (kind k, flags added); in a Dewy file when dewy.
done = (t: int, k: NK = .ident, flags: int = 0, dewy: bool = true) -> int:
    n = node(k); nodes[n].type = i32(t); nodes[n].flags = i32(128 | flags)
    if dewy: nodes[n].pos = (1 << 40) + n
    n
# Call arguments: holes take the parameter's type, settled values stay, the rest is the host's.
arguments = ():
    loop a in [node(.hole), done(T_INT), done(T_U8), done(T_INT, .ident, 1), node(.int_lit), node(.bool_lit)]:
        finish_arg(a, T_INT, false)
        print("arg:{a}:{nodes[a].type}:{int(nodes[a].flags)}")
    finish_arg(done(T_INT), T_INT, true)
    finish_arg(done(T_INT), 0, false)
binop = (op: Tok, a: int, b: int, dewy: bool = true) -> int:
    n = node(.binary, a); nodes[n].b = i32(b); nodes[n].op_ext = node_with_op(nodes[n].op_ext, i32(i32(int(op))))
    if dewy: nodes[n].pos = (1 << 40) + n
    n
# An unchecked operand outside Dewy (an integer literal there is typed int).
fresh = (k: NK, flags: int = 0) -> int:
    n = node(k); nodes[n].flags = i32(flags); n
'''

MAIN = r'''
main = ():
    prepare_expr()
    own = local_of(T_INT, 1)
    # A checked node keeps its type; an unchecked one is routed by kind.
    n = node(.binary); nodes[n].type = i32(T_U8); nodes[n].flags = 128
    show(n)
    show(node(.call), T_INT)
    show(node(.int_lit))
    show(node(.int_lit), T_FLOAT)
    show(node(.bool_lit))
    show(node(.float_lit), T_FLOAT)
    show(node(.str_lit))
    loop k in [NK.lambda, NK.block, NK.match_, NK.range, NK.propagate, NK.intrinsic, NK.vardecl]: show(node(k), T_INT)
    # Binary checking may grow every arena and reenter before the result is published.
    xe_grow = true
    n = binop(.plus, done(T_STR), done(T_STR))
    show(n, T_INT)
    assert(not xe_grow and nodes[n].type == i32(T_FLOAT))
    # Names: the scope above the function's floor, else the module cache, else the host.
    scoped(sym_of(.local, own), 4)
    show(name_node())
    print("lookup:{lookup(2)}:{lookup(3)}")
    ctxs[cx].floor = 5
    g = sym_of(.local, own)
    cached(int(ctxs[cx].mod), g, 1)
    show(name_node())
    xe_ticks = [0, 0, 7]
    xe_module_result = g
    show(name_node())
    xe_at[2] = 7
    show(name_node())
    xe_mods[2] = 5
    show(name_node())
    print("lookup:{lookup(2)}")
    xe_mods[2] = int(ctxs[cx].mod)
    xe_ticks = [0, 0, 0]
    xe_struct = 7
    show(name_node())
    print("lookup:{lookup(2)}")
    # Outside every function: no floor, the module -1; a module name, which reads no context.
    cx = -1
    xe_mods[2] = -1
    xe_found[2] = sym_of(.module, 0)
    xe_scope.top[2] = -1
    show(name_node())
    print("lookup:{lookup(2)}")
    cx = 1
    ctxs[cx].floor = 0
    # Every symbol kind reaches the identifier leaf with its frozen ordinal.
    loop k in [SK.global, SK.fns, SK.struct_, SK.enum_, SK.const_, SK.module, SK.type_, SK.alias_]:
        globals.push(Global(type = i32(T_INT), state = 2))
        scoped(sym_of(k, globals.len() - 1), 4)
        show(name_node(), T_INT)
    # Rare tables, completion, temperatures and several values.
    scoped(sym_of(.local, own), 4)
    xe_watch_counts.const_views = 1
    xe_watch_counts.decimal_globals = 2
    show(name_node())
    xe_watch_counts.const_views = 0
    xe_watch_counts.decimal_globals = 0
    xe_sentinel_name = 2
    show(name_node())
    xe_sentinel_name = 3
    show(name_node())
    xe_temperature_on = true
    xe_values_on = true
    show(name_node())
    xe_temperature_on = false
    xe_values_on = false
    binaries()
    arguments()
    print(events)
    print("ok")
'''



# The Jo services the dispatcher calls (expr.jo, temperature_kinds.jo), routed to the driver.
EXPR_JO = r'''use 'driver.jo'
use 'node_store.dewy'
use 'checker_types.dewy'
use 'checker_expr.dewy'
expr_complete = (): xe_complete_host()
ident_unknown = (n: int, expected: int, nm: int): xe_unknown_host(n, expected, nm)
expr_module = (m: int, name: int) -> int: xe_module_host(m, name)
expr_values_use = (n: int, t: int): xe_values_host(n, t)
check_dotted = (n: int, expected: int) -> int: xe_dotted_host(n, expected)
binary_juxt = (n: int): xe_juxt_host(n)
binary_char_code = (n: int): xe_char_host(n)
binary_membership = (n: int, expected: int) -> int: xe_member_host(n, expected)
range_membership_ordered = (n: int, expected: int) -> int: -1
binary_quantity_hint = (t: int) -> int: xe_quantity_hint_host(t)
binary_decimal = (e: int): xe_decimal_host(e)
binary_decimal_const = (e: int) -> bool: false
dewy_set_literal = (a: int) -> bool: xe_set_host(a)
binary_context = (e: int, t: int, op: int) -> bool: xe_context_host(e, t, op)
binary_nd_hint = (n: int, ta: int, h: int) -> int: xe_nd_host(n, ta, h)
binary_secret = (n: int, a: int, b: int) -> int: xe_secret_host(n, a, b)
binary_rest = (n: int, expected: int, a: int, b: int, ta: int, tb: int, hint: int, flags: int) -> int: xe_rest_host(n, expected, a, b, ta, tb, hint, flags)
call_head = (n: int, expected: int) -> int: zc_head
call_typeapply = (n: int, expected: int) -> int: xe_call_host(n, expected)
call_ident_special = (n: int, expected: int) -> int: zc_special
call_dotname = (n: int, expected: int) -> int: xe_call_host(n, expected)
call_index = (n: int, expected: int) -> int: zc_index
call_value = (n: int, expected: int) -> int:
    events.push("value-call:{n}")
    xe_call_host(n, expected)
type_receiver_at = 0
zm_hint = 0
zm_receiver_type = 0
zm_prepared = -1
zm_field = -1
zm_tail = -1
zm_name = 0
zm_extra = 0
zm_soa = false
zm_grow = false
zm_error = false
receiver_literal_hint = (recv: int, name: int, count: int, expected: int, pos: int) -> int:
    events.push("receiver:{recv}:{name}:{count}:{expected}:{type_receiver_at}")
    zm_hint
call_member_prepare = (n: int, callee: int, recv: int, rt: mut int, args: int[], expected: int) -> int:
    events.push("member-prepare:{recv}:{rt}:{type_receiver_at}")
    if zm_receiver_type != 0: rt = zm_receiver_type
    if zm_grow:
        zm_grow = false
        loop i in [0..256): nodes.push(Node()); types.push(TypeInfo())
    zm_prepared
call_member_type = (n: int, callee: int, rt: int, fname: int, args: int[], expected: int) -> int:
    events.push("member-type:{rt}:{fname}:{args}:{expected}")
    if zm_error: print(events); exit(19)
    T_BOOL
call_member_callable = (n: int, callee: int, recv: int, rt: int, fname: int, args: int[], expected: int) -> int:
    events.push("member-field:{recv}:{rt}:{fname}")
    zm_field
call_member_tail = (n: int, callee: int, recv: int, rt: int, fname: mut int, args: mut int[], expected: int) -> int:
    events.push("member-tail:{recv}:{rt}:{fname}:{args}")
    if zm_error: print(events); exit(19)
    if zm_name != 0: fname = zm_name
    if zm_extra != 0: args.push(zm_extra)
    zm_tail
check_soa_method = (n: int, recv: int, fname: int, args: int[], expected: int) -> int:
    events.push("member-soa:{recv}:{fname}:{args}")
    T_FLOAT
dewy_len_check = (callee: int, member: bool, rt: int, recv: int): events.push("member-len:{rt}:{recv}")
path_literal_module = (n: int, callee: int, args: int[]) -> int: zc_module
path_args = (n: int, callee: int, args: int[], pm: int) -> int[]: args
path_finish = (n: int, callee: int): int(n)
call_name_early = (n: int, name: int, mod_scope: int, args: int[], expected: int, ufcs: bool) -> int:
    if mod_scope >= 0 or args.len() != 1: events.push("by-name:{name}:{mod_scope}:{args}:{ufcs}")
    zn_early
call_name_intrinsic = (n: int, ii: int) -> int: if zn_hidden: -2 else: ii
take_name = 21
relocate_name = 22
release_name = 21
call_name_array = (n: int, name: int, mod_scope: int, args: int[], expected: int, ufcs: bool, ii: int) -> int:
    events.push("array:{name}:{ii}")
    zn_array
call_name_sym = (n: int, name: int, mod_scope: int, s: int, args: int[], expected: int, hidden_assert: bool, decls: mut int[]) -> int:
    events.push("sym:{name}:{s}:{hidden_assert}")
    if zn_builtin: decls.push(name)
    zn_sym
call_name_collect = (n: int, name: int, mod_scope: int, args: int[], expected: int, ufcs: bool, decls: mut int[]) -> int:
    if zn_decls: decls.push(name)
    zn_collect
call_name_unknown = (n: int, name: int, mod_scope: int, args: int[], expected: int, ufcs: bool, ii: int, hidden_assert: bool) -> int:
    events.push("unknown-call:{name}:{ii}:{hidden_assert}")
    if zn_fatal: print("unknown-call:{name}"); exit(19)
    xe_call_host(n, expected)
call_int_literal = (n: int, ex: int) -> int:
    events.push("int-literal:{n}:{ex}")
    if zc_literal == -2: print("literal-error:{n}"); exit(19)
    if zc_literal >= 0: nodes[n].op_ext = node_with_aux2(nodes[n].op_ext, i32(0))
    zc_literal
call_shaped_value = (n: int, ex: int) -> int:
    at = int(nodes[n].list)
    check_expr(int(lists[at]), ex)
    nodes[xe_checked].flags |= 128
    lists[at] = i32(xe_checked)
    -1
call_stack_alike = (n: int) -> bool: false
expr_shaped_rows = (n: int, expected: int) -> int: 0
expr_set_from_array = (n: int, expected: int) -> int: -1
call_map_rows = (n: int, ex: int): events.push("map-rows:{n}:{ex}")
is_nd = (t: int) -> bool: zc_nd
is_unchecked_at = (n: int) -> bool: zc_unchecked
dewy_partial = (n: int, expected: int) -> int:
    events.push("partial:{n}:{expected}")
    T_INT
dewy_data_after_give = (n: int): events.push("give:{n}")
expr_sibling = (n: int, t: int) -> int: xe_sibling_host(n, t)
expr_literal = (n: int, expected: int, ex: int) -> int: xe_literal_host(n, expected, ex)
expr_other = (n: int, expected: int) -> int: xe_other_host(n, expected)
call_finish_double = (a: int, pt: int, is_mut: bool): xe_arg_host(a, pt, is_mut)
'''
# The Jo services checker_numeric calls, routed to the driver.
EXPR_NUMERIC_JO = {
    'expr.jo': {
        'coerce': 'coerce = (n: int, target: int) -> int: xe_num_coerce(n, target)',
        'num_join': 'num_join = (a0: int, b0: int) -> int: xe_num_numjoin(a0, b0)',
        'join_types': 'join_types = (a: int, b: int, pos: int) -> int: xe_num_join(a, b, pos)',
        'numeric_exact': 'numeric_exact = (n: int) -> int: xe_num_exact(n)',
        # (the frozen Jo casts mixed-sign comparisons: this differential keeps the cast)
        'numeric_mixed_compare': 'numeric_mixed_compare = (n: int, a: int, b: int, ta: int, tb: int) -> int: -1',
        'numeric_nan': 'numeric_nan = (v: f64) -> f64: xe_num_nan(v)',
        'numeric_warn_division': 'numeric_warn_division = (n: int, x: int, y: int): xe_num_division(n, x, y)',
        'numeric_warn_percent': 'numeric_warn_percent = (n: int, a: int): xe_num_percent(n, a)',
        'numeric_error': 'numeric_error = (n: int, code: int): xe_num_error(n, code)',
    },
    'util.jo': {
        'pos_in_lib': 'pos_in_lib = (p: int) -> bool: xe_num_library(p)',
        'name_of': 'name_of = (id: int) -> str: ""',
    },
}

JO_DOUBLES = {'expr.jo': EXPR_JO,
              'types.jo': "use 'expr.jo'\nis_soa = (t: int) -> bool: zm_soa\n",
              'ast.jo': "id_dewy_len = 30\n",
              'temperature_kinds.jo': "use 'driver.jo'\ntemperature_read = (n: int, t: int) -> int: xe_temperature_host(n, t)\n",
              'check.jo': """use 'driver.jo'
values_call = (n: int, expected: int) -> int:
    events.push("values:{n}:{expected}")
    zc_values
sink_pack_call = (n: int): events.push("pack:{n}")
sink_pack_site = 0
sink_pack_hit = 0
module_lookup = (m: int, name: int) -> int:
    events.push("module-lookup:{m}:{name}")
    zn_module_sym
module_member_lookup = (m: int, name: int) -> int:
    module_lookup(m, name)
""",
              'concurrency.jo': """use 'driver.jo'
concurrency_tasks: int[]
concurrency_runtime_needed = false
concurrency_calls: int[]
concurrency_atomic_call = (n: int): events.push("atomic:{n}")
""",
              'juxtapose.jo': """use 'driver.jo'
juxt_head_numeric = (r: int) -> bool: zc_numeric
juxt_member_check = (c: int): events.push("member-juxt:{c}")
juxt_product = (n: int):
    events.push("member-product:{n}")
    nodes[n].kind = .int_lit; nodes[n].type = i32(T_INT); nodes[n].flags = 128
juxt_factor = (c: int) -> int:
    events.push("factor:{c}")
    c
""",
              'parallel_lower.jo': "use 'driver.jo'\nparallel_prepare = (n: int): events.push(\"parallel:{n}\")\n",
              'util.jo': "use 'driver.jo'\npos_in_lib = (pos: int) -> bool: zc_lib\n",
              'effects.jo': "use 'driver.jo'\ncallable_base = (t0: int) -> int: if zc_base != 0: zc_base else: t0\n"}

JO_DOUBLES['parallel_ops.dewy'] = 'from p"parallel_lower.jo" import (parallel_prepare as prepare_double)\nparallel_prepare=(n:int64):>void=>prepare_double(n)\n'
JO_DOUBLES['parallel_ops.jo'] = "use 'parallel_lower.jo'\n"

for _module, _definitions in EXPR_NUMERIC_JO.items():
    _existing = JO_DOUBLES.get(_module, '')
    _missing = {_name: _definition for _name, _definition in _definitions.items()
                if not any(_line.startswith(_name + ' = ') for _line in _existing.splitlines())}
    JO_DOUBLES[_module] = _existing + jo_doubles({_module: _missing}).get(_module, '')

import re
from tests.test_selfhost_checker_logic import LOGIC_JO
from tests.test_selfhost_checker_members import MEMBER_JO
from tests.test_selfhost_checker_indexes import INDEX_JO
from tests.test_selfhost_checker_receivers import RECEIVER_JO
from tests.test_selfhost_checker_cast import CAST_JO
for _table in (IDENT_JO, LITERAL_JO, CONDITIONAL_JO, LOGIC_JO, MEMBER_JO, INDEX_JO, RECEIVER_JO, CAST_JO):
    for _module, _functions in _table.items():
        _existing = JO_DOUBLES.get(_module, '')
        _missing = {_name: _definition for _name, _definition in _functions.items()
                    if not any(_line.startswith(f'{_name} = ') for _line in _existing.splitlines())}
        # These three leaves are not exercised by this dispatcher differential.
        # Keep their unused direct services explicit, and fail if a route reaches one.
        if _table in (LOGIC_JO, MEMBER_JO, INDEX_JO, RECEIVER_JO, CAST_JO):
            for _name, _definition in _missing.items():
                if _definition.startswith('use '):
                    continue
                _head, _body = _definition.rsplit(': ', 1)
                _return = re.search(r' -> (\w+)$', _head)
                _value = '' if not _return else '; ' + ('false' if _return[1] == 'bool' else '0')
                _missing[_name] = _head + ': assert(false)' + _value
        JO_DOUBLES[_module] = _existing + jo_doubles({_module: _missing}).get(_module, '')

# The expression differential isolates the resolver at its new module boundary.
# (the zero-argument call style check has its own differential: here it asks nothing)
JO_DOUBLES['call_style.dewy'] = 'call_style_form=(n:int64):>int64=>0\ncall_style_check=(n:int64 packed:int64 t:int64):>void=>{}\n'
JO_DOUBLES['call_style.jo'] = "call_style_form = (n: int) -> int: 0\ncall_style_check = (n: int, packed: int, t: int): return\n"
JO_DOUBLES['checker_call_resolve.jo'] = "use 'driver.jo'\n" + 'resolve_fn_call = (n: int, name: int, decls: int[], args: int[], expected: int, closure: int = 0, ufcs: bool = false) -> int:\n    if decls.len() != 1: events.push("pick:{name}:{decls}:{closure}:{ufcs}")\n    xe_call_host(n, expected)\nrfc_direct_fast = (n: int, name: int, decl: int, n_args: int, expected: int) -> int: -1\n'
JO_DOUBLES['checker_call_resolve.dewy'] = r'''from p"expr.jo" import call_resolver_double
resolve_fn_call=(n:int64 name:int64 decls:array<int64> args:array<int64> expected:int64 closure:int64=0 ufcs:bool=false):>int64=>call_resolver_double(n name decls args expected closure ufcs)
rfc_direct_fast=(n:int64 name:int64 decl:int64 n_args:int64 expected:int64):>int64=>-1
'''
JO_DOUBLES['expr.jo'] += 'call_resolver_double = (n: int, name: int, decls: int[], args: int[], expected: int, closure: int = 0, ufcs: bool = false) -> int:\n    if decls.len() != 1: events.push("pick:{name}:{decls}:{closure}:{ufcs}")\n    xe_call_host(n, expected)\n'

JO_DOUBLES['checker_call_convert.dewy'] = r'''from p"expr.jo" import call_finish_double
arg_finish_rest=(a:int64 pt:int64 mutable:bool):>void=>call_finish_double(a pt mutable)
'''
JO_DOUBLES['checker_call_convert.jo'] = "use 'expr.jo'\narg_finish_rest = (a: int, pt: int, mutable: bool): call_finish_double(a, pt, mutable)\n"

from tests.selfhost_call_service_double import isolate_call_services
isolate_call_services(JO_DOUBLES)



@pytest.mark.core_quick
@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checker_expr_twins(compiler, tmp_path, release):  # noqa: F811
    assert compare(compiler, tmp_path, release, DRIVER + MAIN, extra_stems=STEMS, jo_doubles=JO_DOUBLES).endswith(b'ok\n')


@pytest.mark.parametrize('setup', ['xe_module_result = 0', 'ctxs[cx].floor = 9'])
def test_checker_expr_unknown_names(compiler, tmp_path, setup):  # noqa: F811
    main = f'''
main = ():
    prepare_expr()
    scoped(sym_of(.local, local_of(T_INT, 1)), 4)
    {setup}
    if ctxs[cx].floor == 0: xe_scope.top[2] = -1
    show(name_node())
    print("unreachable")
'''
    output = compare(compiler, tmp_path, False, DRIVER + main, status=19, extra_stems=STEMS, jo_doubles=JO_DOUBLES)
    assert b'unknown:' in output and b'module:' in output

# Value expansion has its own leaf differential; dispatcher tests keep the same stub.
JO_DOUBLES['checker_value_calls.dewy'] = 'from p"check.jo" import value_call_double\nvalues_call=(n:int64 expected:int64):>int64=>value_call_double(n expected)\n'
JO_DOUBLES['checker_value_calls.jo'] = "use 'check.jo'\nvalues_call = (n: int, expected: int) -> int: value_call_double(n, expected)\n"
JO_DOUBLES['check.jo'] = JO_DOUBLES['check.jo'].replace('values_call = ', 'value_call_double = ')

from tests.selfhost_expr_double import isolate_sinks
isolate_sinks(JO_DOUBLES)
