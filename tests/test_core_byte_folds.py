"""facts_byte_folds requires a complete byte walk and facts_preconds' closed callers."""
from pathlib import Path
import subprocess

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience


SOURCE = (Path(__file__).parent / 'cases/provergaps19/byte_fold.dewy').read_text()
BAD = '9223372036854775808'
MALFORMED = 'raw(0x"61bfbfbfbfbfbfbfbfbfbfbf")'


def foreign(tmp_path, src):
    # Byte views of foreign text can have more than three continuations.
    (tmp_path / 'foreign.jo').write_text('raw = (b: u8[]) -> str: str_from_bytes(b)\n')
    return 'from p"foreign.jo" import raw\n' + src


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,where', [
    ('bytes', 'array<uint8>', '0x"61bfbfbfbfbfbfbfbfbfbfbf"', '# view'),
    ('b', 'int', BAD, '# byte'), ('value', 'int', BAD, '# step'),
    ('codes', 'array<int>', f'[{BAD}]', '# output'),
    ('values', 'array<int>', f'[{BAD}]', '# read'),
    ('text', 'string', MALFORMED, '# argument'),
])
def test_mutated_fold(compiler, tmp_path, name, ty, bad, where, write):
    src = SOURCE
    if name == 'text' and write == 'global':
        src = src.replace('roundtrip = (text:string)', 'roundtrip = (_other:string)')
    src = mutation(src, name, ty, bad, write, where)
    rejected(compiler, tmp_path, foreign(tmp_path, src) if name == 'text' else src, 'chr(n)')


@pytest.mark.parametrize('old,new', [
    ('b <? 128 or', 'b <? 32 or'), ('b >=? 192', 'b >? 192'),
    ('value = if', 'value = value + if'), ('b%32', BAD),
    ('64 + b%64', '1073741824 + b%64'),
    ('codes.push(0)', 'codes.push(' + BAD + ')'),
    ('codes[end] = value', 'codes[end] = ' + BAD),
    ('# step', 'if b =? 97 return [' + BAD + ']'),
    ('# view', 'bytes.extend(bytes)'), ('# output', 'codes.push(' + BAD + ')'),
    ('# read', 'values.push(' + BAD + ')'),
    ('# read', 'values.extend(values); if values.is_empty return ""; values[0] = ' + BAD),
    ('chr(n)', '1 // n'),
])
def test_bad_fold(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), '1 // n' if new == '1 // n' else 'chr(n)')


@pytest.mark.parametrize('call', [
    f'printl(roundtrip({MALFORMED}))',
    f'let call = @roundtrip; printl(call({MALFORMED}))',
    f'let other = {MALFORMED}; printl(roundtrip(other))',
])
def test_foreign_text_is_not_evidence(compiler, tmp_path, call):
    src = SOURCE.replace('printl(roundtrip("z"))', call)
    rejected(compiler, tmp_path, foreign(tmp_path, src), 'chr(n)')


def test_read_only_obligations(compiler, tmp_path):
    path = tmp_path / 'codepoints.dewy'
    path.write_text(SOURCE)
    checked = subprocess.run([compiler, 'check', '--obligations', path], capture_output=True,
                             text=True, timeout=patience(30))
    assert checked.returncode == 0, checked.stderr
