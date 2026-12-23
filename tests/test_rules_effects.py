"""What a call, hook, closure, generator or task may write or keep, where a rule said it left
something alone. Each has the program that broke it, its variants, and one that still works."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_rules_loops import build, outputs  # noqa: F401

# A function that writes a global through a name for it, or through its narrowed value, was
# seen as leaving it alone, so its caller kept reading storage that was gone.
REFILL = 'loop i in [0..50) {xs.push("k{i}")}'
WRITERS = {
    'named_place': ('array<string>', '%s', 'let xs = @g; xs.clear(); ' + REFILL, 'loop x in g { %s }'),
    'named_twice': ('array<string>', '%s', 'let p = @g; let xs = @p; xs.clear(); ' + REFILL, 'loop x in g { %s }'),
    'named_field': ('R', 'R[%s]', 'let p = @g; let xs = @p.xs; xs.clear(); ' + REFILL, 'loop x in g.xs { %s }'),
    'optional': ('array<string>?', '%s', 'if g isnt? none { g.push("q{1}"); g.push("q{2}") }',
                 'if g isnt? none { loop x in g { %s } }'),
    'union': ('R | S', 'R[%s]', 'if g is? R { g.xs.clear(); ' + REFILL.replace('xs', 'g.xs') + ' }',
              'if g is? R { loop x in g.xs { %s } }'),
    'lent': ('array<string>', '%s', 'let p = @g; refill(@p)', 'loop x in g { %s }'),
    'argument': ('array<string>', '%s', 'let xs = @g; xs.clear(); ' + REFILL, 'read(g)'),
}


@pytest.mark.parametrize('name', WRITERS)
def test_global_written_by_another_name(compiler, tmp_path, name):
    kind, value, write, loop = WRITERS[name]
    source = f'''
R:type = [xs:array<string>]
S:type = [y:int64]
let g:{kind} = {value % '["a{1}" "b{2}" "c{3}"]'}
let t = ""
refill = (@xs:array<string>):>void => {{ xs.clear(); {REFILL} }}
change = ():>void => {{ {write} }}
read = (xs:array<string>):>void => {{ change(); loop x in xs {{ t = "{{t}}{{x}}" }} }}
main = () => {{
    {loop.replace('%s', 'change(); t = "{t}{x}"')}
    printl(t)
}}
'''
    assert outputs(compiler, tmp_path, 'writer', source) == [['a1b2c3']] * 3
