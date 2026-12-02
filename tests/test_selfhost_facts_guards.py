"""Guard callees, union members and cross-call summaries agree with frozen Jo."""
from tests.selfhost_facts_double import compare_facts
from tests.support import compiler  # noqa: F401
import pytest

pytestmark = pytest.mark.nightly

LEAF = ('facts_guards',)
CASES = [
    'call_facts/guard_argument_length',
    'call_facts/guard_integer_range',
    'call_facts/guard_mutable_argument',
    'call_facts/guard_wrapper_chain',
    'call_facts/returned_dict_length',
    'call_facts/returned_union_payload',
    'call_facts/returned_optional_array',
    'call_facts/returned_coalesce_union',
    'call_facts/guard_conditional_bad',
    'call_facts/guard_alias_global_mut_bad',
    'call_facts/returned_recursive_bad',
    'call_facts/returned_error_unknown_bad',
]


def test_facts_guards_twins(compiler, tmp_path, monkeypatch):
    assert compare_facts(compiler, tmp_path, monkeypatch, CASES, leaves=LEAF) > 0
