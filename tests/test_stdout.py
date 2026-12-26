"""Captured `sys.stdout`: the output of a block, of nothing else, and only while it runs."""

import sys
import threading
from typing import TYPE_CHECKING

from mknodes.mdext import execute_ext
from mknodes.utils import stdout


if TYPE_CHECKING:
    import pytest


def test_execute_ext_restores_stdout_replaced_by_the_code() -> None:
    original = sys.stdout
    code = "import io, sys\nsys.stdout.write('a')\nsys.stdout = io.StringIO()"
    assert execute_ext._run_python(code) == "a"
    assert sys.stdout is original


def test_execute_ext_captures_threads_of_the_code() -> None:
    code = """
import sys, threading
thread = threading.Thread(target=lambda: sys.stdout.write("from-thread"))
thread.start()
thread.join()
"""
    assert execute_ext._run_python(code) == "from-thread"


def test_captures_leave_out_other_threads(capsys: pytest.CaptureFixture[str]) -> None:
    started, captured, done = threading.Event(), threading.Event(), threading.Event()

    def other() -> None:
        started.set()
        assert captured.wait(timeout=5)
        sys.stdout.write("other")
        done.set()

    thread = threading.Thread(target=other)
    thread.start()
    assert started.wait(timeout=5)
    with stdout.capture_stdout() as buffer:
        captured.set()
        assert done.wait(timeout=5)
        sys.stdout.write("own")
    thread.join()
    assert buffer.getvalue() == "own"
    assert capsys.readouterr().out == "other"
