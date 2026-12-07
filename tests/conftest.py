"""A run that never ends fails its test after 10 seconds instead of hanging the whole test run."""

import signal

import pytest


@pytest.fixture(autouse=True)
def fail_a_run_that_never_ends():
    if not hasattr(signal, "SIGALRM"):  # not available on Windows
        yield
        return

    def too_long(signum, frame):
        raise TimeoutError("the run did not end within 10 seconds")

    previous = signal.signal(signal.SIGALRM, too_long)
    signal.alarm(10)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, previous)
