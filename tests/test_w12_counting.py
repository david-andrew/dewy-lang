"""W12 counting facts: iteration-bounded counters, bounded-step accumulators,
nested constant pushes, text-loop counters, progress axiom on proven-bounded
steps (with `$no_assumed_bounds` opt-out), and relational struct-field counters.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def _run_dewy(compiler, tmp_path: Path, name: str, source: str, *, check_only: bool = False):
    src = tmp_path / f"{name}.dewy"
    src.write_text(source, encoding="utf-8")
    if check_only:
        return subprocess.run(
            [compiler, "check", str(src)],
            text=True,
            capture_output=True,
            timeout=patience(60),
        )
    out = tmp_path / name
    built = subprocess.run(
        [compiler, "build", str(src), "-o", str(out)],
        text=True,
        capture_output=True,
        timeout=patience(60),
    )
    if built.returncode != 0:
        return built
    return subprocess.run(
        [str(out)],
        text=True,
        capture_output=True,
        timeout=patience(30),
    )


def test_w12_counter_le_iterations_collection_and_range(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "counter_le_iter",
        """\
count_hashes = (lines:array<string>):>int => {
    let n:int64 = 0
    loop l in lines if l.startswith('#') n += 1
    let hist:array<int> = fill(0 lines.length + 1)
    hist[n] += 1
    hist[n]
}
count_range = (m:int64<m => 0 <=? m and m <=? 1000>):>int => {
    let k:int64 = 0
    loop i in [0..m) if i % 2 =? 0 k += 1
    let hist:array<int> = fill(0 m + 1)
    hist[k] += 1
    hist[k]
}
main = () => printl("{count_hashes(['#a' 'b' '#c'])} {count_range(5)}")
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "1 1"

    # Incrementing by 2 per iteration must NOT prove n <=? lines.length.
    bad = _run_dewy(
        compiler,
        tmp_path,
        "counter_step2_bad",
        """\
bad = (lines:array<string>):>int => {
    let n:int64 = 0
    loop l in lines if l.startswith('#') n += 2
    let hist:array<int> = fill(0 lines.length + 1)
    hist[n]
}
main = () => { let f = @bad; printl(f(['#a'])) }
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert "cannot prove index is in bounds" in bad.stderr, bad.stderr


def test_w12_counter_into_int64_text_loops(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "text_counter",
        """\
Tok:type = [text:string pos:int64]
scan = (s:string):>int64 => {
    let toks:array<Tok> = []
    let i = 0
    loop ch in s {
        toks.push(Tok[ch i])
        i += 1
    }
    let total:int64 = i
    toks.length + total
}
main = () => {
    let toks:array<Tok> = []
    let i = 0
    loop ch in "hello world" {
        toks.push(Tok[ch i])
        i += 1
    }
    printl("{toks.length} {scan('abc')}")
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "11 6"


def test_w12_bounded_step_accumulator(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "bounded_acc",
        """\
measure = (data:array<uint8 length=4> count:uint16):>int64 => {
    let at = 0
    loop i in [0..(count as int64)) {
        at += 9 + (data[0] as int64)
    }
    let pos:int64 = at
    pos
}
main = () => printl(measure([3 1 2 3] 2))
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "24"

    # Unbounded int step must still fail int64 narrowing.
    bad = _run_dewy(
        compiler,
        tmp_path,
        "unbounded_acc_bad",
        """\
measure = (count:uint16 step:int):>int64 => {
    let at = 0
    loop i in [0..(count as int64)) {
        at += step
    }
    let pos:int64 = at
    pos
}
main = () => { let f = @measure; printl(f(2 5)) }
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert "cannot prove" in bad.stderr, bad.stderr


def test_w12_nested_constant_pushes(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "nested_const_push",
        """\
Key:type = array<uint8 length=8>
pack = ():>Key => {
    let out:array<uint8> = []
    loop row in [0..2) loop i in [0..2) {
        out.push(1)
        out.push(2)
    }
    out
}
main = () => {
    let k = pack()
    printl("{k.length} {k[0]} {k[7]}")
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "8 1 2"

    # Wrong fixed length must still be rejected.
    bad = _run_dewy(
        compiler,
        tmp_path,
        "nested_const_push_bad",
        """\
Key:type = array<uint8 length=9>
pack = ():>Key => {
    let out:array<uint8> = []
    loop row in [0..2) loop i in [0..2) {
        out.push(1)
        out.push(2)
    }
    out
}
main = () => printl(pack())
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert "9 elements" in bad.stderr, bad.stderr


def test_w12_progress_axiom_length_and_bounded_steps(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "progress_length",
        """\
sum_lens = (lines:array<string>):>int64 => {
    let total:int64 = 0
    loop l in lines total += l.length
    total
}
sum_guarded = (xs:array<int>):>int64 => {
    let total:int64 = 0
    loop x in xs {
        if 0 <=? x and x <=? 1000 {
            total += x
        }
    }
    total
}
main = () => printl("{sum_lens(['ab' 'cde'])} {sum_guarded([10 20 5000])}")
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "5 30"

    # `$no_assumed_bounds` must disable the progress axiom for both string length and guarded steps.
    no_bounds = _run_dewy(
        compiler,
        tmp_path,
        "progress_no_assumed",
        """\
$no_assumed_bounds
sum_lens = (lines:array<string>):>int64 => {
    let total:int64 = 0
    loop l in lines total += l.length
    total
}
main = () => printl(sum_lens(['ab']))
""",
        check_only=True,
    )
    assert no_bounds.returncode != 0
    assert "fits in int64:" in no_bounds.stderr, no_bounds.stderr

    # Narrow 32-bit counter gets no progress axiom.
    narrow = _run_dewy(
        compiler,
        tmp_path,
        "progress_narrow_bad",
        """\
sum_lens = (lines:array<string>):>int32 => {
    let total:int32 = 0
    loop l in lines total += l.length
    total
}
main = () => printl(sum_lens(['ab']))
""",
        check_only=True,
    )
    assert narrow.returncode != 0
    assert "cannot prove" in narrow.stderr, narrow.stderr


def test_w12_relational_counter_struct_field(compiler, tmp_path: Path):
    r = _run_dewy(
        compiler,
        tmp_path,
        "rel_counter",
        """\
Log:type = [rejected:int64<c => 0 <=? c and c <=? 100>]
main = () => {
    let log = Log[0]
    let lines = 0
    loop lines <? 100 {
        lines += 1
        if lines % 3 =? 0 log.rejected += 1
    }
    printl(log.rejected)
}
""",
    )
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "33"

    # Off-by-one loop bound (<=? 100 allows 101 iterations) must still reject.
    bad = _run_dewy(
        compiler,
        tmp_path,
        "rel_counter_bad",
        """\
Log:type = [rejected:int64<c => 0 <=? c and c <=? 100>]
main = () => {
    let log = Log[0]
    let lines = 0
    loop lines <=? 100 {
        lines += 1
        if lines % 3 =? 0 log.rejected += 1
    }
    printl(log.rejected)
}
""",
        check_only=True,
    )
    assert bad.returncode != 0
    assert "cannot prove refinement" in bad.stderr, bad.stderr
