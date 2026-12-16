"""Check the exact byte and prefix differences emitted by compiler/x64_baseline.dewy."""

import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_string_order_words(compiler, tmp_path):
    source = ['main = () -> void:']
    expected = []

    def check(a, b, difference):
        for left, right, result in [(a, b, difference), (b, a, -difference)]:
            source.append(f'    print(__str_cmp({left}, {right}))')
            expected.append(result)

    # Nil and allocated empty strings both have length zero.
    nil = '(0 as *u8) as str'
    check(nil, nil, 0)
    check(nil, '""', 0)
    check(nil, '"abc"', -3)
    for length in range(1, 25):
        prefix = 'x' * length
        check(f'"{prefix}"', f'"{prefix}abc"', -3)
        # A later difference in the other direction must never decide order.
        for pos in range(length):
            a = prefix[:pos] + 'A' + 'z' * (length - pos - 1)
            b = prefix[:pos] + 'z' + 'A' * (length - pos - 1)
            check(f'"{a}"', f'"{b}"', ord('A') - ord('z'))

    src = tmp_path / 'compare.jo'
    src.write_text('\n'.join(source) + '\n')
    exe = tmp_path / 'compare'
    subprocess.run([compiler, 'build', src, '-o', exe], check=True, timeout=patience(60))
    output = subprocess.check_output([exe], text=True, timeout=patience(15))
    assert list(map(int, output.splitlines())) == expected
