"""Draw the six figures used in the final paper (paper/main.tex).

Reads only CSV outputs of the other stages (run them first), so no LSEG calls. Writes PDFs to
data/USD/analysis/paper_figures/, which the paper includes directly. Uses LaTeX (pgf backend,
TeX Gyre Pagella) when pdflatex is installed so the figure text matches the paper; otherwise
falls back to matplotlib's own serif text.

Usage:
    .venv\\Scripts\\python run_paper_figures.py
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src import config as C
from src.paper_figures import make_all


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=C.DATA_DIR / "USD")
    a = ap.parse_args(argv)
    C.setup_logging("run_paper_figures")
    for p in make_all(a.data / "analysis"):
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
