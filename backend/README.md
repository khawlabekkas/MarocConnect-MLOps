# MarocConnect — Livraison Membre 3 : API, monitoring et déploiement

Le Membre 3 intègre les modules de M1 (données) et de M2 (modèles). Il sert le modèle approuvé, garde l'historique et rend le système observable.
**M3 ne réentraîne aucun modèle et ne duplique pas le pipeline data** : l'API appelle `src.data.*`, `src.models.serving` et `src.pipelines.*`.

## 1. Démarrage

### Docker (démarrage complet)

```bash
cp .env.example .env          # adapter le mot de passe PostgreSQL
docker compose up --build
```

| Service | URL |
|---|---|
| Interface React | http://localhost:8080 |
| API + Swagger | http://localhost:8000/docs |
| Prefect UI | http://localhost:4200 |
| MLflow UI (registre) | http://localhost:5000 |
| PostgreSQL | localhost:5432 |

Les migrations Alembic sont appliquées automatiquement au démarrage de l'API.
`data/`, `reports/`, `mlflow/` et `delivery/models/` sont montés depuis l'hôte : après `dvc pull` (M1) et la restauration du registre (M2, `delivery/README.md` §6), l'API sert directement depuis MLflow.

### En local, sans Docker

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r backend/requirements.txt          # + delivery/requirements_models.txt pour MLflow
uvicorn backend.main:app --reload                # API sur :8000 (SQLite par défaut)

cd frontend && npm install && npm run dev        # interface sur :5173 (proxy /api -> :8000)
```

### Tests

```bash
pytest tests/test_api.py tests/test_monitoring.py
```

27 tests couvrent les contrats, la persistance, le retour arrière, les erreurs et alertes, la simulation et le rejet des fichiers incorrects.

## 2. Serving du modèle approuvé

`GET /api/forecasts?horizon=1..4` sert le modèle **actif** et indique la source réellement utilisée (`serving_source`) :

1. `mlflow` : registre MLflow, via `src.models.serving.predict` pour le champion de M2 ;
2. `portable` : modèles exportés par M2 (`delivery/models/<famille>`) ;
3. `report` : prévisions pré-calculées par M2 (`reports/ml/future_predictions.csv`).

Si une source est indisponible, l'API passe à la suivante, renseigne `fallback_reasons` et crée une alerte `serving`. Avec `SERVING_MODE=mlflow`, aucun repli n'est autorisé.
Chaque prévision est historisée (table `predictions`) avec le trimestre cible, l'origine, la version du modèle, le `run_id` et le hash du dataset.

**Retour arrière** : `POST /api/models/rollback` revient à la version servie précédente, ou au challenger de M2. `POST /api/models/{id}/activate` sert une version précise.
Ces opérations ne changent que la version servie par l'API. Les alias MLflow restent sous la gouvernance de M2.

## 3. Routes

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/health` | Santé : API, base, MLflow, Prefect, artefacts |
| GET | `/api/data/kpis` · `/history` · `/validation` | Fonctions M1 (dataset, sinon rapports) |
| POST | `/api/data/upload?save=` | Import ANRT validé par M1 ; fichier incorrect rejeté (422) |
| GET | `/api/forecasts` · `/history` | Prévision du modèle actif · historique |
| GET | `/api/models` · `/active` · `/comparison` | Versions, modèle servi, métriques validation/test |
| POST | `/api/models/rollback` · `/{id}/activate` · `/sync` | Retour arrière, activation, resynchronisation M2 |
| GET | `/api/pipeline/status` · `/runs` · `/prefect/runs` | État et étapes du flow, exécutions, polling Prefect |
| POST | `/api/pipeline/run` | Lance `marocconnect_pipeline` (409 si déjà en cours) |
| GET | `/api/monitoring/summary` · `/alerts` | Erreurs MAE/RMSE/MAPE par horizon, alertes |
| POST | `/api/monitoring/actuals` · `/actuals/sync` | Valeur réelle → calcul des erreurs + alertes |
| POST | `/api/monitoring/simulate` | Rejoue le test final de M2 (mode simulation, soutenance) |
| POST | `/api/monitoring/alerts/{id}/resolve` | Traiter une alerte |

