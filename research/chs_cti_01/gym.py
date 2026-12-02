"""Standalone pilot entry point, including when the checkout is not installed."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from spiral_ln.cti.reference import *  # noqa: F403 - preserve the pilot's public API
