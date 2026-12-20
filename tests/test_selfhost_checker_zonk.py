"""Body finalization: zonked types, index/global summaries and write sites match frozen Jo."""
import pytest
from tests.selfhost_expr_double import jo_doubles

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_checker_resolve import DRIVER as RESOLVER, compare

DRIVER = RESOLVER.split('main = ():')[0] + r'''
fns: FnInst[] = [FnInst()]
locals: Local[] = [Local()]
globals: Global[] = [Global()]
zonk_write_sites: int[]
zonk_collect_writes = false
zonk_indexes = 0
zonk_user_globals = 0
type_exposures = 0
da_decls: int[]
xz_prelude_host = (m: int) -> bool:
    events.push("prelude:{m}")
    m == 1
xz_local_error_host = (l: int):
    print(events)
    print("error:{l}:1")
    exit(19)
xz_copy_host = (f: int): events.push("copy:{f}")
xz_definite_host = (b: int, mark: int): events.push("definite:{b}:{mark}")
typed = (k: NK, t: int, a: int = 0, kids: int[] = []) -> int:
    n = node(k, a, 0, 0, kids); nodes[n].type = i32(t); n
global_ident = (module: int) -> int:
    globals.push(Global(mod = i32(module)))
    n = node(.ident); nodes[n].aux = 2; nodes[n].sym = i32(globals.len() - 1); n
alias_ident = () -> int:
    locals.push(Local(flags = 8))
    n = node(.ident); nodes[n].aux = 1; nodes[n].sym = i32(locals.len() - 1); n
show = (from: int):
    out: str[]
    loop i in [from..nodes.len()): out.push("{nodes[i].type}")
    print(out)
    print("{zonk_indexes}:{zonk_user_globals}:{zonk_write_sites}:{zonk_collect_writes}")
build_body = () -> int:
    v = int(tb_mk_var())
    tu_unify(v, T_STR)
    w = int(tb_mk_var())
    inner = typed(.index, v, global_ident(1))
    lam = typed(.lambda, v, typed(.ident, v))
    loop_body = node(.block, 0, 0, 0, [typed(.assign, w, alias_ident()), node(.break_)])
    f = node(.for_, typed(.ident, v)); nodes[f].b = i32(loop_body); nodes[f].c = i32(typed(.ident, v))
    wh = node(.while_, typed(.bool_lit, T_BOOL)); nodes[wh].b = i32(node(.block, 0, 0, 0, [node(.continue_)]))
    d = typed(.vardecl, v, inner); nodes[d].op_ext = node_with_d(nodes[d].op_ext, i32(i32(global_ident(3))))
    nodes[d].op_ext = node_with_list2(nodes[d].op_ext, i32(nodes[node(.block, 0, 0, 0, [typed(.ident, v)])].list)); nodes[d].op_ext = node_with_nlist2(nodes[d].op_ext, i32(1))
    node(.block, 0, 0, 0, [d, lam, f, wh, node(.return_, global_ident(1)), node(.fn_, typed(.ident, v))])
'''

MAIN = r'''
main = ():
    prepare()
    start = nodes.len()
    root = build_body()
    zonk_collect_writes = true
    xz_tree(root)
    show(start)
    zonk_collect_writes = false
    xz_summary(root)
    print("{zonk_indexes}:{zonk_user_globals}")
    xz_summary(node(.block, 0, 0, 0, [global_ident(4), typed(.index, T_INT)]))
    print("{zonk_indexes}:{zonk_user_globals}")
    xz_summary(node(.block, 0, 0, 0, [global_ident(1), alias_ident()]))
    print("{zonk_indexes}:{zonk_user_globals}")
    # Finalization: quiet normal bodies are summarized; others zonked, writes collected
    # for assigned semantic integers; locals zonked.
    body = build_body()
    locals.push(Local(type = i32(T_MATH_INT), flags = 16))
    fns.push(FnInst(body = i32(body), locals = [locals.len() - 1]))
    f = fns.len() - 1
    zonk_write_sites = [99]
    zonk_collect_writes = true
    xz_finalize(f, 0, 0, 0, 0)
    print("{fns[f].write_sites}:{fns[f].writes_ready}:{fns[f].no_indexes}:{fns[f].no_user_globals}:{zonk_write_sites}:{zonk_collect_writes}")
    v = int(tb_mk_var()); tu_unify(v, T_BOOL)
    locals.push(Local(type = i32(v)))
    fns.push(FnInst(body = i32(node(.block, 0, 0, 0, [typed(.ident, T_INT)])), locals = [locals.len() - 1]))
    f = fns.len() - 1
    da_decls = [1, 2]
    xz_finalize(f, var_counter, type_binds, type_exposures, 1)
    print("{fns[f].write_sites}:{fns[f].writes_ready}:{fns[f].no_indexes}:{fns[f].no_user_globals}:{locals[locals.len() - 1].type}")
    fns.push(FnInst(kind = 1, body = i32(build_body())))
    xz_finalize(fns.len() - 1, var_counter, type_binds, type_exposures, 2)
    print("{fns[fns.len() - 1].no_indexes}:{fns[fns.len() - 1].no_user_globals}:{zonk_indexes}:{zonk_user_globals}")
    print(events)
    print("ok")
'''



# The Jo services checker_zonk calls, routed to the driver.
ZONK_JO = {
    'fixed_index.jo': {
        'FI_OPEN': 'const FI_OPEN = 1 << 32',
        'fi_begin': 'fi_begin = (f: int) -> bool: false',
        'fi_event': 'fi_event = (n: int): pass',
        'fi_index': 'fi_index = (n: int): pass',
        'FI_CLOSE': 'const FI_CLOSE = 2 << 32',
        'FI_RANGE': 'const FI_RANGE = 5 << 32',
        'fi_declaration': 'fi_declaration = (n: int): pass',
        'fi_children': 'fi_children = (n: int, stack: mut int[], sp: int) -> int: -1',
        'fi_finish': 'fi_finish = (): pass',
        'fi_template': 'fi_template = (): pass',
    },
    'check.jo': {
        'zonk_prelude': 'zonk_prelude = (m: int) -> bool: xz_prelude_host(m)',
        'zonk_local_error': 'zonk_local_error = (l: int): xz_local_error_host(l)',
        'zonk_copy_warnings': 'zonk_copy_warnings = (f: int): xz_copy_host(f)',
        'zonk_definite': 'zonk_definite = (body: int, mark: int): xz_definite_host(body, mark)',
    },
}

@pytest.mark.core_quick
@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checker_zonk_twins(compiler, tmp_path, release):  # noqa: F811
    assert compare(compiler, tmp_path, release, DRIVER + MAIN,
                   jo_doubles=jo_doubles(ZONK_JO), extra_stems=('checker_zonk',)).endswith(b'ok\n')


def test_checker_zonk_unresolved_local(compiler, tmp_path):  # noqa: F811
    main = '''
main = ():
    prepare()
    locals.push(Local(type = i32(int(tb_mk_var()))))
    fns.push(FnInst(body = i32(node(.block)), locals = [locals.len() - 1]))
    xz_finalize(fns.len() - 1, 0, 0, 0, 0)
    print("unreachable")
'''
    output = compare(compiler, tmp_path, False, DRIVER + main, status=19, jo_doubles=jo_doubles(ZONK_JO), extra_stems=('checker_zonk',))
    assert output.rstrip().endswith(b':1')
