import pandas as pd
import pytest

from src.data.clean import clean
from src.data.ingest import load_raw


@pytest.fixture(scope="session")
def raw() -> pd.DataFrame:
    return load_raw()


@pytest.fixture(scope="session")
def clean_df(raw) -> pd.DataFrame:
    return clean(raw)
