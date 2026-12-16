"""Paths shared by the laboratory and the standalone experiments."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
TRIALS = DATA_DIR / "trials"
CERTIFICATES = DATA_DIR / "certificates"
NATIVE = ROOT / "native"
