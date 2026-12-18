"""The compiler pins its hash key before any file's start-up fills a dictionary, so its counts repeat."""
# Covers compiler/hash_key.dewy and the leaf-driver template in tests/compiler_modules.py.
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


@pytest.mark.nightly
def test_no_start_up_fills_a_dictionary_before_the_pin(compiler):
    # Every Jo module (main.jo after its pin) first imports a file whose start-up fills a
    # dictionary: whichever of them starts first, the key must already be pinned (the leaf
    # drivers' added imports included).
    modules = dict(compiler_modules())
    for name, text in list(modules.items()):
        if name == 'main.jo':
            pin, _, rest = text.partition('\n')
            modules[name] = pin + "\nuse 'hash_key_probe.dewy'\n" + rest
        elif name.endswith('.jo'):
            modules[name] = "use 'hash_key_probe.dewy'\n" + text
    modules['hash_key_probe.dewy'] = 'let hash_key_probe:dict<string int64>=["filled" -> 1]\n'
    modules['driver.jo'] = "use 'main.jo'\nuse 'hash_key.dewy'\nmain = (): exit(if hash_key_pinned: 0 else: 3)\n"
    driver = build_driver(compiler, modules)
    assert subprocess.run([driver], capture_output=True, timeout=patience(60)).returncode == 0
