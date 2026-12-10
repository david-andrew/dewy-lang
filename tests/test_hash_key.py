"""The compiler pins its hash key before any file's start-up fills a dictionary, so its counts repeat."""
# Covers compiler/hash_key.dewy.
import subprocess

import pytest

from tests.compiler_modules import compiler_modules
from tests.driver_cache import build_driver
from tests.support import compiler, patience  # noqa: F401


@pytest.mark.nightly
def test_the_key_is_pinned_at_start_up(compiler):
    modules = dict(compiler_modules())
    modules['driver.jo'] = "use 'main.jo'\nuse 'hash_key.dewy'\nmain = (): exit(if hash_key_pinned: 0 else: 3)\n"
    driver = build_driver(compiler, modules)
    assert subprocess.run([driver], capture_output=True, timeout=patience(60)).returncode == 0
