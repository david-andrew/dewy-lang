"""A float32's math is a float32, as its arithmetic is (lib/core/math.jo's float32 forms; the angle forms
through compiler/unit_ops.dewy, their ranges through compiler/float_ops.dewy), and an integer's or a
float64's stays a float64. Shaders compute the float32 forms with the GPU's functions
(compiler/glsl.dewy sl_turns_fns and sl_aturns_fns, in spirv_stmts.dewy, glsl_stmts.dewy and msl_stmts.dewy),
so trigonometry in a GPU array function or a graphics shader needs no float64 (glsl_ops.dewy, gl_f64)."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tools.headless import headless
from tests.waiting import patience

FLOAT32 = ['sin(x * rad)', 'cos(x * turn)', 'tan(x * rad)', 'asin(x)', 'acos(x)', 'atan(x)', 'atan2(x x)',
           'hypot(x x)', 'sqrt(x)', 'exp(x)', 'log(x)', 'log2(x)', 'log10(x)', 'pow(x x)', 'x ^ x', 'floor(x)',
           'ceil(x)', 'round(x)', 'trunc(x)', 'fract(x)', 'sign(x)', 'tanh(x)', 'abs(x)', 'hypot(x*m x*m)',
           'atan2(x*m x*m)']
FLOAT64 = ['sin(1 * rad)', 'sin(y * rad)', 'asin(1)', 'asin(y)', 'atan2(1.0 2.0)', 'hypot(3 4)', 'hypot(y y)',
           'sqrt(2)', 'exp(1)', 'floor(y)', 'log2(8)', 'hypot(3.0m 4.0m)']


def _env():
    env = {k: v for k, v in os.environ.items() if not k.startswith('DEWY_')}
    headless(env)
    return env


def _found(compiler, tmp_path, expr):
    src = tmp_path / 'width.dewy'
    src.write_text('from units import rad, turn, m\nmain=()=>{\n    let x:float32 = 0.5\n    let y:float64 = 0.5\n'
                   f'    let r = {expr}\n    let s:string = r\n    printl(s)\n}}\n')
    checked = subprocess.run([compiler, 'check', src], env=_env(), capture_output=True, text=True, timeout=patience(60))
    match = re.search(r'found (float32|float64)( \* \w+)?', checked.stderr)
    assert match, f'{expr}\n{checked.stderr}'
    return match[1]


def test_float32_math_is_float32(compiler, tmp_path):
    for expr in FLOAT32:
        assert _found(compiler, tmp_path, expr) == 'float32', expr
    for expr in FLOAT64:
        assert _found(compiler, tmp_path, expr) == 'float64', expr


def _float64_modules(compiler, tmp_path, source):
    dump = tmp_path / source.stem
    dump.mkdir()
    built = subprocess.run([compiler, 'build', source, '-o', dump / 'bin'],
                           env=dict(_env(), DEWY_SPIRV_DUMP=str(dump)), capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stderr
    out = []
    for m in sorted(dump.glob('*.spv')):
        data = m.read_bytes()
        words = [int.from_bytes(data[i:i + 4], 'little') for i in range(0, len(data) - 3, 4)]
        caps, i = [], 5
        while i + 1 < len(words) and words[i] == 0x00020011:
            caps.append(words[i + 1])
            i += 2
        out.append((m.name, len(data), 10 in caps))
    return out


def test_gpu_trig_is_float32(compiler, tmp_path):
    """terrain_array's function (sin and cos of float32 angles) is a float32 GPU program again, and
    hypot over float32 GPU arrays is the GPU's float32 hypot (sv_hypot), not a CPU fallback; dunes' graphics
    shaders (trigonometry of float32 values) build with no float64 in them."""
    terrain = _float64_modules(compiler, tmp_path, ROOT / 'examples/terrain_array.dewy')
    assert terrain[0][1] > 0 and not terrain[0][2], terrain
    hyp = _float64_modules(compiler, tmp_path, ROOT / 'tests/cases/gpu_upload_shape/float_hypot_special.dewy')
    assert hyp[0][1] > 0 and not hyp[0][2], hyp
    dunes = _float64_modules(compiler, tmp_path, ROOT / 'examples/dunes.dewy')
    assert dunes and not any(f64 for _, _, f64 in dunes), dunes
    if shutil.which('spirv-val'):
        for m in sorted(tmp_path.glob('*/*.spv')):
            if m.stat().st_size:
                val = subprocess.run(['spirv-val', '--target-env', 'vulkan1.3', m], capture_output=True, text=True)
                assert val.returncode == 0, f'{m}\n{val.stdout}{val.stderr}'
