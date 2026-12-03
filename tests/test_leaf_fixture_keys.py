"""Content keys survive independent recordings and concurrent fixture edits."""
import hashlib
import json

import pytest

from tests import leaf_oracle as oracle
from tools.merge_leaf_fixtures import merge


def test_rewrite_preserves_literals_and_collects_unused_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(oracle, 'FIXTURES', tmp_path)
    files = {'z': 'x' * 200, 'a': ['\udcff']}
    canonical = oracle.canonical(files)
    key = hashlib.sha256(canonical.encode()).hexdigest()[:oracle.KEY_LENGTH]
    runs = [{'args': [], 'stdout': key, 'files': files},
            {'args': [], 'stdout': key, 'files': dict(reversed(files.items()))}]
    modules = {'test_a': {'probe': runs}}
    oracle._write_fixtures(modules)
    assert oracle._shared(tmp_path)[key] == files
    assert oracle._read('test_a') == modules['test_a']
    before = {p: p.read_bytes() for p in tmp_path.glob('*.json')}
    oracle._write_fixtures({'test_a': oracle._read('test_a')})
    assert all(p.read_bytes() == data for p, data in before.items())
    oracle._write_fixtures({'test_a': {'probe': [{'args': []}]}})
    assert oracle._shared(tmp_path) == {}


def test_short_hash_collision_extends_key():
    value = json.dumps('long value' * 100)
    digest = hashlib.sha256(value.encode()).hexdigest()
    prefix = digest[:oracle.KEY_LENGTH]
    shared = {prefix: '"different"'}
    pool = oracle._intern([value, value], shared, {'"different"': prefix})
    assert pool[value].startswith(prefix) and pool[value] != prefix
    assert shared[prefix] == '"different"'


def test_shared_union_rejects_collision_and_keeps_one_sided_references():
    assert merge('_shared', {'a': 1}, {}, {'a': 1, 'b': 2}) == {'a': 1, 'b': 2}
    with pytest.raises(ValueError, match='different values'):
        merge('_shared', {}, {'a': 1}, {'a': True})


def test_module_merge_preserves_deletions_and_reports_divergent_runs():
    first, second = ['a'], ['b']
    assert merge('probe', {'a': first}, {'b': second}, {'a': first, 'c': first}) == {
        'b': second, 'c': first}
    with pytest.raises(ValueError, match='both branches changed test'):
        merge('probe', {'a': first}, {}, {'a': second})
