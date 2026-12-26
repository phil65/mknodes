"""Capturing `sys.stdout` for one block of code without affecting other threads."""

import contextlib
import dataclasses
from io import StringIO
import sys
import threading
from typing import TYPE_CHECKING, Any


if TYPE_CHECKING:
    from collections.abc import Generator


@dataclasses.dataclass(eq=False)
class _Capture:
    buffer: StringIO
    thread: threading.Thread = dataclasses.field(default_factory=threading.current_thread)
    others: list[threading.Thread] = dataclasses.field(default_factory=threading.enumerate)
    """Threads which were running before: what they print doesn't belong to the block."""


class _StdoutProxy:
    """Stands in for `sys.stdout` while there are captures and passes each write on."""

    def __init__(self, wrapped: Any) -> None:
        self.wrapped = wrapped
        self.captures: list[_Capture] = []

    def _target(self) -> Any:
        thread = threading.current_thread()
        captures = self.captures[::-1]  # the innermost one first
        if found := [i for i in captures if i.thread is thread]:
            return found[0].buffer
        # Threads started by the code of the block.
        if found := [i for i in captures if thread not in i.others]:
            return found[0].buffer
        return self.wrapped

    def write(self, text: str) -> int:
        return self._target().write(text)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._target(), name)


_lock = threading.Lock()
_proxy: _StdoutProxy | None = None


@contextlib.contextmanager
def capture_stdout() -> Generator[StringIO]:
    """Capture what this thread, and the threads it starts, write to `sys.stdout`.

    Code which replaces `sys.stdout` inside the block has no effect on the time after it.
    """
    global _proxy
    capture = _Capture(StringIO())
    with _lock:
        if _proxy is None:
            _proxy = _StdoutProxy(sys.stdout)
        proxy = _proxy
        proxy.captures.append(capture)
        sys.stdout = proxy
    try:
        yield capture.buffer
    finally:
        with _lock:
            proxy.captures.remove(capture)
            if proxy.captures:
                sys.stdout = proxy
            else:
                sys.stdout = proxy.wrapped
                _proxy = None
