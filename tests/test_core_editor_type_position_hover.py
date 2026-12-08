"""Hover on type-position identifiers, imports, generic params, unit literals, and string.chars."""
# Covers compiler/checker_type_names.dewy, compiler/checker_call_services.dewy,
# compiler/ide_decls.dewy, compiler/ide_index.dewy, compiler/lsp_text.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''import net
import net as net_alias
from units import (m)

Box:type = <T>[items:array<T>]
Unused:type = <K V>[entries:dict<K V>]

inspect = <Elem>(xs:array<Elem> d:dict<string int64> txt:string):>int64 | net.NetError => {
    let cs = txt.chars
    let wait = 50ms
    let tick = 2s
    let dist = 3.5m
    let b = Box[items=xs]
    printl("{wait} {tick} {dist} {d.length}")
    cs.length + b.items.length
}

main = ():>void => {
    let d:dict<string int64> = dict<string int64>()
    let _ = inspect([1 2] d "hi")
}
'''


@pytest.fixture
def session(tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SOURCE)
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), SOURCE, 1)
        assert not [d for d in diags if d['severity'] == 1], diags
        yield client, path
    finally:
        client.close()


def hover_at(client, path, needle, offset=0):
    res = client.request('textDocument/hover', {
        'textDocument': {'uri': path.as_uri()},
        'position': position(SOURCE, needle, offset),
    })
    assert res is not None, f'missing hover at {needle!r}+{offset}'
    return res['contents']['value']


def test_type_position_import_unit_and_chars_hover(session):
    client, path = session

    # Import module names
    assert 'module net' in hover_at(client, path, 'import net', 7)
    assert 'module net' in hover_at(client, path, 'import net as net_alias', 7)
    assert 'module net' in hover_at(client, path, 'net_alias', 0)
    assert 'module units' in hover_at(client, path, 'from units', 5)

    # Qualified module name in type position (`net.NetError`)
    assert 'module net' in hover_at(client, path, 'net.NetError', 0)
    assert 'NetError' in hover_at(client, path, 'net.NetError', 4)

    # Builtin container types in type positions (both instantiated and uninstantiated)
    assert 'array<T>' in hover_at(client, path, 'array<T>', 0)
    assert 'array<T>' in hover_at(client, path, 'array<Elem>', 0)
    assert 'dict<K V>' in hover_at(client, path, 'dict<K V>', 0)
    assert 'dict<K V>' in hover_at(client, path, 'dict<string int64>', 0)

    # Generic type parameters (declaration and use sites, including uninstantiated)
    assert 'type parameter T' in hover_at(client, path, '<T>', 1)
    assert 'type parameter T' in hover_at(client, path, 'array<T>', 6)
    assert 'type parameter K' in hover_at(client, path, '<K V>', 1)
    assert 'type parameter V' in hover_at(client, path, 'dict<K V>', 7)
    assert 'type parameter Elem' in hover_at(client, path, '<Elem>', 1)
    assert 'type parameter Elem' in hover_at(client, path, 'array<Elem>', 6)

    # Built-in duration units and imported SI units
    ms_hover = hover_at(client, path, '50ms', 2)
    assert 'ms' in ms_hover and 'Time' in ms_hover, ms_hover
    s_hover = hover_at(client, path, '2s', 1)
    assert 's: Time' in s_hover, s_hover
    m_hover = hover_at(client, path, '3.5m', 3)
    assert 'Length' in m_hover, m_hover

    # string.chars property
    chars_hover = hover_at(client, path, 'txt.chars', 4)
    assert 'string.chars' in chars_hover and 'array<char>' in chars_hover, chars_hover
