"""Collecte Eurostat, accessible par la CLI et le wrapper Cellar."""

from ingestion.sources.eurostat.pipeline import run

__all__ = ["run"]
