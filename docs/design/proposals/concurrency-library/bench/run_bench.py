#!/usr/bin/env python3
"""Run Q1 read-heavy cache benchmarks on redfox: 1t instruction counts + 4c wall times."""
import json
import socket
import statistics
import subprocess
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
COUNTER = BASE.parent / "count-instructions"
HOST = socket.gethostname()

VARIANTS = [
    ("b1_mutex", "Mutex<CacheState> (hold lock)"),
    ("b2_cow", "Mutex + COW snapshot copy"),
    ("b3_ver_local", "Atomic ver + local snapshot"),
    ("b4_owner", "Channel-fed owner task"),
    ("b5_rwlock", "Single-word RwLock (proto)"),
    ("b6_rwlock_striped", "Reader-striped RwLock (proto)"),
]

def run_insn(binary: Path, mode: str):
    p = subprocess.run([str(COUNTER), str(binary), mode], capture_output=True, text=True, timeout=60, check=True)
    line = p.stderr.strip().splitlines()[-1]
    data = json.loads(line)
    assert data["enabled_ns"] == data["running_ns"], f"multiplexed: {data}"
    return data["instructions"], p.stdout.strip()

def run_wall(binary: Path, mode: str, reps: int = 5):
    # 1 warmup
    w = subprocess.run([str(binary), mode], capture_output=True, text=True, timeout=60, check=True)
    times = []
    for _ in range(reps):
        t0 = time.perf_counter()
        p = subprocess.run([str(binary), mode], capture_output=True, text=True, timeout=60, check=True)
        dt = (time.perf_counter() - t0) * 1000.0
        times.append(dt)
    return statistics.median(times), min(times), max(times), w.stdout.strip()

print(f"Host: {HOST}")
print("\n=== Single-threaded user-space instructions (release builds, exact perf_event) ===")
for mode in ["1t_short", "1t_med"]:
    print(f"\n-- {mode} --")
    base_insns = None
    for name, label in VARIANTS:
        insns, out = run_insn(BASE / name, mode)
        if base_insns is None:
            base_insns = insns
        ratio = insns / base_insns
        print(f"  {label:32s}: {insns:14,d} insns ({ratio:5.2f}x vs Mutex)  [{out}]")

print("\n=== 4-core wall time (release builds, median of 5 runs after 1 warmup, ms) ===")
for mode in ["4c_short", "4c_med", "4c_inc"]:
    print(f"\n-- {mode} --")
    base_ms = None
    for name, label in VARIANTS:
        if mode == "4c_inc" and name == "b4_owner":
            continue
        med, lo, hi, out = run_wall(BASE / name, mode, reps=5)
        if base_ms is None:
            base_ms = med
        speedup = base_ms / med
        print(f"  {label:32s}: {med:8.2f} ms (min {lo:6.2f}, max {hi:6.2f}) | {speedup:5.2f}x vs Mutex  [{out}]")
