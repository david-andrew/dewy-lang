"""LSP diagnostics for proven-range int machine-word storage."""
# Covers compiler/exact_fact_transfer.dewy, compiler/facts_capture.dewy,
# compiler/math_ops.dewy.
import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_core_editor_diagnostic_help import messages


@pytest.fixture
def client(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        yield client
    finally:
        client.close()


def test_intword_heap_and_promotion_in_lsp(client, tmp_path):
    source = (
        'BinaryHeap:type = <T>[\n'
        '    items:array<T> = []\n'
        '    push = (value:T):>void => {\n'
        '        items.push(value)\n'
        '        let i = items.length - 1\n'
        '        loop i >? 0 {\n'
        '            let p = (i - 1) // 2\n'
        '            if items[i] <? items[p] {\n'
        '                let tmp = items[i]\n'
        '                items[i] = items[p]\n'
        '                items[p] = tmp\n'
        '                i = p\n'
        '            } else {\n'
        '                break\n'
        '            }\n'
        '        }\n'
        '    }\n'
        '    pop = ():>T? => {\n'
        '        if items.length =? 0 return none\n'
        '        let top = items[0]\n'
        '        let last = items.pop\n'
        '        if items.length >? 0 {\n'
        '            items[0] = last\n'
        '            let i = 0\n'
        '            loop true {\n'
        '                let left = 2 * i + 1\n'
        '                if left >=? items.length break\n'
        '                let right = left + 1\n'
        '                let best = left\n'
        '                if right <? items.length and items[right] <? items[left] {\n'
        '                    best = right\n'
        '                }\n'
        '                if items[best] <? items[i] {\n'
        '                    let tmp = items[i]\n'
        '                    items[i] = items[best]\n'
        '                    items[best] = tmp\n'
        '                    i = best\n'
        '                } else {\n'
        '                    break\n'
        '                }\n'
        '            }\n'
        '        }\n'
        '        return top\n'
        '    }\n'
        ']\n'
        'promote = (xs:array<int64>):>int => {\n'
        '    let x = xs.length - 1\n'
        '    let y = if x >=? 0 { xs[x] } else { int64(0) }\n'
        '    x = (1 << 100) + y\n'
        '    x\n'
        '}\n'
        'bad_narrow = (x:int):>int64 => int64(x)\n'
        'main = ():>void => {\n'
        '    let h = BinaryHeap<int64>[]\n'
        '    h.push(3)\n'
        '    h.push(1)\n'
        '    printl(h.pop)\n'
        '    printl(promote([10 20]))\n'
        '    printl(bad_narrow(1 << 100))\n'
        '}\n'
    )
    msgs = messages(client, tmp_path, source, 'intword_lsp.dewy', later=True)
    assert len(msgs) == 1, msgs
    assert 'cannot prove `x` fits in int64' in msgs[0], msgs
