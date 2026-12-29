-- Vues d'indicateurs (J3) : rendements, base 100, moyennes mobiles.
-- Réexécutable. Une vue ne stocke rien : elle est à jour dès que l'ingestion a tourné.
-- Ni ROUND ni ORDER BY ici : on arrondit et on trie à la lecture (requête ou Power BI).

-- CASCADE : supprime aussi les vues qui en dépendent ; creer_vues.py recrée tout ensuite
DROP VIEW IF EXISTS v_moyennes_mobiles CASCADE;
DROP VIEW IF EXISTS v_rendements_journaliers CASCADE;


-- 1. Rendement journalier et base 100
CREATE VIEW v_rendements_journaliers AS
WITH prix_avec_reference AS (
    SELECT instrument_id,
           date_cours,
           cloture,
           -- clôture de la séance précédente du même instrument (NULL à la 1re séance)
           LAG(cloture) OVER w         AS cloture_veille,
           -- toute première clôture de l'instrument, qui sert de base 100
           FIRST_VALUE(cloture) OVER w AS premiere_cloture
    FROM prix_journaliers
    WINDOW w AS (PARTITION BY instrument_id ORDER BY date_cours)
)
SELECT i.instrument_id,
       i.ticker,
       i.nom,
       i.type_instrument,
       i.devise,
       p.date_cours,
       p.cloture,
       p.cloture / p.cloture_veille - 1     AS rendement,   -- 0.02 = +2 %
       p.cloture / p.premiere_cloture * 100 AS base_100
FROM prix_avec_reference AS p
JOIN instruments AS i ON i.instrument_id = p.instrument_id;


-- 2. Moyennes mobiles 20 et 50 séances, et tendance
CREATE VIEW v_moyennes_mobiles AS
WITH moyennes AS (
    SELECT instrument_id,
           date_cours,
           cloture,
           -- NULL tant que la fenêtre n'est pas complète (19 et 49 premières séances)
           CASE WHEN COUNT(*) OVER w20 = 20 THEN AVG(cloture) OVER w20 END AS mm20,
           CASE WHEN COUNT(*) OVER w50 = 50 THEN AVG(cloture) OVER w50 END AS mm50
    FROM prix_journaliers
    -- ROWS est obligatoire : sans lui, on obtient une moyenne cumulée depuis 2019
    WINDOW w20 AS (PARTITION BY instrument_id ORDER BY date_cours
                   ROWS BETWEEN 19 PRECEDING AND CURRENT ROW),
           w50 AS (PARTITION BY instrument_id ORDER BY date_cours
                   ROWS BETWEEN 49 PRECEDING AND CURRENT ROW)
)
SELECT i.instrument_id,
       i.ticker,
       i.nom,
       i.type_instrument,
       i.devise,
       m.date_cours,
       m.cloture,
       m.mm20,
       m.mm50,
       CASE WHEN m.mm20 > m.mm50  THEN 'haussière'
            WHEN m.mm20 <= m.mm50 THEN 'baissière'
       END AS tendance                                      -- NULL tant que mm50 est NULL
FROM moyennes AS m
JOIN instruments AS i ON i.instrument_id = m.instrument_id;
