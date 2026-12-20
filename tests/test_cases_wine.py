"""Check that Windows golden cases start without Wine's preloader."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_cross_target_runs import wine_ready
from tools import cases


@pytest.mark.nightly
def test_windows_case_skips_preloader(compiler, monkeypatch):  # noqa: F811
    target = 'x86_64-windows'
    image, command = cases.CROSS_IMAGES[target]
    if not wine_ready():
        pytest.skip(f'needs podman and {image}')

    # Wine 11's preloader rejects malformed reserve ranges. The regular loader
    # ignores them, so this detects the extra startup step regardless of ASLR.
    monkeypatch.setitem(cases.CROSS_IMAGES, target, (image, ['env', 'WINEPRELOADRESERVE=invalid', *command]))
    case = cases.parse(cases.CASES / 'matcharity/optional_position.dewy')
    case.modes = ('native-release',)
    assert cases.run(compiler, [case], target=target, workers=1) == 0
