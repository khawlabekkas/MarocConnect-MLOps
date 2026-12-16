from src.data.ingest import SERIES, read_legend


def test_shape_and_periods(raw):
    assert raw.shape == (83, 1 + len(SERIES))
    assert raw["period_raw"].iloc[0] == "T1-2006"
    assert raw["period_raw"].iloc[-1] == "T3-2026"


def test_all_series_renamed(raw):
    for name, _ in SERIES.values():
        assert name in raw.columns


def test_legend_codes_A_to_R(raw):  # `raw` : ignoré si les données DVC sont absentes
    legend = read_legend()
    assert list(legend["code"]) == list("ABCDEFGHIJKLMNOPQR")
    assert legend.loc[legend.code == "K", "unit_source"].item() == "unités"


def test_known_raw_values(raw):
    first = raw.iloc[0]
    assert first["internet_total"] == 316
    assert first["adsl_total"] == 302
