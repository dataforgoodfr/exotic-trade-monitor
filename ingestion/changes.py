import json
import os
import shutil
import subprocess  # nosec B404 - fixed git invocations with shell=False
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from ingestion import REPO_ROOT


class ChangeDetectionError(RuntimeError):
    """Raised when the git diff base or changed file list cannot be determined."""


@dataclass(frozen=True)
class DiffBase:
    """Resolved comparison base for change detection (`ref=None` means full refresh)."""

    ref: str | None
    reason: str


def _git(args: Sequence[str], repo_root: Path) -> subprocess.CompletedProcess[str]:
    git_bin = shutil.which("git")
    if git_bin is None:
        raise ChangeDetectionError("git executable not found in PATH")
    return subprocess.run(  # nosec B603 - fixed git argv, shell=False
        [git_bin, *args],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _load_github_event(env: Mapping[str, str]) -> dict[str, object]:
    event_path_str = env.get("GITHUB_EVENT_PATH", "").strip()
    if not event_path_str:
        raise ChangeDetectionError("GITHUB_EVENT_PATH is not set")

    event_path = Path(event_path_str)
    try:
        raw = event_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ChangeDetectionError(
            f"Cannot read GitHub event payload at {event_path}: {exc}"
        ) from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ChangeDetectionError(
            f"Invalid JSON in GitHub event payload at {event_path}: {exc}"
        ) from exc

    if not isinstance(payload, dict):
        raise ChangeDetectionError(
            f"Expected JSON object in GitHub event payload at {event_path}"
        )
    return payload


def resolve_base(
    env: Mapping[str, str] = os.environ,
    repo_root: Path = REPO_ROOT,
) -> DiffBase:
    """Resolve the git diff base automatically from CI environment or local git remotes."""
    if env.get("GITHUB_ACTIONS") == "true":
        event_name = env.get("GITHUB_EVENT_NAME", "").strip()
        if event_name in {"workflow_dispatch", "schedule"}:
            return DiffBase(ref=None, reason=f"GitHub Actions {event_name}")

        if event_name == "pull_request":
            payload = _load_github_event(env)
            pull_request = payload.get("pull_request")
            base = pull_request.get("base") if isinstance(pull_request, dict) else None
            sha = base.get("sha") if isinstance(base, dict) else None
            if not isinstance(sha, str) or not sha.strip():
                raise ChangeDetectionError(
                    "Missing 'pull_request.base.sha' in GitHub pull_request event payload"
                )
            return DiffBase(ref=sha.strip(), reason="GitHub Actions pull_request base")

        if event_name == "push":
            payload = _load_github_event(env)
            before = payload.get("before")
            if not isinstance(before, str) or not before.strip():
                raise ChangeDetectionError(
                    "Missing 'before' SHA in GitHub push event payload"
                )
            before = before.strip()
            if set(before) == {"0"}:
                return DiffBase(
                    ref=None,
                    reason="GitHub Actions push with all-zeros before SHA",
                )
            return DiffBase(ref=before, reason="GitHub Actions push before SHA")

        raise ChangeDetectionError(f"Unsupported GitHub Actions event: {event_name!r}")

    symref = _git(
        ["symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"],
        repo_root,
    )
    if symref.returncode == 0 and symref.stdout.strip():
        return DiffBase(ref=symref.stdout.strip(), reason="local origin/HEAD")

    origin_main = _git(["rev-parse", "--verify", "--quiet", "origin/main"], repo_root)
    if origin_main.returncode == 0:
        return DiffBase(ref="origin/main", reason="local origin/main fallback")

    raise ChangeDetectionError(
        "Cannot determine diff base: neither 'origin/HEAD' nor 'origin/main' exists. "
        "Run 'git fetch origin' or configure 'origin/HEAD'."
    )


def changed_files(base: str, repo_root: Path = REPO_ROOT) -> frozenset[str]:
    """Return repo-relative POSIX paths changed since ``merge-base(base, HEAD)`` (including working tree)."""
    merge_base_proc = _git(["merge-base", "--end-of-options", base, "HEAD"], repo_root)
    if merge_base_proc.returncode != 0 or not merge_base_proc.stdout.strip():
        detail = merge_base_proc.stderr.strip() or "unknown git error"
        raise ChangeDetectionError(
            f"Cannot compute merge-base between {base!r} and HEAD: {detail}"
        )
    merge_base = merge_base_proc.stdout.strip()

    diff_proc = _git(
        ["diff", "--name-only", "-z", "--no-renames", merge_base, "--"],
        repo_root,
    )
    if diff_proc.returncode != 0:
        detail = diff_proc.stderr.strip() or "unknown git error"
        raise ChangeDetectionError(f"git diff failed against {merge_base}: {detail}")

    untracked_proc = _git(
        ["ls-files", "-z", "--others", "--exclude-standard"],
        repo_root,
    )
    if untracked_proc.returncode != 0:
        detail = untracked_proc.stderr.strip() or "unknown git error"
        raise ChangeDetectionError(f"git ls-files failed: {detail}")

    paths = [
        path
        for output in (diff_proc.stdout, untracked_proc.stdout)
        for path in output.split("\0")
        if path
    ]
    return frozenset(paths)
