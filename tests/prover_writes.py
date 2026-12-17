"""Exercise the same stale-evidence paths on scalar and collection subjects."""
import re
from tests.test_core_vm_arity import WRITES as WRITES


def mutation(source, subject, ty, bad, write, site='# write'):
    """The subject is a freshly declared local. Shadow it except in the global case."""
    intro = f'''Value:type = {ty}
let {subject}:Value = {bad}
hidden = ():>void => {{ {subject} = {bad} }}
replace = (@v:Value) => {{ v = {bad} }}
late = (_old:Value @v:Value) => replace(@v)
'''
    if write == 'global':
        source = re.sub(rf'let {subject}(:\S+)? = ', f'{subject} = ', source, count=1)
        write = 'hidden()'
    assert site in source
    effect = re.sub(r'\bx\b', subject, write).replace('words.length >=? 0', 'true')
    return intro + source.replace(site, effect.replace('bad', bad), 1)