## 4. Base de données (PostgreSQL, SQLAlchemy, Alembic)

Tables : `model_versions`, `predictions`, `actual_values`, `forecast_errors`, `alerts`, `pipeline_runs`. Migration initiale : `backend/migrations/versions/0001_initial.py`.

```bash
cd backend && alembic revision -m "..." && alembic upgrade head   # nouvelles migrations
```

## 5. Monitoring

- Quand une valeur réelle de Q arrive (saisie, import du dataset M1 ou nouveau trimestre), toutes les prévisions stockées pour ce trimestre sont évaluées : erreur et APE.
- Alerte `warning` dès 5 % d'APE, `critical` dès 10 % (`ALERT_WARNING_APE`, `ALERT_CRITICAL_APE`).
- La simulation rejoue les 20 prévisions du test final de M2 (2024Q4 → 2026Q3). Elle est marquée `simulation` et reste séparée du monitoring réel : elle ne crée pas d'alerte.
  Contrôle de cohérence : elle redonne la MAPE test publiée par M2 (Ridge : 3,39 %).
- Les pages se rafraîchissent par polling (5 à 15 s), sans rechargement.

## 6. Frontend

```
frontend/src/
  api/client.js          client Axios commun + tous les contrats REST
  hooks/usePolling.js    actualisation automatique
  layouts/               AppLayout (navigation commune) + navigation.js
  components/            ui.jsx (Card, StatCard, Table, Badge, Button…), StatusDot
  pages/Pipeline.jsx     M3 : état du flow, étapes, exécutions, Prefect, versions / retour arrière
  pages/Monitoring.jsx   M3 : santé, réel vs prévu, MAPE par horizon, alertes, saisie du réel
  pages/Placeholder.jsx  emplacements des pages M1 / M2
```

**Pour M1 et M2** : créez votre page dans `src/pages/`, puis remplacez le `Placeholder` correspondant dans `src/App.jsx`, au même chemin (`/overview`, `/market`, `/data`, `/forecasts`, `/models`). Réutilisez `endpoints` et les composants communs.

## 7. Kubernetes (kind)

Manifestes dans `k8s/` : PostgreSQL (Secret, PVC), API (2 réplicas, sondes startup / readiness / liveness sur `/api/health`, HPA 2 → 5 réplicas à 70 % CPU) et interface Nginx.
Procédure complète et commandes de démonstration : [k8s/README.md](../k8s/README.md).

```bash
kind create cluster --name marocconnect --config k8s/kind-config.yaml
docker build -t marocconnect-backend:latest -f backend/Dockerfile .
docker build -t marocconnect-frontend:latest frontend
kind load docker-image marocconnect-backend:latest marocconnect-frontend:latest --name marocconnect
kubectl apply -f k8s/namespace.yaml && kubectl apply -f k8s/postgres.yaml -f k8s/backend.yaml -f k8s/frontend.yaml
```

## 8. Intégration continue (GitHub Actions)

`.github/workflows/ci.yml` s'exécute à chaque push et pull request :

| Job | Contenu |
|---|---|
| `tests` | Pytest : API, monitoring et modules données M1 (les tests qui exigent les données DVC sont ignorés en CI) |
| `frontend` | `npm ci` + `npm run build` |
| `kubernetes` | Validation des manifestes `k8s/` avec kubeconform |
| `docker` | Build des images backend et frontend (sans publication) |

Les dépendances de l'image backend sont figées dans `backend/constraints-docker.txt` (résolution rapide et reproductible).

## 9. Limites

- Sur une machine sans `dvc pull` ni registre MLflow restauré, l'API fonctionne sur les rapports versionnés (source `report`). L'historique de Q est alors partiel (2014Q4 → 2026Q3, issu des rapports M2) : le champ `complete` vaut `false`.
- `POST /api/pipeline/run` exige Prefect et les dépendances de M1/M2 (incluses dans l'image Docker).
- Le pipeline complet, lancé dans Docker avec les vraies données DVC, reste à valider sur la machine de démonstration.
