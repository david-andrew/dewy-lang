"""Wall-clock budgets for test harnesses."""
import os
import time


def patience(seconds):
    """The limit for a wait that ends as soon as its event arrives: it bounds only a hang.
    A shared machine's load stretches every rebuild, so the limit grows with the load per CPU."""
    try:
        load = os.getloadavg()[0] / (os.cpu_count() or 1)
    except (AttributeError, OSError):
        load = 0.0
    return max(0.0, seconds) * (1 + max(load, 0.0))


def remaining_time(deadline):
    """Seconds still available to block, or zero if the deadline has passed."""
    return max(0.0, deadline - time.monotonic())
