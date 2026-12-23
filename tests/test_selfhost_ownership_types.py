"""Resource-type predicates (ownership_types) match their frozen Jo twin."""
import re
import subprocess

import pytest
from tests.selfhost_expr_double import jo_doubles
from tests.test_selfhost_type_properties import LAYOUT_JO

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_selfhost_type_properties import DRIVER as PROPERTIES
from tests.selfhost_effect_double import moved_state_doubles, type_helpers_home
from tests import leaf_oracle
from tests.leaf_driver import _from_driver, isolated_source
from tests.waiting import patience

pytestmark = pytest.mark.nightly

STEMS = ('checker_types', 'checker_tokens', 'checker_state', 'refinement_types', 'refine_predicates',
         'refine_queries', 'type_queries', 'type_intern', 'type_inference', 'type_format', 'type_layout',
         'type_properties', 'type_constructors', 'ownership_types')

# Shared compiler state the ownership leaves import: the driver defines it under the real
# names, except what a module's double defines itself.
STATE_HOMES = ('ast.jo', 'check.dewy', 'copies.dewy', 'effect_contracts.dewy', 'errors.dewy', 'expr.jo',
               'ownership.dewy', 'ownership_hooks.dewy', 'types.dewy', 'util.dewy')


def driver_state(text, doubles):
    """An ownership leaf whose state imports name the driver where no double defines them."""
    homes = '|'.join(map(re.escape, STATE_HOMES))
    return re.sub(rf'(?m)^from p"({homes})" import \(([^)]*)\)$',
                  lambda m: _from_driver(m.group(1), m.group(2).split(), doubles), text)


# The declarations a Map's position is read from (test_selfhost_ownership_checks has whole nodes).
NODES = '''struct Node:
    pos: int = 0
nodes: Node[] = [Node()]
'''

