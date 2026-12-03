"""A descheduled watch reader must report which output it was waiting for."""
import queue
from unittest.mock import Mock

import pytest

from tests.test_core_watch import Watch


@pytest.mark.parametrize('now', [10.5, 12])
def test_watch_deadline(monkeypatch, now):
    watcher = object.__new__(Watch)
    watcher.output = 'started'
    watcher.position = 0
    watcher.chunks = Mock()
    watcher.chunks.get.side_effect = queue.Empty
    clock = Mock()
    clock.monotonic.side_effect = (10, now)
    monkeypatch.setattr('tests.test_core_watch.patience', lambda seconds: seconds)
    monkeypatch.setattr('tests.test_core_watch.time', clock)
    monkeypatch.setattr('tests.waiting.time', clock)
    with pytest.raises(AssertionError, match="Timed out waiting for 'ready':\nstarted"):
        watcher.expect('ready', timeout=1)
    if now < 11:
        watcher.chunks.get.assert_called_once_with(timeout=0.5)
    else:
        watcher.chunks.get.assert_not_called()
