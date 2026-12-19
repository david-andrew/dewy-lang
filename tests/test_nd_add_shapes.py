"""`a + b` and `a - b` of float and integer N-D arrays (lib/std/nd.jo) need one shape. The facts prove it
as they prove a dotted operation's (compiler/nd_contract_query.dewy kind 132,
compiler/nd_contract_ops.dewy fact_nd_check and fact_nd_capture): equal ranks, then each
axis; one shape value, as `a + a` has, needs no axes; the result has the left operand's
shape. An axis or rank known to differ is an error naming it; an open one asks for the
whole shape, `a.length =? b.length`. The shape is the call's only check, for integer
elements too.
"""
import subprocess

from tests.support import compiler


def run(compiler, tmp_path, source, *args):
    path = tmp_path / 'p.dewy'
    path.write_text(source)
    return subprocess.run([compiler, *args, path], capture_output=True, text=True)


def accepted(compiler, tmp_path, source, out):
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0, result.stderr
    assert result.stdout == out


def rejected(compiler, tmp_path, source, *words):
    result = run(compiler, tmp_path, source)
    assert result.returncode != 0, result.stdout
    for w in words:
        assert w in result.stderr, result.stderr


def test_same_value_and_constructed_shapes(compiler, tmp_path):
    accepted(compiler, tmp_path, '''main=()=>{
let a=ones(2 3)
let b=ones(2 3)
let c=a+a
printl(flatten(c-b))
printl((a+b-c)[1 2])
}
''', '[1.0 1.0 1.0 1.0 1.0 1.0]\n0.0\n')


def test_parameter_shapes_and_guard(compiler, tmp_path):
    accepted(compiler, tmp_path, '''same=(a:array<float64 length=[m n]> b:array<float64 length=[m n]>)=>flatten(a+b)
guarded=(a:array<float64 length=[m n]> b:array<float64 length=[p q]>)=>{
    if a.length =? b.length {printl(flatten(a-b))}
}
quiet=(a:array<float32 length=[m n]> b:array<float32 length=[m n]>):>array<float32 length=[m n]> & no panics=>a+b
main=()=>{
    printl(same(ones(1 2) ones(1 2)))
    guarded(ones(1 2) zeros(1 2))
    printl(flatten(quiet(ones<float32>(1 2) ones<float32>(1 2))))
}
''', '[2.0 2.0]\n[1.0 1.0]\n[2.0 2.0]\n')


def test_axis_known_to_differ(compiler, tmp_path):
    rejected(compiler, tmp_path, 'main=()=>{\nlet a=ones(2 3)\nlet b=ones(3 2)\nprintl(flatten(a-b))\n}\n',
             'p.dewy:4:16: error: array shape/index contract `a.length[0] =? b.length[0]` is false',
             'help: `-` takes arrays of one shape; `.-` broadcasts an axis of length one')


def test_rank_known_to_differ(compiler, tmp_path):
    rejected(compiler, tmp_path, 'main=()=>{\nlet a=ones(2 3)\nlet b=zeros(2 3 1)\nprintl(flatten(a+b))\n}\n',
             'error: array shape/index contract `a.length.length =? b.length.length` is false')


def test_open_shapes_ask_for_one_guard(compiler, tmp_path):
    rejected(compiler, tmp_path, '''f=(a:array<float64 length=[m n]> b:array<float64 length=[p q]>)=>printl(flatten(a-b))
main=()=>f(ones(2 3) ones(2 3))
''', 'cannot prove array shape/index contract `a.length =? b.length`', 'help: check it first (`if a.length =? b.length')


def test_swapped_parameter_shapes_in_a_no_panics_body(compiler, tmp_path):
    rejected(compiler, tmp_path, '''f=(a:array<float64 length=[m n]> b:array<float64 length=[n m]>):>array<float64 length=[m n]> & no panics=>a+b
main=()=>printl(f(ones(2 2) ones(2 2)))
''', 'cannot prove array shape/index contract `a.length =? b.length`')


def test_runtime_scope_lists_the_shape_check(compiler, tmp_path):
    result = run(compiler, tmp_path, '$runtime_checks\nmain=()=>{\nlet a=ones(2 3)\nlet b=ones(3 2)\nprintl(flatten(a+b))\n}\n',
                 'check', '--obligations')
    assert result.returncode == 0, result.stderr
    assert result.stdout.endswith('p.dewy:5:16: runtime check: array shape/index contract `a.length[0] =? b.length[0]` '
                                  'is false ($runtime_checks)\n'), result.stdout
    assert result.stdout.count('\n') == 1, result.stdout


def test_integer_elements_prove_the_shape(compiler, tmp_path):
    accepted(compiler, tmp_path, '''same=(a:array<int64 length=[m n]> b:array<int64 length=[m n]>)=>flatten(a+b)
main=()=>{
    let a=zeros<int64>(2 2)
    printl(flatten(a+a))
    printl(same(zeros<int64>(1 2) zeros<int64>(1 2)))
    let c=zeros<int32>(2 3)
    if c.length =? a.length {printl(flatten(c-c))}
}
''', '[0 0 0 0]\n[0 0]\n')


def test_integer_axis_known_to_differ(compiler, tmp_path):
    rejected(compiler, tmp_path, 'main=()=>{\nlet a=zeros<int64>(2 3)\nlet b=zeros<int64>(3 2)\nprintl(flatten(a+b))\n}\n',
             'p.dewy:4:16: error: array shape/index contract `a.length[0] =? b.length[0]` is false',
             'help: `+` takes arrays of one shape; `.+` broadcasts an axis of length one')


def test_integer_open_shapes_ask_for_one_guard(compiler, tmp_path):
    rejected(compiler, tmp_path, '''f=(a:array<int32 length=[m n]> b:array<int32 length=[p q]>)=>printl(flatten(a-b))
main=()=>f(zeros<int32>(2 3) zeros<int32>(2 3))
''', 'cannot prove array shape/index contract `a.length =? b.length`', 'help: check it first (`if a.length =? b.length')
