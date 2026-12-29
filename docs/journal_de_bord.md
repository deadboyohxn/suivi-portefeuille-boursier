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

## J3 — Indicateurs en SQL (validé le 29 décembre 2026) ✅

### Objectif
Calculer en SQL les rendements journaliers, la base 100, les moyennes mobiles 20/50 séances et la tendance, puis **prouver** que les résultats sont justes.

### Ce qui a été fait
- `sql/03_vues_indicateurs.sql` : deux vues, `v_rendements_journaliers` et `v_moyennes_mobiles`.
- `src/creer_vues.py` : exécute tous les fichiers `sql/*_vues_*.sql` en une seule transaction.
- `src/controle_indicateurs.py` : 10 contrôles (comptages attendus + recalcul indépendant avec pandas).

### Résultats
- **Ingestion** : 100 nouvelles lignes (10 séances × 10 instruments, du 14 au 28 décembre) → **20 274 lignes**.
- **Contrôle : 10/10.** 10 rendements `NULL` (la 1re séance de chaque instrument), 20 084 valeurs de `mm20`, 19 784 de `mm50`, valeurs identiques à pandas.
- **Base comparée à un téléchargement complet de Yahoo** : aucune séance manquante, aucun écart de prix supérieur à 0,01 %.

Situation au 28 décembre 2026 (base 100 au 2 janvier 2019) :

| Ticker | Clôture | Base 100 | MM20 | MM50 | Tendance |
|---|---|---|---|---|---|
| NVDA | 141,85 | 4 216,8 | 137,12 | 165,52 | baissière |
| AAPL | 343,76 | 918,9 | 342,68 | 345,62 | baissière |
| BNP.PA | 96,46 | 398,6 | 93,09 | 91,29 | haussière |
| JPM | 311,42 | 388,9 | 309,12 | 323,99 | baissière |
| ^GSPC | 7 418,97 | 295,6 | 7 247,46 | 7 399,19 | baissière |
| AIR.PA | 209,40 | 275,0 | 201,41 | 199,07 | haussière |
| KO | 94,86 | 257,0 | 94,40 | 94,78 | baissière |
| SAN.PA | 100,68 | 185,6 | 98,93 | 89,56 | haussière |
| ^FCHI | 8 401,16 | 179,2 | 8 258,67 | 8 143,53 | haussière |
| MC.PA | 375,50 | 171,4 | 382,09 | 386,63 | baissière |

### Choix techniques et justifications

| Choix | Pourquoi |
|---|---|
| Des vues, pas des tables | Une vue ne stocke rien : elle est à jour dès que l'ingestion a tourné. |
| `LAG` partitionné par instrument | Rendement par rapport à la séance précédente **du même instrument**, sans auto-jointure ni calcul de dates (week-ends, jours fériés). |
| `ROWS BETWEEN 19 PRECEDING AND CURRENT ROW` | Sans cette précision, `AVG() OVER (ORDER BY ...)` donne une moyenne cumulée depuis 2019. |
| `NULL` tant que la fenêtre n'est pas complète | Une « moyenne 50 séances » calculée sur 3 séances serait trompeuse. |
| Base 100 | Compare des titres dont les prix n'ont rien à voir (indice à 7 419, action à 95). |
| Contrôle par pandas | Deux calculs indépendants qui donnent le même résultat : une erreur dans l'un se verrait. |

### Problèmes rencontrés et solutions

| Problème | Cause | Solution / leçon |
|---|---|---|
| Le 2e lancement de l'ingestion insère 9 lignes au lieu de 0 | Quelques heures après la clôture, Yahoo renvoie parfois la dernière séance sans prix (`NaN`) ; `dropna` l'écarte. | Relancer suffit : l'incrémental reprend la séance manquante. Les 10 clôtures du 28/12 ont été vérifiées avec la cotation officielle. |
| NVIDIA à +31,48 % le 23 novembre 2026 | Ressemblait à une erreur de données. | Vérifié : volume de 782,6 millions de titres et presse concordante (retour de Jensen Huang comme PDG). Valeur conservée : on vérifie une valeur extrême, on ne la supprime pas d'office. |

### Notions clés retenues
- **Fonctions de fenêtre** : `LAG`, `FIRST_VALUE`, `AVG() OVER`, clause `WINDOW` ; elles gardent toutes les lignes, contrairement à `GROUP BY`.
- **`ROWS` et `RANGE`** : `ROWS` compte des lignes, `RANGE` (par défaut) raisonne sur les valeurs.

---

## J4 — Risque et portefeuille (29 décembre 2026) ✅

