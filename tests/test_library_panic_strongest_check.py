"""A call into another module's runtime-checked function names the check that can fail at the
call, not merely the first one the callee's analysis noted (compiler/directive_ops.dewy,
dir_strongest_index), and the repair that lifts it: the requirement declared on the
callee's parameter, which each caller then proves. A check before the call does not lift a
check inside the callee, so the message no longer suggests one.
"""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

UTF8 = '''$runtime_checks
encode_rune = (@p:array<uint8> r:int64):>int64 => {
    if r <? 0x80 {
        p[0] = uint8<overflow='wrap'>(r)
        return 1
    }
    p[3] = uint8<overflow='wrap'>(0x80 | (r & 0x3F))
    p[2] = uint8<overflow='wrap'>(0x80 | ((r >> 6) & 0x3F))
    p[1] = uint8<overflow='wrap'>(0x80 | ((r >> 12) & 0x3F))
    p[0] = uint8<overflow='wrap'>(0xF0 | (r >> 18))
    4
}
'''
MAIN = '''from p"utf8.dewy" import (encode_rune)
main = () => {
    let buf:array<uint8> = [0 0 0]
    printl(encode_rune(@buf 0x1F600))
}
'''


def run(compiler, tmp_path, utf8, main):
    (tmp_path / 'utf8.dewy').write_text(utf8)
    (tmp_path / 'main.dewy').write_text(main)
    return subprocess.run([compiler, 'main.dewy'], text=True, capture_output=True, timeout=patience(120), cwd=tmp_path)


def test_names_the_check_that_can_fail(compiler, tmp_path):
    result = run(compiler, tmp_path, UTF8, MAIN)
    assert result.returncode != 0, result.stdout
    assert ('calling `encode_rune` may panic: it needs `buf.length >? 3`, which it checks at run time, and this '
            'scope has no runtime checks (no traps): state it where `encode_rune` declares its parameter, '
            '`@p:array<uint8 length >? 3>`, so each caller proves it') in result.stderr, result.stderr
    assert 'before the call' not in result.stderr, result.stderr


def test_the_declared_parameter_is_the_repair(compiler, tmp_path):
    declared = UTF8.replace('@p:array<uint8>', '@p:array<uint8 length >? 3>')
    short = run(compiler, tmp_path, declared, MAIN)
    assert 'refinement refuted: buf violates the declared contract' in short.stderr, short.stderr
    assert 'help: check it first (`if buf.length >? 3' in short.stderr, short.stderr
    fits = run(compiler, tmp_path, declared, MAIN.replace('[0 0 0]', '[0 0 0 0]'))
    assert fits.returncode == 0 and fits.stdout.strip() == '4', fits.stderr
