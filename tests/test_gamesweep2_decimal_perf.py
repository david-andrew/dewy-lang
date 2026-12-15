"""Pin 06_particles release instruction count for unannotated decimal constants."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parent.parent
COUNTER_SRC = ROOT / 'tools' / 'compiler' / 'count_instructions.c'

PARTICLES_TEMPLATE = """\
to_i = (x:float64):>int => if is_finite(x) { int(x) } else { 0 }
Particle:type = [x:float64 y:float64 vx:float64 vy:float64 life:float64 size:float64]
__TOP__
main = ():>void => {
    let particles:array<Particle> = []
    let r = rng(424242)
__DECLS__
    let spawned = 0
    let expired = 0

    loop frame in [0..400) {
        loop k in [0..12) {
            let vx = (r.next_float - 0.5) * 14.0
            let vy = -4.0 - r.next_float * 10.0
            let life = 0.4 + r.next_float * 1.2
            let size = 1.0 + r.next_float * 3.0
            particles.push(Particle[x=0.0 y=0.0 vx=vx vy=vy life=life size=size])
            spawned += 1
        }

        let i = 0
        loop i <? particles.length {
            let p = particles[i]
            p.life -= __DT__
            if p.life <=? 0.0 {
                let last = particles.length - 1
                if i <? last {
                    particles[i] = particles[last]
                }
                particles.pop();
                expired += 1
            } else {
                p.vy += __G__ * __DT__
                p.vx *= __DRAG__
                p.vy *= __DRAG__
                p.x += p.vx * __DT__
                p.y += p.vy * __DT__
                p.size *= 0.996
                particles[i] = p
                i += 1
            }
        }
    }

    let checksum = 0
    loop p in particles {
        checksum += to_i(round(p.x * 100.0)) * 3 + to_i(round(p.y * 100.0)) * 7 + to_i(round(p.life * 1000.0))
    }
    printl("{spawned} {expired} {particles.length} {checksum}")
}
"""


def _render(top, decls, dt, g, drag):
    return (
        PARTICLES_TEMPLATE
        .replace('__TOP__', top)
        .replace('__DECLS__', decls)
        .replace('__DT__', dt)
        .replace('__G__', g)
        .replace('__DRAG__', drag)
    )


def _build_release(compiler, tmp_path, name, source):
    src = tmp_path / f'{name}.dewy'
    exe = tmp_path / name
    src.write_text(source)
    r = subprocess.run([str(compiler), 'build', '--release', str(src), '-o', str(exe)],
                       capture_output=True, text=True, timeout=patience(60))
    assert r.returncode == 0, f'{name} build failed:\n{r.stdout}\n{r.stderr}'
    return exe


def _count_instructions(counter, exe):
    for _ in range(3):
        r = subprocess.run([str(counter), str(exe)], capture_output=True, text=True, timeout=patience(30))
        if r.returncode != 0:
            return None, r.stdout
        lines = [line for line in r.stderr.splitlines() if line.strip()]
        if not lines:
            return None, r.stdout
        try:
            data = json.loads(lines[-1])
        except json.JSONDecodeError:
            return None, r.stdout
        if data.get('enabled_ns') == data.get('running_ns') and data.get('instructions', 0) > 0:
            return int(data['instructions']), r.stdout
    return None, ''


def test_particles_decimal_consts_near_float64(compiler, tmp_path):
    variants = {
        'f64': _render(
            '',
            '    let dt:float64 = 0.016\n    let gravity:float64 = 9.8\n    let drag:float64 = 0.985',
            'dt', 'gravity', 'drag',
        ),
        'local_let': _render(
            '',
            '    let dt = 0.016\n    let gravity = 9.8\n    let drag = 0.985',
            'dt', 'gravity', 'drag',
        ),
        'module_let': _render(
            'let G_DT = 0.016\nlet G_GRAVITY = 9.8\nlet G_DRAG = 0.985\n',
            '',
            'G_DT', 'G_GRAVITY', 'G_DRAG',
        ),
        'record_default': _render(
            'Cfg:type = [dt = 0.016 gravity = 9.8 drag = 0.985]\n',
            '    let cfg = Cfg[]',
            'cfg.dt', 'cfg.gravity', 'cfg.drag',
        ),
    }
    bins = {name: _build_release(compiler, tmp_path, name, src) for name, src in variants.items()}
    outputs = {}
    for name, exe in bins.items():
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
        assert r.returncode == 0, f'{name} failed: {r.stderr}'
        outputs[name] = r.stdout.strip()
    assert outputs['local_let'] == outputs['f64'] == '4800 4057 743 -570738'
    assert outputs['module_let'] == outputs['f64']
    assert outputs['record_default'] == outputs['f64']

    if sys.platform != 'linux' or not COUNTER_SRC.exists():
        return
    cc = shutil.which('cc') or shutil.which('gcc') or shutil.which('clang')
    if not cc:
        return
    counter = tmp_path / 'count-instructions'
    built = subprocess.run([cc, '-O2', str(COUNTER_SRC), '-o', str(counter)],
                           capture_output=True, text=True, timeout=patience(30))
    if built.returncode != 0:
        return
    f64_inst, _ = _count_instructions(counter, bins['f64'])
    if f64_inst is None:
        pytest.skip('perf_event_open instruction counter unavailable on this host')
    for name in ('local_let', 'module_let', 'record_default'):
        inst, _ = _count_instructions(counter, bins[name])
        assert inst is not None, f'could not read instruction count for {name}'
        # Previously 25.4x (385.2M vs 15.16M); pin within 15% of explicit :float64.
        assert inst <= f64_inst * 1.15, (
            f'{name} retired {inst:,} instructions vs float64 {f64_inst:,} '
            f'({inst / f64_inst:.2f}x; expected <= 1.15x)'
        )


def test_loop_growth_warning_kept_with_const_decimal_rate(compiler, tmp_path):
    src = tmp_path / 'growth.dewy'
    exe = tmp_path / 'growth'
    src.write_text(
        'grow = (n:int64):>rational => {\n'
        '    let rate = 1.05\n'
        '    let balance = 100.0\n'
        '    loop i in [0..n) { balance *= rate }\n'
        '    balance\n'
        '}\n'
        'main = ():>void => { printl(grow(3)) }\n'
    )
    r = subprocess.run([str(compiler), 'build', str(src), '-o', str(exe)],
                       capture_output=True, text=True, timeout=patience(60))
    assert r.returncode == 0, r.stdout + r.stderr
    assert 'this exact value grows each iteration' in (r.stdout + r.stderr)
    out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
    assert out.returncode == 0
    assert out.stdout.strip() == '115.7625'
