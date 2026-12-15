"""A splat import replaces a prelude family for every type, so its warning points a library
at members (compiler/checks_imports.dewy splat_shadow_warning, splat_members_only): a
function whose first parameter is the library's own type can be declared inside that type
and called as a method; a member is no bare name of the importer, so it shadows nothing."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

FREE = '''Box:type = <T>[items:array<T>]
get = <T>(b:Box<T> i:int64):>T | none => if 0 <=? i and i <? b.items.length { b.items[i] } else { none }
contains = (xs:array<int64> x:int64):>bool => false
'''

MEMBERS = '''Box:type = <T>[items:array<T>
    get = (i:int64):>T | none => if 0 <=? i and i <? items.length { items[i] } else { none }
    contains = (x:T):>bool => x in? items
]
'''

MAIN = '''import p"box.dewy"
main = () => {
    let b = Box<int>[[1 2 3]]
    printl(b.get(1) ?? 0)
    let xs = [4 5 6]
    printl(xs.get(0) ?? 0)
    printl(xs.contains(5))
}
'''


def run(compiler, tmp_path, box, verb):
    (tmp_path / 'box.dewy').write_text(box)
    (tmp_path / 'main.dewy').write_text(MAIN)
    return subprocess.run([compiler, verb, 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_free_function_of_the_library_type(compiler, tmp_path):
    result = run(compiler, tmp_path, FREE, 'check')
    assert ("warning: `get` from the splat import of box.dewy replaces the prelude's `get` (lib/core/array.jo) for every type, not only Box: "
            "make it a member of Box, declared inside the type and called `b.get(...)` (container operations are methods), "
            "or import it by name, `from p\"box.dewy\" import get`") in result.stderr, result.stderr
    # (a function of another type: no member to suggest)
    assert ("warning: `contains` from the splat import of box.dewy replaces the prelude's `contains` (lib/core/array.jo) for every type: "
            "import it by name, `from p\"box.dewy\" import contains`, or import the module under a name, `import p\"box.dewy\" as box`") in result.stderr, result.stderr


def test_members_shadow_nothing(compiler, tmp_path):
    result = run(compiler, tmp_path, MEMBERS, 'run')
    assert result.returncode == 0 and result.stdout == '2\n4\ntrue\n', result.stdout + result.stderr
    assert 'warning' not in result.stderr, result.stderr
