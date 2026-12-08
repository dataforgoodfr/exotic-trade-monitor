"""Lance la collecte avec python -m ingestion.sources.eurostat."""

from ingestion.sources.eurostat.pipeline import run

if __name__ == "__main__":
    run()