### Objectif
Mesurer le risque de chaque titre (volatilité, drawdown, Sharpe, bêta) et suivre la valeur d'un portefeuille simulé, en euros.

### Ce qui a été fait
- `sql/04_taux_change.sql` : table `taux_change` (EUR/USD), alimentée par `update_taux_change()` dans `src/ingestion.py` (2 078 taux depuis 2019).
- `sql/05_seed_transactions.sql` : 10 achats **simulés** entre mars 2023 et novembre 2025, au prix de clôture en base.
- `sql/06_vues_risque_portefeuille.sql` : `v_drawdowns`, `v_risque`, `v_portefeuille_journalier`, `v_positions`.
- `src/controle_risque.py` : recalcul indépendant avec pandas. **Contrôle : 12/12.**

### Résultats

Risque, du 2 janvier 2019 au 28 décembre 2026 :

| Ticker | Rendement annualisé | Volatilité | Sharpe | Drawdown max | Date du creux | Bêta |
|---|---|---|---|---|---|---|
| NVDA | 60,4 % | 52,1 % | 1,12 | −66,3 % | 14/10/2022 | 1,87 |
| AIR.PA | 19,3 % | 37,0 % | 0,47 | −64,7 % | 18/03/2020 | 1,45 |
| BNP.PA | 22,3 % | 32,5 % | 0,63 | −54,5 % | 21/04/2020 | 1,34 |
| AAPL | 32,5 % | 30,4 % | 1,00 | −33,4 % | 08/04/2025 | 1,16 |
| MC.PA | 10,9 % | 29,4 % | 0,30 | −56,7 % | 16/12/2026 | 1,23 |
| JPM | 21,3 % | 29,1 % | 0,66 | −43,6 % | 23/03/2020 | 1,04 |
| SAN.PA | 10,3 % | 23,1 % | 0,36 | −29,6 % | 05/10/2026 | 0,49 |
| KO | 13,8 % | 19,8 % | 0,60 | −37,0 % | 23/03/2020 | 0,48 |
| ^GSPC | 15,5 % | 19,5 % | 0,69 | −33,9 % | 23/03/2020 | — |
| ^FCHI | 8,9 % | 18,5 % | 0,37 | −38,6 % | 18/03/2020 | — |

Les hypothèses du J1 sont confirmées : NVIDIA dynamique (bêta 1,87), Coca-Cola et Sanofi défensifs (bêta < 0,5).

Portefeuille simulé au 28 décembre 2026 : **14 572 € investis, valeur 24 190 €, plus-value latente 9 618 € (+66,0 %)**.
- Plus forte ligne : NVIDIA, 27,4 % du portefeuille.
- Seule ligne perdante : LVMH, −51,8 %.
- Ces achats ont été choisis après coup : ils servent à tester le calcul, **pas à prouver une stratégie**.

### Choix techniques et justifications

| Choix | Pourquoi |
|---|---|
| Volatilité × √252 | La variance s'additionne dans le temps (rendements supposés indépendants), donc l'écart-type croît avec la racine du temps. 252 séances par an est la convention. |
| Bêta avec `REGR_SLOPE` | Le bêta est la pente de la régression des rendements de l'action sur ceux de l'indice, soit covariance / variance. |
| Dates communes **avant** le calcul des rendements | Sinon, après un jour férié d'un seul côté, on comparerait un rendement d'un jour à un rendement de deux jours. |
| Taux sans risque de 2 % pour les deux devises | Hypothèse simple, écrite à un seul endroit de `v_risque`. À citer avec tout ratio de Sharpe. |
| Rendement annualisé = moyenne × 252 | Convention du ratio de Sharpe. Ce n'est pas la performance composée, qui se lit sur la base 100. |
| Table `taux_change` séparée | Un taux n'est ni une action ni un indice : il aurait pollué les listes de titres et les vues du J3. |
| Investi converti au taux du **jour d'achat**, valeur au taux **du jour** | La plus-value en euros inclut ainsi l'effet de change, comme pour un vrai investisseur en euros. |
| `LATERAL` + `ORDER BY ... LIMIT 1` | Dernier cours connu quand une seule des deux bourses est ouverte. |
| Taux du jour exclu à l'ingestion | Le marché des changes tourne presque 24 h/24 : `DO NOTHING` figerait un taux provisoire. |

### Notions clés retenues
- **Bêta et volatilité** : la volatilité mesure le risque total, le bêta seulement la sensibilité au marché.
- **Drawdown** : baisse depuis le plus haut atteint **jusque-là** (`MAX() OVER (ORDER BY date)`), pas depuis le maximum de toute la période.
- **Effet de change** : NVIDIA gagne 93,1 % en dollars et 101,5 % en euros.

