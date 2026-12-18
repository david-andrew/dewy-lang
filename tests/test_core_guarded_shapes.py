"""checks_unpack, facts_collect, facts_conditions and effect_scan keep only current evidence."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CASES = Path(__file__).parent / 'cases/provergaps20'


@pytest.mark.parametrize('items', ['[s]', '[s s s]', '[s extra...]', '[loop x in extra x]'])
def test_unpack_still_checks_actual_arity(compiler, tmp_path, items):
    src = (CASES / 'unpack.dewy').read_text().replace('show=(s:string)', 'show=(s:string extra:array<string>)')
    src = src.replace('[s "suffix"]', items).replace('show("text")', 'show("text" [])')
    rejected(compiler, tmp_path, src, 'unpacking requires exactly 2')


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('src,subject,ty,bad,reason', [
    ('''slice = (xs:array<int> raw:int) => {
    let start = raw
    if start <? 0 { start = 0 }
    # write
    if start >? xs.length { start = xs.length }
    xs[start..]
}
printl(slice([1] -1))
''', 'start', 'int', '-1', 'slice'),
    ('''scale = (n:int64 input:int64) => {
    let shift = input
    if n % 8 not=? 0 or shift not in? [0 1 3 4 6] { return 0 }
    # write
    let acc:int = 1
    acc << (5 * shift)
}
printl(scale(8 1))
''', 'shift', 'int64', '-1', 'shift count'),
    ('''test_byte = (s:string) => {
    let bytes = s as array<uint8>
    if bytes.length =? 1 and (bytes[0] <? 32 or bytes[0] =? 127) {
        # write
        printl(bytes[0])
    }
}
test_byte("\\t")
''', 'bytes', 'array<uint8>', 'b""', 'index'),
    ('''bytes_of = (s:string):>array<uint8> => s as array<uint8>
lookup = (key:string) => {
    let table = dict<string int64>()
    if key not in? table { table[key] = 1 }
    # write
    let bytes = bytes_of(key)
    printl(bytes table[key])
}
lookup("x")
''', 'table', 'dict<string int64>', 'dict<string int64>()', 'dictionary'),
])
def test_stale_evidence(compiler, tmp_path, write, src, subject, ty, bad, reason):
    rejected(compiler, tmp_path, mutation(src, subject, ty, bad, write), reason)


@pytest.mark.parametrize('operand', ['erase(text)', '{ table = []; text }'])
def test_byte_view_evaluates_operand(compiler, tmp_path, operand):
    src = (CASES / 'byte_view.dewy').read_text()
    src = src.replace('bytes_of =', 'erase = (s:string) => { table = []; s }\nbytes_of =')
    rejected(compiler, tmp_path, src.replace('text as', f'({operand}) as'), 'key is in the dictionary')


@pytest.mark.parametrize('condition', [
    'b.length >=? 0 and (b[0] <? 32 or b[0] =? 127)',
    'b.length =? 1 or (b[0] <? 32 or b[0] =? 127)',
    'b.length =? 1 and (b[1] <? 32 or b[0] =? 127)',
    'b.length =? 1 and (b[0] <? 32 or b[1] =? 127)',
])
def test_index_needs_guard(compiler, tmp_path, condition):
    src = (CASES / 'guards.dewy').read_text()
    rejected(compiler, tmp_path, src.replace('b.length =? 1 and (b[0] <? 0x20 or b[0] =? 0x7f)', condition),
             'index')


@pytest.mark.parametrize('condition', [
    'n % 8 not=? 0 and p not in? [0 1 3 4 6]',
    'n % 8 not=? 0 or p not in? [-1 0 1 3 4 6]',
    'n % 8 not=? 0 or p in? [0 1 3 4 6]',
])
def test_negative_shift_reachable(compiler, tmp_path, condition):
    src = (CASES / 'guards.dewy').read_text()
    rejected(compiler, tmp_path, src.replace('n % 8 not=? 0 or p not in? [0 1 3 4 6]', condition),
             'shift count')
