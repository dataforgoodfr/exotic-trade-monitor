"""Collecte Eurostat, accessible par la CLI et le wrapper Cellar."""

from .constants import OUTPUT_DIR
from .pipeline import run

__all__ = ["OUTPUT_DIR", "run"]