### Limites connues et pistes d'amélioration
- **Ingestion en pleine séance** : le cours provisoire du jour serait figé par `DO NOTHING`. Lancer l'ingestion bourses fermées.
- **Prix d'achat ajustés** : la plus-value inclut les dividendes déjà intégrés aux prix. Si l'historique est rechargé (`--full`), il faudra aussi recalculer `prix_achat`.
- Pas de frais, d'impôts ni de ventes.
- Les bêtas américains et français se lisent chacun par rapport à leur propre indice.

### Prochaine étape : J5
Power BI : connexion à PostgreSQL, modèle en étoile, premières mesures DAX.

---

## J5 — Power BI : modèle en étoile et mesures DAX (29 décembre 2026) ✅

### Objectif
Connecter Power BI à PostgreSQL, construire un modèle en étoile et écrire les premières mesures DAX, avec des résultats vérifiés.

### Ce qui a été fait
- `sql/07_vues_powerbi.sql` : les 5 vues lues par Power BI (2 dimensions, 3 faits).
- `sql/06` : nouvelle vue `v_portefeuille_par_action` (une ligne par jour et par action) ; `v_portefeuille_journalier` en est maintenant la somme.
- `src/controle_modele.py` : 9 contrôles de l'étoile (clés uniques, aucun fait orphelin, calendrier sans trou, totaux).
- `powerbi/suivi_boursier.pbip` : projet Power BI avec 5 tables, 5 relations, 11 mesures et une page « Contrôle J5 ».

```
        dim_instrument ──> fait_cours, fait_portefeuille, fait_risque
        dim_date       ──> fait_cours, fait_portefeuille
```

| Table | Une ligne = | Lignes |
|---|---|---|
| `dim_instrument` | un instrument | 10 |
| `dim_date` | un jour du calendrier (2019 à 2026) | 2 922 |
| `fait_cours` | un instrument, une séance | 20 274 |
| `fait_portefeuille` | une action détenue, un jour | 6 053 |
| `fait_risque` | un instrument | 10 |

### Résultats
- **Contrôle de l'étoile : 9/9.** J3 (10/10) et J4 (12/12) toujours valides après la modification de `sql/06`.
- **Mesures DAX comparées à la base : 22/22 identiques**, par action, par année et par secteur.
- Total affiché : 14 572 € investis, 24 190 € de valeur, +66,0 %.

### Choix techniques et justifications

| Choix | Pourquoi |
|---|---|
| Modèle en étoile | Un filtre sur une dimension s'applique à toutes les tables de faits liées ; les mesures restent courtes. |
| Relations à sens unique, de la dimension vers le fait | Pas d'ambiguïté : les faits ne se filtrent pas entre eux. |
| `dim_date` créée en SQL, par années entières | Un calendrier commun aux deux bourses, sans trou, marqué comme table de dates. Remplace les dates automatiques de Power BI. |
| Mode import | Données copiées dans Power BI : rapide, suffisant pour des cours journaliers. Il faut cliquer sur « Actualiser » après l'ingestion. |
| Valeur du portefeuille = dernier jour de la période | Mesure **semi-additive** : elle s'additionne entre actions, pas entre jours. |
| Volatilité et performance en DAX, bêta et Sharpe en SQL | Les premières réagissent aux dates choisies ; les seconds sont calculés une fois, sur tout l'historique. |
| Mesures vides si plusieurs instruments (`HASONEVALUE`) | Une performance ou une volatilité « de plusieurs titres » calculée ainsi serait fausse : mieux vaut ne rien afficher. |
| Format projet `.pbip` | Fichiers texte : les changements sont lisibles dans Git, contrairement à un `.pbix`. Le cache (`.pbi/`), qui contient les données, est exclu. |
| Conversion en `double precision` dans `sql/07` | Les divisions en `NUMERIC` produisent beaucoup de décimales, que Power BI gère mal. |

### Problèmes rencontrés et solutions

| Problème | Cause | Solution / leçon |
|---|---|---|
| `relation "v_portefeuille_journalier" already exists` | Le `DROP` de cette vue avait été retiré par erreur en modifiant `sql/06`. | `DROP` remis. La transaction unique de `creer_vues.py` a tout annulé : aucune vue perdue. |
| Page du rapport invisible, sans message d'erreur | Fichiers conformes aux schémas, mais sans thème de base. | Thème de base ajouté et version du format passée à 2.0.0. Leçon : un fichier valide n'est pas forcément un fichier qui s'affiche. |

