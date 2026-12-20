"""collect_fns, collect_module, collect_in and collect_named (a call's function family by
name: the module's own table, its uses', the Dewy prelude's, the prelude's, the rational's
exact members; a Dewy module's own binding shadowing them, kept while the name's stamp
stands) match frozen Jo, host services and surface hiding included."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_checker_call_queries import DRIVER as QUERIES
from tests.test_selfhost_checker_resolve import compare

pytestmark = pytest.mark.nightly

DRIVER = QUERIES.split('main = ():')[0] + r'''
ctxs: FnCtx[] = [FnCtx(mod = 0), FnCtx(mod = 1), FnCtx(mod = 2), FnCtx(mod = 3)]
cx = -1
# (modules: 0 Jo, using 1; 1 Dewy; 2 a prelude module; 3 Dewy, the Dewy prelude's)
mod_bits: int[] = [0, 2, 1, 2]
mod_uses: int[][] = [[1], [], [], []]
homes_built = false
prelude_used: bool[]
home_first: int[]
home_mod: int[] = [1, 0]
home_next: int[] = [0, 0]
demanded: bool[]
dp_scanned = false
dp_by_name: int[]
dp_mods: int[] = [3, -1]
rational_module_found = -1
rational_reach: int[]
exact_named: bool[]
cin_mark: i32[]
surface_hidden: int[]
demand_name = (name: int):
    print("demand:{name}")
    loop demanded.len() <= name: demanded.push(false)
    demanded[name] = true
use_home = (m: int, name: int) -> int:
    print("use_home:{m}:{name}")
    homes_built = true
    -2
dewy_prelude_module = (name: int) -> int:
    print("prelude_module:{name}")
    -1
prelude_reach = (m: int, dm: int): print("reach:{m}:{dm}")
collect_rational = (m: int, name: int, out: mut int[]):
    print("rational:{m}:{name}")
    out.push(99)
cin_grow = (d: int): cin_mark.resize(d + 4)
named_first: int[]
named_grow = (name: int):
    print("named_grow:{name}")
    named_first.resize(name + 2)
ide_on = false
ml_name_tick: int[]
ml_struct = 1
named_families: NamedFamily[]
named_hidden: int[]
show = (label: str, out: int[]):
    print("{label}:{out}:{surface_hidden}")
    surface_hidden.clear()
main = ():
    prepare()
    pn = intern("_p")
    qn = intern("__q")
    prelude_syms.resize(qn + 1); prelude_syms[pn] = 2
    name_first.resize(qn + 1); name_first[qn] = 3
    # (declarations 11-13; sym 3's family goes on to 5 (Dewy only) and 6 (Sloppy only))
    syms[1].decl = 11; syms[2].decl = 12; syms[3].decl = 13
    syms.push(Sym(kind = .fns, decl = 15, surface = 1))
    syms.push(Sym(kind = .fns, decl = 16, surface = 2))
    syms[3].next = 5; syms[5].next = 6
    home_first = [0, 0, 1]
    dp_by_name = [0, 1, 2]
    loop round in [0, 1, 2]:
        if round == 1:
            dp_scanned = true
            exact_named = [false, true]
        if round == 2:
            prelude_used = [true]
            dp_mods[0] = 1
            rational_module_found = 7
            rational_reach = [0, 1]
        loop c in [-1, 0, 1, 2, 3]:
            cx = c
            loop name in [1, 2, pn, qn]:
                out: int[]
                collect_fns(name, out)
                show("fns:{round}:{c}:{name}", out)
        cx = 1
        loop m in [-1, 0, 1, 2, 3]:
            loop name in [1, 2, qn]:
                out: int[] = [12]
                collect_module(m, name, out)
                show("module:{round}:{m}:{name}", out)
        loop hide in [0, 1, 2]:
            out: int[] = [13]
            collect_in(1, qn, hide, out)
            collect_in(-1, pn, hide, out)
            show("in:{round}:{hide}", out)
    # collect_named: a Dewy module's own non-method declarations shadow the rest (methods,
    # first parameter `$self...`, stay); kept by name, module and current module per stamp
    self_name = intern("$self")
    param = node(.param); nodes[param].name = i32(self_name)
    loop nodes.len() < 120: nodes.push(Node())
    method = node(.fn_, 0, 0, 0, [param])
    syms.push(Sym(kind = .fns, decl = i32(method)))
    syms[2].next = 7
    loop round in [0, 1, 2]:
        if round == 1: ml_struct = 2
        if round == 2:
            ml_name_tick = [0, 0, 5]
            ide_on = true
        loop c in [0, 1, 3]:
            cx = c
            loop name in [1, 2, qn]:
                loop mod in [-1, 0, 1]:
                    loop again in [0, 1]:
                        out: int[]
                        if again == 1 and mod == 1: out.push(method)
                        if again == 1 and mod == 0: out.push(16)
                        before = out
                        collect_named(name, mod, out)
                        if again == 1 and mod == 1: assert(before == [method])
                        if again == 1 and mod == 0: assert(before == [16])
                        show("named:{round}:{c}:{name}:{mod}:{again}", out)
    # Every visible candidate is already present. Filtering an earlier hidden
    # declaration must detach even if collection never appends.
    prefilled = [16, 11, 12, 13, 15, method]
    original = prefilled
    collect_named(2, 1, prefilled)
    assert(original == [16, 11, 12, 13, 15, method])
    assert(prefilled == [16, 13, 15, method])
    # Include earlier generations in the cumulative declaration count.
    total = 0
    loop family in named_families:
        assert(family.ndecls == family.decls_arr.len())
        total += family.decls_arr.len()
    loop retired in cl_retired_arrs: total += retired.len()
    print("families:{named_families.len()}:{total}:{named_hidden.len()}")
    print("ok")
'''


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checker_collect_twins(compiler, tmp_path, release):  # noqa: F811
    out = compare(compiler, tmp_path, release, DRIVER, extra_stems=('checker_call_queries',))
    assert out.decode().endswith('ok\n')
