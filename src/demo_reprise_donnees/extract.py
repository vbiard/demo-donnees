from pathlib import Path

import kagglehub

DATASET = "ahmedmohamed2003/cafe-sales-dirty-data-for-cleaning-training"
RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"


def download_dataset(force: bool = False) -> Path:
    """Download the raw dataset into data/raw and return its path."""
    path = kagglehub.dataset_download(
        DATASET,
        output_dir=str(RAW_DIR),
        force_download=force,
    )
    return Path(path)