DRIVER = PROPERTIES.split('main = ():')[0] + NODES + r'''
# (type constructors read these; the ownership leaves never build those types)
T_BOOL = 0
T_F32 = 0
T_FLOAT = 0
T_I16 = 0
T_I32 = 0
T_I8 = 0
T_IVEC2 = 0
T_IVEC3 = 0
T_IVEC4 = 0
T_NEVER = 0
T_NULL = 0
T_RANGE = 0
T_RAWPTR = 0
T_STR = 0
T_U16 = 0
T_U32 = 0
T_U64 = 0
T_U8 = 0
T_VEC2 = 0
T_VEC3 = 0
T_VEC4 = 0
T_VOID = 0
secrets_seen = false
values_any = false
var_counter = 0
pos_in_lib = (p: int) -> bool: true  # (every Map here is the library's)
fns: FnInst[] = [FnInst()]
ownership_decls: {int: int} = {}
ownership_copies: {int: int} = {}
ownership_moves: {int: int} = {}
ownership_contained: {int: bool} = {}
kind = (k: TK, elem: int = 0, bits: int = 0) -> int: add(TypeInfo(kind=k, elem=i32(elem), bits=i32(bits)))
nominal = (name: str, decl: int, fts: int[], boxed: int = -1) -> int:
    t = record(name, [], decl)
    si = int(types[t].st)
    structs[si].fields = i32(fields.len())
    structs[si].nfields = i32(fts.len())
    loop i in [0..fts.len()): fields.push(Field(type=i32(fts[i]), name=2, boxed=i == boxed))
    t
row = (t: int) -> str:
    "{t}:{ownership_nominal(t)}:{ownership_type(t)}:{ownership_contains(t)}:{ownership_copyable(t)}:{ownership_inline(t)}:{ownership_layout(t)}:{ownership_fact_type(t)}:{ownership_callable_cap(t)}:{ownership_decl_copyable(t)}:{ownership_scalar(t)}:{ow_scalar(t)}"
main = ():
    reset()
    fields = []
    variants = []
    ts_params = []
    types[1].size = 8; types[1].align = 8; types[1].flags = 2
    types[2].size = 8; types[2].align = 8; types[2].flags = 6
    types[3].size = 1; types[3].align = 1; types[3].flags = 2
    type_format_reset()
    type_layout_reset()
    type_property_reset()
    T_MATH_INT = add(TypeInfo(kind=.int_, rep=.tagged_int, size=8, align=8, flags=2))
    flt = add(TypeInfo(kind=.float_, bits=64, size=8, align=8, flags=2))
    ref_int = kind(.refined, 1)
    res = nominal("Res", 50, [1])
    structs[int(types[res].st)].drop_fn = 7
    cop = nominal("Cop", 60, [1, 3])
    hook = fns.len()
    fns.push(FnInst(ret=i32(cop)))
    mov = nominal("Mov", 61, [1])
    plain = nominal("Plain", 0, [1, 3, flt])
    arr_int = kind(.array, 1)
    holder = nominal("Holder", 0, [res, 1])
    texty = nominal("Texty", 0, [res, 2, arr_int])
    boxed = nominal("Boxed", 0, [res], 0)
    arr_res = kind(.array, res)
    fix_res = kind(.fixed, res, 3)
    opt_res = kind(.opt, res)
    box_res = kind(.box, res)
    var_res = add(TypeInfo(kind=.var, ref=i32(res), flags=1))
    tup_start = type_args.len()
    type_args.push(i32(res)); type_args.push(1)
    tup = add(TypeInfo(kind=.tuple, args=i32(tup_start), nargs=2))
    variants = [Variant(fields=i32(fields.len()), nfields=1)]
    fields.push(Field(type=i32(res), name=2))
    en = record("Choice", [], 0)
    types[en].kind = .enum_
    structs[int(types[en].st)].nfields = 0; structs[int(types[en].st)].nvariants = 1; structs[int(types[en].st)].variants = 0
    map = nominal("Map", 0, [arr_res, 2])
    child = nominal("Child", 71, [1])
    nominal_parent[child] = res
    copy_child = nominal("CopyChild", 72, [res])
    nominal_parent[copy_child] = cop
    loop_t = nominal("Loop", 0, [1])
    opt_loop = kind(.opt, loop_t)
    fields[int(structs[int(types[loop_t].st)].fields)].type = i32(opt_loop)
    calls: int[]
    loop cap in [0..5): calls.push(kind(.callable, 1, cap))
    arr_cop = kind(.array, cop)
    all = [1, 2, 3, flt, T_MATH_INT, ref_int, res, cop, mov, plain, arr_int, holder, texty, boxed, arr_res, fix_res, opt_res, box_res, var_res, tup, en, map, child, copy_child, loop_t, opt_loop, arr_cop] + calls
    # No lifecycle declaration: every resource query takes its early out.
    loop t in all: print(row(t))
    ownership_decls[50 * 4 + 1] = 1
    ownership_decls[60 * 4 + 2] = hook
    ownership_decls[61 * 4 + 3] = 2
    ownership_copies[cop] = hook
    ownership_copies[copy_child] = hook
    ownership_moves[mov] = 2
    loop t in all: print(row(t))
    print(ownership_contained)
    print("res={row(res)}")
    print("cop={row(cop)}")
    ownership_contained.clear()
    loop i in [0..all.len()): print(row(all[all.len() - 1 - i]))
    print(ownership_declared(50), ownership_declared(61), ownership_declared(71))
    print(ownership_inline(holder, 33), ownership_fact_type(child))
    print(types.len(), structs.len(), fields.len())
    print(property_events)
    print("ok")
'''


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_ownership_types_twins(compiler, tmp_path, release):  # noqa: F811
    outputs = []
    for extension in leaf_oracle.extensions():
        directory = tmp_path / extension
        directory.mkdir()
        doubles = jo_doubles(LAYOUT_JO)
        for stem in STEMS:
            text = (ROOT / f'compiler/{stem}.{extension}').read_text()
            text = isolated_source(text, doubles, {f'{s}.dewy' for s in STEMS},
                                   served=[n for table in LAYOUT_JO.values() for n in table])
            text = moved_state_doubles(type_helpers_home(text), LAYOUT_JO)
            if stem.startswith('ownership_'):
                text = driver_state(text, doubles)
            (directory / f'{stem}.{extension}').write_text(text)
        for module, code in doubles.items():
            (directory / module).write_text(code)
        source, binary = directory / 'driver.jo', directory / 'driver'
        source.write_text(''.join(f"use '{s}.{extension}'\n" for s in STEMS) + DRIVER)
        built = subprocess.run([compiler, 'build', source, '-o', binary, *(['--release'] if release else [])],
                               capture_output=True, text=True, timeout=patience(90))
        assert built.returncode == 0, built.stdout + built.stderr
        ran = subprocess.run([binary], capture_output=True, timeout=patience(60))
        assert ran.returncode == 0, ran.stdout[-3000:] + ran.stderr
        outputs.append(ran.stdout)
    leaf_oracle.agree(outputs)
    assert outputs[0].endswith(b'ok\n')
    # A drop hook makes a move-only nominal owner; a copy hook makes it copyable.
    assert b'\nres=28:true:true:true:false:' in outputs[0]
    assert b'\ncop=29:true:true:true:true:' in outputs[0]
