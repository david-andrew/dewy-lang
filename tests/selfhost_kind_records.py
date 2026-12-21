"""The compiler's numbered kinds (IN and CV in expr.dewy, HK in lower.dewy), read from their constant records."""
import re

from tests.support import ROOT

HOMES = {'IN': 'expr.dewy', 'CV': 'expr.dewy', 'HK': 'lower.dewy'}


def kind_members(name):
    """[(member, number)] in declaration order."""
    text = (ROOT / 'compiler' / HOMES[name]).read_text()
    body = re.search(rf'(?ms)^const {name}=\[\n(.*?)^\]', text).group(1)
    return [(member, int(number)) for member, number in re.findall(r'(?m)^\s*(\w+)=(\d+)$', body)]


def kind_double(name):
    """A Jo double of the record: a struct whose fields default to the members' numbers, and its value."""
    return '\n'.join([f'struct {name}Kinds:'] + [f'    {m}: int = {v}' for m, v in kind_members(name)]
                     + [f'{name} = {name}Kinds()'])
