"""Input kinds: how a kind of external input gets identified and fetched."""

import asyncio
import hashlib
import json
import subprocess
from typing import TYPE_CHECKING, Any, ClassVar
import urllib.parse

from mknodes.utils import coroutines, log


if TYPE_CHECKING:
    from collections.abc import Sequence
    import os


logger = log.get_logger(__name__)


class InputUnavailableError(RuntimeError):
    """An input can't be fetched in this environment (missing extra, no API key, ...)."""


def _canonical(params: dict[str, Any]) -> str:
    return json.dumps(params, sort_keys=True, separators=(",", ":"), default=str)


class InputKind:
    """A kind of external input (icons, licenses, LLM texts, ...).

    Subclasses define `name`, `source`, `fetch_async` and optionally `key_id` / `fetch`
    (sync; the default runs `fetch_async` in an event loop).
    """

    name: ClassVar[str]
    """Namespace in the store and in the lock file."""
    source: ClassVar[str] = ""
    """Where values come from (written to the lock file)."""
    locked: ClassVar[bool] = True
    """Whether values get pinned in the lock file.

    Unlocked kinds are local and deterministic for a checkout / environment (git, the
    installed packages): resolved every build, also in offline mode.
    """

    def available(self) -> bool:
        """Whether inputs of this kind can be fetched here (e.g. an optional extra).

        Offline, a missing input of an unavailable kind raises `InputUnavailableError`
        (the node may use a placeholder) instead of `MissingInputError`.
        """
        return True

    def key_id(self, params: dict[str, Any]) -> str:
        """Return the id of the input (key in the lock file)."""
        return _canonical({k: v for k, v in params.items() if v is not None})

    async def fetch_async(self, params: dict[str, Any]) -> Any:
        """Fetch the value (JSON-serializable)."""
        raise NotImplementedError

    def fetch(self, params: dict[str, Any]) -> Any:
        """Fetch the value from sync code."""
        return coroutines.run_sync(self.fetch_async(params))

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.name!r})"


class IconInput(InputKind):
    """Icon SVGs from the Iconify API (params: `icon` + SVG params of `get_icon_svg`).

    Fetches go through the on-disk icon cache (`mknodes.utils.iconcache`).
    """

    name = "icon"
    source = "api.iconify.design"

    def key_id(self, params: dict[str, Any]) -> str:
        icon = params["icon"]
        rest = {
            k: str(v) for k, v in sorted(params.items()) if k != "icon" and v not in (None, False)
        }
        return f"{icon}?{urllib.parse.urlencode(rest)}" if rest else icon

    async def fetch_async(self, params: dict[str, Any]) -> str:
        from mknodes.utils import iconcache

        return await iconcache.fetch_icon_svg_async(**params)

    def fetch(self, params: dict[str, Any]) -> str:
        from mknodes.utils import iconcache

        return iconcache.fetch_icon_svg(**params)


class IconPrefixesInput(InputKind):
    """Prefixes of all Iconify icon sets (no params).

    Needed to turn icon specs without a prefix separator (":fa-brands-github:") into
    pyconify keys (`iconcache.get_pyconify_key`).
    """

    name = "icon_prefixes"
    source = "api.iconify.design"

    def key_id(self, params: dict[str, Any]) -> str:
        return "collections"

    async def fetch_async(self, params: dict[str, Any]) -> list[str]:
        from mknodes.utils import iconcache

        return await asyncio.to_thread(iconcache.fetch_icon_prefixes)

    def fetch(self, params: dict[str, Any]) -> list[str]:
        from mknodes.utils import iconcache

        return iconcache.fetch_icon_prefixes()


class LicenseInput(InputKind):
    """License texts from the SPDX license list (params: `name`, an SPDX id or name)."""

    name = "license"
    source = "spdx.org"

    def key_id(self, params: dict[str, Any]) -> str:
        return params["name"].lower()

    async def fetch_async(self, params: dict[str, Any]) -> dict[str, Any]:
        import dataclasses

        from mknodes.info import license as lic

        obj = await lic.License.from_name(params["name"])
        return dataclasses.asdict(obj)


class RemoteFileInput(InputKind):
    """Text of a remote file (params: `url`: http(s) or another fsspec protocol URL).

    Used by `MkInclude`, `MkText.from_url`, the Jinja `load_file` filter and everything
    else reading files via `mknodes.utils.pathhelpers` (local paths stay unlocked).
    """

    name = "file"
    source = "http"

    def key_id(self, params: dict[str, Any]) -> str:
        return params["url"]

    async def fetch_async(self, params: dict[str, Any]) -> str:
        return (await _fetch_bytes(params["url"])).decode()


class RemoteBinaryFileInput(InputKind):
    """Bytes of a remote file, base64-encoded (params: `url`), e.g. remote images."""

    name = "binary_file"
    source = "http"

    def key_id(self, params: dict[str, Any]) -> str:
        return params["url"]

    async def fetch_async(self, params: dict[str, Any]) -> str:
        import base64

        return base64.b64encode(await _fetch_bytes(params["url"])).decode("ascii")


