"""Shaped result contracts across bindings, fields, calls and successful exits."""
from pathlib import Path

import pytest

from tests.selfhost_build_double import compare_golden_cases
from tests.support import compiler  # noqa: F401

pytestmark = pytest.mark.nightly


def test_nd_result_shapes(compiler, tmp_path, monkeypatch):
    suite = Path(__file__).parent / 'cases/shaped_return'
    cases = [f'shaped_return/{case.stem}' for case in sorted(suite.glob('*.dewy'))
             if not case.stem.startswith('return_')]
    compare_golden_cases(compiler, tmp_path, monkeypatch, 'nd_result_shapes', cases)
