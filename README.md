# Suivi de portefeuille boursier

Pipeline de données complet : les cours de bourse sont téléchargés avec Python, stockés dans PostgreSQL, transformés en indicateurs financiers en SQL, puis présentés dans un tableau de bord Power BI.

**Python · PostgreSQL · SQL · Power BI (DAX) · Git**

![Vue d'ensemble du portefeuille](docs/images/vue_ensemble.jpg)

## English summary

End-to-end data pipeline that tracks a simulated stock portfolio of 8 US and French equities against the S&P 500 and the CAC 40.

- **Ingestion**: incremental and idempotent Python script (yfinance → PostgreSQL), about 20,000 daily prices since 2019.
- **Analytics**: SQL views built on window functions: returns, moving averages, drawdown, volatility, beta, Sharpe ratio, and portfolio value in euros with currency conversion.
- **Reporting**: Power BI star schema (2 dimensions, 3 fact tables), 19 DAX measures, 3 report pages.
- **Quality**: every SQL indicator is recomputed independently with pandas; 31 automated checks.

*The portfolio is simulated. This project is for educational purposes and is not investment advice.*

## Le tableau de bord

| Page | Question posée |
|---|---|
| Vue d'ensemble | Où en est le portefeuille ? |
| Détail par action | Comment évolue cette action, et fait-elle mieux que son indice ? |
| Risque vs marché | Le rendement paie-t-il le risque pris ? |

![Détail par action](docs/images/detail_action.jpg)

![Risque vs marché](docs/images/risque_marche.jpg)

### Ce qu'il montre au 28 décembre 2026

- Le portefeuille simulé vaut **24 190 €** pour **14 572 €** investis, soit **+66,0 %**, effet de change inclus.
- **La technologie pèse 47,3 % du portefeuille** : la performance dépend beaucoup d'Apple et de NVIDIA.
- **Seules NVIDIA et Apple ont un meilleur ratio de Sharpe que le S&P 500** (1,12 et 1,00, contre 0,69).
- **Coca-Cola et Sanofi sont défensives** (bêtas de 0,48 et 0,49), **NVIDIA est la plus sensible au marché** (1,87).

Les achats ont été choisis après coup pour tester les calculs : ces chiffres ne démontrent pas une stratégie.

## Architecture

```mermaid
flowchart LR
    A[Yahoo Finance] -->|yfinance| B[ingestion.py]
    B --> C[(PostgreSQL : tables)]
    C --> D[Vues SQL : indicateurs]
    D --> E[Vues SQL : modèle en étoile]
    E --> F[Power BI]
    D -.->|contrôle| G[pandas]
```

| Dossier | Contenu |
|---|---|
| `sql/` | Tables, données de départ et vues, numérotées dans l'ordre |
| `src/` | Ingestion, création des vues et contrôles |
| `powerbi/` | Projet Power BI au format texte (`.pbip`), lisible dans Git |
| `docs/` | [Journal de bord](docs/journal_de_bord.md) : choix techniques, erreurs rencontrées, résultats |
| `notebooks/` | Exploration des données |

## Les données

8 actions et leurs 2 indices de référence, en cours journaliers depuis janvier 2019 :

- **États-Unis (USD)** : Apple, NVIDIA, Coca-Cola, JPMorgan Chase, comparées au S&P 500
- **France (EUR)** : Sanofi, LVMH, Airbus, BNP Paribas, comparées au CAC 40

Le taux de change EUR/USD sert à calculer la valeur du portefeuille en euros.

## Les indicateurs

| Indicateur | Ce qu'il mesure | Calcul |
|---|---|---|
| Rendement journalier | Variation d'une séance à l'autre | `LAG` par instrument |
| Moyennes mobiles 20 et 50 | Tendance du cours | `AVG() OVER (ROWS ...)` |
| Volatilité annualisée | Ampleur des variations | Écart-type × √252 |
| Drawdown | Baisse depuis le plus haut atteint | `MAX() OVER` |
| Bêta | Sensibilité au marché | `REGR_SLOPE` sur les dates communes |
| Ratio de Sharpe | Rendement par unité de risque | Taux sans risque de 2 % (hypothèse) |

## Choix techniques

- **Ingestion idempotente** : une clé primaire (instrument, date) et `ON CONFLICT DO NOTHING` permettent de relancer le script sans créer de doublon.
- **Mise à jour par titre** : chaque titre repart de sa propre dernière date, car Paris et New York n'ont pas les mêmes jours fériés.
- **Bêta sur les dates communes** : l'action et son indice sont toujours comparés sur le même intervalle.
- **Deux devises, une conversion** : les montants investis sont convertis au taux du jour d'achat, la valeur au taux du jour.
- **Modèle en étoile** : un seul filtre met à jour toutes les tables liées.

## Qualité des données

Chaque indicateur SQL est recalculé avec pandas, sans passer par les vues, puis comparé.

| Script | Vérifie | Contrôles |
|---|---|---|
| `controle_indicateurs.py` | Rendements, base 100, moyennes mobiles | 10 |
| `controle_risque.py` | Volatilité, Sharpe, bêta, drawdown, portefeuille | 12 |
| `controle_modele.py` | Clés, calendrier et totaux du modèle en étoile | 9 |

## Installation

**Prérequis** : PostgreSQL (développé avec la version 18), conda, et Power BI Desktop (Windows) pour le tableau de bord.

**1. Récupérer le projet et créer l'environnement**

```bash
git clone https://github.com/deadboyohxn/suivi-portefeuille-boursier.git
cd suivi-portefeuille-boursier
conda env create -f environment.yml
conda activate suivi_boursier
```

**2. Configurer la connexion**

Créer une base `tracker_db` dans PostgreSQL, copier `.env.example` sous le nom `.env`, puis le remplir :

```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=tracker_db
DB_USER=postgres
DB_PASSWORD=votre_mot_de_passe
```

**3. Créer les tables**

Exécuter dans pgAdmin, dans cet ordre : `sql/01_schema.sql`, `sql/02_seed_instruments.sql`, `sql/04_taux_change.sql`.

> `01_schema.sql` supprime les tables existantes avant de les recréer.

**4. Charger les cours**

```bash
python src/ingestion.py
```

À lancer bourses fermées : en pleine séance, le cours du jour est provisoire.

**5. Ajouter les achats simulés et créer les vues**

Exécuter `sql/05_seed_transactions.sql` dans pgAdmin, puis :

```bash
python src/creer_vues.py
```

**6. Lancer les contrôles**

```bash
python src/controle_indicateurs.py
python src/controle_risque.py
python src/controle_modele.py
```

**7. Ouvrir le tableau de bord**

Ouvrir `powerbi/suivi_boursier.pbip` dans Power BI Desktop, cliquer sur **Actualiser** et saisir ses identifiants PostgreSQL.

Pour une mise à jour quotidienne, il suffit de relancer `python src/ingestion.py`, puis d'actualiser Power BI.

## Limites et pistes d'amélioration

- **Prix ajustés** : Yahoo recalcule l'historique après un dividende ou une division d'actions, mais les cours déjà en base ne sont pas mis à jour. Piste : une option de rechargement complet.
- **Portefeuille simplifié** : achats uniquement, sans frais, impôts ni ventes.
- **Lancement manuel** : l'ingestion pourrait être planifiée chaque soir.

---

*Projet pédagogique. Portefeuille simulé, données Yahoo Finance. Ne constitue pas un conseil en investissement.*
