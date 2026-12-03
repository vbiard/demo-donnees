import pandas as pd

INVALID_MARKERS = {
    "missing": "",
    "error": "ERROR",
    "unknown": "UNKNOWN",
}


def profile(df: pd.DataFrame) -> pd.DataFrame:
    """Count invalid values per column on a raw (all-text) DataFrame.

    Returns one row per column with the count of each invalid marker,
    the total of invalid values and its share of the rows.
    """
    counts = pd.DataFrame(
        {name: (df == marker).sum() for name, marker in INVALID_MARKERS.items()}
    )
    counts["total_invalid"] = counts.sum(axis=1)
    counts["pct_invalid"] = (counts["total_invalid"] / len(df) * 100).round(1)
    return counts.sort_values("total_invalid", ascending=False)


def rows_with_invalid(df: pd.DataFrame) -> pd.Series:
    """Boolean mask of rows that hold at least one invalid value."""
    return df.isin(INVALID_MARKERS.values()).any(axis=1)
