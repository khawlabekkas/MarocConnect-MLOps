import pytest

from src.data.validate import DataValidationError, validate


def test_clean_dataset_passes(clean_df):
    results = validate(clean_df)
    assert all(r.passed for r in results)


def test_duplicate_detected(clean_df):
    import pandas as pd
    bad = pd.concat([clean_df, clean_df.tail(1)], ignore_index=True)
    with pytest.raises(DataValidationError, match="doublon"):
        validate(bad)


def test_gap_detected(clean_df):
    bad = clean_df.drop(index=10).reset_index(drop=True)
    with pytest.raises(DataValidationError, match="trimestres_continus"):
        validate(bad)


def test_unsorted_detected(clean_df):
    bad = clean_df.iloc[::-1].reset_index(drop=True)
    with pytest.raises(DataValidationError, match="ordre_chronologique"):
        validate(bad)


def test_negative_detected(clean_df):
    bad = clean_df.copy()
    bad.loc[5, "leased_lines"] = -1
    with pytest.raises(DataValidationError, match="valeurs_non_negatives"):
        validate(bad)


def test_identity_break_detected(clean_df):
    bad = clean_df.copy()
    bad.loc[50, "internet_iam"] = bad.loc[50, "internet_iam"] + 1_000_000
    with pytest.raises(DataValidationError, match="somme opérateurs"):
        validate(bad)


def test_missing_target_detected(clean_df):
    bad = clean_df.copy()
    bad["total_internet"] = bad["total_internet"].astype("Float64")
    bad.loc[3, "total_internet"] = None
    with pytest.raises(DataValidationError):
        validate(bad)
