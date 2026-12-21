"""Keep isolated checker services bound to their existing effect doubles."""
import re

from tests.selfhost_homes_checks import CHECKS_HOMES, LEAF_HOMES as CHECKS_LEAVES, checker_homes
from tests.selfhost_homes_editor import LEAF_HOMES as EDITOR_LEAVES
from tests.selfhost_homes_facts import LEAF_HOMES as FACTS_LEAVES, facts_homes
from tests.selfhost_homes_process import LEAF_HOMES as PROCESS_LEAVES
from tests.selfhost_homes_reader import LEAF_HOMES as READER_LEAVES
from tests.selfhost_homes_targets import LEAF_HOMES as TARGETS_LEAVES
from tests.support import ROOT

# (a leaf moved out of a Jo module without state of its own, by family: see tests/selfhost_homes_*.py)
LEAF_HOMES = {**CHECKS_LEAVES, **FACTS_LEAVES, **READER_LEAVES, **TARGETS_LEAVES, **EDITOR_LEAVES, **PROCESS_LEAVES}


def moved_state_doubles(text, modules):
    """A Jo double of a compiler module that has since moved to Dewy stands in for the Dewy module."""
    for name in modules:
        stem = name[:-3] if name.endswith('.jo') else None
        if stem and f'{stem}.dewy' not in modules and not (ROOT / f'compiler/{name}').exists() \
                and (ROOT / f'compiler/{stem}.dewy').exists():
            text = text.replace(f'p"{stem}.dewy"', f'p"{name}"').replace(f"'{stem}.dewy'", f"'{name}'")
    return text


def moved_state_reals(text, modules):
    """A driver's import of a compiler module that has since moved to Dewy, with no double, names the Dewy module."""
    for stem in set(re.findall(r"""['"](\w+)\.jo['"]""", text)):
        if f'{stem}.jo' not in modules and not (ROOT / f'compiler/{stem}.jo').exists() \
                and (ROOT / f'compiler/{stem}.dewy').exists():
            text = text.replace(f'p"{stem}.jo"', f'p"{stem}.dewy"').replace(f"'{stem}.jo'", f"'{stem}.dewy'")
    return text


def effect_services(text, modules):
    text = moved_state_doubles(text, modules)
    text = checker_homes(text, modules)
    text = facts_homes(text, modules)
    for leaf, home in LEAF_HOMES.items():
        if home in modules and leaf + '.dewy' not in modules and leaf + '.jo' not in modules:
            text = text.replace(leaf + '.dewy', home).replace(leaf + '.jo', home)
    if 'struct ParSafeVia:' not in modules.get('concurrency.jo', '') and 'ParSafeVia:type=' not in modules.get('concurrency.dewy', ''):
        for stem in ('concurrency_types', 'concurrency_tasks'):
            text = text.replace(stem + '.dewy', 'concurrency.jo').replace(
                stem + '.jo', 'concurrency.jo')
    if 'struct IsolationRow:' not in modules.get('isolation.jo', '') and 'IsolationRow:type=' not in modules.get('isolation.dewy', ''):
        text = text.replace('isolation_ops.dewy', 'isolation.jo').replace(
            'isolation_ops.jo', 'isolation.jo')
    # Whole-compiler differentials supply the real state and switch one leaf.
    # Isolated checker drivers instead own only the effect callbacks they use.
    if 'struct EffectSummary:' in modules.get('effects.jo', '') or 'EffectSummary:type=' in modules.get('effects.dewy', ''):
        return text
    for stem in ('effect_contracts', 'effect_control', 'effect_sources'):
        text = text.replace(stem + '.dewy', 'effects.jo').replace(
            stem + '.jo', 'effects.jo')
    return text


def type_helpers_home(text):
    """An isolated harness whose types.jo is a double reads the moved type helpers from that double."""
    for stem, home in (('type_ops', 'types.jo'), ('word_overflow', 'types.jo'),
                       ('checker_type_entries', 'check.jo')):
        text = text.replace(stem + '.dewy', home).replace(stem + '.jo', home)
    return text