async def _fetch_bytes(url: str) -> bytes:
    """Fetch a remote file: http(s) via anyenv (HTTP cache), other protocols via fsspec."""
    if urllib.parse.urlsplit(url).scheme in {"http", "https"}:
        import anyenv

        return await anyenv.get_bytes(url, cache=True)
    from upath import UPath

    return await asyncio.to_thread(UPath(url).read_bytes)


class LlmInput(InputKind):
    """LLM completions (params: `user_prompt`, `system_prompt`, `model`, `context`).

    The key is a hash of all params: the prompts and the context can be long.
    """

    name = "llm"
    source = "agentpool"

    def key_id(self, params: dict[str, Any]) -> str:
        digest = hashlib.sha256(_canonical(params).encode()).hexdigest()[:24]
        return f"{params.get('model')}:{digest}"

    def available(self) -> bool:
        try:
            import agentpool.functional  # noqa: F401
        except ImportError:  # optional extra (`mknodes[llm]`), missing or broken
            return False
        return True

    async def fetch_async(self, params: dict[str, Any]) -> str:
        from mknodes.templatenodes.mkllm import complete_llm

        if not self.available():
            msg = "agentpool unavailable (install `mknodes[llm]`)"
            raise InputUnavailableError(msg)

        return await complete_llm(**params)


class ChangelogInput(InputKind):
    """A changelog built from the git history (params: see `mkchangelog.get_changelog`)."""

    name = "changelog"
    source = "git-changelog"
    locked = False

    async def fetch_async(self, params: dict[str, Any]) -> str:
        from mknodes.templatenodes.mkchangelog import get_changelog

        return await asyncio.to_thread(get_changelog, **params)

    def fetch(self, params: dict[str, Any]) -> str:
        from mknodes.templatenodes.mkchangelog import get_changelog

        return get_changelog(**params)


class PipDepTreeInput(InputKind):
    """Mermaid code of the dependency tree of an installed package (`pipdeptree`)."""

    name = "pipdeptree"
    source = "pipdeptree"
    locked = False

    async def fetch_async(self, params: dict[str, Any]) -> str:
        from mknodes.templatenodes.mkpipdeptree import get_mermaid

        return await asyncio.to_thread(get_mermaid, **params)

    def fetch(self, params: dict[str, Any]) -> str:
        from mknodes.templatenodes.mkpipdeptree import get_mermaid

        return get_mermaid(**params)


class PyDepsInput(InputKind):
    """SVG of a module dependency graph (`pydeps` + Graphviz `dot`), see `MkPyDeps`.

    Unlocked: computed from the local sources every build.
    """

    name = "pydeps"
    source = "pydeps"
    locked = False

    async def fetch_async(self, params: dict[str, Any]) -> str:
        return await asyncio.to_thread(self.fetch, params)

    def fetch(self, params: dict[str, Any]) -> str:
        from mknodes.templatenodes.mkpydeps import get_dependency_svg

        return get_dependency_svg(**params)


def run_command(
    call: str | Sequence[str],
    cwd: str | os.PathLike[str] | None = None,
) -> str | None:
    """Execute a command and return combined stdout/stderr, preserving quoting and `cwd`.

    Sequence calls run directly without a shell so argument quoting is preserved; string
    calls run via the shell so pipelines/shell syntax keep working. The command gets no
    input: it must not wait for the terminal of mknodes.
    """
    if not call:
        return None
    shell = isinstance(call, str)
    args: str | list[str] = call if shell else list(call)
    try:
        result = subprocess.run(
            args,
            cwd=cwd,
            shell=shell,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
    except OSError as exc:
        logger.warning("Executing %r failed: %s", call, exc)
        return None
    return result.stdout.removesuffix("\n")


class CommandInput(InputKind):
    """Output of a shell command (params: `call`, `cwd`), see `MkCommandOutput`.

    Unlocked: depends on the local environment, runs every build (also offline).
    """

    name = "command"
    source = "subprocess"
    locked = False

    async def fetch_async(self, params: dict[str, Any]) -> str | None:
        return await asyncio.to_thread(self.fetch, params)

    def fetch(self, params: dict[str, Any]) -> str | None:
        return run_command(params["call"], cwd=params.get("cwd"))


# Registered input kinds by name.
KINDS: dict[str, InputKind] = {}


def register_kind(kind: InputKind) -> InputKind:
    """Register an input kind (replaces a kind with the same name)."""
    KINDS[kind.name] = kind
    return kind


def get_kind(name: str) -> InputKind:
    """Return the input kind with given name."""
    try:
        return KINDS[name]
    except KeyError:
        msg = f"Unknown input kind {name!r} (known: {', '.join(sorted(KINDS))})"
        raise KeyError(msg) from None


for _kind in (
    IconInput(),
    IconPrefixesInput(),
    LicenseInput(),
    RemoteFileInput(),
    RemoteBinaryFileInput(),
    LlmInput(),
    ChangelogInput(),
    PipDepTreeInput(),
    PyDepsInput(),
    CommandInput(),
):
    register_kind(_kind)
