"""GPU functions give the CPU's answers (tests/cases/gpu_answers) on Vulkan, OpenGL ES and the CPU
fallback: a loop's end computed once, a place lent with `@` found once and before the call, a variable
read before a call that changes it, shifts by the width or more, literals above int32.max, clamp and sign
of NaN or with the bounds the wrong way round, plain integers' arithmetic, and loops to their type's last value.

What a shader cannot check is proven in every stage: compiler/exact_cold_walk.dewy and
exact_fact_transfer.dewy (ranges), intrinsic_expressions.dewy (a shader's functions) and float_ops.dewy
(conversions). The translators are compiler/glsl_ops.dewy, spirv_stmts.dewy, spirv_emit.dewy, glsl_stmts.dewy, glsl_emit.dewy,
msl_stmts.dewy and msl_emit.dewy; Metal's text is only read here, since running it needs Apple hardware."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_gpu_float64 import LAVAPIPE, _env
from tests.waiting import patience
from tools.cores import on_cores

CASES = sorted((Path(__file__).parent / 'cases' / 'gpu_answers').glob('*.dewy'))
PROFILES = {'cpu': {'DEWY_SOFTWARE': '1'}, 'default': {},
            'gles': {'DEWY_VULKAN': '0', 'LIBGL_ALWAYS_SOFTWARE': '1', 'EGL_PLATFORM': 'surfaceless'}}
if LAVAPIPE.exists():
    PROFILES['lavapipe'] = {'VK_DRIVER_FILES': str(LAVAPIPE), 'VK_ICD_FILENAMES': str(LAVAPIPE)}


@pytest.mark.xdist_group(name='gpu')
@pytest.mark.parametrize('case', CASES, ids=lambda p: p.stem)
def test_answers_on_every_driver(compiler, tmp_path, case):  # noqa: F811
    binary = tmp_path / 'program'
    built = subprocess.run([compiler, 'build', case, '-o', binary], env=_env(), capture_output=True, text=True,
                           timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    expected = case.with_suffix('.out').read_text()
    for name, profile in PROFILES.items():
        ran = subprocess.run(on_cores([binary], 1), env=dict(_env(), **profile), capture_output=True, text=True,
                             timeout=patience(60))
        assert ran.returncode == 0 and ran.stdout == expected, f'{name}\n{ran.stdout}{ran.stderr}'


REFUSED = {
    'literal': ('if a <? 3000000000 {return 1}', '3000000000 does not fit in one'),
    'local': ('let big:int64=3000000000; if a <? big {return 1}', '3000000000 does not fit in one'),
    'plus': ('return int32(S(a)+S(b))', 'saturating arithmetic'),
    'negate': ('return int32(-S(a))', 'saturating arithmetic'),
    'shift': ('return int32(S(a)<<3)', 'saturating arithmetic'),
    'compound': ("let s=S(a); s+=5; return int32(s)", 'saturating arithmetic'),
    'unsigned': ('return int32(min(U(a) U(b))%7)', 'not proven to fit in one'),
    'wrapped': ("if int64(U(uint8<overflow='wrap'>(a))-U(uint8<overflow='wrap'>(b))) <? 0 {return 1}", 'not proven to fit in one'),
    'one more': ('if int32(a)+1 >? 5 {return 1}', 'not proven to stay within int32'),
    'below zero': ('if uint32(U(a))-1 <? 5 {return 1}', 'not proven to stay within uint32'),
    'product': ('let i=int32(a); if i*i*i >? 5000 {return 1}', 'not proven to stay within int32'),
    'an index': ('let xs:array<int32 length=4>=[1 2 3 4]; let i=int32(a); if i >=? 0 and i <? 4 {return xs[i+1]}', 'cannot prove index is in bounds'),
    'an index that wraps': ('let xs:array<int32 length=4>=[1 2 3 4]; let i=int32(a); if i+1 >=? 0 and i+1 <? 4 {return xs[i+1]}', 'not proven to stay within int32'),
    'negated': ('if -int32(a) <? 5 {return 1}', 'not proven to stay within int32'),
    'small': ('if uint8(int32(a) and 255)-100 <? 0 {return 1}', 'not proven to stay within uint8'),
    'narrow': ("return int32(int8<overflow='saturate'>(a))", 'saturating arithmetic'),
}


RECURSIVE = {
    'itself': 'f=(x:W):>W=>{ if x <=? 1 {return 1}; return x*f(x-1) }',
    'through another': """g=(x:W):>W=>{ if x <=? 1 {return 1}; return f(x-1)+1 }
