from pathlib import Path

import pytest

from ingestion.selection import affected_sources, import_closure
from ingestion.sources import SOURCES


def _write_files(root: Path, files: dict[str, str]) -> None:
    for rel_path, content in files.items():
        target = root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


@pytest.fixture
def fake_package(tmp_path: Path) -> Path:
    _write_files(
        tmp_path,
        {
            "fakepkg/__init__.py": "ROOT_CONST = 'root'\n",
            "fakepkg/shared.py": "from fakepkg import ROOT_CONST\nSHARED = ROOT_CONST\n",
            "fakepkg/deep.py": "from .shared import SHARED\n",
            "fakepkg/cycle_a.py": "from .cycle_b import B\nA = 1\n",
            "fakepkg/cycle_b.py": "from .cycle_a import A\nB = 2\n",
            "fakepkg/cli.py": "from fakepkg.sources import REGISTRY\n",
            "fakepkg/sources/__init__.py": (
                "from fakepkg.sources import a, b, c\n"
                "REGISTRY = {'a': a, 'b': b, 'c': c}\n"
            ),
            "fakepkg/sources/helper.py": "HELPER = True\n",
            "fakepkg/sources/a.py": (
                "import json\n"
                "from pathlib import Path\n"
                "from fakepkg.deep import SHARED\n"
                "from . import helper\n"
            ),
            "fakepkg/sources/b.py": (
                "import nonexistent_third_party\n"
                "from .. import ROOT_CONST\n"
                "from fakepkg.shared import SHARED\n"
            ),
            "fakepkg/sources/c.py": (
                "import fakepkg.shared\nfrom fakepkg.cycle_a import A\n"
            ),
        },
    )
    return tmp_path


def test_import_closure_transitive_relative_and_no_registry_coupling(
    fake_package: Path,
) -> None:
    closure = import_closure("fakepkg.sources.a", repo_root=fake_package)
    assert closure == frozenset(
        {
            "fakepkg/sources/a.py",
            "fakepkg/sources/helper.py",
            "fakepkg/deep.py",
            "fakepkg/shared.py",
            "fakepkg/__init__.py",
        }
    )
    assert "fakepkg/sources/__init__.py" not in closure


def test_import_closure_attribute_and_external_imports(fake_package: Path) -> None:
    closure = import_closure("fakepkg.sources.b", repo_root=fake_package)
    assert closure == frozenset(
        {
            "fakepkg/sources/b.py",
            "fakepkg/shared.py",
            "fakepkg/__init__.py",
        }
    )


def test_import_closure_handles_cycles(fake_package: Path) -> None:
    closure = import_closure("fakepkg.sources.c", repo_root=fake_package)
    assert closure == frozenset(
        {
            "fakepkg/sources/c.py",
            "fakepkg/cycle_a.py",
            "fakepkg/cycle_b.py",
            "fakepkg/shared.py",
            "fakepkg/__init__.py",
        }
    )


def test_import_closure_missing_root_module_raises(fake_package: Path) -> None:
    with pytest.raises(FileNotFoundError):
        import_closure("fakepkg.sources.does_not_exist", repo_root=fake_package)


def test_affected_sources_preserves_registry_order_and_ignores_unrelated(
    fake_package: Path,
) -> None:
    registry = {
        "c": "fakepkg.sources.c",
        "a": "fakepkg.sources.a",
        "b": "fakepkg.sources.b",
    }

    assert affected_sources(
        registry, ["fakepkg/shared.py"], repo_root=fake_package
    ) == [
        "c",
        "a",
        "b",
    ]
    assert affected_sources(
        registry, ["fakepkg/sources/helper.py"], repo_root=fake_package
    ) == ["a"]
    assert (
        affected_sources(
            registry,
            ["fakepkg/cli.py", "fakepkg/sources/__init__.py", "README.md"],
            repo_root=fake_package,
        )
        == []
    )


def test_real_ingestion_package_invariants() -> None:
    source_modules = {name: fn.__module__ for name, fn in SOURCES.items()}
    excluded_files = {
        "ingestion/sources/__init__.py",
        "ingestion/cli.py",
        "ingestion/changes.py",
        "ingestion/selection.py",
    }

    for name, module in source_modules.items():
        closure = import_closure(module)
        expected_own_file = f"{module.replace('.', '/')}.py"
        assert expected_own_file in closure, f"{name} missing own file in closure"
        assert closure.isdisjoint(excluded_files), (
            f"{name} unexpectedly coupled to {closure & excluded_files}"
        )

    assert affected_sources(source_modules, ["ingestion/storage.py"]) == [
        "cites_with_storage",
        "eurostat_with_storage",
        "iucn",
        "species_plus_with_storage",
    ]
    assert affected_sources(source_modules, ["ingestion/config.py"]) == [
        "eurostat",
        "species_plus",
        "cites_with_storage",
        "eurostat_with_storage",
        "iucn",
        "species_plus_with_storage",
    ]
    assert affected_sources(source_modules, ["ingestion/sources/eurostat/bulk.py"]) == [
        "eurostat",
        "eurostat_with_storage",
    ]
    assert affected_sources(source_modules, ["ingestion/sources/iucn.py"]) == ["iucn"]
    assert affected_sources(source_modules, ["ingestion/__init__.py"]) == list(
        SOURCES.keys()
    )
    assert affected_sources(source_modules, excluded_files) == []
