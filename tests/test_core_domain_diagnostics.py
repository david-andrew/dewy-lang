"""Editor coverage for checks_call_errors, dewy_reader, effect_control,
witness_nodes and witness_ops. Check the hover as well as the publication.
"""
import pytest

from tests.test_core_editor_diagnostic_help import client, messages  # noqa: F401
from tests.test_core_editor_features import at, hover_text


FMT = '''main = () => {
    let x = 5.4
    printl(fmt(x '.3f'))
}
'''

OPTIONAL = '''Info:type = [why:string]
show = (x:Info?) => printl"{x?.why}"
main = () => show(none)
'''

RANK = '''image = ():>array<uint8> => {
    let img:array<uint8 length=[2 3]> = fill(uint8(0) 2 3)
    img
}
main = () => printl(image())
'''

BYTES = '''first = (col_a:string):>uint8 => (col_a as array<uint8>)[0]
main = () => printl(first(""))
'''

CALL = '''Graph:type = [cities:array<int64> adj:array<array<int64>>]
add_road = (@g:Graph a:int64):>void => {
    if 0 <=? a <? g.adj.length g.adj[a].push(a)
}
city = (@g:Graph inds:array<int64>):>void => {
    add_road(@g 0)
    loop i in inds { printl(g.cities[i]) }
}
main = () => {
    let g = Graph[[1] [[]]]
    city(@g [1])
}
'''

ALLOC = '''scale=(a:int):>int & no allocates => a // 1000
main=()=>printl(scale(1))
'''


@pytest.mark.parametrize(('source', 'needle', 'later', 'expected'), [
    (FMT, 'fmt(x', False, ["fmt'.3f'(x)"]),
    (OPTIONAL, '?.why', False, ['(x ?? default).why']),
    (RANK, 'img\n', True, ['rank 2', 'requires rank 1', 'array<uint8 length=[h w]>', 'flatten(img)']),
    (BYTES, '(col_a as', True, ['(col_a as array<uint8>).length >? 0']),
    (CALL, 'g.cities[i]', True, ['g.cities.length']),
    (ALLOC, 'a //', True, ['a // 1000', 'may allocate']),
])
def test_domain_diagnostic(client, tmp_path, source, needle, later, expected):
    found = messages(client, tmp_path, source, later=later)
    hover = hover_text(client, at(tmp_path / 'main.dewy', source, needle))
    for part in expected:
        assert any(part in message for message in found), found
        assert hover and part in hover, hover
    if source == CALL:
        assert 'add_road' not in hover and all('add_road' not in m for m in found), found