f=(x:W):>W=>{ if x <=? 1 {return 2}; return g(x-1)+3 }""",
}


# (a value nothing bounds: body, and what cannot be proven)
UNPROVEN = {
    'index': ('let xs:array<int32 length=4>=[1 2 3 4]; return float32(xs[near(x)])', 'cannot prove index is in bounds'),
    'divisor': ('return float32(int32(100//near(x)))', 'cannot prove divisor is nonzero'),
    'remainder': ('return float32(int32(100%near(x)))', 'cannot prove divisor is nonzero'),
}
UNPROVEN_CONVERSIONS = {
    'conversion': ('return float32(int32(x*3e9))', 'cannot prove `x*3e9` fits in int32'),
    'conversion in a function the CPU runs too': ('return float32(twice(x))', 'cannot prove `x*2.0` fits in int32'),
    'rational': ('if rational(x) >? 2 {return 1.0}; return 0.0', 'fits in rational'),
}
PROVEN = """let i=near(x)
    let xs:array<int32 length=4>=[1 2 3 4]
    let r=0
    if i >? 0 and i <? 4 {r=xs[i]+100//i+100%i}
    if x >? -5.0 and x <? 5.0 {r=int32(x*3.0)}
    return float32(int32(r))"""


def staged(stage, body):
    """A program whose vertex, fragment or compute function runs f, with `body`, on a float."""
    head = f"""$runtime_checks
near=(x:float32):>int32=>{{if x >? -1000.0 and x <? 1000.0 {{return int32(x)}}; return 0}}
f=(x:float32):>float32=>{{
    {body}
}}
"""
    if stage == 'compute':
        return head + """P:type=[o:GpuBuffer<float32>]
k=(id:int64 p:P):>void=>{ if id >=? 0 and id <? 4 and id <? p.o.length {p.o[id]=f(float32(id))} }
run=():>void=>{ let o=gpu_buffer<float32>(4); dispatch(compute(@k) 4 P(o)); printl(cpu(o)) }
"""
    vertex, fragment = ('f(v.pos.x)', 'q.k') if stage == 'vertex' else ('v.pos.x', 'f(q.k)')
    return head + f"""Vert:type=[pos:vec2]
Out:type=[pos:vec4 k:float32]
None_:type=[t:float32]
vs=(v:Vert _u:None_):>Out=>Out(vec4(v.pos.x v.pos.y 0.0 1.0) {vertex})
fs=(q:Out u:None_):>vec4=>vec4({fragment} u.t 0.0 1.0)
run=():>void=>{{ let s=shader(@vs @fs); printl(s.vs.length >? 0) }}
"""


def build(compiler, tmp_path, text):
    source = tmp_path / 'staged.dewy'
    source.write_text(text)
    return subprocess.run([compiler, 'build', source, '-o', tmp_path / 'program'], env=_env(), capture_output=True,
                          text=True, timeout=patience(120))


@pytest.mark.parametrize('stage', ['vertex', 'fragment', 'compute'])
@pytest.mark.parametrize('name', UNPROVEN)
def test_obligations_are_proven_in_every_stage(compiler, tmp_path, name, stage):  # noqa: F811
    """A shader cannot run a check, so `$runtime_checks` puts nothing off in one."""
    body, message = UNPROVEN[name]
    built = build(compiler, tmp_path, staged(stage, body) + 'main=()=>{ run() }\n')
    assert built.returncode != 0 and message in built.stderr, built.stdout + built.stderr
    assert 'a shader cannot run a check' in built.stderr, built.stderr


@pytest.mark.parametrize('stage', ['vertex', 'fragment', 'compute'])
def test_guarded_obligations_build_in_every_stage(compiler, tmp_path, stage):  # noqa: F811
    built = build(compiler, tmp_path, staged(stage, PROVEN) + 'main=()=>{ run() }\n')
    assert built.returncode == 0, built.stdout + built.stderr


@pytest.mark.parametrize('stage', ['vertex', 'fragment', 'compute'])
@pytest.mark.parametrize('name', UNPROVEN_CONVERSIONS)
def test_conversions_are_proven_in_every_stage(compiler, tmp_path, name, stage):  # noqa: F811
    """compiler/float_ops.dewy decides conversions after the facts, by a walk of its own."""
    body, message = UNPROVEN_CONVERSIONS[name]
    text = staged(stage, body) + """twice=(x:float32):>int32=>int32(x*2.0)
main=()=>{ run(); printl(twice(1.5)) }
"""
    built = build(compiler, tmp_path, text)
    assert built.returncode != 0 and message in built.stderr, built.stdout + built.stderr
    assert 'a shader cannot run a check' in built.stderr and '$runtime_assert {' not in built.stderr, built.stderr


def test_cpu_code_beside_gpu_code_keeps_its_checks(compiler, tmp_path):  # noqa: F811
    """Functions before and after a GPU function still put their conversions off to run time."""
    text = 'before=(x:float32):>int32=>int32(x*3e9)\n' + staged('compute', PROVEN).replace('$runtime_checks\n', '')
    text = '$runtime_checks\n' + text + """after=(x:float32):>int32=>int32(x*3e9)
main=()=>{ run(); printl(before(0.5)); printl(after(0.5)); printl(after(2.0)) }
"""
    built = build(compiler, tmp_path, text)
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([tmp_path / 'program'], env=dict(_env(), DEWY_SOFTWARE='1'), capture_output=True, text=True,
                         timeout=patience(60))
    assert ran.stdout.splitlines()[1:] == ['1500000000', '1500000000'] and ran.returncode != 0, ran.stdout + ran.stderr
    assert 'the float is above the int32 range' in ran.stderr, ran.stderr


@pytest.mark.parametrize('target', ['x86_64-linux', 'aarch64-mac', 'wasm32'])
@pytest.mark.parametrize('run', ['kernel', 'compute'])
@pytest.mark.parametrize('name', RECURSIVE)
def test_recursion_is_refused(compiler, tmp_path, name, run, target):  # noqa: F811
    """No shading language has recursion, and drivers crash on it. (WebAssembly builds run compute
    functions on the CPU, where it works.)"""
    if (run, target) == ('compute', 'wasm32'):
        return
    call = {'kernel': 'printl(flatten(cpu(f.(gpu([W(1) W(5)])))))',
            'compute': 'let o=gpu_buffer<W>(8); dispatch(compute(@k) 8 P(o)); printl(cpu(o))'}[run]
    source = tmp_path / 'recursive.dewy'
    source.write_text(f"""W:type=int32<overflow='wrap'>
P:type=[out:GpuBuffer<W>]
{RECURSIVE[name]}
k=(id:int64 u:P):>void=>{{ if id >=? 0 and id <? 8 and id <? u.out.length {{u.out[id]=f(W(5))}} }}
main=()=>{{ {call} }}
""")
    built = subprocess.run([compiler, 'build', source, '--target', target, '-o', tmp_path / 'program'], env=_env(),
                           capture_output=True, text=True, timeout=patience(120))
    assert built.returncode != 0 and 'is recursive' in built.stderr, built.stdout + built.stderr


@pytest.mark.parametrize('name', REFUSED)
def test_what_shader_words_cannot_answer_is_refused(compiler, tmp_path, name):  # noqa: F811
    """Shader words are 32 bits and wrap: a comparison with a larger number, an unsigned number in a
    signed word, arithmetic that may leave its type, and saturating arithmetic gave other answers than the
    CPU."""
    body, message = REFUSED[name]
    source = tmp_path / 'refused.dewy'
    source.write_text(f"""W:type=int32<overflow='wrap'>
U:type=uint32<overflow='wrap'>
S:type=int32<overflow='saturate'>
f=(a:W b:W):>int32=>{{ {body}; return 0 }}
main=()=>{{ printl(flatten(cpu(f.(gpu([W(1) W(2)]) gpu([W(3) W(4)]))))) }}
""")
    built = subprocess.run([compiler, 'build', source, '-o', tmp_path / 'program'], env=_env(), capture_output=True,
                           text=True, timeout=patience(120))
    assert built.returncode != 0 and message in built.stderr, built.stdout + built.stderr


def metal(compiler, tmp_path, source):
    dump = tmp_path / 'metal'
    dump.mkdir()
    built = subprocess.run([compiler, 'build', source, '--target', 'aarch64-mac', '-o', tmp_path / 'program'],
                           env=dict(_env(), DEWY_MSL_DUMP=str(dump)), capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    texts = [path.read_text() for path in dump.glob('*.metal')]
    assert texts
    return texts


def test_metal_text(compiler, tmp_path):  # noqa: F811
    """Metal binds no reference to a vector's component, so it is lent through a variable; a loop's
    condition computes a lent place's index on every turn."""
    source = tmp_path / 'lent.dewy'
    source.write_text('''W:type=int32<overflow='wrap'>
P:type=[out:GpuBuffer<float32>]
raise=(@x:float32):>void=>{x+=1.0}
less=(@x:W):>bool=>{x-=1; return x >? 0}
k=(id:int64 u:P):>void=>{
    if id <? 0 or id >=? u.out.length {return}
    let v=vec3(1.0 2.0 3.0)
    raise(@v.y)
    let xs:array<W length=2>=[W(3) W(4)]
    let i:W=0
    let n:int32=int32(xs[0]%4)
    loop less(@xs[i%2]) { i+=1 }
    loop j in [0..n) { n=0; v.x+=float32(j) }
    u.out[id]=v.x+v.y
}
main=()=>{ let o=gpu_buffer<float32>(1); dispatch(compute(@k) 1 P(o)); printl(cpu(o)) }
''')
    [text] = metal(compiler, tmp_path, source)
    assert not re.search(r'f_raise_\d+\([^;]*l_v_\d+\.y\)', text), text
    assert re.search(r'float v0 = a0\.y;\n    f_raise_\d+\(tx, sl_sg_size, sl_sg_id, v0\);\n    a0\.y = v0;', text), text
    assert re.search(r'while \(f_less_\d+\(tx, sl_sg_size, sl_sg_id, l_xs_\d+\[sl_fmod\(int\(l_i_\d+\)', text), text
    assert re.search(r'for \(int l_j_\d+ = 0, sl_t(\d+) = l_n_\d+; \(l_j_\d+\) < \(sl_t\1\); l_j_\d+\+\+\)', text), text


def test_metal_sign_of_an_integer(compiler, tmp_path):  # noqa: F811
    """Metal's own sign takes only floats: `sign(i) & 1` did not compile there."""
    source = tmp_path / 'sign.dewy'
    source.write_text('''W:type=int32<overflow='wrap'>
f=(a:W):>int32=>sign(int32(a)) and 1
main=()=>{ printl(cpu(f.(gpu([W(1) W(2)])))) }
''')
    [text] = metal(compiler, tmp_path, source)
    assert 'sl_int_sign<int>(' in text and not re.search(r'(?<!\w)sign\(', text), text


@pytest.mark.skipif(not shutil.which('spirv-val'), reason='spirv-val checks the SPIR-V modules')
@pytest.mark.parametrize('case', CASES, ids=lambda p: p.stem)
def test_spirv_is_valid(compiler, tmp_path, case):  # noqa: F811
    built = subprocess.run([compiler, 'build', case, '-o', tmp_path / 'program'],
                           env=dict(_env(), DEWY_SPIRV_DUMP=str(tmp_path)), capture_output=True, text=True,
                           timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    modules = list(tmp_path.glob('*.spv'))
    assert modules
    for module in modules:
        checked = subprocess.run(['spirv-val', '--target-env', 'vulkan1.2', module], capture_output=True, text=True,
                                 timeout=patience(30))
        assert checked.returncode == 0, checked.stdout + checked.stderr
