"""1-D dynamic mask proofs and matrix-literal call arguments in LSP."""
# Covers compiler/sequence_selectors.dewy, compiler/checker_call_queries.dewy,
# compiler/checker_expr.dewy, compiler/call_wait_inference.dewy,
# compiler/aggregate_sources.dewy, compiler/expr_rare.dewy,
# compiler/checker_call_convert.dewy, compiler/value_binder_calls.dewy,
# compiler/checker_call_resolve.dewy.
from tests.test_core_editor_features import Client, at, compiler_path, hover_text
from tests.test_core_editor_diagnostic_help import messages
import pytest


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_ndmask2_diagnostics_and_hover_in_lsp(client, tmp_path):
    mutated_1d = (
        'main = () => {\n'
        '    let xs:array<float64> = [1.0 5.0 8.0 2.0]\n'
        '    let mask = xs .>? 3.0\n'
        '    let p = xs[mask]\n'
        '    mask[0] = true\n'
        '    xs[mask] = p\n'
        '}\n'
    )
    found = messages(client, tmp_path, mutated_1d, name='mutated_1d.dewy', later=True)
    assert any('replacement length equals selected element count' in m for m in found), found

    bad_shape = (
        'f = (a:array<float64 length=[2 3]>):>array<float64> => flatten(a)\n'
        'main = () => {\n'
        '    printl(f([1.0 2.0; 3.0 4.0]))\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_shape, name='bad_shape.dewy', later=True)
    assert any('refinement refuted' in m for m in found), found

    bad_elem = (
        'f = (a:array<int64 length=[r c]>):>array<int64> => flatten(a)\n'
        'main = () => {\n'
        '    printl(f([1.5 2.5; 3.5 4.5]))\n'
        '}\n'
    )
    found = messages(client, tmp_path, bad_elem, name='bad_elem.dewy', later=False)
    assert any("argument 'a' has the wrong type" in m for m in found), found

    ok_source = (
        'pick_pos = (a:array<float64 length=[r c]>):>array<float64> & no panics => a[a .>? 0.0]\n'
        'main = () => {\n'
        '    let xs:array<float64> = [1.0 5.0 8.0 2.0]\n'
        '    let mask = xs .>? 3.0\n'
        '    let picked = xs[mask]\n'
        '    xs[mask] .+= 10.0\n'
        '    xs[mask] = picked .* 2.0\n'
        '    let res = pick_pos([-1.0 2.5; 3.5 -4.0])\n'
        '    printl(xs res)\n'
        '}\n'
    )
    ok_path = tmp_path / 'ok.dewy'
    ok_found = messages(client, tmp_path, ok_source, name='ok.dewy', later=False)
    assert not ok_found, ok_found
    hovered_picked = hover_text(client, at(ok_path, ok_source, 'picked = xs[mask]', 0))
    assert 'array<float64>' in hovered_picked, hovered_picked
    hovered_res = hover_text(client, at(ok_path, ok_source, 'res = pick_pos', 0))
    assert 'array<float64>' in hovered_res, hovered_res
