"""A single background worker for agent runs.

SQLite is a single writer, so runs queue instead of racing. The queue is durable
enough for v0 because every run is persisted before it starts and can be resumed
or reconciled after a restart.
"""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from typing import Any


class AgentRuntime:
    def __init__(self, execute: Callable[[str], Any]) -> None:
        self._execute = execute
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._thread = threading.Thread(target=self._loop, name="pattern-agent", daemon=True)
        self._started = False
        self._lock = threading.Lock()

    def _loop(self) -> None:
        while True:
            run_id = self._queue.get()
            try:
                if run_id is None:
                    return
                self._execute(run_id)
            finally:
                self._queue.task_done()

    def submit(self, run_id: str) -> None:
        with self._lock:
            if not self._started:
                self._thread.start()
                self._started = True
        self._queue.put(run_id)

    def stop(self) -> None:
        if self._started:
            self._queue.put(None)
