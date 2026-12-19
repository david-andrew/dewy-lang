"""An `int64` index parameter with no lower bound: the help names `addr`
(compiler/witness_ops.dewy, wit_index_parameter_help).

`addr` is Dewy's nonnegative index type, so `at:addr<(<? xs.length)>` says what
`at:int64<(>=? 0) (<? xs.length)>` says, the way the guide writes it. A count that is not an
index (`truncate`'s) and an `@` parameter, whose caller's place must match its type, keep
the written type.
"""
import subprocess

import pytest

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, compiler_path, position


def check(compiler, tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True)


@pytest.mark.parametrize('kind', ['int64', 'int'])
def test_index_help_names_addr(compiler, tmp_path, kind):
    source = (f'pick=(xs:array<int64> at:{kind}):>int64=>xs[at]\n'
              'main=()=>{let f=@pick printl(f([1 2] 1))}\n')
    result = check(compiler, tmp_path, 'pick', source)
    assert 'help: or declare it an index, `at:addr<(<? xs.length)>`: each caller then proves it' in result.stderr, result.stderr
    assert '(>=? 0)' not in result.stderr, result.stderr
    fixed = check(compiler, tmp_path, 'fixed', source.replace(f'at:{kind}', 'at:addr<(<? xs.length)>'))
    assert fixed.returncode == 0 and fixed.stdout.strip() == '2', fixed.stderr


def test_lower_bound_alone_names_addr(compiler, tmp_path):
    source = ('read_at=(xs:array<int64> i:int64):>int64 & no panics=>xs[i]\n'
              'main=()=>printl(read_at([1] 0))\n')
    result = check(compiler, tmp_path, 'lower', source)
    assert 'help: or declare it an index, `i:addr`: each caller then proves it' in result.stderr, result.stderr


@pytest.mark.parametrize('source, kept', [
    ('cut=(@xs:array<int64> n:int64):>void=>xs.truncate(n)\nmain=()=>{let xs:array<int64>=[1 2] cut(@xs 1)}\n',
     '`n:int64<(>=? 0)>`'),
    ('get=(xs:array<int> @pos:int):>int=>{\n    if pos >=? xs.length return 0\n    let v=xs[pos]\n    pos+=1\n    v\n}\n'
     'main=()=>{let p:int=0 printl(get([1] @p))}\n',
     '`@pos:int<(>=? 0)>`'),
])
def test_counts_and_at_parameters_keep_their_type(compiler, tmp_path, source, kept):
    result = check(compiler, tmp_path, 'kept', source)
    assert f'or state it where the parameter is declared, {kept}' in result.stderr, result.stderr
    assert ':addr' not in result.stderr, result.stderr


def test_help_reaches_the_editor(tmp_path):
    client = Client(compiler_path(), tmp_path)
    try:
        source = 'pick=(xs:array<int64> at:int64):>int64=>xs[at]\nmain=()=>{let f=@pick printl(f([1 2] 1))}\n'
        found = messages(client, tmp_path, source, name='pick.dewy', later=True)
        assert any('`at:addr<(<? xs.length)>`' in m for m in found), found
        res = client.request('textDocument/hover', {
            'textDocument': {'uri': (tmp_path / 'pick.dewy').as_uri()},
            'position': position(source, 'xs[at]', 0),
        })
        assert res is not None and '`at:addr<(<? xs.length)>`' in res['contents']['value'], res
    finally:
        client.close()
