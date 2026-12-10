import logging

import click

from ingestion.changes import ChangeDetectionError, changed_files, resolve_base
from ingestion.selection import affected_sources
from ingestion.sources import DEFAULT_SOURCES, PUBLISHED_SOURCES, SOURCES


@click.command()
@click.argument(
    "sources",
    nargs=-1,
    type=click.Choice(list(SOURCES.keys()), case_sensitive=False),
)
@click.option(
    "--changed",
    is_flag=True,
    help="Run only sources affected by git changes.",
)
@click.option(
    "--published-only",
    is_flag=True,
    help="Restrict selection to published sources.",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Print selected sources without running them.",
)
def main(
    sources: tuple[str, ...],
    changed: bool,
    published_only: bool,
    dry_run: bool,
) -> None:
    """Run data ingestion pipelines (default local sources, or specific sources)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    if sources and (changed or published_only):
        raise click.UsageError(
            "Cannot combine explicit SOURCES with --changed or --published-only."
        )

    if sources:
        selected = list(dict.fromkeys(name.lower() for name in sources))
        skipped = [name for name in SOURCES if name not in selected]
    else:
        candidates = PUBLISHED_SOURCES if published_only else DEFAULT_SOURCES
        if changed:
            try:
                diff_base = resolve_base()
                if diff_base.ref is None:
                    click.echo(f"Change detection: full refresh ({diff_base.reason})")
                    selected = list(candidates.keys())
                else:
                    changed_paths = changed_files(diff_base.ref)
                    click.echo(
                        f"Change detection: base={diff_base.ref} ({diff_base.reason}), "
                        f"{len(changed_paths)} changed file(s)"
                    )
                    source_modules = {
                        name: fn.__module__ for name, fn in candidates.items()
                    }
                    selected = affected_sources(source_modules, changed_paths)
            except ChangeDetectionError as exc:
                raise click.ClickException(str(exc)) from exc
        else:
            selected = list(candidates.keys())
        skipped = [name for name in candidates if name not in selected]

    if changed or dry_run:
        click.echo(f"Selected sources: {', '.join(selected) if selected else '(none)'}")
        click.echo(f"Skipped sources: {', '.join(skipped) if skipped else '(none)'}")

    if not selected:
        click.echo("No sources to run.")
        return

    if dry_run:
        click.echo("Dry run: skipping execution.")
        return

    for name in selected:
        click.echo(f"=== Running ingestion: {name} ===")
        SOURCES[name]()


if __name__ == "__main__":
    main()
