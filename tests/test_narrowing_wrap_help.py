"""A narrowing conversion that may not fit names the wrapping conversion as written,
`uint8<overflow='wrap'>(r)` (compiler/witness_ops.dewy wit_fit_repair, and the refuted
cases in compiler/witness_ops.dewy and compiler/facts_ranges.dewy).

Go's `byte(r)` keeps the low bits; the help shows the call that does that in Dewy, which
then compiles and runs.
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position

WRAP = "convert with `uint8<overflow='wrap'>(r)` or `uint8<overflow='saturate'>(r)` to wrap or saturate it"


def run(compiler, tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True)


@pytest.mark.parametrize('source', [
    'f=(r:int64):>uint8=>uint8(r)\nmain=()=>{let g=@f printl(g(300))}\n',
    'f=(r:int64):>uint8=>{let b:uint8=r return b}\nmain=()=>{let g=@f printl(g(300))}\n',
    'f=(r:int32):>uint8=>r as uint8\nmain=()=>{let g=@f printl(g(300))}\n',
])
def test_unproven_narrowing_names_the_call(compiler, tmp_path, source):
    result = run(compiler, tmp_path, 'unproven', source)
    assert WRAP in result.stderr, result.stderr
    fixed = source.replace('uint8(r)', "uint8<overflow='wrap'>(r)").replace('b:uint8=r', "b:uint8=uint8<overflow='wrap'>(r)").replace('r as uint8', "uint8<overflow='wrap'>(r)")
    repaired = run(compiler, tmp_path, 'fixed', fixed)
    assert repaired.returncode == 0 and repaired.stdout.strip() == '44', repaired.stderr


def test_refuted_narrowing_names_the_call(compiler, tmp_path):
    source = 'main=()=>{\n    let r:int64=300\n    let b:uint8=uint8(r)\n    printl(b)\n}\n'
    result = run(compiler, tmp_path, 'refuted', source)
    assert 'r does not fit uint8' in result.stderr, result.stderr
    assert f'help: or use `int` for the destination, or {WRAP}' in result.stderr, result.stderr
    repaired = run(compiler, tmp_path, 'fixed', source.replace('uint8(r)', "uint8<overflow='wrap'>(r)"))
    assert repaired.returncode == 0 and repaired.stdout.strip() == '44', repaired.stderr


def test_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        source = 'f=(r:int64):>uint8=>uint8(r)\nmain=()=>{let g=@f printl(g(3))}\n'
        found = messages(client, tmp_path, source, name='narrow.dewy', later=True)
        assert any("`uint8<overflow='wrap'>(r)`" in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'narrow.dewy').as_uri()},
            'position': position(source, 'r)', 0),
        })
        assert res is not None and "`uint8<overflow='wrap'>(r)`" in res['contents']['value'], res
    finally:
        client.close()
