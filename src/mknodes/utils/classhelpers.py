# Lazy on Python 3.15+ (PEP 810; a no-op before): griffe is only used inside functions.
__lazy_modules__ = ["griffe"]

from collections.abc import Callable
import contextlib
import functools
import importlib
import importlib.util
import inspect
import pathlib
import sys
import types
import typing
from typing import Any

import griffe

from mknodes.utils import log


if typing.TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    import os


logger = log.get_logger(__name__)


@typing.overload
def to_module(
    module: str | Sequence[str] | types.ModuleType,
    return_none: typing.Literal[False] = ...,
) -> types.ModuleType: ...


@typing.overload
def to_module(
    module: str | Sequence[str] | types.ModuleType,
    return_none: typing.Literal[True] = ...,
) -> types.ModuleType | None: ...


@functools.cache
def to_module(
    module: str | Sequence[str] | types.ModuleType,
    return_none: bool = True,
) -> types.ModuleType | None:
    """Return a module for given module path. If module is given, just return it.

    Args:
        module: A ModuleType, str or sequence.
        return_none: In case module cant get imported, return None.
                     If False, Exception is thrown.
    """
    match module:
        case (str(), *_) | str():
            module_path = module if isinstance(module, str) else ".".join(module)  # ty: ignore[no-matching-overload]
            try:
                return import_module(module_path)
            except (ImportError, AttributeError) as e:
                logger.warning("Could not import %s", module_path)
                if return_none:
                    return None
                raise ImportError from e
        case types.ModuleType():
            return module
        case _:
            raise TypeError(module)


@functools.cache
def to_class(klass: griffe.Class | type | str | tuple[str, ...] | list[str]):
    """Convert given input to a class.

    If input is a string or Sequence, interpret it as a dotted path.

    Args:
        klass: Name / path to get a klass for
    """
    match klass:
        case type():
            return klass
        case griffe.Class():
            mod = import_module(klass.module.path)
            return getattr(mod, klass.name)
        case str() if ":" in klass:
            # path.to.mod:Classname
            mod_path, klass_name = klass.split(":", maxsplit=1)
            mod = import_module(mod_path)
            return getattr(mod, klass_name)
        case str():
            # path.to.mod.Classname
            parts = klass.split(".")
            mod = import_module(".".join(parts[:-1]))
            return getattr(mod, parts[-1])
        case tuple() | list():
            mod = import_module(".".join(klass[:-1]))
            return getattr(mod, klass[-1])
        case _:
            raise TypeError(klass)


def to_dotted_path(
    obj: Sequence[str] | str | type | types.ModuleType | Callable[..., Any] | griffe.Object,
) -> str:
    """Return dotted path for given input.

    Args:
        obj: Input to return dotted path for
    """
    match obj:
        case (str(), *_):
            return ".".join(obj)  # ty: ignore[no-matching-overload]
        case str():
            return obj
        case types.ModuleType():
            return obj.__name__
        case type() | Callable():
            return f"{obj.__module__}.{obj.__qualname__}"  # ty: ignore[missing-attribute]
        case griffe.Object():
            return obj.path
        case _:
            raise TypeError(obj)


@functools.cache
def list_classes(
    module: types.ModuleType | str | tuple[str, ...],
    *,
    type_filter: type | types.UnionType | None = None,
    module_filter: str | None = None,
    filter_by___all__: bool = False,
    predicate: Callable[[type], bool] | None = None,
    recursive: bool = False,
) -> list[type]:
    """Return list of classes from given module.

    Args:
        module: either a module or a path to a module in form of str or
                tuple of strings.
        type_filter: only return classes which are subclasses of given type.
        module_filter: filter by a module prefix.
        filter_by___all__: Whether to filter based on whats defined in __all__.
        predicate: filter classes based on a predicate.
        recursive: import all submodules recursively and also return their classes.
    """
    return list(
        iter_classes(
            module=module,
            type_filter=type_filter,
            module_filter=module_filter,
            filter_by___all__=filter_by___all__,
            predicate=predicate,
            recursive=recursive,
        )
    )


