-- Vues du J4 : drawdown, risque (volatilité, Sharpe, bêta) et portefeuille.
-- Réexécutable. S'appuie sur v_rendements_journaliers (sql/03).
-- Ni ROUND ni ORDER BY ici : on arrondit et on trie à la lecture.

-- CASCADE : supprime aussi les vues qui en dépendent ; creer_vues.py recrée tout ensuite
DROP VIEW IF EXISTS v_portefeuille_journalier CASCADE;
DROP VIEW IF EXISTS v_portefeuille_par_action CASCADE;
DROP VIEW IF EXISTS v_positions CASCADE;
DROP VIEW IF EXISTS v_risque CASCADE;
DROP VIEW IF EXISTS v_drawdowns CASCADE;


-- 1. Drawdown : écart entre la clôture et le plus haut atteint jusque-là (-0.30 = -30 %)
CREATE VIEW v_drawdowns AS
SELECT i.instrument_id,
       i.ticker,
       i.nom,
       i.type_instrument,
       i.devise,
       p.date_cours,
       p.cloture,
       p.cloture / MAX(p.cloture) OVER (PARTITION BY p.instrument_id
                                        ORDER BY p.date_cours) - 1 AS drawdown
FROM prix_journaliers AS p
JOIN instruments AS i ON i.instrument_id = p.instrument_id;


-- 2. Risque : une ligne par instrument, sur tout l'historique
CREATE VIEW v_risque AS
WITH parametres AS (
    SELECT 252  AS nb_seances,          -- séances par an (convention)
           0.02 AS taux_sans_risque     -- hypothèse : 2 % par an, pour les deux devises
),
stats AS (
    SELECT instrument_id,
           AVG(rendement) * nb_seances               AS rendement_annualise,
           STDDEV_SAMP(rendement) * SQRT(nb_seances) AS volatilite_annualisee
    FROM v_rendements_journaliers
    CROSS JOIN parametres
    GROUP BY instrument_id, nb_seances
),
pires_baisses AS (
    SELECT instrument_id, MIN(drawdown) AS drawdown_max
    FROM v_drawdowns
    GROUP BY instrument_id
),
-- Bêta : on garde d'abord les dates communes, PUIS on calcule les rendements.
-- Ainsi, l'action et son indice sont toujours mesurés sur le même intervalle.
rendements_communs AS (
    SELECT a.instrument_id,
           pa.cloture / LAG(pa.cloture) OVER w - 1 AS rendement_action,
           pi.cloture / LAG(pi.cloture) OVER w - 1 AS rendement_indice
    FROM instruments AS a
    JOIN prix_journaliers AS pa ON pa.instrument_id = a.instrument_id
    JOIN prix_journaliers AS pi ON pi.instrument_id = a.indice_de_ref_id
                               AND pi.date_cours = pa.date_cours
    WINDOW w AS (PARTITION BY a.instrument_id ORDER BY pa.date_cours)
),
betas AS (
    SELECT instrument_id,
           -- pente de la droite rendement_action = alpha + beta * rendement_indice
           REGR_SLOPE(rendement_action, rendement_indice) AS beta
    FROM rendements_communs
    GROUP BY instrument_id
)
SELECT i.instrument_id,
       i.ticker,
       i.nom,
       i.type_instrument,
       i.devise,
       s.rendement_annualise,
       s.volatilite_annualisee,
       (s.rendement_annualise - par.taux_sans_risque) / s.volatilite_annualisee AS sharpe,
       d.drawdown_max,
       b.beta                                               -- NULL pour les indices
FROM instruments AS i
JOIN stats AS s         ON s.instrument_id = i.instrument_id
JOIN pires_baisses AS d ON d.instrument_id = i.instrument_id
LEFT JOIN betas AS b    ON b.instrument_id = i.instrument_id
CROSS JOIN parametres AS par;