### Notions clés retenues
- **Fait et dimension** : un fait contient les chiffres, une dimension sert à filtrer et à regrouper.
- **Granularité** : toujours savoir ce que représente une ligne.
- **Contexte de filtre** : une même mesure donne un résultat différent selon la ligne, l'année ou le secteur affiché ; `CALCULATE` modifie ce contexte.
- **Colonne ou mesure** : une colonne est stockée ligne par ligne, une mesure est calculée à l'affichage.

### Limites connues et pistes d'amélioration
- Le drawdown filtré sur une année reste mesuré depuis le plus haut **historique**, pas depuis le plus haut de l'année.
- La plus-value en % ne tient pas compte du calendrier des achats : ce n'est pas un rendement annualisé.

### Prochaine étape : J6
Trois pages : vue d'ensemble, détail par action, risque vs marché.

---

## J6 — Power BI : les 3 pages du tableau de bord (29 décembre 2026) ✅

### Objectif
Construire un tableau de bord lisible en quelques secondes : où en est le portefeuille, comment évolue chaque action, quel risque est pris par rapport au marché.

### Ce qui a été fait

| Page | Question posée | Contenu |
|---|---|---|
| Vue d'ensemble | Où en est le portefeuille ? | 4 chiffres clés, valeur et montant investi, poids des secteurs, positions, plus-value par action |
| Détail par action | Comment évolue cette action ? | 5 chiffres clés, cours et moyennes mobiles, comparaison à l'indice en base 100, drawdown |
| Risque vs marché | Le rendement paie-t-il le risque ? | nuage rendement / volatilité, bêta, ratio de Sharpe, tableau des indicateurs |

- **8 nouvelles mesures DAX** (19 au total), dont `Base 100`, `Indice de référence (base 100)`, `Rendement annualisé` et `Tendance actuelle`.
- Thème commun à tout le rapport : `theme_suivi.json`.
- La page « Contrôle J5 » a été retirée, remplacée par ces 3 pages.

### Résultats
- **Nouvelles mesures comparées à la base : 17/17 identiques**, sur tout l'historique, en 2019 et en 2025.
- Rendu des 3 pages vérifié à l'écran dans Power BI Desktop.

Ce que montre le tableau de bord au 28 décembre 2026 :
- **Technologie : 47,3 % du portefeuille** (Apple et NVIDIA). C'est une concentration à signaler.
- **NVIDIA et Apple** ont les meilleurs ratios de Sharpe (1,12 et 1,00). Le S&P 500 (0,69) fait mieux que les 6 autres actions.
- **LVMH** a le plus faible ratio (0,30) et c'est la seule ligne en perte (−806 €).

### Choix techniques et justifications

| Choix | Pourquoi |
|---|---|
| Une question par page | Le lecteur sait où regarder ; pas de page fourre-tout. |
| Base 100 pour comparer l'action et son indice | Un seul axe. Deux axes d'échelles différentes feraient croire à des liens qui n'existent pas. |
| Base 100 calculée sur la période choisie (`ALLSELECTED`) | Elle repart de la dernière clôture avant la période : la valeur finale correspond exactement à la performance affichée. |
| Barres triées plutôt que camembert | On compare mieux des longueurs que des angles. |
| Une couleur fixe par élément | L'action est toujours en bleu, la référence en gris. Le rouge est réservé aux pertes et aux baisses. |
| Pas de filtre d'année sur la page Risque | Le bêta et le Sharpe portent sur tout l'historique : un filtre donnerait des chiffres de périodes différentes côte à côte. |
| Page Détail ouverte sur 2026 | Sur 8 ans, les moyennes mobiles se confondent avec le cours. |

### Problèmes rencontrés et solutions

| Problème | Cause | Solution / leçon |
|---|---|---|
| « 24K € » au lieu de 24 190 € | Power BI abrège les grands nombres par défaut. | Unité d'affichage fixée à « aucune ». |
| Lignes de tableau cachées | Visuel trop peu haut. | Hauteurs revues. Toujours vérifier le rendu à l'écran, pas seulement les chiffres. |

### Notions clés retenues
- **`ALLSELECTED`** : retire le filtre de l'axe du graphique mais garde celui du segment choisi par l'utilisateur.
- **Lire le nuage rendement / risque** : à volatilité égale, le point le plus haut est le meilleur.

### Limites connues et pistes d'amélioration
- L'année par défaut (2026) est écrite dans le rapport : à changer en 2027.
- Séparateurs de nombres (24,190 € ou 24 190 €) : ils suivent la langue régionale de Windows.

### Prochaine étape : J7
README complet avec résumé en anglais, export PDF, post LinkedIn, pitch de 3 minutes.

---