def iter_classes(
    module: types.ModuleType | str | tuple[str, ...],
    *,
    type_filter: type | types.UnionType | None = None,
    module_filter: str | None = None,
    filter_by___all__: bool = False,
    predicate: Callable[[type], bool] | None = None,
    recursive: bool = False,
    # _seen: set | None = None,
) -> Iterator[type]:
    """Yield classes from given module.

    Args:
        module: either a module or a path to a module in form of str or
                tuple of strings.
        type_filter: only yield classes which are subclasses of given type.
        module_filter: filter by a module prefix.
        filter_by___all__: Whether to filter based on whats defined in __all__.
        predicate: filter classes based on a predicate.
        recursive: import all submodules recursively and also yield their classes.
    """
    mod = to_module(module)
    if not mod:
        return
    if recursive:
        # seen = _seen or set()
        for submod in get_submodules(mod):
            # if submod not in seen:
            #     seen.add(submod)
            if submod.__name__.startswith(module_filter or ""):
                yield from iter_classes(
                    submod,
                    type_filter=type_filter,
                    module_filter=submod.__name__,
                    filter_by___all__=filter_by___all__,
                    predicate=predicate,
                    recursive=True,
                )
    for klass_name, kls in get_members(mod, inspect.isclass):
        has_all = hasattr(mod, "__all__")
        if filter_by___all__ and (not has_all or klass_name not in mod.__all__):
            continue
        if predicate and not predicate(kls):
            continue
        if type_filter is not None and not issubclass(kls, type_filter):
            continue
        if module_filter is not None and not kls.__module__.startswith(module_filter):
            continue
        yield kls


@functools.cache
def get_topmost_module_path(obj: Callable[..., Any]) -> str:
    """Return path of topmost module containing given class.

    If a class is imported in any of its parent modules, return that "shorter" path.

    So for a class "submodule.classmodule.Class", it could return "submodule.Class"

    Args:
        obj: Klass to get the path for.
    """
    to_search_for = obj.__self__ if hasattr(obj, "__self__") else obj
    path = obj.__module__ or to_search_for.__module__
    parts = path.split(".")
    while parts:
        with contextlib.suppress(TypeError):
            new_path = ".".join(parts)
            mod = import_module(new_path)
            objs = [i for _i_name, i in get_members(mod)]
            if to_search_for in objs:
                path = new_path
        parts = parts[:-1]
    return path


@functools.cache
def get_submodules(
    module: types.ModuleType | str | tuple[str, ...],
    filter_by___all__: bool = False,
) -> list[types.ModuleType]:
    """Return list of submodules of given module.

    Args:
        module: Module to return submodules from.
        filter_by___all__: Whether to only return submodules listed in __all__
    """
    mod = to_module(module, return_none=False)
    import pkgutil

    if hasattr(mod, "__path__"):
        path = mod.__path__
    elif mod.__file__:
        path = [mod.__file__]
    else:
        msg = f"Module {mod} has no path"
        raise ValueError(msg)
    names = [mod_name for _importer, mod_name, _ispkg in pkgutil.iter_modules(path)]
    if filter_by___all__:
        # filter before importing, so unlisted (e.g. optional) submodules are never imported
        export = mod.__all__ if hasattr(mod, "__all__") else []
        names = [name for name in names if name in export]
    return [load_module(f"{mod.__name__}.{name}") for name in names]
    # return [
    #     mod
    #     for name, mod in get_members(module, inspect.ismodule)
    #     if name.startswith(module.__name__)
    # ]


def load_module(mod: str) -> types.ModuleType:
    """Import a module which may be a script: `sys.exit()` is a failed import.

    Otherwise the build would end there, for `sys.exit()` even without an error.

    Args:
        mod: The module to import.

    Raises:
        ImportError: The module calls `sys.exit()` when it gets imported
    """
    try:
        return importlib.import_module(mod)
    except SystemExit as e:
        msg = f"{mod} calls sys.exit({'' if e.code is None else repr(e.code)}) when imported"
        raise ImportError(msg) from e


@functools.cache
def import_module(mod: str) -> types.ModuleType:
    """Cached version of `load_module`.

    Args:
        mod: The module to import.
    """
    return load_module(mod)


@functools.cache
def get_members(obj: object, predicate: Callable[[Any], Any] | None = None):
    """Cached version of inspect.getmembers.

    Members whose name is not a Python identifier are skipped: they can't be
    referenced by a dotted path. Pydantic, for example, stores parametrized
    generics such as `RootModel[Foo]` in the module namespace of the module
    that parametrizes them (with that module as `__module__`), so they would
    otherwise look like classes defined there.
    Members of a module which can't be loaded are skipped, too: with a lazy `__getattr__`,
    reading them imports other modules (which may need an optional dependency).

    Args:
        obj: Object to get members for
        predicate: Optional predicate for the members
    """
    if isinstance(obj, types.ModuleType):
        members = _get_module_members(obj)
        found = [i for i in members if predicate is None or predicate(i[1])]
    else:
        found = inspect.getmembers(obj, predicate)
    return [(name, member) for name, member in found if name.isidentifier()]


