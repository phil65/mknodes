"""Loaders for YAML which isn't the user's own text, or has tags for other programs."""

from typing import TYPE_CHECKING, Any, Literal

import yaml
import yamling
from yamling import deepmerge
from yamling.yaml_loaders import get_include_constructor

from mknodes.utils import log


if TYPE_CHECKING:
    from collections.abc import Iterable

    import upath


logger = log.get_logger(__name__)

YamlModeStr = Literal["safe", "full", "unsafe"]

_SafeLoader: Any = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class PlainLoader(_SafeLoader):
    """Safe loader for plain data, all other tags are errors.

    yamling adds its tags for files (`!include`) and environment variables (`!ENV`) in every
    mode, also to a loader class passed as `mode`. This one doesn't take them.
    """

    @classmethod
    def add_constructor(cls, tag: str, constructor: Any) -> None:
        if tag not in {"!include", "!ENV"}:
            super().add_constructor(tag, constructor)


class ConfigLoader(_SafeLoader):
    """Safe loader for a config which has tags for its own program.

    Python objects (`!!python/name:...`) and unknown tags are None.
    """


class ForeignConfigLoader(PlainLoader):
    """`ConfigLoader` for a config of others: `!ENV` gives its default, `!include` None."""


def _construct_env_default(loader: Any, _suffix: str, node: yaml.Node) -> Any:
    has_default = isinstance(node, yaml.SequenceNode) and len(node.value) > 1
    return loader.construct_object(node.value[-1], deep=True) if has_default else None


# yamling 2.2 turns it off for safe loaders which don't have their own
ConfigLoader.add_constructor("!include", get_include_constructor())
# The first matching prefix counts
ForeignConfigLoader.add_multi_constructor("!ENV", _construct_env_default)
for _cls in (ConfigLoader, ForeignConfigLoader):
    _cls.add_constructor(
        "tag:yaml.org,2002:python/tuple",
        lambda loader, node: tuple(loader.construct_sequence(node, deep=True)),
    )
    for _prefix in ("!", "tag:yaml.org,2002:python/"):
        _cls.add_multi_constructor(_prefix, lambda _loader, _suffix, _node: None)


def is_local(path: upath.UPath) -> bool:
    return path.protocol in {"", "file", "local"}


def load_foreign_config(path: upath.UPath, _children: Iterable[str] = ()) -> Any:
    """Load the config of another project, with the files of its folder it inherits from.

    Args:
        path: Path to the config
    """
    data = yamling.load_yaml(path.read_text(encoding="utf-8"), mode=ForeignConfigLoader)
    if not isinstance(data, dict) or not (names := data.pop("INHERIT", None)):
        return data
    seen = {*_children, str(path)}
    merger = deepmerge.DeepMerger()
    for name in reversed(names if isinstance(names, list) else [names]):
        parent = path.parent / str(name)
        if not _is_below(parent, str(name), path.parent) or str(parent) in seen:
            logger.warning("%s: not inheriting from %r", path, name)
            continue
        try:
            parent_data = load_foreign_config(parent, seen)
        except OSError as e:
            logger.warning("%s: can't inherit from %r: %s", path, name, e)
            continue
        if isinstance(parent_data, dict):
            data = merger.merge(data, parent_data)
    return data


def _is_below(path: upath.UPath, name: str, folder: upath.UPath) -> bool:
    parts = name.replace("\\", "/").split("/")
    if ".." in parts or not parts[0] or ":" in name:
        return False
    return not is_local(folder) or path.resolve().is_relative_to(folder.resolve())
