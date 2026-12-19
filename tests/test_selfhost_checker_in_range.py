"""`x in a..b`: the bound tests built from it match frozen Jo node for node."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_checker_resolve import DRIVER as RESOLVER, compare

pytestmark = pytest.mark.nightly

DRIVER = RESOLVER.split('main = ():')[0] + r'''
# (the compiler's intern: the resolver's names)
intern = (s: str) -> int: intern_text(s)
bc_count = 2
check_expr = (n: int, expected: int) -> int:
    events.push("check:{n}:{expected}:{nodes.len()}")
    T_BOOL
range_membership_check_to = (n: int, t: int) -> int:
    events.push("check-to:{n}:{t}")
    t
capture_value = (n: int, t: int, statements: mut int[]) -> int:
    d = node(.vardecl, n); statements.push(d)
    v = node(.ident); nodes[v].sym = i32(d)
    events.push("capture:{n}:{t}:{d}:{v}")
    v
in_range_error = (n: int):
    print("error:{n}:1")
    exit(19)
DEWY = 1 << 40
dump = (from: int):
    loop i in [from..nodes.len()):
        x = nodes[i]
        print("{i}:{int(x.kind)}:{node_op(x.op_ext)}:{x.a}:{x.b}:{x.ival}:{x.name}:{x.type}:{x.aux}:{x.flags}:{x.list}:{x.nlist}")
membership = (needle: int, lo: int, hi: int, inclusive: bool, dewy: bool) -> int:
    r = node(.range, lo); nodes[r].b = i32(hi)
    if inclusive: nodes[r].flags = i32(2)
    n = node(.binary, needle); nodes[n].b = i32(r)
    if dewy: nodes[n].pos = DEWY + n
    n
run = (n: int):
    start = nodes.len()
    print(xy_check(n, 0))
    dump(start)
    print("{int(nodes[n].kind)}:{nodes[n].list}:{nodes[n].nlist}:{nodes[n].type}:{bc_count}")
prepare_in_range = ():
    prepare()
    files.push(SrcFile(is_dewy = true))
'''

MAIN = r'''
main = ():
    prepare_in_range()
    x = node(.ident); nodes[x].name = 2
    run(membership(x, node(.int_lit), node(.int_lit), false, false))
    run(membership(node(.call), node(.int_lit), node(.int_lit), true, false))
    run(membership(node(.int_lit), 0, node(.int_lit), false, false))
    run(membership(node(.call), node(.int_lit), 0, false, false))
    run(membership(node(.ident), node(.int_lit), node(.int_lit), true, true))
    run(membership(node(.ident), 0, node(.int_lit), false, true))
    run(membership(node(.ident), node(.int_lit), 0, false, true))
    run(membership(node(.ident), 0, 0, false, true))
    print(lists)
    print(names)
    print(events)
    print("ok")
'''


@pytest.mark.parametrize('release', [False, True], ids=['default', 'release'])
def test_checker_in_range_twins(compiler, tmp_path, release):  # noqa: F811
    assert compare(compiler, tmp_path, release, DRIVER + MAIN,
                   extra_stems=('checker_in_range',)).endswith(b'ok\n')


def test_checker_in_range_unbounded(compiler, tmp_path):  # noqa: F811
    main = '''
main = ():
    prepare_in_range()
    run(membership(node(.int_lit), 0, 0, false, false))
    print("unreachable")
'''
    output = compare(compiler, tmp_path, False, DRIVER + main, status=19, extra_stems=('checker_in_range',))
    assert output.rstrip().endswith(b':1')
