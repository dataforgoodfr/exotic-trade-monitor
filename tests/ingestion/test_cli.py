from collections.abc import Callable

import pytest
from click.testing import CliRunner

from ingestion import cli
from ingestion.changes import ChangeDetectionError, DiffBase


@pytest.fixture
def fake_sources(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    def _make_runner(name: str, module: str) -> Callable[[], None]:
        def _run() -> None:
            calls.append(name)

        _run.__module__ = module
        return _run

    default_sources = {
        "eurostat": _make_runner("eurostat", "ingestion.sources.eurostat"),
        "species_plus": _make_runner("species_plus", "ingestion.sources.species_plus"),
    }
    published_sources = {
        "cites_with_storage": _make_runner(
            "cites_with_storage", "ingestion.sources.cites_with_storage"
        ),
        "iucn": _make_runner("iucn", "ingestion.sources.iucn"),
    }
    all_sources = {**default_sources, **published_sources}

    monkeypatch.setattr(cli, "DEFAULT_SOURCES", default_sources)
    monkeypatch.setattr(cli, "PUBLISHED_SOURCES", published_sources)
    monkeypatch.setattr(cli, "SOURCES", all_sources)
    return calls


def test_cli_default_runs_default_sources(fake_sources: list[str]) -> None:
    result = CliRunner().invoke(cli.main, [])
    assert result.exit_code == 0
    assert fake_sources == ["eurostat", "species_plus"]


def test_cli_explicit_sources_case_insensitive(fake_sources: list[str]) -> None:
    result = CliRunner().invoke(cli.main, ["EUROSTAT", "cites_with_storage"])
    assert result.exit_code == 0
    assert fake_sources == ["eurostat", "cites_with_storage"]


def test_cli_published_only(fake_sources: list[str]) -> None:
    result = CliRunner().invoke(cli.main, ["--published-only"])
    assert result.exit_code == 0
    assert fake_sources == ["cites_with_storage", "iucn"]


def test_cli_dry_run_skips_execution(fake_sources: list[str]) -> None:
    result = CliRunner().invoke(cli.main, ["--published-only", "--dry-run"])
    assert result.exit_code == 0
    assert fake_sources == []
    assert "Selected sources: cites_with_storage, iucn" in result.output
    assert "Skipped sources: (none)" in result.output
    assert "Dry run: skipping execution." in result.output


def test_cli_changed_runs_only_affected_sources(
    fake_sources: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cli,
        "resolve_base",
        lambda: DiffBase(ref="origin/main", reason="local origin/main fallback"),
    )
    monkeypatch.setattr(
        cli,
        "changed_files",
        lambda base: frozenset({"ingestion/sources/eurostat/bulk.py", "README.md"}),
    )

    result = CliRunner().invoke(cli.main, ["--changed"])
    assert result.exit_code == 0
    assert fake_sources == ["eurostat"]
    assert (
        "base=origin/main (local origin/main fallback), 2 changed file(s)"
        in result.output
    )
    assert "Selected sources: eurostat" in result.output
    assert "Skipped sources: species_plus" in result.output


def test_cli_published_only_changed_dry_run(
    fake_sources: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cli,
        "resolve_base",
        lambda: DiffBase(ref="abc123", reason="GitHub Actions pull_request base"),
    )
    monkeypatch.setattr(
        cli,
        "changed_files",
        lambda base: frozenset({"ingestion/storage.py"}),
    )

    result = CliRunner().invoke(
        cli.main, ["--published-only", "--changed", "--dry-run"]
    )
    assert result.exit_code == 0
    assert fake_sources == []
    assert (
        "base=abc123 (GitHub Actions pull_request base), 1 changed file(s)"
        in result.output
    )
    assert "Selected sources: cites_with_storage, iucn" in result.output
    assert "Dry run: skipping execution." in result.output


def test_cli_changed_full_refresh(
    fake_sources: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cli,
        "resolve_base",
        lambda: DiffBase(ref=None, reason="GitHub Actions workflow_dispatch"),
    )

    result = CliRunner().invoke(cli.main, ["--published-only", "--changed"])
    assert result.exit_code == 0
    assert fake_sources == ["cites_with_storage", "iucn"]
    assert (
        "Change detection: full refresh (GitHub Actions workflow_dispatch)"
        in result.output
    )


def test_cli_changed_empty_selection_exits_zero(
    fake_sources: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        cli,
        "resolve_base",
        lambda: DiffBase(ref="origin/main", reason="local origin/HEAD"),
    )
    monkeypatch.setattr(
        cli,
        "changed_files",
        lambda base: frozenset({"ingestion/cli.py"}),
    )

    result = CliRunner().invoke(cli.main, ["--published-only", "--changed"])
    assert result.exit_code == 0
    assert fake_sources == []
    assert "Selected sources: (none)" in result.output
    assert "Skipped sources: cites_with_storage, iucn" in result.output
    assert "No sources to run." in result.output


@pytest.mark.parametrize(
    "args",
    [
        ["eurostat", "--changed"],
        ["eurostat", "--published-only"],
        ["eurostat", "--changed", "--published-only"],
    ],
)
def test_cli_rejects_explicit_sources_with_selection_flags(
    fake_sources: list[str], args: list[str]
) -> None:
    result = CliRunner().invoke(cli.main, args)
    assert result.exit_code == 2
    assert fake_sources == []
    assert "Cannot combine explicit SOURCES" in result.output


def test_cli_change_detection_error_exits_one(
    fake_sources: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def _boom() -> DiffBase:
        raise ChangeDetectionError("origin/main not found")

    monkeypatch.setattr(cli, "resolve_base", _boom)

    result = CliRunner().invoke(cli.main, ["--changed"])
    assert result.exit_code == 1
    assert fake_sources == []
    assert "origin/main not found" in result.output
