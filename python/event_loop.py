"""The event loop of asyncio, which waits like time.sleep(). The one of Pyodide only works while the browser waits for Python."""

import asyncio
import time


class _Clock:
    """In place of the selector, since there is no network: only the clock can wake the loop."""

    def select(self, timeout=None):
        time.sleep(3600 if timeout is None else max(timeout, 0))
        return []


class PageLoop(asyncio.base_events.BaseEventLoop):
    def __init__(self):
        super().__init__()
        self._selector = _Clock()

    def _process_events(self, events):
        pass

    def _write_to_self(self):
        pass

    def run_in_executor(self, executor, function, *args):
        """Without threads, the function runs at once."""
        future = self.create_future()
        try:
            future.set_result(function(*args))
        except Exception as error:
            future.set_exception(error)
        return future


class _Policy(asyncio.events._BaseDefaultEventLoopPolicy):
    _loop_factory = PageLoop


def install():
    asyncio.events._set_running_loop(None)
    asyncio.events._set_event_loop_policy(_Policy())
    asyncio.run = asyncio.runners.run
