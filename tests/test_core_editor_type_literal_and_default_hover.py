"""Hover on type-level string literals, refinement bounds, and uninstantiated field defaults."""
# Covers compiler/ide_decls.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path, position

SOURCE = '''Kind:type = 'ident' | 'number'
Wrap64:type = uint64<overflow='wrap'>

Cfg:type = <T>[
    gain:float64 = 0.0
    enabled:bool = false
    limit:int64<0 <=? limit <? 100> = 0
    tag:string = "anon"
    item:T
]

main = ():>void => {
    let k:Kind = 'ident'
    let w:Wrap64 = 7
    printl("{k} {w}")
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


def test_type_level_literals_refinement_bounds_and_generic_defaults(session):
    client, path = session

    # Type-level string literals in union types and type arguments
    assert hover_at(client, path, "'ident'", 1) == "```dewy\n'ident'\n```"
    assert hover_at(client, path, "'number'", 1) == "```dewy\n'number'\n```"
    assert hover_at(client, path, "'wrap'", 1) == "```dewy\n'wrap'\n```"

    # Integer bounds inside refinement predicates
    assert hover_at(client, path, '<0 <=?', 1) == '```dewy\nint\n```'
    assert hover_at(client, path, '<? 100>', 3) == '```dewy\nint\n```'

    # Uninstantiated generic record field defaults show their field's type
    assert hover_at(client, path, '0.0', 0) == '```dewy\nfloat64\n```'
    assert hover_at(client, path, 'false', 0) == '```dewy\nbool\n```'
    assert hover_at(client, path, '= 0\n', 2) == '```dewy\nint64\n```'
    assert hover_at(client, path, '"anon"', 1) == '```dewy\nstring\n```'
