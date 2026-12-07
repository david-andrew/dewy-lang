"""Number-adjacent unit names resolving to non-unit locals emit a warning."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401


def _build(compiler, tmp_path: Path, name: str, source: str) -> subprocess.CompletedProcess[str]:
    src = tmp_path / name
    out = tmp_path / (name + '.bin')
    src.write_text(source, encoding='utf-8')
    return subprocess.run(
        [str(compiler), 'build', str(src), '-o', str(out)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_unit_shadow_warnings_by_role_and_unit(compiler, tmp_path):
    source = (
        'from units import (m)\n'
        'from_param = (s: int) => printl(0s)\n'
        'main = () => {\n'
        '    loop s in [1 2] {\n'
        '        printl(0s)\n'
        '    }\n'
        '    loop s in [0..2) {\n'
        '        printl(0.5s)\n'
        '    }\n'
        '    let m = 3\n'
        '    printl(5m)\n'
        '    let ms = 4\n'
        '    printl(1ms)\n'
        '    from_param(7)\n'
        '}\n'
    )
    res = _build(compiler, tmp_path, 'warn_roles.dewy', source)
    assert res.returncode == 0, res.stderr
    assert '`s` here is your loop variable, not seconds; rename it' in res.stderr, res.stderr
    assert '`s` here is your parameter, not seconds; rename it' in res.stderr, res.stderr
    assert '`m` here is your local variable, not metres; rename it' in res.stderr, res.stderr
    assert '`ms` here is your local variable, not milliseconds; rename it' in res.stderr, res.stderr


def test_ordinary_uses_and_unit_locals_do_not_warn(compiler, tmp_path):
    source = (
        'from units import (m)\n'
        'f = (s: int) => {\n'
        '    printl(2 * s)\n'
        '    printl(s + 1)\n'
        '}\n'
        'main = () => {\n'
        '    loop s in [1 2] {\n'
        '        printl(s)\n'
        '        printl(2 * s)\n'
        '    }\n'
        '    let m = 3\n'
        '    printl(m)\n'
        '    printl(2 * m)\n'
        '    printl(m + 1)\n'
        '    let s = 1s\n'
        '    printl(5s)\n'
        '    f(4)\n'
        '}\n'
    )
    res = _build(compiler, tmp_path, 'no_warn.dewy', source)
    assert res.returncode == 0, res.stderr
    assert 'warning:' not in res.stderr, res.stderr


def test_unimported_math_juxtaposition_does_not_warn(compiler, tmp_path):
    source = (
        'main = () => {\n'
        '    let m = 3\n'
        '    printl(5m + 1)\n'
        '}\n'
    )
    res = _build(compiler, tmp_path, 'plain_math.dewy', source)
    assert res.returncode == 0, res.stderr
    assert 'warning:' not in res.stderr, res.stderr
