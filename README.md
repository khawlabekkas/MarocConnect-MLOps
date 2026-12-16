# MarocConnect — Partie Membre 1 : Data Engineering

Plateforme de prévision du parc Internet au Maroc (données ANRT, 2006Q1 → 2026Q3).
Cette branche (`membre1-data`) contient la **phase 1** : ingestion, nettoyage, analyse du marché, versionnement DVC et tests.

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Mac/Linux : source .venv/bin/activate)
pip install -r requirements.txt
```

## Utilisation

```bash
dvc repro          # Excel brut -> internet_clean.csv -> KPI (relance seulement ce qui a changé)
pytest             # 28 tests
dvc metrics show   # résumé validation + KPI
```

## Structure

```
data/raw/parc_internet.xlsx        Source ANRT (versionnée par DVC : parc_internet.xlsx.dvc)
data/processed/internet_clean.csv  Dataset propre (sortie DVC « prepare »)
data/processed/market_kpis.csv     Indicateurs de marché trimestriels (sortie DVC « kpi »)
src/data/ingest.py                 Lecture de l'Excel ANRT (légende, en-tête, codes A..R)
src/data/clean.py                  Périodes, unités, manquants, harmonisation FTTH
src/data/validate.py               13 contrôles bloquants (doublons, ordre, trous, cohérence)
src/data/kpi.py                    Fonctions statistiques : QoQ, YoY, TCAC, parts, HHI, KPI
src/data/eda.py                    Fonctions d'exploration et graphiques
src/data/prepare.py                Script de l'étape DVC « prepare »
src/data/market.py                 Script de l'étape DVC « kpi » + load_clean()
notebooks/01_ingestion_eda.ipynb   EDA du fichier brut
notebooks/02_analyse_marche.ipynb  Analyse du marché (croissance, parts, technologies, saisonnalité)
docs/data_dictionary.md            Dictionnaire des données et règles de nettoyage
tests/                             Tests Pytest (ingestion, nettoyage, validation, KPI)
dvc.yaml / dvc.lock                Pipeline DVC reproductible
reports/                           Rapports JSON et figures
```

## DVC et remote partagé

Le remote par défaut s'appelle `storage` et pointe vers un dossier local, `../dvc-storage`, à côté du projet. Pour partager les données avec le groupe, remplacez-le par un stockage commun, **une seule fois**, puis faites un commit de `.dvc/config` :

```bash
# Option A — DagsHub (gratuit, recommandé)
dvc remote modify storage url https://dagshub.com/<user>/marocconnect.dvc
dvc remote modify storage --local auth basic
dvc remote modify storage --local user <user>
dvc remote modify storage --local password <token>

# Option B — Google Drive (créer un dossier partagé, copier son ID depuis l'URL)
pip install dvc-gdrive
dvc remote modify storage url gdrive://<ID_DU_DOSSIER>

dvc push
```

Les identifiants passent par `--local` : ils sont stockés dans `.dvc/config.local`, qui n'est jamais commité.

## Livraison au Membre 2 (contrat fin J1)

```bash
git checkout membre1-data   # ou après merge
dvc pull                    # récupère parc_internet.xlsx + internet_clean.csv
```

```python
from src.data.market import load_clean
df = load_clean()                  # 83 trimestres, period = pandas Period (Q)
y = df.set_index("period")["total_internet"]   # cible, en abonnements
```

- **Schéma garanti :** `period` (unique, trié, continu) et `total_internet` (abonnements, sans manquant). Il est vérifié par `validate.py` et par les tests.
- **Points d'attention pour la modélisation :**
  - forte saisonnalité (T3 en hausse, environ +9 % en moyenne depuis 2016 ; T4 en baisse) ;
  - nette rupture de tendance après 2020 (TCAC ≈ 5,5 %/an sur 5 ans, contre 27 %/an sur 20 ans).
- **Fonctions réutilisables :** `src.data.kpi` (`summary_kpis`, `market_table`, `operator_shares`…). Le Membre 3 peut les appeler directement depuis l'API.

## Chiffres clés (2026Q3)

| KPI | Valeur |
|---|---|
| Parc Internet total | 44,3 millions d'abonnements |
| Croissance annuelle | +2,1 % |
| Taux de pénétration | 118,9 % |
| Leader | inwi (41,7 %), devant Maroc Telecom (30,6 %) et Orange (27,8 %) |
| Mobile | 93,2 % du parc |
| FTTH | 1,65 million d'abonnés (+27 % sur un an), au-dessus de l'ADSL depuis 2026Q1 |

## Membre 3 : API, monitoring et déploiement

Démarrage complet : `docker compose up --build`. L'interface est sur http://localhost:8080 et Swagger sur http://localhost:8000/docs.
Détails (routes, serving, retour arrière, monitoring) : [backend/README.md](backend/README.md).
