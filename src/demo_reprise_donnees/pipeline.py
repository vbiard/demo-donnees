import pandas as pd

from demo_reprise_donnees.extract import download_dataset, load_raw
from demo_reprise_donnees.load import load
from demo_reprise_donnees.quality import rows_with_invalid
from demo_reprise_donnees.transform import clean


def run() -> pd.DataFrame:
    """Download, clean and load the dataset; return the migration summary."""
    download_dataset()
    raw = load_raw()
    result = clean(raw)
    loaded = load(result.clean, result.rejected)

    summary = pd.DataFrame(
        {
            "rows": [
                len(raw),
                int((~rows_with_invalid(raw)).sum()),
                loaded.rows_loaded,
                loaded.rows_rejected,
            ]
        },
        index=[
            "source",
            "valid without correction",
            "loaded after correction",
            "rejected",
        ],
    )
    summary["pct_of_source"] = (summary["rows"] / len(raw) * 100).round(1)
    return summary
