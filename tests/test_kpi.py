import math

import pandas as pd
import pytest

from src.data.kpi import (cagr, hhi, market_table, operator_shares, qoq_growth,
                          summary_kpis, technology_shares, yoy_growth)


def test_qoq_growth():
    g = qoq_growth(pd.Series([100, 110, 99]))
    assert math.isnan(g.iloc[0])
    assert g.iloc[1] == pytest.approx(10.0)
    assert g.iloc[2] == pytest.approx(-10.0)


def test_yoy_growth():
    g = yoy_growth(pd.Series([100, 1, 1, 1, 120]))
    assert g.iloc[4] == pytest.approx(20.0)
    assert g.iloc[:4].isna().all()


def test_growth_from_zero_is_nan_not_inf():
    g = qoq_growth(pd.Series([0, 10]))
    assert math.isnan(g.iloc[1])


def test_cagr():
    assert cagr(100, 121, 2) == pytest.approx(10.0)
    with pytest.raises(ValueError):
        cagr(0, 10, 1)


def test_operator_shares_sum_to_100(clean_df):
    s = operator_shares(clean_df).sum(axis=1)
    assert (s.sub(100).abs() < 0.5).all()


def test_technology_shares_sum_to_100(clean_df):
    s = technology_shares(clean_df).sum(axis=1)
    assert (s.sub(100).abs() < 0.5).all()


def test_hhi_bounds(clean_df):
    h = hhi(operator_shares(clean_df))
    assert ((h > 0) & (h <= 10_000)).all()
    assert hhi(pd.DataFrame({"a": [100.0]})).iloc[0] == pytest.approx(10_000)


def test_market_table(clean_df):
    t = market_table(clean_df)
    assert len(t) == len(clean_df)
    assert {"period", "qoq_growth_pct", "yoy_growth_pct", "hhi_operators"} <= set(t.columns)


def test_summary_kpis(clean_df):
    k = summary_kpis(clean_df)
    assert k["last_period"] == "2026Q3"
    assert k["total_internet"] == 44_306_000
    assert k["leader_operator"] == "inwi"
    assert k["n_quarters"] == 83
    assert sum(k["operator_shares_pct"].values()) == pytest.approx(100, abs=0.5)
