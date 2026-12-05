r"""Sobe a plataforma de estudos: .venv\Scripts\python.exe plataforma.py  (ou dois cliques em plataforma.bat)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pscpp.__main__ import main  # noqa: E402

main(["servidor", *sys.argv[1:]])
