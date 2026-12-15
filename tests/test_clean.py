import pandas as pd

from src.data.clean import OUTPUT_COLUMNS, standardize_periods, to_csv_ready


def test_standardize_periods():
    df = pd.DataFrame({"period_raw": ["T1-2006", "T4-2026"], "x": [1, 2]})
    out = standardize_periods(df)
    assert list(out["period"].astype(str)) == ["2006Q1", "2026Q4"]
    assert list(out["period_end"].dt.strftime("%Y-%m-%d")) == ["2006-03-31", "2026-12-31"]
    assert "period_raw" not in out.columns


def test_schema_contract(clean_df):
    assert list(clean_df.columns) == OUTPUT_COLUMNS
    assert clean_df.columns[0] == "period"
    assert "total_internet" in clean_df.columns


def test_units_in_subscriptions(clean_df):
    # 316 milliers en T1-2006 -> 316 000 abonnements
    assert clean_df["total_internet"].iloc[0] == 316_000
    # FTTH déjà en abonnés : pas de multiplication
    assert clean_df["ftth_total"].iloc[-1] == 1_645_726
    assert clean_df["penetration_rate_pct"].iloc[-1] == 118.93


def test_decimals_rounded(clean_df):
    row = clean_df[clean_df["period"].astype(str) == "2023Q3"].iloc[0]
    assert row["total_internet"] == 39_539_083


def test_structural_zeros_and_unmeasured_nan(clean_df):
    first = clean_df.iloc[0]
    assert first["mobile_total"] == 0          # pas encore d'Internet mobile en 2006
    assert first["adsl_orange"] == 0
    assert pd.isna(first["mobile_data_only"])  # non mesuré avant 2011
    assert pd.isna(first["penetration_rate_pct"])


def test_no_missing_target(clean_df):
    assert clean_df["total_internet"].notna().all()


def test_ftth_harmonized(clean_df):
    y2017 = clean_df[clean_df["year"] == 2017]
    assert (y2017["other_offers_excl_ftth"] < y2017["other_offers"]).all()
    y2020 = clean_df[clean_df["year"] == 2020]
    assert (y2020["other_offers_excl_ftth"] == y2020["other_offers"]).all()


def test_csv_ready(clean_df):
    out = to_csv_ready(clean_df)
    assert out["period"].iloc[0] == "2006Q1"
    assert out["period_end"].iloc[0] == "2006-03-31"
