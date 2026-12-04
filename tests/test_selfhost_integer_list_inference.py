"""Later uses choose a literal binding's integer storage before its first read."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401


@pytest.mark.parametrize(("program", "output"), [
    ("""
        visit = (next:array<array<int64>>) => {
            let frontier = [[0 0]]
            printl(frontier[0][0] is? int64)
            frontier = next
            printl(frontier)
        }
        visit([[6 4]])
    """, "true\n[[6 4]]\n"),
    ("""
        main = () => {
            let frontier = [[0 0]]
            printl(frontier[0][0] is? int64)
            let next:array<array<int64>> = [[7 8]]
            frontier = next
            printl(frontier)
        }
    """, "true\n[[7 8]]\n"),
    ("""
        let frontier = [[0 0]]
        let next:array<array<int32>> = [[7 5]]
        printl(frontier)
        frontier = next
        printl(frontier[0][0] is? int32)
    """, "[[0 0]]\ntrue\n"),
    ("""
        show = (rows:array<array<int64>>) => printl(rows)
        row = ():>array<int32> => {let xs = [-2 3]; xs}
        main = () => {let xs = [[9]]; show(xs); printl(row())}
    """, "[[9]]\n[-2 3]\n"),
    ("""
        width = ((xs:array<int8>) => 'int8') & ((xs:array<int32>) => 'int32')
        main = () => {let xs = [-200 300]; printl(width(xs))}
    """, "int32\n"),
    ("""
        let xs = [1 2]
        show = (values:array<int32>) => printl(values)
        main = () => show(xs)
    """, "[1 2]\n"),
    ("""
        take = <T>(next:array<T>) :> array<T> => {let xs = [1]; xs = next; xs}
        main = () => {
            let narrow:array<int8> = [10]
            let wide:array<int64> = [70000]
            printl(take(narrow))
            printl(take(wide))
        }
    """, "[10]\n[70000]\n"),
    ("""
        go = (ys:array<int64>) => {
            let xs = [0]
            if ys.length >? 0 {
                let xs = [0]
                let small:array<int8> = [4]
                xs = small
                printl(xs)
            }
            xs = ys
            printl(xs)
        }
        go([70000])
    """, "[4]\n[70000]\n"),
    ("""
        kind = ((x:int) => 'int') & ((x:int64) => 'int64')
        main = () => {let xs = [[0 0]]; printl(kind(xs[0][0]))}
    """, "int\n"),
])
def test_literal_element_type(compiler, tmp_path, program, output):
    source = tmp_path / "frontier.dewy"
    source.write_text(program)
    result = subprocess.run([compiler, source], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == output


@pytest.mark.parametrize(("program", "diagnostics"), [
    ("""
        visit = (words:array<int64> shorts:array<int32>) => {
            let xs = [0]
            xs = words
            xs = shorts
        }
        visit([5] [8])
    """, ("incompatible array types", "let xs:array<int64>", "let xs:array<int32>")),
    ("""
        take = ((xs:array<int32>) => printl(xs)) & ((xs:array<int64>) => printl(xs))
        main = () => {let xs = [0]; take(xs)}
    """, ("ambiguous call", "let xs:array<int64>", "let xs:array<int32>")),
    ("""
        visit = (next:array<uint8>) => {let xs = [300]; xs = next; printl(xs)}
        visit([1])
    """, ("300", "uint8")),
    ("""
        visit = (next:array<int64>) => {let xs:array<int> = [0]; xs = next; printl(xs)}
        visit([1])
    """, ("array<int64>", "array<int>")),
    ("""
        visit = (next:array<int64>) => {let xs = [int32(0)]; xs = next; printl(xs)}
        visit([1])
    """, ("array<int32>", "array<int64>")),
])
def test_incompatible_element_types(compiler, tmp_path, program, diagnostics):
    source = tmp_path / "incompatible.dewy"
    source.write_text(program)
    result = subprocess.run([compiler, "check", source], capture_output=True, text=True)
    assert result.returncode != 0
    for diagnostic in diagnostics:
        assert diagnostic in result.stderr
