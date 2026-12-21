"""Start a test's child with the signal dispositions a shell gives it."""
import signal


def default_signals():
    """For `preexec_fn`: a test run started in the background of a non-interactive shell, or under
    nohup, has SIGINT ignored, and a child inherits that. A program leaves an ignored signal
    ignored by design, so a test about a signal's default action starts its program with the defaults."""
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT, signal.SIGUSR1, signal.SIGUSR2,
                signal.SIGWINCH):
        signal.signal(sig, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_SETMASK, [])