-- 3a. Portefeuille en euros : une ligne par jour et par action détenue
CREATE VIEW v_portefeuille_par_action AS
WITH calendrier AS (
    -- tous les jours où au moins une des deux bourses est ouverte
    SELECT DISTINCT date_cours
    FROM prix_journaliers
    WHERE date_cours >= (SELECT MIN(date_achat) FROM transactions)
),
lignes AS (
    SELECT c.date_cours,
           t.instrument_id,
           t.quantite,
           t.quantite * t.prix_achat / CASE i.devise WHEN 'EUR' THEN 1 ELSE fx_achat.eur_usd END AS investi_eur,
           t.quantite * p.cloture    / CASE i.devise WHEN 'EUR' THEN 1 ELSE fx_jour.eur_usd  END AS valeur_eur
    FROM calendrier AS c
    JOIN transactions AS t ON t.date_achat <= c.date_cours
    JOIN instruments AS i  ON i.instrument_id = t.instrument_id
    -- LATERAL : pour chaque ligne, le dernier cours (ou taux) connu à cette date
    CROSS JOIN LATERAL (SELECT cloture FROM prix_journaliers
                        WHERE instrument_id = t.instrument_id AND date_cours <= c.date_cours
                        ORDER BY date_cours DESC LIMIT 1) AS p
    CROSS JOIN LATERAL (SELECT eur_usd FROM taux_change
                        WHERE date_cours <= c.date_cours
                        ORDER BY date_cours DESC LIMIT 1) AS fx_jour
    CROSS JOIN LATERAL (SELECT eur_usd FROM taux_change
                        WHERE date_cours <= t.date_achat
                        ORDER BY date_cours DESC LIMIT 1) AS fx_achat
)
SELECT date_cours,
       instrument_id,
       SUM(quantite)    AS quantite,
       SUM(investi_eur) AS investi_eur,
       SUM(valeur_eur)  AS valeur_eur
FROM lignes
GROUP BY date_cours, instrument_id;


-- 3b. Total du portefeuille : une ligne par jour
CREATE VIEW v_portefeuille_journalier AS
SELECT date_cours,
       SUM(investi_eur)                       AS investi_eur,
       SUM(valeur_eur)                        AS valeur_eur,
       SUM(valeur_eur) - SUM(investi_eur)     AS plus_value_eur,
       SUM(valeur_eur) / SUM(investi_eur) - 1 AS plus_value_pct
FROM v_portefeuille_par_action
GROUP BY date_cours;


-- 4. Positions au dernier cours connu : une ligne par action
CREATE VIEW v_positions AS
WITH achats AS (
    SELECT t.instrument_id,
           SUM(t.quantite)                AS quantite,
           SUM(t.quantite * t.prix_achat) AS investi_devise,
           SUM(t.quantite * t.prix_achat
               / CASE i.devise WHEN 'EUR' THEN 1 ELSE fx.eur_usd END) AS investi_eur
    FROM transactions AS t
    JOIN instruments AS i ON i.instrument_id = t.instrument_id
    CROSS JOIN LATERAL (SELECT eur_usd FROM taux_change
                        WHERE date_cours <= t.date_achat
                        ORDER BY date_cours DESC LIMIT 1) AS fx
    GROUP BY t.instrument_id
),
valeurs AS (
    SELECT a.*,
           p.cloture AS dernier_cours,
           a.quantite * p.cloture AS valeur_devise,
           a.quantite * p.cloture
               / CASE i.devise WHEN 'EUR' THEN 1 ELSE fx.eur_usd END AS valeur_eur
    FROM achats AS a
    JOIN instruments AS i ON i.instrument_id = a.instrument_id
    CROSS JOIN LATERAL (SELECT cloture FROM prix_journaliers
                        WHERE instrument_id = a.instrument_id
                        ORDER BY date_cours DESC LIMIT 1) AS p
    -- taux à la dernière séance en base, pour rester cohérent avec les cours
    CROSS JOIN LATERAL (SELECT eur_usd FROM taux_change
                        WHERE date_cours <= (SELECT MAX(date_cours) FROM prix_journaliers)
                        ORDER BY date_cours DESC LIMIT 1) AS fx
)
SELECT i.instrument_id,
       i.ticker,
       i.nom,
       i.secteur,
       i.devise,
       v.quantite,
       v.investi_devise / v.quantite          AS prix_moyen,       -- en devise de cotation
       v.dernier_cours,
       v.valeur_devise / v.investi_devise - 1 AS plus_value_pct_devise,  -- sans effet de change
       v.investi_eur,
       v.valeur_eur,
       v.valeur_eur - v.investi_eur           AS plus_value_eur,   -- effet de change inclus
       v.valeur_eur / v.investi_eur - 1       AS plus_value_pct,
       v.valeur_eur / SUM(v.valeur_eur) OVER () AS poids
FROM valeurs AS v
JOIN instruments AS i ON i.instrument_id = v.instrument_id;
