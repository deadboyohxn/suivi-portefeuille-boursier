# Journal de bord — Suivi de portefeuille boursier

Ce journal retrace l'avancement du projet, les choix techniques que j'ai faits et pourquoi, les problèmes rencontrés et ce que j'en ai appris.

**Objectif du projet :** construire un pipeline complet de données boursières :
récupération des cours avec Python (yfinance) → stockage dans PostgreSQL → calcul d'indicateurs en SQL/Python → dashboard Power BI.

---

## J1 — Mise en place du projet (1er → 4 décembre 2026) ✅

### Objectif
Poser des fondations propres avant d'écrire la moindre ligne de pipeline : environnement reproductible, base de données prête, repo GitHub structuré, panier d'actions choisi et vérifié.

### Ce qui a été fait

**1. Environnement Python**
- Environnement conda dédié : `suivi_boursier` (Python 3.11).
- Librairies installées avec pip : `yfinance`, `pandas`, `sqlalchemy`, `psycopg2-binary`, `python-dotenv`, `jupyter`.
- Test d'import des librairies : OK.

**2. Base de données**
- PostgreSQL 18, base `tracker_db` (encodage UTF8) créée avec pgAdmin.
- Test de connexion : `SELECT current_database();` renvoie bien `tracker_db`.

**3. Configuration**
- Identifiants de connexion stockés dans un fichier `.env` (jamais versionné).
- Fichier `.env.example` versionné : il liste les variables à renseigner, sans les valeurs.
- Test de lecture avec `python-dotenv` : OK.

**4. Repo GitHub**
- Structure : `sql/`, `src/`, `notebooks/`, `powerbi/`, `docs/`, `data/`.
- `.gitignore` créé avant le premier commit (`.env`, `data/`, fichiers Python et Jupyter temporaires).
- Vérification sur GitHub : `.env` n'apparaît pas.

**5. Choix et test du panier** (voir le tableau plus bas)
- 8 actions (4 US, 4 françaises) + 2 indices de référence.
- Test des 10 tickers avec yfinance depuis le 1er janvier 2019 : tous renvoient des données.

**6. Schéma PostgreSQL** (`sql/01_schema.sql`)
- `instruments` : actions et indices dans une seule table, avec un lien de chaque action vers son indice de référence.
- `prix_journaliers` : une ligne par instrument et par jour de cotation.
- `transactions` : achats du portefeuille simulé.
- Script réexécutable : `DROP TABLE IF EXISTS` en tête (tables dépendantes supprimées en premier).

**7. Insertion du panier** (`sql/02_seed_instruments.sql`)
- Les 2 indices insérés en premier, puis les 8 actions.
- L'identifiant de l'indice de référence est récupéré par une sous-requête sur le ticker, jamais écrit en dur.
- Vérification par auto-jointure : 10 lignes, chaque action US pointe vers `^GSPC`, chaque action française vers `^FCHI`.

### Schéma de la base

```
instruments (1) ──< prix_journaliers (N)
     │  └── indice_de_ref_id → instruments (auto-référence : action → son indice)
     └──< transactions (N)
```

| Table | Clé primaire | Contraintes principales |
|---|---|---|
| `instruments` | `instrument_id` (identité) | `ticker` NOT NULL UNIQUE, `type_instrument` IN ('action', 'indice'), `devise` CHAR(3) NOT NULL, clé étrangère `indice_de_ref_id` vers `instruments` |
| `prix_journaliers` | (`instrument_id`, `date_cours`) | `cloture` NOT NULL et > 0, `plus_haut` >= `plus_bas`, clé étrangère vers `instruments` |
| `transactions` | `transaction_id` (identité) | `quantite` entier > 0, `prix_achat` > 0, clé étrangère vers `instruments` |

### Choix techniques et justifications

