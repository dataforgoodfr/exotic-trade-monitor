import ast
import importlib.util
from collections.abc import Iterable, Mapping
from pathlib import Path

from ingestion import REPO_ROOT


def _resolve_module_file(module: str, repo_root: Path) -> tuple[Path, bool] | None:
    """Resolve a dotted module name to ``(file_path, is_package)`` under ``repo_root``."""
    parts = module.split(".")
    if not module or any(not part for part in parts):
        return None

    package_init = repo_root.joinpath(*parts, "__init__.py")
    if package_init.is_file():
        return package_init, True

    module_file = repo_root.joinpath(*parts[:-1], f"{parts[-1]}.py")
    if module_file.is_file():
        return module_file, False

    return None


def _in_package(module: str, top_package: str) -> bool:
    return module == top_package or module.startswith(f"{top_package}.")


def _direct_imports(
    file_path: Path,
    current_module: str,
    is_package: bool,
    top_package: str,
    repo_root: Path,
) -> list[str]:
    """Return direct internal module dependencies declared in ``file_path``."""
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    pkg_context = current_module if is_package else current_module.rpartition(".")[0]
    targets: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _in_package(alias.name, top_package):
                    targets.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                rel = ("." * node.level) + (node.module or "")
                try:
                    base_module = importlib.util.resolve_name(rel, pkg_context)
                except (ImportError, ValueError):
                    continue
            else:
                if not node.module:
                    continue
                base_module = node.module

            if not _in_package(base_module, top_package):
                continue

            for alias in node.names:
                if alias.name == "*":
                    targets.append(base_module)
                    continue
                submodule = f"{base_module}.{alias.name}"
                if _resolve_module_file(submodule, repo_root) is not None:
                    targets.append(submodule)
                else:
                    targets.append(base_module)

    return targets


def import_closure(module: str, repo_root: Path = REPO_ROOT) -> frozenset[str]:
    """Return repo-relative POSIX paths of all internal modules reachable from ``module``.

    Implicit parent ``__init__.py`` execution is intentionally ignored so package
    registries (e.g. ``ingestion/sources/__init__.py``) do not couple unrelated sources.
    """
    resolved = _resolve_module_file(module, repo_root)
    if resolved is None:
        raise FileNotFoundError(f"Module {module!r} not found under {repo_root}")

    top_package = module.split(".", 1)[0]
    visited: set[str] = set()
    pending: list[str] = [module]
    files: set[str] = set()

    while pending:
        current = pending.pop()
        if current in visited:
            continue
        current_resolved = _resolve_module_file(current, repo_root)
        if current_resolved is None:
            continue
        visited.add(current)

        file_path, is_package = current_resolved
        files.add(file_path.relative_to(repo_root).as_posix())

        for target in _direct_imports(
            file_path, current, is_package, top_package, repo_root
        ):
            if (
                target not in visited
                and _resolve_module_file(target, repo_root) is not None
            ):
                pending.append(target)

    return frozenset(files)


def affected_sources(
    source_modules: Mapping[str, str],
    changed: Iterable[str],
    repo_root: Path = REPO_ROOT,
) -> list[str]:
    """Return source names whose static import closure intersects ``changed``, in registry order."""
    changed_set = {path.replace("\\", "/") for path in changed}
    return [
        name
        for name, module in source_modules.items()
        if import_closure(module, repo_root=repo_root) & changed_set
    ]
