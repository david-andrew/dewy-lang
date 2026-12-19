"""An operation whose exact result may not fit its fixed-width destination names the wrapping
conversion as written, `uint8<overflow='wrap'>(x << 4)` (compiler/exact_fact_transfer.dewy):
Go's `byte(x << 4)` keeps the low bits, and the conversion of the exact value does the same.
"""
import subprocess

from tests.support import compiler


def run(compiler, tmp_path, source):
    path = tmp_path / 'p.dewy'
    path.write_text(source)
    return subprocess.run([compiler, path], capture_output=True, text=True)


def test_shift_into_a_byte_names_the_call(compiler, tmp_path):
    source = 'f = (x:uint8):>uint8 => uint8(x << 4)\nmain = () => {\n    let g = @f\n    printl(g(0xF1))\n}\n'
    result = run(compiler, tmp_path, source)
    assert ("convert with `uint8<overflow='wrap'>(x << 4)` or `uint8<overflow='saturate'>(x << 4)` "
            'to wrap or saturate it') in result.stderr, result.stderr
    fixed = run(compiler, tmp_path, source.replace('uint8(x << 4)', "uint8<overflow='wrap'>(x << 4)"))
    assert fixed.returncode == 0 and fixed.stdout.strip() == '16', fixed.stderr


def test_sum_wraps_and_saturates_as_named(compiler, tmp_path):
    source = ("add = (a:int64 b:int64):>int64 => int64<overflow='wrap'>(a + b)\n"
              "mul = (a:int64 b:int64):>int64 => int64<overflow='saturate'>(a*b)\n"
              'main = () => {\n    let f = @add\n    let g = @mul\n    printl(f(int64.max 1) g(int64.max 2))\n}\n')
    result = run(compiler, tmp_path, source)
    assert result.returncode == 0 and result.stdout.strip() == '-9223372036854775808 9223372036854775807', result.stderr
