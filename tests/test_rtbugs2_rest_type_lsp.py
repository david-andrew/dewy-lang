"""A rest function type `(...xs:array<int>:>int)` in the editor: its rejections, and an element type
written alone, show in hover, and a handle's type shows with its rest parameter's container.
Covers compiler/checks_type_hooks.dewy, compiler/ide_decls.dewy,
compiler/ide_index.dewy, compiler/ide_text.dewy, compiler/lsp_requests.dewy, compiler/lsp_text.dewy,
compiler/dewy_reader.dewy, compiler/checker_resolve.dewy, compiler/type_format.dewy,
compiler/type_substitute.dewy, compiler/callable_compatibility.dewy, compiler/callable_checks.dewy,
compiler/callable_policies.dewy, compiler/checker_call_values.dewy, compiler/partial_checks.dewy,
compiler/function_value_checks.dewy."""
import pytest

from tests.test_core_editor_features import Client, at, compiler_path, hover_text


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def errors(client, path, source):
    found = client.set_text(path.as_uri(), source, 1)
    return [d for d in found if d.get('severity', 1) == 1]


def test_rest_type_rejections_show_in_hover(client, tmp_path):
    fixed = ('two = (a:int b:int):>int => a+b\n'
             'apply = (g:(...xs:array<int>:>int)):>int => g(1 2 3)\n'
             'main = () => printl(apply(@two))\n')
    path = tmp_path / 'fixed.dewy'
    found = errors(client, path, fixed)
    assert len(found) == 1 and "no version of 'two' matches (...xs:array<int>:>int)" in found[0]['message'], found
    hovered = hover_text(client, at(path, fixed, '@two', 1))
    assert "no version of 'two' matches (...xs:array<int>:>int)" in hovered, hovered

    element = ('joined = (...xs:array<string>):>int => xs.length\n'
               'apply = (g:(...xs:array<int>:>int)):>int => g(1 2 3)\n'
               'main = () => printl(apply(@joined))\n')
    path = tmp_path / 'element.dewy'
    found = errors(client, path, element)
    assert len(found) == 1 and "no version of 'joined' matches (...xs:array<int>:>int)" in found[0]['message'], found
    hovered = hover_text(client, at(path, element, '@joined', 1))
    assert "no version of 'joined' matches" in hovered, hovered

    twice = 'apply = (g:((...xs:array<int> ...ys:array<int>):>int)):>int => g(1)\nmain = () => printl(1)\n'
    path = tmp_path / 'twice.dewy'
    found = errors(client, path, twice)
    assert found and 'at most one rest parameter' in found[0]['message'], found
    hovered = hover_text(client, at(path, twice, '...ys', 0))
    assert 'at most one rest parameter' in hovered, hovered


def test_rest_type_shows_in_hover(client, tmp_path):
    source = ('total = (...xs:array<int>):>int => sum(xs)\n'
              'apply = (g:(...xs:array<int>:>int)):>int => g(1 2 3)\n'
              'main = () => printl(apply(@total))\n')
    path = tmp_path / 'ok.dewy'
    assert not errors(client, path, source)
    hovered = hover_text(client, at(path, source, 'g(1 2 3)', 0))
    assert '...xs:array<int>' in hovered, hovered


def test_element_type_alone_shows_in_hover(client, tmp_path):
    for name, source, needle in (
            ('decl.dewy', 'total = (...xs:int):>int => sum(xs)\nmain = () => printl(total(1 2))\n', 'xs:int'),
            ('type.dewy', 'apply = (g:(...xs:int:>int)):>int => g(1)\nmain = () => printl(1)\n', 'int:>')):
        path = tmp_path / name
        found = errors(client, path, source)
        assert found and 'write `...xs:array<int>`' in found[0]['message'], found
        hovered = hover_text(client, at(path, source, needle, 0))
        assert 'the container it gathers into' in hovered, hovered


def test_set_container_shows_in_hover(client, tmp_path):
    source = ('distinct = (...xs:set<int>):>int => xs.length\n'
              'main = () => printl(distinct(1 1 2))\n')
    path = tmp_path / 'set.dewy'
    assert not errors(client, path, source)
    hovered = hover_text(client, at(path, source, 'distinct(1', 0))
    assert '...xs:set<int>' in hovered, hovered
