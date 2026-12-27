"""Tests for InputStore foreign lock versions, tool detection scope, and thread-safe exec stdout."""

import json
import sys
import threading
from typing import TYPE_CHECKING

import pytest

from mknodes.data import tools
from mknodes.info import folderinfo
from mknodes.inputs import InputStore
from mknodes.inputs.store import InputEntry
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


@pytest.mark.parametrize("version", [{}, {"version": None}, {"version": 99}])
def test_lock_files_of_other_versions_are_kept_until_deleted(
    tmp_path: pathlib.Path, version: dict[str, int | None]
) -> None:
    lock_path = tmp_path / "mknodes.lock"
    original = json.dumps({**version, "inputs": {"icon": {"mdi:home": {"value": "<svg/>"}}}})
    lock_path.write_text(original, encoding="utf-8")
    store = InputStore(lock_path)
    store.entries["license", "MIT"] = InputEntry({"name": "MIT"}, "2026-01-01", "spdx")
    assert not store.save()
    assert lock_path.read_text(encoding="utf-8") == original
    lock_path.unlink()
    assert store.save()
    assert "MIT" in InputStore(lock_path).to_lock_data()["inputs"]["license"]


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


def test_mkdocs_tool_matches_mkdocs_config_not_ruff(tmp_path: pathlib.Path) -> None:
    ruff_only = tmp_path / "ruff_only"
    ruff_only.mkdir()
    (ruff_only / "pyproject.toml").write_text(
        '[project]\nname = "demo"\n[tool.ruff]\nline-length = 100\n',
        encoding="utf-8",
    )
    detected = {t.identifier for t in tools.get_tools_for_folder(folderinfo.FolderInfo(ruff_only))}
    assert "ruff" in detected
    assert "mkdocs" not in detected

    for filename in ("mkdocs.yml", "mkdocs.yaml"):
        mkdocs_only = tmp_path / f"proj_{filename.replace('.', '_')}"
        mkdocs_only.mkdir()
        (mkdocs_only / "pyproject.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
        (mkdocs_only / filename).write_text("site_name: Demo\n", encoding="utf-8")
        found = tools.get_tools_for_folder(folderinfo.FolderInfo(mkdocs_only))
        assert {t.identifier for t in found} == {"mkdocs"}
        mkdocs_tool = found[0]
        assert mkdocs_tool.cfg["type"] == "yamlfile"
        assert mkdocs_tool.cfg["filename"] == filename
        assert mkdocs_tool.cfg["syntax"] == "yaml"
        assert mkdocs_tool.cfg["content"] == "site_name: Demo\n"
        assert mkdocs_tool.setup_cmd is not None
        assert "mkdocs" in mkdocs_tool.setup_cmd.lower()
        assert "ruff" not in mkdocs_tool.setup_cmd.lower()
        assert "mkdocs" in mkdocs_tool.description.lower()
        assert "ruff" not in mkdocs_tool.description.lower()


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


def test_task_runners_of_parent_folders_are_not_shown(tmp_path: pathlib.Path) -> None:
    (tmp_path / "Makefile").write_text("help:\n", encoding="utf-8")
    project = tmp_path / "subproject"
    project.mkdir()
    (project / "pyproject.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
    assert folderinfo.FolderInfo(project).task_runners == []
    (project / "Makefile").write_text("help:\n", encoding="utf-8")
    (runner,) = folderinfo.FolderInfo(project).task_runners
    assert runner.identifier == "makefile"
