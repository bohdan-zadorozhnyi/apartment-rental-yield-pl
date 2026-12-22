"""Step 1: clean the raw Kaggle files.

Reads the 19 CSV files in the raw data folder (11 sale files, 8 rent files),
adds the month taken from each file name, applies one function per
cleaning decision, prints row counts before and after every step,
and writes compressed cleaned files to data/clean/.

Run from the project folder:
    python Scripts/clean_data.py                      # raw files in data/raw/
    python Scripts/clean_data.py --raw-dir OTHER_DIR  # raw files somewhere else
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_DIR / "data" / "raw"
CLEAN_DIR = PROJECT_DIR / "data" / "clean"


def main():
    """Read the raw folder from the command line, then run all cleaning steps in order."""
    parser = argparse.ArgumentParser(description="Clean the raw Kaggle files.")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR,
                        help="folder with the 19 Kaggle CSV files (default: data/raw)")
    args = parser.parse_args()
    raw_dir = args.raw_dir

    # TODO Stage 1


if __name__ == "__main__":
    main()
