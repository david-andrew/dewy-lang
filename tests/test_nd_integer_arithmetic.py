"""Integer operators in lib/std/nd.jo, including both generated dotted loops.

dotted_checks and checker_store_checks infer exact cells. nd_contract_query
retains equal-shape checks, rational_literals tracks the scalar divisor and
coerce_expression honors a fixed-width destination. The generated index in
compiler/prelude.dewy must expose the same operations in a lazy build.
"""
from fractions import Fraction
import subprocess

import pytest

from tests.support import compiler  # noqa: F401


def build(compiler, tmp_path, source, flags):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    exe = tmp_path / 'main'
    result = subprocess.run([compiler, 'build', *flags, path, '-o', exe], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return exe


def output(exe, arg, expected):
    result = subprocess.run([exe, arg], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == expected


def overflow(exe, arg):
    result = subprocess.run([exe, arg], capture_output=True, text=True)
    assert result.returncode != 0 and 'integer overflow' in result.stderr, (arg, result)


@pytest.mark.parametrize('flags', [('-g',), ('--release',)])
@pytest.mark.parametrize('bits', [8, 16, 32, 64])
@pytest.mark.parametrize('signed', [True, False])
def test_integer_operators(compiler, tmp_path, flags, bits, signed):
    word = ('int' if signed else 'uint') + str(bits)
    hi = 2**(bits - signed) - 1
    lo = -hi - 1 if signed else 0
    # The same executable checks each failure independently. Each product
    # fits in the accumulation cases, but the second addition does not.
    source = f"""$runtime_checks
main = (args:array<string>) => {{
    let mode = args[1]
    let a:array<{word}> = [{word}.max 2 3 4 5 6]
    let m = reshape(a 2 3)
    let two:{word} = 2
    let v:array<{word}> = [two]
    let b = reshape(v 1 1)
    let x = fill({word}.max 1 1)
    let y = fill({word}.min 1 1)
    let row = reshape([{word}.max {word}(1)] 1 2)
    let pair:array<{word}> = [1 1]
    if mode =? "product" {{ printl(flatten(x*b)); return }}
    if mode =? "sum" {{ printl(flatten(row*reshape(pair 2 1))); return }}
    if mode =? "vector" {{ printl(x*v); return }}
    if mode =? "vector sum" {{ printl(row*pair); return }}
    if mode =? "typed" {{
        let out:array<{word} length=[1 1]> = x+x
        printl(out)
        return
    }}
    if mode =? "update" {{ x += x; printl(x); return }}
    if mode =? "dotted" {{ x .*= b; printl(x); return }}
    let doubled = m+m
    printl(flatten(doubled))
    printl(flatten(doubled-m))
    printl(flatten(y-x))
    printl(flatten(x*two))
    printl(flatten(two*x))
    printl(flatten(x/two))
    printl(flatten(x .+ x))
    printl(flatten(y .- x))
    printl(flatten(x .* b))
    printl(flatten(x ./ b))
    printl(flatten(x .// b))
    printl(flatten(x .% b))
    printl(flatten(x .^ 2))
    printl(flatten(m .+ x))
    printl(flatten(b*b))
    printl(b*v)
    let fixed:array<{word} length=[1 1]> = b+b
    printl(flatten(fixed))
}}
"""
    exe = build(compiler, tmp_path, source, flags)
    half = Fraction(hi, 2)
    output(exe, 'values', [
        f'[{hi*2} 4 6 8 10 12]', f'[{hi} 2 3 4 5 6]',
        *(f'[{v}]' for v in (lo-hi, hi*2, hi*2, half, hi*2, lo-hi, hi*2,
                             half, hi//2, hi%2, hi**2)),
        '[' + ' '.join(str(hi+v) for v in (hi, 2, 3, 4, 5, 6)) + ']',
        '[4]', '[4]', '[4]'])
    for case in ('product', 'sum', 'vector', 'vector sum', 'typed', 'update', 'dotted'):
        overflow(exe, case)


@pytest.mark.parametrize('flags', [('-g',), ('--release',)])
def test_signed_endpoints_and_policies(compiler, tmp_path, flags):
    exe = build(compiler, tmp_path, """$runtime_checks
main = (args:array<string>) => {
    let x = fill(int64.min 1 1)
    let neg = fill(int64(-1) 1 1)
    if args[1] =? "product" { printl(flatten(x*neg)); return }
    let a = fill(int64.max 1 2)
    let c:array<int64> = [-1 1]
    printl(flatten(a*reshape(c 2 1)))
    printl(a*c)
    printl(flatten(x*ones<int64>(1 1)))
    printl(flatten(x .// neg))
    printl(flatten(x .% neg))
    let w = fill(int64<overflow='wrap'>(int64.max) 1 1)
    let s = fill(int64<overflow='saturate'>(int64.max) 1 1)
    printl(flatten(w+w))
    printl(flatten(s+s))
}
""", flags)
    output(exe, 'values', ['[0]', '[0]', f'[{-2**63}]', f'[{2**63}]', '[0]', '[-2]', f'[{2**63-1}]'])
    overflow(exe, 'product')


def test_exact_arithmetic_without_runtime_checks(compiler, tmp_path):
    exe = build(compiler, tmp_path, """Small:type=int64<x=>x>=? 0>
main=()=>{
    let xs:array<Small>=[int64.max]
    let a=reshape(xs 1 1)
    printl(flatten(a+a))
    printl(flatten(a .+ a))
    printl(flatten(a*int64(2)))
    printl(flatten(a+a-a))
    let w=fill(int64<overflow='wrap'>(int64.max) 1 1)
    printl(flatten(w+w))
}
""", [])
    output(exe, 'values', [f'[{2**64-2}]'] * 3 + [f'[{2**63-1}]', '[-2]'])


@pytest.mark.parametrize('statement,error', [
    ('let d=m+m\nlet g:array<int64>=flatten(d)\nprintl(g)', 'found array<int>'),
    ('let d:array<int64 length=[2 3]>=m+m\nprintl(d)', 'fits in int64'),
    ('m+=m', 'fits in int64'),
    ('m.*=m', 'fits in int64'),
    ('let n=fill(int64.max 1 1)\nprintl(n*n)', 'cannot prove matrix product'),
    ('let n=m\nn=fill(int64(1) 1 1)\nprintl(flatten(n-m))', 'shape/index contract'),
    ('let k=int64(1)\nk=int64(0)\nprintl(flatten(m/k))', 'divisor is zero'),
    ('printl(flatten(m/int64(0)))', 'divisor is zero'),
])
def test_static_obligations(compiler, tmp_path, statement, error):
    path = tmp_path / 'main.dewy'
    path.write_text('''main=()=>{
let a:array<int64>=[int64.max 2 3 4 5 6]
let m=reshape(a 2 3)
''' + statement + '\n}\n')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert result.returncode != 0 and error in result.stderr, result.stderr
