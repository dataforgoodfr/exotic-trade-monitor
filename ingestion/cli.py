import logging

import click

from ingestion import storage
from ingestion.changes import ChangeDetectionError, changed_files, resolve_base
from ingestion.selection import affected_sources
from ingestion.sources import SOURCES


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
    "--publish",
    is_flag=True,
    help="Publish each source's output directory to Cellar after extraction.",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Print selected sources without running them.",
)
def main(
    sources: tuple[str, ...],
    changed: bool,
    publish: bool,
    dry_run: bool,
) -> None:
    """Run data ingestion pipelines (all sources, or specific sources)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    if sources and changed:
        raise click.UsageError("Cannot combine explicit SOURCES with --changed.")

    if sources:
        selected = list(dict.fromkeys(name.lower() for name in sources))
        skipped = [name for name in SOURCES if name not in selected]
    else:
        if changed:
            try:
                diff_base = resolve_base()
                if diff_base.ref is None:
                    click.echo(f"Change detection: full refresh ({diff_base.reason})")
                    selected = list(SOURCES.keys())
                else:
                    changed_paths = changed_files(diff_base.ref)
                    click.echo(
                        f"Change detection: base={diff_base.ref} ({diff_base.reason}), "
                        f"{len(changed_paths)} changed file(s)"
                    )
                    source_modules = {
                        name: fn.__module__ for name, fn in SOURCES.items()
                    }
                    selected = affected_sources(source_modules, changed_paths)
            except ChangeDetectionError as exc:
                raise click.ClickException(str(exc)) from exc
        else:
            selected = list(SOURCES.keys())
        skipped = [name for name in SOURCES if name not in selected]

    if changed or dry_run:
        click.echo(f"Selected sources: {', '.join(selected) if selected else '(none)'}")
        click.echo(f"Skipped sources: {', '.join(skipped) if skipped else '(none)'}")
        if publish:
            click.echo("Publish to Cellar: enabled")

    if not selected:
        click.echo("No sources to run.")
        return

    if dry_run:
        click.echo("Dry run: skipping execution.")
        return

    if publish and not storage.has_credentials():
        raise click.UsageError(
            "CLEVER_KEY_ID and CLEVER_KEY_SECRET must be set when using --publish."
        )

    for name in selected:
        click.echo(f"=== Running ingestion: {name} ===")
        output_dir = SOURCES[name]()
        if publish:
            if output_dir is None:
                click.echo(
                    f"=== Skipping Cellar publish: {name} (no publishable output) ==="
                )
            else:
                click.echo(f"=== Publishing to Cellar: {name} ({output_dir}) ===")
                storage.publish(output_dir)


if __name__ == "__main__":
    main()
