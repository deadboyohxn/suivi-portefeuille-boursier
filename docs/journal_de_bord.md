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

---

## J2 — Script d'ingestion Python → PostgreSQL (7 → 13 décembre 2026) ✅

### Objectif
Écrire un script qui remplit `prix_journaliers` pour tous les instruments : **réexécutable sans doublons** (idempotent), **incrémental** (repart de la dernière date de chaque ticker), **robuste** (un ticker en erreur n'arrête pas les autres) et **lisible** (fonctions courtes, logs, résumé).

### Ce qui a été fait

**1. Module de connexion** (`src/db.py`)
- `get_engine()` lit les 5 variables du `.env`, vérifie qu'aucune ne manque (erreur explicite sinon), construit l'URL avec `URL.create()` et renvoie un engine SQLAlchemy.
- Bloc de test sous `if __name__ == "__main__":` : `SELECT current_database(), version();` → `tracker_db`, PostgreSQL 18.6.

**2. Script d'ingestion** (`src/ingestion.py`), une fonction = une responsabilité

| Fonction | Rôle |
|---|---|
| `get_instruments(engine)` | Lit la liste des `(instrument_id, ticker)` dans la table `instruments` |
| `get_last_date(engine, instrument_id)` | `MAX(date_cours)` en base pour cet instrument, ou `None` s'il n'a encore aucun prix |
| `download_prices(ticker, start)` | Télécharge les cours avec yfinance et les met au format de `prix_journaliers` (noms de colonnes, date sans fuseau, lignes sans clôture supprimées) |
| `insert_prices(engine, df)` | `INSERT ... ON CONFLICT (instrument_id, date_cours) DO NOTHING` en une transaction ; renvoie le nombre de lignes réellement insérées |
| `main()` | Pour chaque instrument : date de départ → téléchargement → ajout de `instrument_id` → insertion → log ; `try/except` par ticker ; résumé final |

```
instruments ──> pour chaque ticker :
   dernière date en base ? ── None ──> depuis 2019-01-01
                            └─ date ──> depuis le lendemain
   → yfinance → nettoyage → INSERT ... ON CONFLICT DO NOTHING → log
→ résumé : total inséré + tickers en échec
```

### Résultats
- **Test unitaire de l'insertion** (AIR.PA, novembre–décembre 2026) : 1er essai **30 lignes**, 2e essai **0 ligne** → idempotence prouvée. Les 30 lignes correspondent exactement aux jours ouvrés (21 en novembre à partir du 2 + 9 en décembre), le 11 novembre inclus (Euronext ouvert).
- **Chargement complet** : **20 174 lignes** pour les 10 instruments depuis le 1er janvier 2019. Cohérent avec le test du J1 (≈ 20 100 lignes) + les séances écoulées depuis.
- **2e lancement** : **0 ligne insérée** pour les 10 tickers.
- Prix stockés avec exactement 4 décimales (`191.7200` au lieu du `191.720001` de pandas) : le `NUMERIC(12,4)` arrondit à l'insertion.

### Choix techniques et justifications

| Choix | Pourquoi |
|---|---|
| Module `db.py` séparé | Principe DRY (*Don't Repeat Yourself*) : les scripts du J3 et du J4 réutiliseront `get_engine()` sans dupliquer le code de connexion. |
| `URL.create()` plutôt qu'une f-string | Gère les caractères spéciaux du mot de passe (`@`, `:`, `/`) qui casseraient une URL écrite à la main. |
| Vérification des variables du `.env` au démarrage | *Fail fast* : un message « DB_PASSWORD manquante » se corrige en 10 secondes, une erreur d'authentification obscure 50 lignes plus loin fait perdre du temps. |
| Liste des tickers lue en base, jamais écrite dans le code | La table `instruments` est la source de vérité : ajouter une action en SQL suffit, le script la prend en compte tout seul. |
| Incrémental **par ticker** (`MAX(date_cours)` de chaque instrument) | Les bourses n'ont pas le même calendrier (constaté au J1) : une date globale ferait rater des séances sur l'une des deux places. |
| Requêtes paramétrées (`:instrument_id`) | Protège contre l'injection SQL ; bonne habitude même quand la valeur vient de ma propre base. |
| `.dt.date` sur la date yfinance, jamais de conversion en UTC | yfinance donne minuit heure locale de la bourse ; minuit à Paris = 23 h UTC **la veille** : une conversion en UTC décalerait toutes les dates françaises d'un jour. |
| Colonnes **gardées** listées explicitement (`df[[...]]`) plutôt que supprimées | Plus robuste : si yfinance ajoute une colonne un jour, elle est écartée automatiquement. |
| `instrument_id` ajouté dans `main()`, pas dans `download_prices()` | `download_prices` ne connaît que le ticker ; seule `main` connaît à la fois le ticker et son id. Chaque fonction ne fait que ce qu'elle sait faire. |
| Insertion groupée (`df.to_dict("records")` + un seul `execute`) | SQLAlchemy envoie toutes les lignes en un appel (*executemany*) au lieu de 2 000 requêtes une par une. |
| `ON CONFLICT (instrument_id, date_cours) DO NOTHING` | Rend le script idempotent grâce à la clé primaire composée du J1. Deuxième filet de sécurité si la source renvoie des lignes déjà en base. |
| `engine.begin()` pour écrire | Transaction : commit automatique si tout passe, rollback sinon. Jamais d'insertion à moitié faite pour un ticker. |
| `try/except` **à l'intérieur** de la boucle | Un ticker en erreur est journalisé et listé dans le résumé, les autres continuent. |
| `logging` plutôt que `print` | Horodatage et niveau (INFO / WARNING / ERROR) sur chaque message ; `logging.exception` affiche la trace complète d'une erreur. Configuration (`basicConfig`) dans le bloc `__main__` : c'est le rôle du programme lancé, pas du module. |

### Problèmes rencontrés et solutions

| Problème | Cause | Solution / leçon |
|---|---|---|
| `SyntaxError` sur `python src/db.py` | Commande tapée dans l'interpréteur Python (`>>>`) au lieu du terminal. | `exit()` pour sortir ; les commandes (`python`, `git`, `conda`) se tapent dans le terminal. |
| `relation "prix_journaliers" does not exist` | Au J1, `01_schema.sql` s'était arrêté sur une erreur juste après la création d'`instruments` ; le script corrigé n'avait jamais été relancé en entier. Diagnostic par `information_schema.tables` : une seule table. | Relancer `01_schema.sql` puis `02_seed_instruments.sql` en entier. Après chaque modification d'un script de schéma, le relancer **en entier** et vérifier dans le catalogue. Vérifier l'état réel plutôt que supposer. |
| Ancien test exécuté en plus du nouveau | Deux blocs `if __name__ == "__main__":` dans le même fichier (l'ancien n'avait pas été supprimé). | Un seul point d'entrée, tout en bas du fichier. |
| `return get_instruments(requete)` | La fonction s'appelait elle-même → récursion infinie. | Une fonction renvoie son résultat (`return lignes`). |
| `len(instrument_id)` | Variable de boucle (un entier) confondue avec la liste. | `len(instruments)` : la liste au pluriel, l'élément au singulier. |
| `SELECT date_cours` sans `MAX` | Aurait renvoyé une date au hasard (pas d'ordre garanti sans `ORDER BY`) : bug invisible tant que la table est vide. | `SELECT MAX(date_cours)`. |
| `"Hight"` dans le `rename` | Faute de frappe : `rename` ignore sans erreur les clés qui n'existent pas. | Erreur détectée plus loin (`KeyError`) : relire les noms de colonnes. |
| Noms de colonnes sans guillemets dans `df[[...]]` et `dropna` | Python cherchait des variables, pas des textes. | En pandas, les noms de colonnes sont toujours des chaînes entre guillemets. |
| Fonctions appelées sans arguments dans `main()` | `get_last_date()`, `download_prices()`… alors que leur `def` attend des paramètres (`TypeError`). | Un appel doit correspondre à la définition : regarder la ligne `def` et passer les valeurs, dans l'ordre. |
| `start = timedelta(days=1)` | Une durée n'est pas une date. | `derniere_date + timedelta(days=1)` = le lendemain. |
| Lignes de test AIR.PA (nov.–déc. 2026) restées en base | L'incrémental serait reparti du 12 décembre et n'aurait jamais chargé 2019 → octobre 2026 pour AIR.PA. | `DELETE FROM prix_journaliers;` avant le chargement complet. L'incrémental suppose des données continues depuis la date de départ : il ne comble jamais un trou. |

### Notions clés retenues
- **Idempotence** : un traitement qu'on peut relancer sans changer le résultat ; qualité n°1 d'un pipeline.
- **Chargement incrémental vs complet** (*incremental load* / *full load*) et l'hypothèse de continuité de l'incrémental.
- **Upsert** : `INSERT ... ON CONFLICT DO NOTHING` / `DO UPDATE` ; les colonnes du `ON CONFLICT` doivent correspondre à une contrainte `PRIMARY KEY` ou `UNIQUE`.
- **Transaction** : tout ou rien (`engine.begin()` → commit ou rollback).
- **Requêtes paramétrées** contre l'injection SQL.
- **`if __name__ == "__main__"`** : séparer le code réutilisable (les fonctions) du code exécuté (le point d'entrée) ; importer un module ne doit pas déclencher d'effets de bord.
- **Portée d'une variable** : une variable créée dans une fonction n'existe que dans cette fonction.
- **Séquence / identité PostgreSQL** : des numéros uniques, pas forcément consécutifs (trous après un rollback ou une suppression).
- **`information_schema.tables`** : le catalogue de la base, premier réflexe quand une table « n'existe pas ».
- **Lire un traceback** : de bas en haut ; la dernière ligne donne l'erreur, les lignes de mon fichier donnent l'endroit.
- **`float` pour calculer, `NUMERIC` pour stocker**.
- **Broadcasting pandas** : affecter une seule valeur à une colonne la recopie sur toutes les lignes.

### Limites connues et pistes d'amélioration
- **Prix ajustés** : après un dividende ou une division d'actions, Yahoo recalcule tout l'historique passé, mais `DO NOTHING` ne met jamais à jour les lignes déjà en base. Piste : une option `--full` qui recharge tout avec `ON CONFLICT ... DO UPDATE`.
- **Lancement le week-end** : yfinance peut renvoyer la dernière séance déjà en base ; `ON CONFLICT` la filtre (0 ligne insérée).

### Prochaine étape : J3
SQL avancé : rendements journaliers, moyennes mobiles 20/50 jours, fonctions de fenêtre (`LAG`, `AVG() OVER`), création de vues.

---
