from pathlib import Path

import kagglehub
import pandas as pd

DATASET = "ahmedmohamed2003/cafe-sales-dirty-data-for-cleaning-training/versions/1"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"
RAW_FILE = "dirty_cafe_sales.csv"


def download_dataset(force: bool = False) -> Path:
    """Download the raw dataset into data/raw and return its path."""
    path = kagglehub.dataset_download(
        DATASET,
        output_dir=str(RAW_DIR),
        force_download=force,
    )
    return Path(path)


def load_raw(path: Path | None = None) -> pd.DataFrame:
    """Load the raw CSV as text, without any type conversion or NA parsing.

    Keeping every value as a string preserves the dirty values ("ERROR",
    "UNKNOWN", empty) exactly as they appear in the source file.
    """
    path = path or RAW_DIR / RAW_FILE
    return pd.read_csv(path, dtype=str, keep_default_na=False)
