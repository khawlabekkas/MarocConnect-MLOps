
# MarocConnect — Livraison Membre 2

## 1. Objectif

Prévision trimestrielle du parc Internet au Maroc
à partir des données historiques de l'ANRT.

## 2. Modèles disponibles

- Naive
- Seasonal Naive
- Holt-Winters
- Ridge
- Random Forest
- XGBoost

Champion : Ridge Optimized, version 1.
Challenger : Holt-Winters Optimized, version 1.

## 3. Performances du champion

- MAPE validation : 4.1842 %
- MAPE test : 3.3918 %
- Dernière observation : 2026Q3
- Horizons disponibles : 1 à 4 trimestres

Le champion est sélectionné sur la validation,
et non sur le jeu de test.

## 4. Installation

Depuis la racine du projet :

    python -m pip install -r requirements.txt

Pour une utilisation uniquement prédictive :

    python -m pip install -r delivery/requirements_models.txt

## 5. Prédiction portable

    from delivery.portable_serving import predict

    result = predict(horizon=4)

Cette interface ne nécessite ni réentraînement
ni connexion au registre MLflow original.

Elle utilise le champion exporté lors de la livraison.

## 6. Restauration du registre MLflow

Utiliser un registre neuf.

Depuis la racine du projet, dans Python :

    from pathlib import Path
    from delivery.restore_registry import restore_registry
    from delivery.sync_registry import synchronize_registry

    db = Path("mlflow/mlflow.db").resolve()
    db.parent.mkdir(parents=True, exist_ok=True)

    tracking_uri = f"sqlite:///{db.as_posix()}"

    result = restore_registry(tracking_uri)

    synchronize_registry(
        result,
        "reports/ml/active_model.json"
    )

Les six modèles sont restaurés sans réentraînement.
Les nouveaux Run IDs sont synchronisés avec
le manifeste du modèle actif.

Configurer MLFLOW_TRACKING_URI avec cette URI
avant de démarrer les services.

## 7. Interface dynamique

    from src.models.serving import predict

    result = predict(horizon=4)

Cette interface utilise le champion actif
du registre MLflow.

Elle doit être privilégiée pour l'intégration FastAPI
avec la gouvernance Champion-Challenger.

## 8. Pipeline Prefect

Démarrer le serveur Prefect :

    prefect server start

Configurer l'API Prefect :

    prefect config set PREFECT_API_URL=http://127.0.0.1:4200/api

Exécuter le pipeline depuis Python :

    from src.pipelines.forecast_flow import marocconnect_pipeline

    result = marocconnect_pipeline()

Pour forcer une réévaluation :

    result = marocconnect_pipeline(force_retrain=True)

## 9. Rapports pour le dashboard

### Comparaison des modèles

- reports/ml/selected_global_metrics.csv
- reports/ml/selected_metrics_by_horizon.csv
- reports/ml/test_global_metrics.csv
- reports/ml/test_metrics_by_horizon.csv

### Prévisions

- reports/ml/future_predictions.csv
- Interface predict()

### Explainable AI

- reports/ml/xai/shap_global_importance.csv
- reports/ml/xai/shap_local_explanation.csv
- reports/ml/xai/lime_local_explanation.csv
- reports/ml/xai/model_card.json

### Gouvernance

- reports/ml/active_model.json
- reports/ml/governance/promotion_policy.json
- reports/ml/governance/promotion_decision.json

### Monitoring

- reports/ml/pipeline/pipeline_status.json
- reports/ml/pipeline/pipeline_scenarios.csv

Interface de consultation du statut :

    from src.pipelines.status import get_pipeline_status

    status = get_pipeline_status()

## 10. Validations réalisées

- Exportation des six modèles.
- Reproductibilité des prévisions.
- Chargement autonome dans un processus indépendant.
- Restauration dans un registre MLflow isolé.
- Synchronisation des alias et des Run IDs.
- Prédiction dynamique sur les quatre horizons.
- Exécution Prefect sans modification des données.
- Exécution Prefect avec réévaluation forcée.

## 11. Limites et précautions

- Le dataset contient 83 observations trimestrielles.
- Les prévisions ne disposent pas d'intervalles
  de confiance.
- Le parc Internet représente des abonnements,
  et non des personnes uniques.
- Les explications locales SHAP et LIME concernent H1.
- Les rapports historiques conservent les Run IDs
  d'origine.
- La restauration ne recrée pas tout l'historique MLflow.
- Le pipeline complet reste à tester sur la machine cible.
- Une promotion réelle après arrivée de nouvelles
  données reste à valider de bout en bout.
- Une nouvelle source Excel nécessite la mise à jour
  du suivi DVC.
- La fenêtre de test évolue avec les nouvelles données.
  Les résultats historiques restent conservés.
- En cas de conservation du champion après modification
  des données, vérifier sa date de fin d'entraînement.
- Après promotion, actualiser les explications XAI
  et les artefacts portables avant leur publication.
