"""An `int` local made a refined integer whose refinement it cannot show: the error names the
refinement and reaches the editor's hover (compiler/witness_ops.dewy wit_refined_unknown,
called from compiler/facts_ranges.dewy's width check)."""
import pytest

from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, at, compiler_path, hover_text

SOURCE = '''bump = (@k:int):>void => {k = 5}
main = () => {
    n = 0
    bump(@n)
    let x:int64<(<? 1)> = n
    printl(x)
}
'''


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_refined_int_names_the_refinement(client, tmp_path):
    found = messages(client, tmp_path, SOURCE, later=True)
    assert any('cannot prove refinement `n <? 1`: `n` is an `int`' in m for m in found), found
    hovered = hover_text(client, at(tmp_path / 'main.dewy', SOURCE, '= n\n', 2))
    assert 'cannot prove refinement `n <? 1`' in hovered, hovered
    assert 'int64.min <=? n and n <? 1' in hovered, hovered


def test_width_alone_keeps_the_width_message(client, tmp_path):
    source = SOURCE.replace('    let x:int64<(<? 1)> = n\n    printl(x)\n',
                            '    if n <? 1 {\n        let x:int64<(<? 1)> = n\n        printl(x)\n    }\n')
    found = messages(client, tmp_path, source, later=True)
    assert any('cannot prove `n` fits in int64: it could be smaller than `int64.min`' in m for m in found), found
