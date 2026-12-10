"""Scalar contract boundaries: proof, fallback, and erasure on both lowerers."""
import os
import re
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401

CASES = ROOT / 'tests/cases/refinements'


@pytest.mark.parametrize('release', [False, True])
@pytest.mark.parametrize('source', [
    'f=(x:int64):>int64<i => i >? 0>=>x\nmain=()=>printl(f(0))',
    'f=(x:int8<i => i >? 0>):>int8<i => i >? 0>=>x+1\nmain=()=>printl(f(127))',
    'f=(x:uint64):>uint64<i => i <? uint64.max>=>x\nmain=()=>printl(f(18446744073709551615))',
    'change=(@x:int64):>int64=>{let old=x;x=0;if old <? -9223372036854775802 return 0;return old-6}\nf=(x:int64 y:int64<i => i >? x>):>int64=>y\nmain=()=>{let x:int64=7;let r=f(x change(@x));printl(r)}',
    'value=(x:int64):>int64=>if args().length >=? 10 {20} else {x}\n'
    'main=()=>{const limit=value(10);let a:int64<i => i <? limit>=7;if a >? 0 {const limit=value(3);let b:int64<i => i <? limit>=7;printl(b)}}',
])
def test_refinement_runtime_and_strict(compiler, tmp_path, release, source):
    # (under `$runtime_checks` the contract is checked when the program runs;
    # by default, and under the strict harness, it is a compile error)
    checked = tmp_path / 'checked.dewy'
    checked.write_text(('$runtime_checks\n\n') + (source))
    path = tmp_path / 'boundary.dewy'
    path.write_text(source)
    binary = tmp_path / 'boundary'
    result = subprocess.run([compiler, 'build', checked, '-o', binary,
                             *(['--release'] if release else [])], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    ran = subprocess.run([binary], capture_output=True, text=True)
    assert ran.returncode != 0
    assert ('integer overflow' if 'f(127)' in source else 'refinement failed') in ran.stderr
    for command in ('check', 'build'):
        result = subprocess.run([compiler, command, path, *(['-o', binary] if command == 'build' else [])],
                                capture_output=True, text=True)
        assert result.returncode != 0
        assert ('fits in int8:' if 'f(127)' in source else 'cannot prove refinement') in result.stderr and 'help:' in result.stderr, result.stderr


@pytest.mark.parametrize('release', [False, True])
def test_refinement_proven_erasure(compiler, tmp_path, release):
    path = tmp_path / 'erase.dewy'
    path.write_text('f=(x:int64<i => i >? 0>):>int64<i => i >? 0>=>x\nmain=()=>printl(f(2))')
    result = subprocess.run([compiler, 'build', path, '-o', tmp_path / 'erase', '--ir',
                             *(['--release'] if release else [])], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    bodies = re.findall(r'^fn (?:f_f_|f_main_).*?\n(.*?)(?=^fn |\Z)', result.stdout, re.M | re.S)
    assert bodies
    assert all('__assert_fail' not in body for body in bodies)


@pytest.mark.parametrize('source,diagnostic', [
    ('main=()=>{let x:int64<i => i >? 0>; printl(x)}', 'is read before it is given a value'),
    ('main=()=>{let x:int64<i => i >? 0>=1; x=0; printl(x)}', 'refinement refuted'),
    ('$runtime_checks\n\nf=(x:int64):>int64<i => i =? x>=>{x=0; return x}\nmain=()=>printl(f(3))\n', None),
    ('main=()=>{let limit:int64=5; let x:int64<i => i <? limit>=1; limit=0; printl(x)}', 'is changed here, but a contract names it'),
    ('f=(@x:int64)=>{x=0}\nmain=()=>{let x:int64<i => i >? 0>=1; f(@x)}', 'mutable refinement'),
    ('f=(x:int64<i => i*i >? 0>)=>printl(x)\nmain=()=>f(2)', 'unsupported refinement term'),
    ('f=(x:int64<i => i >? 0>):>int64=>x\nmain=()=>{let cb:(x:int64:>int64)=@f; printl(cb(2))}', 'type mismatch'),
])
def test_refinement_rejections(compiler, tmp_path, source, diagnostic):
    path = tmp_path / 'reject.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'build', path, '-o', tmp_path / 'reject'], capture_output=True, text=True)
    if diagnostic:
        assert result.returncode != 0
        assert diagnostic in result.stderr, result.stderr
    else:
        assert result.returncode == 0, result.stderr
        ran = subprocess.run([tmp_path / 'reject'], capture_output=True, text=True)
        assert ran.returncode != 0 and 'refinement failed' in ran.stderr


@pytest.mark.parametrize('name', ['pilot', 'snapshot', 'generic', 'mutate', 'uint',
                                  'recursive', 'local', 'later_dependent'])
def test_refinement_internal_static_positive(compiler, name):
    result = subprocess.run([compiler, '--internal-fact-policy=require-static', 'check', CASES / f'{name}.dewy'],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_refinement_uint_zero_strict(compiler, tmp_path):
    path = tmp_path / 'zero.dewy'
    path.write_text('f=(x:uint64):>uint64=>{let z:uint64=0; return x//z}\nmain=()=>printl(f(2))')
    result = subprocess.run([compiler, '--internal-fact-policy=require-static', 'check', path],
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert 'divisor is zero' in result.stderr, result.stderr
