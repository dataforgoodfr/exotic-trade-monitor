from collections.abc import Callable
from pathlib import Path

import pytest
from click.testing import CliRunner

from ingestion import cli, storage
from ingestion.changes import ChangeDetectionError, DiffBase


@pytest.fixture
def fake_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[list[str], list[Path]]:
    """Patch CLI sources and storage helpers, returning recorded calls and published paths."""
    calls: list[str] = []
    published: list[Path] = []

    def _make_runner(name: str, module: str) -> Callable[[], Path]:
        def _run() -> Path:
            calls.append(name)
            return tmp_path / name / "last_version"

        _run.__module__ = module
        return _run

    all_sources = {
        "cites": _make_runner("cites", "ingestion.sources.cites"),
        "eurostat": _make_runner("eurostat", "ingestion.sources.eurostat.pipeline"),
        "species_plus": _make_runner("species_plus", "ingestion.sources.species_plus"),
        "iucn": _make_runner("iucn", "ingestion.sources.iucn"),
    }

    monkeypatch.setattr(cli, "SOURCES", all_sources)
    monkeypatch.setattr(storage, "has_credentials", lambda: True)
    monkeypatch.setattr(storage, "publish", lambda path: published.append(path))
    return calls, published


def test_cli_default_runs_all_sources_without_publishing(
    fake_sources: tuple[list[str], list[Path]],
) -> None:
    calls, published = fake_sources
    result = CliRunner().invoke(cli.main, [])
    assert result.exit_code == 0
    assert calls == ["cites", "eurostat", "species_plus", "iucn"]
    assert published == []


def test_cli_explicit_sources_case_insensitive_and_deduplicated(
    fake_sources: tuple[list[str], list[Path]],
) -> None:
    calls, published = fake_sources
    result = CliRunner().invoke(cli.main, ["EUROSTAT", "cites", "eurostat"])
    assert result.exit_code == 0
    assert calls == ["eurostat", "cites"]
    assert published == []


def test_cli_explicit_sources_with_publish(
    tmp_path: Path, fake_sources: tuple[list[str], list[Path]]
) -> None:
    calls, published = fake_sources
    result = CliRunner().invoke(cli.main, ["--publish", "cites", "eurostat"])
    assert result.exit_code == 0
    assert calls == ["cites", "eurostat"]
    assert published == [
        tmp_path / "cites" / "last_version",
        tmp_path / "eurostat" / "last_version",
    ]


