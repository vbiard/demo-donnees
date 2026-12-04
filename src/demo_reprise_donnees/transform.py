from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from demo_reprise_donnees.quality import INVALID_MARKERS
from demo_reprise_donnees.reference import MENU_PRICES

# Prices shared by several items cannot identify an item.
_price_counts = Counter(MENU_PRICES.values())
ITEM_BY_UNIQUE_PRICE = {
    price: item for item, price in MENU_PRICES.items() if _price_counts[price] == 1
}

# Payment method and location are optional: a missing value stays empty (NULL)
# instead of rejecting the row.
REQUIRED_COLUMNS = [
    "Item",
    "Quantity",
    "Price Per Unit",
    "Total Spent",
    "Transaction Date",
]


@dataclass
class CleaningResult:
    clean: pd.DataFrame
    rejected: pd.DataFrame
    report: pd.DataFrame


def normalize(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn invalid markers into NA and cast columns to their target types."""
    df = raw.replace(list(INVALID_MARKERS.values()), pd.NA)
    df["Quantity"] = pd.to_numeric(df["Quantity"]).astype("Int64")
    df["Price Per Unit"] = pd.to_numeric(df["Price Per Unit"]).astype("Float64")
    df["Total Spent"] = pd.to_numeric(df["Total Spent"]).astype("Float64")
    df["Transaction Date"] = pd.to_datetime(df["Transaction Date"])
    return df


# Each rule fills missing values in place and returns the number of cells fixed.


def price_from_item(df: pd.DataFrame) -> int:
    mask = df["Price Per Unit"].isna() & df["Item"].notna()
    df.loc[mask, "Price Per Unit"] = df.loc[mask, "Item"].map(MENU_PRICES)
    return int(mask.sum())


def item_from_price(df: pd.DataFrame) -> int:
    mask = df["Item"].isna() & df["Price Per Unit"].isin(ITEM_BY_UNIQUE_PRICE)
    df.loc[mask, "Item"] = df.loc[mask, "Price Per Unit"].map(ITEM_BY_UNIQUE_PRICE)
    return int(mask.sum())


def total_from_quantity_and_price(df: pd.DataFrame) -> int:
    mask = (
        df["Total Spent"].isna()
        & df["Quantity"].notna()
        & df["Price Per Unit"].notna()
    )
    df.loc[mask, "Total Spent"] = (
        df.loc[mask, "Quantity"] * df.loc[mask, "Price Per Unit"]
    )
    return int(mask.sum())


def price_from_total_and_quantity(df: pd.DataFrame) -> int:
    mask = (
        df["Price Per Unit"].isna()
        & df["Total Spent"].notna()
        & df["Quantity"].notna()
    )
    df.loc[mask, "Price Per Unit"] = (
        df.loc[mask, "Total Spent"] / df.loc[mask, "Quantity"]
    )
    return int(mask.sum())


def quantity_from_total_and_price(df: pd.DataFrame) -> int:
    candidates = (
        df["Quantity"].isna()
        & df["Total Spent"].notna()
        & df["Price Per Unit"].notna()
    )
    quantity = df.loc[candidates, "Total Spent"] / df.loc[candidates, "Price Per Unit"]
    # Only accept whole quantities: anything else would be a guess.
    quantity = quantity[quantity == quantity.round()]
    df.loc[quantity.index, "Quantity"] = quantity.astype("Int64")
    return len(quantity)


RULES: list[tuple[str, str, Callable[[pd.DataFrame], int]]] = [
    ("price_from_item", "Price deduced from the menu item", price_from_item),
    ("item_from_price", "Item deduced from a unique menu price", item_from_price),
    (
        "total_from_quantity_and_price",
        "Total = quantity x price",
        total_from_quantity_and_price,
    ),
    (
        "price_from_total_and_quantity",
        "Price = total / quantity",
        price_from_total_and_quantity,
    ),
    (
        "quantity_from_total_and_price",
        "Quantity = total / price",
        quantity_from_total_and_price,
    ),
]


def apply_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Apply deduction rules until nothing changes; return cells fixed per rule.

    Rules feed each other (e.g. a price recovered from the total can then
    identify the item), hence the loop until a fixed point is reached.
    """
    fixed = dict.fromkeys((name for name, _, _ in RULES), 0)
    while True:
        changed = 0
        for name, _, rule in RULES:
            n = rule(df)
            fixed[name] += n
            changed += n
        if not changed:
            break
    return pd.DataFrame(
        [(name, description, fixed[name]) for name, description, _ in RULES],
        columns=["rule", "description", "cells_fixed"],
    )


# Labels of the required columns in reject reasons, which are read by the business.
REJECT_LABELS = {
    "Item": "article",
    "Quantity": "quantité",
    "Price Per Unit": "prix unitaire",
    "Total Spent": "montant",
    "Transaction Date": "date",
}


def split_rejected(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate rows still missing a required value, with the reason why."""
    missing = df[REQUIRED_COLUMNS].isna()
    is_rejected = missing.any(axis=1)
    rejected = df[is_rejected].copy()
    rejected["Reject Reason"] = pd.Series(
        [
            "Non renseigné : " + ", ".join(REJECT_LABELS[column] for column in row.index[row])
            for _, row in missing[is_rejected].iterrows()
        ],
        index=rejected.index,
        dtype="str",
    )
    return df[~is_rejected].copy(), rejected


def clean(raw: pd.DataFrame) -> CleaningResult:
    """Run the full cleaning pipeline on the raw (all-text) dataset."""
    df = normalize(raw)
    report = apply_rules(df)
    clean_df, rejected = split_rejected(df)
    return CleaningResult(clean=clean_df, rejected=rejected, report=report)