| Choix | Pourquoi |
|---|---|
| Un environnement conda par projet | Isoler les versions des librairies : mettre à jour une librairie pour un autre projet ne casse pas celui-ci. |
| `environment.yml` écrit à la main, versions figées (`==`) | J'ai installé les paquets avec pip, or `conda env export --from-history` ne voit pas les paquets pip. Figer les versions garantit que le projet fonctionnera encore dans 6 mois. |
| `requirements.txt` limité aux 6 dépendances directes | Un `pip freeze` listait ~105 paquets, dont `pywinpty` qui ne s'installe que sous Windows. Garder uniquement les dépendances directes : fichier lisible, installable sur tout OS, cohérent avec `environment.yml`. pip retrouve seul les dépendances transitives. |
| Identifiants dans `.env`, jamais dans le code | Séparer la configuration du code (principe 12-Factor App) : le code peut être publié sans risque et fonctionner en local comme sur un serveur. |
| `.gitignore` avant le premier commit | Un fichier commité reste dans l'historique Git même s'il est supprimé ensuite : un mot de passe qui fuit doit être changé. |
| Fichiers `.gitkeep` dans les dossiers vides | Git ne suit pas les dossiers vides ; sans eux, la structure n'apparaîtrait pas sur GitHub. |
| Messages de commit avec préfixe (`feat:`, `fix:`, `docs:`, `chore:`) | Convention *Conventional Commits* : historique lisible. Règle : un commit = un changement. |
| Historique depuis le 1er janvier 2019 | Environ 8 ans de données, période qui inclut le krach du Covid (2020) : drawdowns et volatilité intéressants à analyser. |
| Actions et indices dans une seule table `instruments` | Une seule table de prix suffit pour les deux ; le lien action → indice est une clé étrangère vers la même table (auto-référence), utilisée au J4 pour le bêta. |
| Clé technique `instrument_id` plutôt que le ticker | Un ticker peut changer (Facebook : `FB` → `META` en 2022). Le ticker reste `UNIQUE` pour éviter les doublons. |
| Clé primaire composée (`instrument_id`, `date_cours`) | Une ligne = un instrument à une date. Empêche les doublons quand le script d'ingestion est relancé (J2). |
| `NUMERIC(12,4)` pour les prix, jamais `float` | Type exact (en `float`, 0,1 + 0,2 ≠ 0,3). 4 décimales car les prix ajustés anciens sont petits (NVIDIA ≈ 3 $ en 2019 après ses divisions d'actions de 2021 et 2024). |
| Une seule colonne `cloture` | `history()` de yfinance renvoie des prix déjà ajustés des dividendes et des divisions d'actions : pas besoin de colonne `Adj Close`. |
| `CHECK` de bon sens sur les prix (`cloture > 0`, `plus_haut >= plus_bas`) | Contrôle qualité dès l'ingestion : une donnée corrompue est bloquée à l'entrée au lieu de fausser les rendements plus tard. |
| `transactions` : achats uniquement | Simplification volontaire : suffisant pour calculer la valeur et la plus-value du portefeuille. Clé technique, car on peut acheter deux fois la même action le même jour. |

### Le panier

| Société | Ticker | Type | Secteur | Place | Devise | Indice de réf. |
|---|---|---|---|---|---|---|
| Apple | AAPL | action | Technologie | Nasdaq | USD | ^GSPC |
| NVIDIA | NVDA | action | Technologie | Nasdaq | USD | ^GSPC |
| Coca-Cola | KO | action | Consommation | NYSE | USD | ^GSPC |
| JPMorgan Chase | JPM | action | Banque | NYSE | USD | ^GSPC |
| Sanofi | SAN.PA | action | Santé | Euronext Paris | EUR | ^FCHI |
| LVMH | MC.PA | action | Luxe | Euronext Paris | EUR | ^FCHI |
| Airbus | AIR.PA | action | Aéronautique | Euronext Paris | EUR | ^FCHI |
| BNP Paribas | BNP.PA | action | Banque | Euronext Paris | EUR | ^FCHI |
| S&P 500 | ^GSPC | indice | — | — | USD | — |
| CAC 40 | ^FCHI | indice | — | — | EUR | — |

**Logique du panier :**
- **6 secteurs différents** pour diversifier les profils.
- **Une banque de chaque côté (JPMorgan et BNP Paribas)** : secteur cohérent avec mon objectif de stage en finance, et comparaison directe US / France possible.
- **Des profils de risque contrastés** : des valeurs dynamiques (NVIDIA, bêta attendu > 1) face à des valeurs défensives (Coca-Cola, Sanofi, bêta attendu < 1). Ce contraste rendra la page « risque vs marché » du dashboard parlante.
- **Deux devises (USD et EUR)** : la devise de chaque instrument doit être stockée en base pour calculer correctement la valeur du portefeuille.

### Observations sur les données

Résultat du test des tickers (depuis le 01/01/2019) :

| Groupe | Nombre de lignes |
|---|---|
| Actions US + ^GSPC | 1 991 |
| Actions françaises | 2 030 |
| ^FCHI (CAC 40) | 2 028 |

- **Les calendriers de marché diffèrent.** La bourse de New York ferme ~10 jours par an (Thanksgiving, 4 juillet, etc.), Euronext Paris seulement ~5–6 (elle reste ouverte le 14 juillet, le 15 août, le 11 novembre). Environ 5 jours d'écart par an sur 8 ans ≈ 39 lignes.
- **Les données gratuites ont des trous.** Le CAC 40 a 2 lignes de moins que les actions françaises : la dernière séance n'était pas encore publiée par Yahoo, et une date manque dans l'historique.

**Conséquences pour la suite :**
- **J2 (ingestion)** : la mise à jour incrémentale doit repartir de la dernière date **de chaque ticker**, pas d'une date globale.
- **J3–J4 (calculs)** : pour le bêta, joindre les rendements de l'action et de son indice sur les **dates communes** uniquement. Pour la valeur du portefeuille, reprendre le dernier cours connu les jours où une seule bourse est ouverte.

### Problèmes rencontrés et solutions

| Problème | Cause | Solution / leçon |
|---|---|---|
| `environment.yml` invalide | Faute de frappe : `dependancies` au lieu de `dependencies`. Une clé mal écrite est ignorée sans erreur. | Toujours tester un fichier de configuration (recréer l'environnement à partir du fichier). |
| `.env` incorrect | `DB_USER=postgress` au lieu de `postgres` : la connexion aurait échoué au J2. | Relire les fichiers de configuration ; un test de connexion réelle détecte ce type d'erreur. |
| Push refusé par GitHub | Le README avait été créé sur le site de GitHub : le dépôt distant contenait un commit absent en local. | `git pull --rebase` puis `git push`. `git status` compare avec la dernière version connue du dépôt distant, pas la version en direct. |
| Premier script de test des tickers en erreur | Liste séparée par des `;`, `dat.history` au lieu de l'élément de la boucle, `period` au lieu de `start`, résultat non affiché. | Liste de tickers en texte, objet `Ticker` créé dans la boucle, `start="2019-01-01"`, `if df.empty: continue` pour ne pas planter sur un ticker vide. |
| Erreurs de syntaxe dans le schéma | `;` oublié entre deux `CREATE TABLE`, `CHECK IN (action, indice)` sans nom de colonne ni apostrophes, `FOREIGN KEY` sans parenthèses. | Chaque `CREATE TABLE` se termine par `);`. Les valeurs texte vont entre apostrophes. |
| Clé étrangère impossible à créer | Colonne `indice_de_ref` en `text` alors que `instrument_id` est en `bigint`. | Une clé étrangère doit avoir le même type que la colonne qu'elle référence. |
| Identifiant « 1 » consommé par une insertion refusée | Un compteur d'identité ne revient jamais en arrière, même si l'insertion échoue. | Ne jamais écrire un identifiant en dur : le retrouver par une sous-requête sur le ticker. |

### Notions clés retenues
- **Reproductibilité** : un projet doit pouvoir être réinstallé à l'identique par quelqu'un d'autre (`environment.yml`, versions figées).
- **Dépendances directes et transitives** : celles que mon code importe et celles dont mes librairies ont besoin.
- **`git add` / `commit` / `push`**, **`merge` ou `rebase`** : on ne rebase jamais un commit déjà poussé et partagé.
- **Qualité des données** : vérifier le nombre de lignes, les dates, les trous ; ne jamais supposer que la source est parfaite.
- **Dans pgAdmin**, le Query Tool s'exécute dans la base depuis laquelle il a été ouvert : toujours vérifier le nom de la base dans l'onglet.
- **Contraintes = qualité des données à la source** : `NOT NULL`, `UNIQUE`, `CHECK`, `FOREIGN KEY`.
- **Où placer un `CHECK`** : sur la ligne de la colonne s'il ne porte que sur elle, en bas de la table s'il compare plusieurs colonnes. Un `CHECK` laisse passer les valeurs `NULL`.
- **Ordre des scripts** : on supprime d'abord les tables qui dépendent des autres, on crée d'abord celles dont les autres dépendent.
- **Auto-jointure** : joindre une table avec elle-même (action ↔ son indice).

### Prochaine étape : J2
Script d'ingestion Python → PostgreSQL : propre, réexécutable sans doublons (`ON CONFLICT`), mise à jour incrémentale par ticker, gestion des erreurs.

---
