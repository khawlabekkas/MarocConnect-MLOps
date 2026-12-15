
# Model Card — MarocConnect Ridge

### Identification

- **Modèle :** Ridge Regression
- **Version :** 1
- **Statut :** Champion candidat
- **Alpha :** 3.7574
- **Source :** ANRT / data.gov.ma
- **Observations :** 83
- **Variables :** 12
- **Horizons :** 1 à 4 trimestres

### Performances historiques

| Métrique | Validation | Test |
|---|---:|---:|
| MAE | 920,385 | 1,405,787 |
| RMSE | 1,173,977 | 1,568,876 |
| MAPE | 4.18% | 3.39% |
| R² | 0.9823 | -0.6632 |

### Explicabilité

- Additivité SHAP : validée
- Fidélité LIME : 0.999992
- Corrélation de Spearman : 0.9441
- Concordance Top 5 : 100%

### Utilisation

Prévision trimestrielle du nombre d'abonnements
Internet au Maroc et aide à la décision.

### Limites

- Historique limité à 83 observations.
- Risque de changements structurels.
- Variables temporelles corrélées.
- R² négatif sur le test final.
- Absence d'intervalles de prévision.
- Prévisions non garanties.

### Traçabilité

- **Registry :** MarocConnect_Ridge
- **Run ID :** bb15260a8e1149dbba1b5aeabc35b773
- **URI :** models:/MarocConnect_Ridge/1


### Protocole d'évaluation

Backtesting historique avant réentraînement final sur les 83 observations.