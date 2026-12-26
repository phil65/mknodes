"""Tests for InputStore foreign lock versions, tool detection scope, and thread-safe exec stdout."""

import json
import sys
import threading
from typing import TYPE_CHECKING

from mknodes.data import tools
from mknodes.info import folderinfo
from mknodes.inputs import InputStore
from mknodes.mdext import execute_ext


if TYPE_CHECKING:
    import pathlib


def test_input_store_save_preserves_foreign_lock_version(tmp_path: pathlib.Path) -> None:
    lock_path = tmp_path / "mknodes.lock"
    original = json.dumps(
        {"version": 99, "inputs": {"icon": {"mdi:home": {"value": "<svg/>"}}}},
        indent=2,
    )
    lock_path.write_text(original, encoding="utf-8")

    store = InputStore(lock_path, mode="live")
    assert store.save() is False
    assert lock_path.read_text(encoding="utf-8") == original


def test_tool_detection_does_not_search_parent_folders(tmp_path: pathlib.Path) -> None:
    parent_cfg = tmp_path / ".coveragerc"
    parent_cfg.write_text("[run]\nbranch = true\n", encoding="utf-8")
    project = tmp_path / "subproject"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "demo"\nversion = "0.1.0"\n',
        encoding="utf-8",
    )

    fi = folderinfo.FolderInfo(project)
    detected = {t.identifier for t in tools.get_tools_for_folder(fi)}
    assert "coverage" not in detected

    # When present in the project folder itself, it is detected.
    (project / ".coveragerc").write_text("[run]\nbranch = false\n", encoding="utf-8")
    detected_local = {t.identifier for t in tools.get_tools_for_folder(fi)}
    assert "coverage" in detected_local


def test_execute_ext_stdout_is_isolated_per_thread() -> None:
    a_entered = threading.Event()
    b_entered = threading.Event()
    both_wrote = threading.Barrier(2)
    results: dict[str, str] = {}
    errors: list[Exception] = []

    def run_a() -> None:
        code = (
            "import sys\n"
            "a_entered.set()\n"
            "assert b_entered.wait(timeout=5)\n"
            "sys.stdout.write('from-A')\n"
            "both_wrote.wait(timeout=5)\n"
        )
        try:
            results["A"] = execute_ext._run_python(
                code,
                extra_globals={
                    "a_entered": a_entered,
                    "b_entered": b_entered,
                    "both_wrote": both_wrote,
                },
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    def run_b() -> None:
        assert a_entered.wait(timeout=5)
        code = (
            "import sys\nb_entered.set()\nsys.stdout.write('from-B')\nboth_wrote.wait(timeout=5)\n"
        )
        try:
            results["B"] = execute_ext._run_python(
                code,
                extra_globals={"b_entered": b_entered, "both_wrote": both_wrote},
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    original_stdout = sys.stdout
    t1 = threading.Thread(target=run_a)
    t2 = threading.Thread(target=run_b)
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)

    assert not errors
    assert sys.stdout is original_stdout
    assert results["A"] == "from-A"
    assert results["B"] == "from-B"
