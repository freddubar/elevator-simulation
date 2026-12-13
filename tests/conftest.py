"""A run that never ends fails its test after 10 seconds instead of hanging the whole test run.

Tests marked `browser` (they start Chrome several times) get 120 seconds; tests marked `slow` (the crowd test,
the re-run of README 5.1) get 60. A mark set on a helper instead of a test stops the run (#147).
"""

import inspect
import signal

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "browser: opens a page in headless Chrome; allowed 120 seconds")
    config.addinivalue_line("markers", "slow: runs many buildings or traffics; allowed 60 seconds")


def pytest_collection_finish(session):
    """A mark on a helper function does nothing: the test that calls it keeps the 10-second limit. On #147 `slow`
    sat on the helper above the 5.1 re-run, which then timed out in full runs as if by chance."""
    modules = {item.module for item in session.items if getattr(item, "module", None)}
    misplaced = sorted(f"{module.__name__}.{name}" for module in modules for name, value in vars(module).items()
                       if inspect.isfunction(value) and getattr(value, "pytestmark", None) and not name.startswith("test_")
                       and getattr(value, "__module__", None) == module.__name__)
    if misplaced:
        raise pytest.UsageError(f"a pytest mark on a function that is not a test (move it onto the test): {', '.join(misplaced)}")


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