def _get_module_members(module: types.ModuleType) -> Iterator[tuple[str, Any]]:
    for name in sorted(dir(module)):
        try:
            member = getattr(module, name)
        except (Exception, SystemExit) as e:  # noqa: BLE001
            logger.debug("Skipping %s.%s: %r", module.__name__, name, e)
            continue
        yield name, member


@functools.cache
def import_file(path: str | os.PathLike[str]) -> types.ModuleType:
    """Import a module based on a file path.

    Args:
        path: Path which should get imported
    """
    p = pathlib.Path(path)
    if p.is_dir():
        msg = f"{path!r} is a directory."
        raise IsADirectoryError(msg)
    module_name = p.stem
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None:
        raise RuntimeError
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    assert spec.loader
    spec.loader.exec_module(module)
    return module


def to_callable(path: str | Callable[..., Any]) -> Callable[..., Any]:
    """Return a callable from a string describing the path to a Callable.

    If path already is a callable, return it without changes.
    Must be of format "module.path:object.fn"

    Args:
        path: The path to the callable to return.

    Returns:
        The callable object specified by the path or the original callable.

    Raises:
        TypeError: If the resolved object is not callable.
    """
    if callable(path):
        return path
    # Split at the last colon: a file path may contain one itself (Windows drive
    # letter, "C:\\docs\\build.py:build"), the object path after it never does.
    modname, sep, qualname = path.rpartition(":")
    if not sep or not modname or not qualname:
        msg = f"Expected 'module.path:object' or 'file.py:object', got {path!r}"
        raise ValueError(msg)
    obj = import_file(modname) if modname.endswith(".py") else import_module(modname)
    for attr in qualname.split("."):
        obj = getattr(obj, attr)
    if not callable(obj):
        msg = "Incorrect path"
        raise TypeError(msg)
    return obj


def get_code_name(obj: Any) -> str:
    """Get a title for an object representing code.

    Args:
        obj: The object to get a name for.
    """
    match obj:
        case types.CodeType():
            return obj.co_name
        case types.TracebackType():
            return obj.tb_frame.f_code.co_name
        case types.FrameType():
            return obj.f_code.co_name
        case Callable():
            return to_dotted_path(obj)
        case _:
            return obj.__name__

    # def collect_modules(
    #     self,
    #     *,
    #     recursive: bool = False,
    #     predicate: Callable[[types.ModuleType], bool] | None = None,
    #     submodule: types.ModuleType | str | tuple[Any, ...] | list | None = None,
    # ):
    #     """Collect submodules.

    #     Args:
    #         recursive: Collect recursively
    #         predicate: Module filter predicate
    #         submodule: Module to collect from. If None, collect from project module.
    #     """
    #     for module in self.iter_modules(
    #         recursive=recursive,
    #         predicate=predicate,
    #         submodule=submodule,
    #     ):
    #         self.submodules.add(module)

    # def iter_modules(
    #     self,
    #     *,
    #     submodule: types.ModuleType | str | tuple[Any, ...] | list | None = None,
    #     recursive: bool = False,
    #     predicate: Callable[[types.ModuleType], bool] | None = None,
    #     _seen: set | None = None,
    # ) -> Iterator[types.ModuleType]:
    #     """Iterate over all submodules of the module.

    #     Args:
    #         submodule: filter based on a submodule
    #         recursive: whether to only iterate over members of current module
    #                    or whether it should also include modules from submodules.
    #         predicate: filter modules based on a predicate.
    #     """
    #     mod = classhelpers.to_module(submodule) if submodule else self.module
    #     seen = _seen or set()
    #     if mod is None:
    #         return
    #     for submod_name, submod in inspect.getmembers(mod, inspect.ismodule):
    #         not_in_all = hasattr(mod, "__all__") and submod_name not in mod.__all__
    #         filtered_by_all = self.filter_by___all__ and not_in_all
    #         not_filtered_by_pred = predicate(submod) if predicate else True
    #         # if self.module_name in mod.__name__.split(".")
    #         if not filtered_by_all and not_filtered_by_pred:
    #             yield submod
    #         if recursive and submod not in seen:
    #             seen.add(submod)
    #             yield from self.iter_modules(
    #                 submodule=submod,
    #                 recursive=True,
    #                 predicate=predicate,
    #                 _seen=seen,
    #             )


if __name__ == "__main__":
    import mknodes as mk

    print(get_topmost_module_path(mk.MkCode.for_object))
    print(mk.MkCode.for_object.__qualname__)
