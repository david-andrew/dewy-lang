from pathlib import Path

from tools.compiler.census import counts, ordinary, sites


def test_census_counts_imported_sites_once_and_separates_test_exit(tmp_path):
    first = tmp_path / 'tests/cases/demo/first.dewy'
    first.parent.mkdir(parents=True)
    first.write_text('main=()=>exit(run())\n'
                     'exit(count + 3)\n'
                     'printl(count as uint8)\n')
    common = '../common.dewy:4:2: runtime check: the exact sum of `xs` fits `int64` ($runtime_checks)'
    exit_fit = 'first.dewy:1:15: runtime check: `run()` fits in uint8: it could be larger than `uint8.max` ($runtime_checks)'
    exit_sum = 'first.dewy:2:6: runtime check: `count + 3` fits in uint8: it could be larger than `uint8.max` ($runtime_checks)'
    other_fit = "first.dewy:3:8: runtime check: `count` fits in uint8: it could be outside uint8's range ($runtime_checks)"
    mask = 'first.dewy:2:3: runtime check: array shape/index contract `mask.length =? data.length` ($prototype)'
    records = [
        dict(path='tests/cases/demo/first.dewy', rc=0, stdout='\n'.join([common, exit_fit, exit_sum, other_fit, mask])),
        dict(path='tests/cases/demo/second.dewy', rc=0, stdout=common),
        dict(path='tests/cases/demo/bad.dewy', rc=1, stdout=common.replace('4:2', '9:4')),
    ]
    found = sites(records, tmp_path)
    imported = next(programs for (path, _, _, _), programs in found.items() if path.name == 'common.dewy')
    assert imported == {Path(record['path']) for record in records[:2]}
    assert counts(found, tmp_path) == {
        'fixed-width arithmetic': 1,
        'test exit narrowing': 2,
        'integer fit conversion': 1,
        'array shape/index contract': 1,
    }


def test_census_separates_intended_panic_tests(tmp_path):
    cases = tmp_path / 'tests/cases/demo'
    cases.mkdir(parents=True)
    (cases / 'panics.dewy').write_text('# exit: 101\n$runtime_checks\nmain=()=>printl([1][2])\n')
    (cases / 'plain.dewy').write_text('# exit: 0\n$runtime_checks\nmain=()=>printl([1][0])\n')
    shared = '../shared.dewy:3:5: runtime check: index is in bounds: `xs[i]` needs `xs.length >? i` ($runtime_checks)'
    own = 'panics.dewy:3:17: runtime check: index is not in bounds: `[1][2]` needs `1 >? 2` ($runtime_checks)'
    records = [
        dict(path='tests/cases/demo/panics.dewy', rc=0, stdout='\n'.join([own, shared])),
        dict(path='tests/cases/demo/plain.dewy', rc=0, stdout=shared),
    ]
    found = sites(records, tmp_path)
    assert len(found) == 2
    kept = ordinary(found, tmp_path)
    assert [path.name for path, _, _, _ in kept] == ['shared.dewy']
