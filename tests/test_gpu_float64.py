"""float64 on the GPU (tests/cases/gpu_float64): real f64 in SPIR-V compute functions and GPU array kernels
(compiler/spirv_stmts.dewy, spirv_ops.dewy, gpu_type_checks.dewy), the CPU's answers to the bit on every
driver, and the CPU fallback where a device has no float64 or flushes subnormals (lib/game/gpubuffer.jo,
__gb_gpu_runs; lib/game/gpuarray.jo, __gpu_kernel_runs), on OpenGL (compiler/glsl_stmts.dewy, glsl_kernel;
glsl_ops.dewy) and on Metal (compiler/msl_stmts.dewy, msl_compute, msl_kernel). Graphics shaders reject the
float64 a program declares (glsl_ops.dewy, gl_f64_declared; intrinsic_expressions.dewy, gpu_graphics_f64)."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support import Scripts, compiler  # noqa: F401
from tools.cores import on_cores
from tools.headless import headless
from tests.waiting import patience

CASES = Path(__file__).parent / 'cases' / 'gpu_float64'
LAVAPIPE = Path('/usr/share/vulkan/icd.d/lvp_icd.x86_64.json')


def _env():
    env = {k: v for k, v in os.environ.items() if not k.startswith('DEWY_')}
    headless(env)
    env.update(LP_NUM_THREADS='1', DEWY_VK_PIPELINE_CACHE='0')
    return env


def _profiles():
    profiles = [{}, {'DEWY_VK_NO_FLOAT64': '1'}, {'DEWY_NO_GPU': '1'}, {'DEWY_SOFTWARE': '1'}]
    if LAVAPIPE.exists():
        profiles.append({'VK_DRIVER_FILES': str(LAVAPIPE), 'VK_ICD_FILENAMES': str(LAVAPIPE)})
    return profiles


@pytest.mark.xdist_group(name='gpu')
@pytest.mark.parametrize('target', ['native', 'wasm'])
def test_gpu_float64_cases(compiler, tmp_path, target):
    env = _env()
    profiles = _profiles()
    if target == 'wasm':
        if not shutil.which('node'):
            pytest.skip('Node is needed for wasm CPU fallback')
        profiles = [{'DEWY_SOFTWARE': '1'}]
    sources = sorted(CASES.glob('*.dewy'))
    assert len(sources) >= 6
    for source in sources:
        binary = tmp_path / source.stem
        flags = ['--target', 'wasm32'] if target == 'wasm' else []
        built = subprocess.run([compiler, 'build', source, '-o', binary, *flags],
                               env=env, capture_output=True, text=True, timeout=patience(120))
        if source.with_suffix('.err').exists():
            if target == 'wasm' and source.read_text().startswith('# modes: native'):
                # (the web has no compute programs: there it runs on the CPU, in float64)
                assert built.returncode == 0, built.stderr
                continue
            assert built.returncode != 0, source.name
            assert source.with_suffix('.err').read_text().strip() in built.stderr, built.stderr
            continue
        assert built.returncode == 0, f'{source.name}\n{built.stdout}{built.stderr}'
        command = [binary]
        if target == 'wasm':
            scripts = Scripts()
            scripts.feed(binary.with_suffix('.html').read_text())
            runner = binary.with_suffix('.cjs')
            runner.write_text("const dewyFs = require('node:fs');\nconst dewyArgs = process.argv.slice(1);\n"
                              + '\n'.join(scripts.parts))
            command = ['node', runner]
        expected = source.with_suffix('.out').read_text()
        assert 'as on the CPU: true' in expected
        for profile in profiles:
            ran = subprocess.run(on_cores(command, 1), env=dict(env, **profile), capture_output=True, text=True,
                                 timeout=patience(60))
            assert ran.returncode == 0 and ran.stdout == expected, f'{source.name} {profile}\n{ran.stdout}{ran.stderr}'


def _capabilities(module: bytes) -> list[int]:
    words = [int.from_bytes(module[i:i + 4], 'little') for i in range(0, len(module) - 3, 4)]
    assert words[0] == 0x07230203
    caps, i = [], 5
    while i + 1 < len(words) and words[i] == 0x00020011:
        caps.append(words[i + 1])
        i += 2
    return caps


def test_float64_spirv_is_f64(compiler, tmp_path):
    """The compute function's module computes in f64 (capability Float64, OpTypeFloat 64), never through
    float32; a float32-only one asks for no float64."""
    dump = tmp_path / 'spv'
    dump.mkdir()
    built = subprocess.run([compiler, 'build', CASES / 'mixed_widths.dewy', '-o', tmp_path / 'bin'],
                           env=dict(_env(), DEWY_SPIRV_DUMP=str(dump)), capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stderr
    modules = sorted(dump.glob('*.comp.spv'))
    with_f64 = [m for m in modules if 10 in _capabilities(m.read_bytes())]
    without = [m for m in modules if 10 not in _capabilities(m.read_bytes())]
    # (k and the library's subnormal probe; `twice` is float32 only)
    assert len(with_f64) == 2 and len(without) == 1, modules
    for m in with_f64:
        # OpTypeFloat 64: (3 << 16) | 22, id, 64
        words = [int.from_bytes(m.read_bytes()[i:i + 4], 'little') for i in range(0, m.stat().st_size, 4)]
        assert any(words[i] == (3 << 16) | 22 and words[i + 2] == 64 for i in range(len(words) - 2))
    if shutil.which('spirv-val'):
        for m in modules:
            val = subprocess.run(['spirv-val', '--target-env', 'vulkan1.3', m], capture_output=True, text=True)
            assert val.returncode == 0, f'{m.name}\n{val.stdout}{val.stderr}'


def test_float64_metal_runs_on_cpu(compiler, tmp_path):
    """Metal has no float64: a compute function that computes in one gets no Metal program (it runs on the
    CPU), and a float32 one still does."""
    dump = tmp_path / 'msl'
    dump.mkdir()
    built = subprocess.run([compiler, 'build', '--target', 'aarch64-mac', CASES / 'mixed_widths.dewy',
                            '-o', tmp_path / 'bin'],
                           env=dict(_env(), DEWY_MSL_DUMP=str(dump)), capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stderr
    metal = sorted(dump.glob('*.comp.metal'))
    assert len(metal) == 1 and 'double' not in metal[0].read_text(), metal
    bad = subprocess.run([compiler, 'build', '--target', 'aarch64-mac', CASES / 'exp_bad.dewy', '-o', tmp_path / 'bad'],
                         env=_env(), capture_output=True, text=True, timeout=patience(120))
    assert bad.returncode != 0 and (CASES / 'exp_bad.err').read_text().strip() in bad.stderr, bad.stderr


def test_float64_kernel_programs(compiler, tmp_path):
    """(compiler/dotted_checks.dewy) A GPU array kernel that computes in float64 is a real f64 SPIR-V module with a float64 number passed
    whole (array_function), and one that needs exp or sin of a float64 has no program: it runs on the CPU
    (array_math). Neither has an OpenGL program."""
    for case, real in (('array_function', True), ('array_math', False)):
        dump = tmp_path / case
        dump.mkdir()
        built = subprocess.run([compiler, 'build', CASES / f'{case}.dewy', '-o', tmp_path / f'{case}.bin'],
                               env=dict(_env(), DEWY_SPIRV_DUMP=str(dump)), capture_output=True, text=True,
                               timeout=patience(120))
        assert built.returncode == 0, built.stderr
        modules = [m.read_bytes() for m in sorted(dump.glob('*.comp.spv'))]
        user = [m for m in modules if m and 10 in _capabilities(m)]
        if real:
            # (the user's kernels, and the library's subnormal probes)
            assert len(user) >= 3, len(user)
        else:
            assert any(len(m) == 0 for m in modules), [len(m) for m in modules]
