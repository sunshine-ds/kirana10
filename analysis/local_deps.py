"""Add dependencies installed into the project's optional .deps directory."""
import sys
from pathlib import Path

path = Path(__file__).resolve().parent / '.deps'
if path.is_dir():
    sys.path.insert(0, str(path))
