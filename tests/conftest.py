import pandas as pd
import pytest

from src.data.clean import clean
from src.data.ingest import RAW_PATH, load_raw


@pytest.fixture(scope="session")
def raw() -> pd.DataFrame:
    # Le fichier ANRT est versionné par DVC, pas par Git : sans `dvc pull`
    # (ex. en CI), les tests qui en dépendent sont ignorés au lieu d'échouer.
    if not RAW_PATH.exists():
        pytest.skip("data/raw/parc_internet.xlsx absent : lancez `dvc pull`")
    return load_raw()


@pytest.fixture(scope="session")
def clean_df(raw) -> pd.DataFrame:
    return clean(raw)
