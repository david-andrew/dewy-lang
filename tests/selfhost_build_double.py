"""Check whole-compiler builds against their recorded outcomes."""
import subprocess
from functools import partial

from tests import leaf_oracle, whole_oracle
from tests.selfhost_lsp_double import leaf_compilers
from tests.support import ROOT, internal_flags_for
from tests.waiting import patience
from tools.cases import parse


def build_all(binary, tmp_path, label, paths, flags=((),)):
    out = tmp_path / label
    out.mkdir()
    results = []
    for i, path in enumerate(paths):
        for j, extra in enumerate(flags):
            target = out / f'p{i}-{j}'
            # (messages may quote source bytes that are not UTF-8: kept exactly)
            extra = (*extra, *internal_flags_for(path))
            r = subprocess.run([binary, 'build', *extra, path, '-o', target], cwd=tmp_path, capture_output=True,
                               text=True, errors='surrogateescape', timeout=patience(120), check=False)
            # (everything the build wrote: a Windows build adds .exe and .pdb)
            made = {p.name: p.read_bytes() for p in sorted(out.glob(f'p{i}-{j}*')) if p.is_file()}
            results.append((str(path), extra, r.returncode, r.stdout,
                            r.stderr.replace(str(binary), 'dewy-core'), made))
    return results


def compare_builds(compiler, tmp_path, monkeypatch, leaves, paths, flags=((),)):
    """paths: test cases (relative to the repository) or programs written in tmp_path, each built
    with each of flags; the live build's results (path, flags, exit code, stdout, stderr, files)."""
    monkeypatch.setenv('DEWY_CORE_LIB', str(ROOT / 'lib'))
    paths = [p if (tmp_path / p).exists() else ROOT / p for p in paths]
    dewy, _ = leaf_compilers(compiler, tmp_path, leaves, recorded=False)
    got = build_all(dewy, tmp_path, 'dewy', paths, flags)
    record_builds(got, tmp_path, 'dewy')
    return got


def record_builds(got, tmp_path, label):
    """Hold build_all's results (made under tmp_path/label) to their records: recorded outcomes stand in
    for the twin's builds when it is not built (tests/whole_oracle.py)."""
    for path, extra, status, stdout, stderr, made in got:
        leaf_oracle.check_entry(partial(
            whole_oracle.build, ('build', *extra, path), status, stdout.encode(errors='surrogateescape'),
            stderr.encode(errors='surrogateescape'), [tmp_path / label / name for name in made], tmp_path))


def compare_golden_cases(compiler, tmp_path, monkeypatch, leaf, cases, flags=((),)):
    """Compare both compilers and require the build outcome specified by each golden case."""
    paths = [ROOT / 'tests' / 'cases' / f'{case}.dewy' for case in cases]
    should_build = {str(path): parse(path).kind != 'reject' for path in paths}
    results = compare_builds(compiler, tmp_path, monkeypatch, (leaf,), paths, flags)
    for path, _, status, *_ in results:
        assert (status == 0) == should_build[path], path
