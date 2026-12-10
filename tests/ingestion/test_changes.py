import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from ingestion.changes import (
    ChangeDetectionError,
    DiffBase,
    changed_files,
    resolve_base,
)


def _run_git(cwd: Path, *args: str) -> str:
    git_bin = shutil.which("git")
    assert git_bin is not None
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"}
    }
    proc = subprocess.run(
        [git_bin, *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return proc.stdout.strip()


@pytest.fixture
def git_workspace(tmp_path: Path) -> tuple[Path, Path]:
    """Create a bare origin repo and a cloned working tree with an initial main commit."""
    origin = tmp_path / "origin.git"
    origin.mkdir()
    _run_git(origin, "init", "--bare", "-b", "main")

    work = tmp_path / "work"
    _run_git(tmp_path, "clone", str(origin), str(work))
    _run_git(work, "config", "user.name", "Test User")
    _run_git(work, "config", "user.email", "test@example.com")
    _run_git(work, "checkout", "-b", "main")

    (work / ".gitignore").write_text("*.ignored\n", encoding="utf-8")
    (work / "tracked.py").write_text("x = 1\n", encoding="utf-8")
    (work / "rename_me.py").write_text("y = 2\n", encoding="utf-8")
    _run_git(work, "add", ".")
    _run_git(work, "commit", "-m", "initial")
    _run_git(work, "push", "-u", "origin", "main")
    _run_git(work, "remote", "set-head", "origin", "main")
    return origin, work


def _write_event(tmp_path: Path, payload: object) -> Path:
    event_file = tmp_path / "event.json"
    event_file.write_text(json.dumps(payload), encoding="utf-8")
    return event_file


def test_resolve_base_github_pull_request(tmp_path: Path) -> None:
    event = _write_event(tmp_path, {"pull_request": {"base": {"sha": "abc1234"}}})
    result = resolve_base(
        env={
            "GITHUB_ACTIONS": "true",
            "GITHUB_EVENT_NAME": "pull_request",
            "GITHUB_EVENT_PATH": str(event),
        },
        repo_root=tmp_path,
    )
    assert result == DiffBase(ref="abc1234", reason="GitHub Actions pull_request base")


def test_resolve_base_github_push_normal_and_zero_sha(tmp_path: Path) -> None:
    normal_event = _write_event(tmp_path, {"before": "1234567890abcdef"})
    result = resolve_base(
        env={
            "GITHUB_ACTIONS": "true",
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_EVENT_PATH": str(normal_event),
        },
        repo_root=tmp_path,
    )
    assert result == DiffBase(
        ref="1234567890abcdef", reason="GitHub Actions push before SHA"
    )

    zero_event = _write_event(tmp_path, {"before": "0" * 40})
    zero_result = resolve_base(
        env={
            "GITHUB_ACTIONS": "true",
            "GITHUB_EVENT_NAME": "push",
            "GITHUB_EVENT_PATH": str(zero_event),
        },
        repo_root=tmp_path,
    )
    assert zero_result.ref is None
    assert "all-zeros" in zero_result.reason


@pytest.mark.parametrize("event_name", ["workflow_dispatch", "schedule"])
def test_resolve_base_github_full_refresh_events(
    tmp_path: Path, event_name: str
) -> None:
    result = resolve_base(
        env={"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": event_name},
        repo_root=tmp_path,
    )
    assert result == DiffBase(ref=None, reason=f"GitHub Actions {event_name}")


def test_resolve_base_github_errors(tmp_path: Path) -> None:
    with pytest.raises(ChangeDetectionError, match="Unsupported GitHub Actions event"):
        resolve_base(
            env={"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "release"},
            repo_root=tmp_path,
        )

    with pytest.raises(ChangeDetectionError, match="Unsupported GitHub Actions event"):
        resolve_base(env={"GITHUB_ACTIONS": "true"}, repo_root=tmp_path)

    with pytest.raises(ChangeDetectionError, match="GITHUB_EVENT_PATH"):
        resolve_base(
            env={"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "pull_request"},
            repo_root=tmp_path,
        )

    with pytest.raises(ChangeDetectionError, match="Cannot read"):
        resolve_base(
            env={
                "GITHUB_ACTIONS": "true",
                "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_EVENT_PATH": str(tmp_path / "missing.json"),
            },
            repo_root=tmp_path,
        )

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ChangeDetectionError, match="Invalid JSON"):
        resolve_base(
            env={
                "GITHUB_ACTIONS": "true",
                "GITHUB_EVENT_NAME": "push",
                "GITHUB_EVENT_PATH": str(bad_json),
            },
            repo_root=tmp_path,
        )

    list_json = _write_event(tmp_path, ["not", "an", "object"])
    with pytest.raises(ChangeDetectionError, match="Expected JSON object"):
        resolve_base(
            env={
                "GITHUB_ACTIONS": "true",
                "GITHUB_EVENT_NAME": "push",
                "GITHUB_EVENT_PATH": str(list_json),
            },
            repo_root=tmp_path,
        )

    missing_pr_sha = _write_event(tmp_path, {"pull_request": None})
    with pytest.raises(ChangeDetectionError, match="pull_request.base.sha"):
        resolve_base(
            env={
                "GITHUB_ACTIONS": "true",
                "GITHUB_EVENT_NAME": "pull_request",
                "GITHUB_EVENT_PATH": str(missing_pr_sha),
            },
            repo_root=tmp_path,
        )

    missing_before = _write_event(tmp_path, {"before": ""})
    with pytest.raises(ChangeDetectionError, match="before"):
        resolve_base(
            env={
                "GITHUB_ACTIONS": "true",
                "GITHUB_EVENT_NAME": "push",
                "GITHUB_EVENT_PATH": str(missing_before),
            },
            repo_root=tmp_path,
        )


def test_resolve_base_local_origin_head_and_fallback(
    git_workspace: tuple[Path, Path],
) -> None:
    _, work = git_workspace
    assert resolve_base(env={}, repo_root=work) == DiffBase(
        ref="origin/main", reason="local origin/HEAD"
    )

    _run_git(work, "remote", "set-head", "origin", "-d")
    assert resolve_base(env={}, repo_root=work) == DiffBase(
        ref="origin/main", reason="local origin/main fallback"
    )

    _run_git(work, "update-ref", "-d", "refs/remotes/origin/main")
    with pytest.raises(ChangeDetectionError, match="origin/main"):
        resolve_base(env={}, repo_root=work)


def test_changed_files_covers_all_working_tree_and_git_states(
    git_workspace: tuple[Path, Path],
) -> None:
    _, work = git_workspace
    assert changed_files("origin/main", repo_root=work) == frozenset()

    _run_git(work, "checkout", "-b", "feature")

    # Committed change + path with spaces
    (work / "committed.py").write_text("a = 1\n", encoding="utf-8")
    space_file = work / "dir with spaces" / "my file.py"
    space_file.parent.mkdir(parents=True)
    space_file.write_text("s = 1\n", encoding="utf-8")
    _run_git(work, "add", "committed.py", "dir with spaces/my file.py")
    _run_git(work, "commit", "-m", "feature commit")

    # Rename (with --no-renames, both old and new paths must appear)
    _run_git(work, "mv", "rename_me.py", "renamed.py")

    # Staged new file
    (work / "staged.py").write_text("b = 2\n", encoding="utf-8")
    _run_git(work, "add", "staged.py")

    # Unstaged modification
    (work / "tracked.py").write_text("x = 99\n", encoding="utf-8")

    # Untracked file + ignored file
    (work / "untracked.py").write_text("c = 3\n", encoding="utf-8")
    (work / "skip.ignored").write_text("ignored\n", encoding="utf-8")

    assert changed_files("origin/main", repo_root=work) == frozenset(
        {
            "committed.py",
            "dir with spaces/my file.py",
            "rename_me.py",
            "renamed.py",
            "staged.py",
            "tracked.py",
            "untracked.py",
        }
    )


def test_changed_files_uses_merge_base_when_origin_main_diverges(
    git_workspace: tuple[Path, Path], tmp_path: Path
) -> None:
    origin, work = git_workspace
    _run_git(work, "checkout", "-b", "feature")
    (work / "feature_only.py").write_text("f = 1\n", encoding="utf-8")
    _run_git(work, "add", "feature_only.py")
    _run_git(work, "commit", "-m", "feature work")

    # Advance origin/main from a separate clone
    other = tmp_path / "other"
    _run_git(tmp_path, "clone", str(origin), str(other))
    _run_git(other, "config", "user.name", "Other User")
    _run_git(other, "config", "user.email", "other@example.com")
    (other / "main_only.py").write_text("m = 1\n", encoding="utf-8")
    _run_git(other, "add", "main_only.py")
    _run_git(other, "commit", "-m", "main advances")
    _run_git(other, "push", "origin", "main")

    _run_git(work, "fetch", "origin")

    assert changed_files("origin/main", repo_root=work) == frozenset(
        {"feature_only.py"}
    )


@pytest.mark.parametrize("bad_ref", ["deadbeef" * 5, "--not-a-ref"])
def test_changed_files_invalid_or_unreachable_base_raises(
    git_workspace: tuple[Path, Path], bad_ref: str
) -> None:
    _, work = git_workspace
    with pytest.raises(ChangeDetectionError, match="merge-base"):
        changed_files(bad_ref, repo_root=work)
