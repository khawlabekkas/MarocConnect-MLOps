# Dictionnaire des données — `internet_clean.csv`

**Projet :** MarocConnect · **Responsable :** Membre 1 (Data Engineering)
**Source :** ANRT via data.gov.ma, fichier `parc_internet.xlsx`, feuille `Parc_Internet`
**Produit par :** `dvc repro`, étape `prepare` (`python -m src.data.prepare`)
**Granularité :** 1 ligne = 1 trimestre (situation **à fin** de trimestre)
**Couverture :** 83 trimestres, de **2006Q1** à **2026Q3**, sans trou ni doublon

## Contrat pour le Membre 2

| Élément | Valeur |
|---|---|
| Clé temporelle | `period` (texte `AAAAQn`, ex. `2026Q3`), unique et triée |
| Variable cible | `total_internet`, en **abonnements** (entier), jamais vide |
| Relecture conseillée | `src.data.market.load_clean()` (convertit `period` en `Period` pandas) |

## Colonnes

Sauf mention contraire, l'unité est le **nombre d'abonnements** (entier). Les valeurs de l'ANRT, publiées en milliers, ont été multipliées par 1 000.

| Colonne | Code ANRT | Description | Unité source → livrée | Données à partir de | Manquants |
|---|---|---|---|---|---|
| `period` | — | Trimestre (`2006Q1`) | « T1-2006 » → `AAAAQn` | 2006Q1 | 0 |
| `period_end` | — | Dernier jour du trimestre (ISO `AAAA-MM-JJ`) | — | 2006Q1 | 0 |
| `year` | — | Année | — | 2006 | 0 |
| `quarter` | — | Numéro du trimestre (1–4) | — | — | 0 |
| **`total_internet`** | Q | **Parc Internet global (cible ML)** | milliers → abonnements | 2006Q1 | 0 |
| `adsl_total` | D | Parc ADSL, tous opérateurs | milliers → abonnements | 2006Q1 | 0 |
| `mobile_total` | H | Parc Internet mobile, tous opérateurs | milliers → abonnements | 2007Q2 | 0 (0 avant) |
| `ftth_total` | K | Parc fibre optique (FTTH) | **abonnés → abonnés** (pas ×1000) | 2015Q4 | 0 (0 avant) |
| `leased_lines` | L | Liaisons louées Internet | milliers → abonnements | 2006Q1 | 0 |
| `other_offers` | M | « Autres offres », telles que publiées (**inclut la FTTH avant 2019**) | milliers → abonnements | 2006Q1 | 0 |
| `other_offers_excl_ftth` | M − K | Autres offres **hors FTTH**, série homogène (colonne calculée) | abonnements | 2006Q1 | 0 |
| `internet_iam` | N | Parc Internet Itissalat Al-Maghrib (Maroc Telecom) | milliers → abonnements | 2006Q1 | 0 |
| `internet_orange` | O | Parc Internet Médi Telecom (Orange) | milliers → abonnements | 2008Q2 | 0 (0 avant) |
| `internet_inwi` | P | Parc Internet Wana Corporate (inwi) | milliers → abonnements | 2006Q1 | 0 |
| `adsl_iam` | A | ADSL Maroc Telecom | milliers → abonnements | 2006Q1 | 0 |
| `adsl_orange` | B | ADSL Orange | milliers → abonnements | 2018Q1 | 0 (0 avant) |
| `adsl_inwi` | C | ADSL inwi | milliers → abonnements | 2006Q1 | 0 |
| `mobile_iam` | E | Internet mobile Maroc Telecom | milliers → abonnements | 2008Q2 | 0 (0 avant) |
| `mobile_orange` | F | Internet mobile Orange | milliers → abonnements | 2008Q2 | 0 (0 avant) |
| `mobile_inwi` | G | Internet mobile inwi | milliers → abonnements | 2007Q2 | 0 (0 avant) |
| `mobile_data_only` | I | Mobile « Data only » (clés 3G/4G…) | milliers → abonnements | 2011Q1 | **20 (NaN avant 2011)** |
| `mobile_voice_data` | J | Mobile « Voix + Data » | milliers → abonnements | 2011Q1 | **20 (NaN avant 2011)** |
| `penetration_rate_pct` | R | Taux de pénétration de l'Internet | ratio → **%** (×100, 2 décimales) | 2010Q4 | **19 (NaN avant)** |

## Règles de nettoyage

1. **Périodes** : le texte « T*n*-AAAA » est converti en trimestre pandas `AAAAQn`, avec en plus la date de fin de trimestre.
2. **Unités** : toutes les séries de parc sont en abonnements entiers. Seule la FTTH était déjà publiée en abonnés. Les quelques valeurs décimales publiées depuis 2022 (ex. 39 539,083 milliers) sont arrondies à l'abonnement.
3. **Manquants structurels → 0** : quand l'offre n'existait pas encore (mobile avant 2007, Orange avant 2008, Orange ADSL avant 2018, FTTH avant T4-2015), la valeur est 0, ce qui est la réalité du marché.
4. **Manquants non mesurés → NaN** : quand l'ANRT ne publiait pas encore la décomposition (data-only / voix + data avant 2011, pénétration avant T4-2010), la valeur reste vide. On n'invente aucune donnée.
5. **Rupture FTTH 2019** : jusqu'en 2018, l'ANRT compte la FTTH dans « autres offres ». À partir de T1-2019, elle la compte à part. `other_offers_excl_ftth` corrige cette rupture.
6. **Tri et doublons** : les lignes sont triées par période, et un éventuel doublon est supprimé (on garde la dernière occurrence).

## Contrôles de validation (`src/data/validate.py`)

Tous ces contrôles sont bloquants : si l'un échoue, `dvc repro` s'arrête. Le résultat est enregistré dans `reports/validation_report.json`.

| Contrôle | Résultat actuel |
|---|---|
| Colonnes requises (`period`, `period_end`, `total_internet`) | OK |
| Aucun doublon de période | OK |
| Ordre chronologique | OK |
| Trimestres continus, sans trou | OK, 83 trimestres |
| Début en 2006Q1 | OK |
| Cible sans valeur manquante | OK |
| Aucune valeur négative | OK |
| ADSL total = somme des opérateurs | écart max 1 000 |
| Mobile total = somme des opérateurs | écart max 1 000 |
| Total = somme des opérateurs | écart max 1 000 |
| Total = ADSL + mobile + FTTH + liaisons louées + autres hors FTTH | écart max 5 173 |
| Mobile = data-only + voix+data (depuis 2011) | écart max 1 000 |
| Pénétration entre 0 et 200 % | OK, de 5,92 % à 118,93 % |

La tolérance des égalités comptables est de 6 000 abonnements. L'ANRT arrondit chaque série au millier, donc la somme de 5 séries peut s'écarter de quelques milliers du total publié.

## Autres sorties

| Fichier | Contenu |
|---|---|
| `data/processed/market_kpis.csv` | Pour chaque trimestre : croissance QoQ et YoY du total et de chaque technologie, parts par opérateur et par technologie, HHI, pénétration |
| `reports/kpi_summary.json` | KPI du dernier trimestre (dashboard « Overview » du Membre 3) |
| `reports/validation_report.json` | Résultat détaillé des contrôles |
