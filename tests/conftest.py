"""A run that never ends fails its test after 10 seconds instead of hanging the whole test run.

Tests marked `browser` (they start Chrome several times) get 120 seconds; tests marked `slow` (the crowd test,
the re-run of README 5.1) get 60.
"""

import signal

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "browser: opens a page in headless Chrome; allowed 120 seconds")
    config.addinivalue_line("markers", "slow: runs many buildings or traffics; allowed 60 seconds")


@pytest.fixture(autouse=True)
def fail_a_run_that_never_ends(request):
    limit = 10
    if request.node.get_closest_marker("slow"):
        limit = 60
    if request.node.get_closest_marker("browser"):
        limit = 120
    if not hasattr(signal, "SIGALRM"):  # not available on Windows
        yield
        return

    def too_long(signum, frame):
        raise TimeoutError(f"the run did not end within {limit} seconds")

    previous = signal.signal(signal.SIGALRM, too_long)
    signal.alarm(limit)
    yield
    signal.alarm(0)
    signal.signal(signal.SIGALRM, previous)
