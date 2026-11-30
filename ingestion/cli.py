import logging

import click

from ingestion.sources import DEFAULT_SOURCES, SOURCES


@click.command()
@click.argument(
    "sources",
    nargs=-1,
    type=click.Choice(list(SOURCES.keys()), case_sensitive=False),
)
def main(sources: tuple[str, ...]) -> None:
    """Run data ingestion pipelines (default local sources, or specific sources)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    selected = sources or tuple(DEFAULT_SOURCES.keys())
    for name in selected:
        click.echo(f"=== Running ingestion: {name} ===")
        SOURCES[name.lower()]()


if __name__ == "__main__":
    main()
