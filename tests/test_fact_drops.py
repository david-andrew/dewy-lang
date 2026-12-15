"""`--internal-fact-drops=DIR` (fact_drops.dewy) counts the relation rows facts_lengths and
facts_pushes decline to keep: none for a table under the row cap, some past it."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def table(columns: int) -> str:
    names = [f'c{i}' for i in range(columns)]
    fields = ' '.join(f'{n}:array<int64>' for n in names)
    guards = '\n'.join(f'    if t.{n}.length not=? t.rows return -1' for n in names)
    reads = ' + '.join(f't.{n}[r]' for n in names)
    return (f'Table:type = [rows:int64 {fields}]\n'
            f'total = (t:Table):>int => {{\n{guards}\n    let s:int = 0\n'
            f'    loop r in [0..t.rows) {{ s += {reads} }}\n    s\n}}\n'
            'printl"{total(Table[0 ' + ' '.join('[]' for _ in names) + '])}"\n')


def drops(compiler, tmp_path, columns: int) -> tuple[int, int, int]:
    src = tmp_path / f'table{columns}.dewy'
    src.write_text(table(columns))
    out = tmp_path / f'drops{columns}'
    out.mkdir()
    res = subprocess.run([compiler, f'--internal-fact-drops={out}', 'check', str(src)],
                         capture_output=True, text=True, timeout=patience(120))
    value, total, _limit, program = (out / "drops.txt").read_text().split()
    assert program == str(src)
    return int(value), int(total), res.returncode


def test_fact_drops_counts_rows_past_the_cap(compiler, tmp_path):  # noqa: F811
    assert drops(compiler, tmp_path, 12) == (0, 0, 0)
    value, total, code = drops(compiler, tmp_path, 20)
    assert value > 0 and total == 0
    assert code != 0


def cursors(count: int) -> str:
    arrays = ' '.join(f'x{i}:array<int64>' for i in range(count))
    guard = ' or '.join(f'x{i}.length <? n' for i in range(count))
    lets = '\n'.join(f'    let i{i}:int64 = 0' for i in range(count))
    steps = '\n'.join(f'        i{i} += 1' for i in range(count))
    reads = ' + '.join(f'(x{i}[i{i}] % 8)' for i in range(count))
    return (f'walk = ({arrays} n:int64<(>=? 0)>):>int64 => {{\n    if {guard} return -1\n{lets}\n'
            f'    let s:int64 = 0\n    loop i0 <? n {{\n        s = {reads}\n{steps}\n    }}\n    s\n}}\n')


def test_fact_drops_counts_loops_past_their_limits(compiler, tmp_path):  # noqa: F811
    counts = {}
    for count in (10, 20):
        src = tmp_path / f'cursors{count}.dewy'
        src.write_text(cursors(count))
        out = tmp_path / f'limit{count}'
        out.mkdir()
        subprocess.run([compiler, f'--internal-fact-drops={out}', 'check', str(src)],
                       capture_output=True, text=True, timeout=patience(120))
        counts[count] = int((out / 'drops.txt').read_text().split()[2])
    assert counts[10] == 0 and counts[20] > 0
