"""Identifier collisions in compiler/lexer_scan.dewy and compiler/dewy_lexer.dewy."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('suffix', ['jo', 'dewy'])
def test_identifier_cache_collision(compiler, tmp_path, suffix):
    # n98 and n204 share short slot 1837. The longer pair share slot 38
    # and have the same first word. Read each again after its eviction.
    source = tmp_path / f'collision.{suffix}'
    decl = 'let ' if suffix == 'dewy' else ''
    source.write_text(f'''{decl}n98 = 1
{decl}n204 = 2
{decl}longname11 = 3
{decl}longname103 = 4
print("{{n98}} {{n204}} {{n98}} {{longname11}} {{longname103}} {{longname11}}")
''')
    binary = tmp_path / 'collision'
    built = subprocess.run([compiler, 'build', source, '-o', binary],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(10))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.strip() == '1 2 1 3 4 3'