def test_cli_publish_skips_when_source_returns_none(
    tmp_path: Path,
    fake_sources: tuple[list[str], list[Path]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls, published = fake_sources

    def _skip_iucn() -> None:
        calls.append("iucn")

    _skip_iucn.__module__ = "ingestion.sources.iucn"
    monkeypatch.setitem(cli.SOURCES, "iucn", _skip_iucn)

    result = CliRunner().invoke(cli.main, ["--publish", "cites", "iucn"])
    assert result.exit_code == 0
    assert calls == ["cites", "iucn"]
    assert published == [tmp_path / "cites" / "last_version"]
    assert "Skipping Cellar publish: iucn (no publishable output)" in result.output


def test_cli_publish_fails_fast_without_credentials(
    fake_sources: tuple[list[str], list[Path]], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, published = fake_sources
    monkeypatch.setattr(storage, "has_credentials", lambda: False)

    result = CliRunner().invoke(cli.main, ["--publish", "cites"])
    assert result.exit_code == 2
    assert calls == []
    assert published == []
    assert "CLEVER_KEY_ID and CLEVER_KEY_SECRET must be set" in result.output


def test_cli_publish_dry_run_skips_credentials_and_execution(
    fake_sources: tuple[list[str], list[Path]], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, published = fake_sources
    monkeypatch.setattr(storage, "has_credentials", lambda: False)

    result = CliRunner().invoke(cli.main, ["--publish", "--dry-run"])
    assert result.exit_code == 0
    assert calls == []
    assert published == []
    assert "Selected sources: cites, eurostat, species_plus, iucn" in result.output
    assert "Skipped sources: (none)" in result.output
    assert "Publish to Cellar: enabled" in result.output
    assert "Dry run: skipping execution." in result.output


def test_cli_changed_runs_and_publishes_only_affected_sources(
    tmp_path: Path,
    fake_sources: tuple[list[str], list[Path]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls, published = fake_sources
    monkeypatch.setattr(
        cli,
        "resolve_base",
        lambda: DiffBase(ref="origin/main", reason="local origin/main fallback"),
    )
    monkeypatch.setattr(
        cli,
        "changed_files",
        lambda base: frozenset(
            {
                "ingestion/sources/cites.py",
                "ingestion/sources/eurostat/bulk.py",
                "README.md",
            }
        ),
    )

    result = CliRunner().invoke(cli.main, ["--publish", "--changed"])
    assert result.exit_code == 0
    assert calls == ["cites", "eurostat"]
    assert published == [
        tmp_path / "cites" / "last_version",
        tmp_path / "eurostat" / "last_version",
    ]
    assert (
        "base=origin/main (local origin/main fallback), 3 changed file(s)"
        in result.output
    )
    assert "Selected sources: cites, eurostat" in result.output
    assert "Skipped sources: species_plus, iucn" in result.output
    assert "Publish to Cellar: enabled" in result.output


def test_cli_publish_changed_dry_run_skips_credentials(
    fake_sources: tuple[list[str], list[Path]], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, published = fake_sources
    monkeypatch.setattr(storage, "has_credentials", lambda: False)
    monkeypatch.setattr(
        cli,
        "resolve_base",
        lambda: DiffBase(ref="abc123", reason="GitHub Actions pull_request base"),
    )
    monkeypatch.setattr(
        cli,
        "changed_files",
        lambda base: frozenset({"ingestion/sources/cites.py"}),
    )

    result = CliRunner().invoke(cli.main, ["--publish", "--changed", "--dry-run"])
    assert result.exit_code == 0
    assert calls == []
    assert published == []
    assert (
        "base=abc123 (GitHub Actions pull_request base), 1 changed file(s)"
        in result.output
    )
    assert "Selected sources: cites" in result.output
    assert "Publish to Cellar: enabled" in result.output
    assert "Dry run: skipping execution." in result.output


def test_cli_changed_full_refresh_publishes_all(
    tmp_path: Path,
    fake_sources: tuple[list[str], list[Path]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls, published = fake_sources
    monkeypatch.setattr(
        cli,
        "resolve_base",
        lambda: DiffBase(ref=None, reason="GitHub Actions workflow_dispatch"),
    )

    result = CliRunner().invoke(cli.main, ["--publish", "--changed"])
    assert result.exit_code == 0
    assert calls == ["cites", "eurostat", "species_plus", "iucn"]
    assert published == [
        tmp_path / "cites" / "last_version",
        tmp_path / "eurostat" / "last_version",
        tmp_path / "species_plus" / "last_version",
        tmp_path / "iucn" / "last_version",
    ]
    assert (
        "Change detection: full refresh (GitHub Actions workflow_dispatch)"
        in result.output
    )


def test_cli_changed_empty_selection_exits_zero_without_credentials(
    fake_sources: tuple[list[str], list[Path]], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, published = fake_sources
    monkeypatch.setattr(storage, "has_credentials", lambda: False)
    monkeypatch.setattr(
        cli,
        "resolve_base",
        lambda: DiffBase(ref="origin/main", reason="local origin/HEAD"),
    )
    monkeypatch.setattr(
        cli,
        "changed_files",
        lambda base: frozenset({"ingestion/storage.py"}),
    )

    result = CliRunner().invoke(cli.main, ["--publish", "--changed"])
    assert result.exit_code == 0
    assert calls == []
    assert published == []
    assert "Selected sources: (none)" in result.output
    assert "Skipped sources: cites, eurostat, species_plus, iucn" in result.output
    assert "No sources to run." in result.output


@pytest.mark.parametrize(
    "args",
    [
        ["eurostat", "--changed"],
        ["eurostat", "--changed", "--publish"],
    ],
)
def test_cli_rejects_explicit_sources_with_changed(
    fake_sources: tuple[list[str], list[Path]], args: list[str]
) -> None:
    calls, published = fake_sources
    result = CliRunner().invoke(cli.main, args)
    assert result.exit_code == 2
    assert calls == []
    assert published == []
    assert "Cannot combine explicit SOURCES with --changed." in result.output


def test_cli_change_detection_error_exits_one(
    fake_sources: tuple[list[str], list[Path]], monkeypatch: pytest.MonkeyPatch
) -> None:
    calls, published = fake_sources

    def _boom() -> DiffBase:
        raise ChangeDetectionError("origin/main not found")

    monkeypatch.setattr(cli, "resolve_base", _boom)

    result = CliRunner().invoke(cli.main, ["--changed"])
    assert result.exit_code == 1
    assert calls == []
    assert published == []
    assert "origin/main not found" in result.output
