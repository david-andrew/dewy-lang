"""Pin binary-heap release instruction count for unannotated proven-range int bindings."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parent.parent
COUNTER_SRC = ROOT / 'tools' / 'compiler' / 'count_instructions.c'

HEAP_TEMPLATE = """\
BinaryHeap:type = <T>[
    items:array<T> = []
    push = (value:T):>void => {
        items.push(value)
        let i__PUSH_T__ = items.length - 1
        loop i >? 0 {
            let p__PUSH_T__ = (i - 1) // 2
            if items[i] <? items[p] {
                let tmp = items[i]
                items[i] = items[p]
                items[p] = tmp
                i = p
            } else {
                break
            }
        }
    }
    pop = ():>T? => {
        if items.length =? 0 return none
        let top = items[0]
        let last = items.pop
        if items.length >? 0 {
            items[0] = last
            let i__POP_I_T__ = 0
            loop true {
                let left__POP_T__ = 2 * i + 1
                if left >=? items.length break
                let right__POP_T__ = left + 1
                let best__POP_T__ = left
                if right <? items.length and items[right] <? items[left] {
                    best = right
                }
                if items[best] <? items[i] {
                    let tmp = items[i]
                    items[i] = items[best]
                    items[best] = tmp
                    i = best
                } else {
                    break
                }
            }
        }
        return top
    }
]
main = ():>void => {
    let h = BinaryHeap<int64>[]
    let seed:uint64<overflow='wrap'> = 123456789
    const N:int64 = 100000
    loop _ in [0..N) {
        seed = seed * 6364136223846793005 + 1442695040888963407
        let v:int64 = int64((seed >> 33) and 0x7fffffff)
        h.push(v)
    }
    let checksum:uint64<overflow='wrap'> = 0
    let idx:int64 = 1
    loop true {
        let v = h.pop
        if v is? none break
        checksum = checksum * 131 + uint64<overflow='wrap'>(v) + uint64<overflow='wrap'>(idx)
        idx += 1
    }
    printl("heap checksum={checksum} count={idx - 1}")
}
"""


def _render(push_t, pop_i_t, pop_t):
    return (
        HEAP_TEMPLATE
        .replace('__PUSH_T__', push_t)
        .replace('__POP_I_T__', pop_i_t)
        .replace('__POP_T__', pop_t)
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


def test_binary_heap_unannotated_int_near_int64(compiler, tmp_path):
    variants = {
        'all_int64': _render(':int64', ':int64', ':int64'),
        'direct': _render('', ':int64', ''),
        'all_int': _render('', '', ''),
    }
    bins = {name: _build_release(compiler, tmp_path, name, src) for name, src in variants.items()}
    outputs = {}
    for name, exe in bins.items():
        r = subprocess.run([str(exe)], capture_output=True, text=True, timeout=patience(30))
        assert r.returncode == 0, f'{name} failed: {r.stderr}'
        outputs[name] = r.stdout.strip()
    expected = 'heap checksum=10656328280671233571 count=100000'
    assert outputs['all_int64'] == expected
    assert outputs['direct'] == expected
    assert outputs['all_int'] == expected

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
    i64_inst, _ = _count_instructions(counter, bins['all_int64'])
    if i64_inst is None:
        pytest.skip('perf_event_open instruction counter unavailable on this host')
    for name in ('direct', 'all_int'):
        inst, _ = _count_instructions(counter, bins[name])
        assert inst is not None, f'could not read instruction count for {name}'
        # Previously 2.29x (direct: 90.3M) and 5.12x (all_int: 202.2M) vs 39.5M all_int64.
        assert inst <= i64_inst * 1.10, (
            f'{name} retired {inst:,} instructions vs all_int64 {i64_inst:,} '
            f'({inst / i64_inst:.2f}x; expected <= 1.10x)'
        )
