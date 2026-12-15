"""Compile the Dewy examples directly from the language guide's Python table."""

import re
import subprocess

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


def test_coming_from_python_examples(compiler, tmp_path):
    guide = (ROOT / 'docs/LANGUAGE.md').read_text()
    section = guide.split('## Coming from Python\n', 1)[1].split('\n## ', 1)[0]
    rows = [line for line in section.splitlines() if line.startswith('| ')][2:]
    assert 0 < len(rows) <= 10

    bindings = 'let a = 1\nlet b = 2\nlet s:string = "a"\nlet x:int = 0\n'
    for index, row in enumerate(rows):
        python, dewy = row.strip('|').split('|')
        snippets = re.findall(r'`([^`]+)`', dewy)
        assert snippets, row
        source = tmp_path / f'example{index}.dewy'
        source.write_text(bindings + '\n'.join(snippets) + '\n')
        checked = subprocess.run([compiler, 'check', source], capture_output=True,
                                 text=True, timeout=patience(30))
        assert checked.returncode == 0, f'{python.strip()}\n{checked.stderr}'
