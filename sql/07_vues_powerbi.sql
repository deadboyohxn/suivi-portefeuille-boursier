-- Vues lues par Power BI (J5) : un modèle en étoile, 2 dimensions et 3 faits.
-- Réexécutable. S'appuie sur les vues du J3 (sql/03) et du J4 (sql/06).
-- Conversion en double precision : Power BI gère mal les NUMERIC à très nombreuses décimales.

DROP VIEW IF EXISTS v_dim_instrument;
DROP VIEW IF EXISTS v_dim_date;
DROP VIEW IF EXISTS v_fait_cours;
DROP VIEW IF EXISTS v_fait_portefeuille;
DROP VIEW IF EXISTS v_fait_risque;


-- Dimension : une ligne par instrument
CREATE VIEW v_dim_instrument AS
SELECT i.instrument_id,
       i.ticker,
       i.nom,
       i.type_instrument,
       i.secteur,
       i.place,
       i.devise,
       r.nom AS indice_de_ref
FROM instruments AS i
LEFT JOIN instruments AS r ON r.instrument_id = i.indice_de_ref_id;


-- Dimension : une ligne par jour, sans trou et par années entières (exigé par Power BI)
CREATE VIEW v_dim_date AS
SELECT j::date                             AS date_jour,
       EXTRACT(YEAR FROM j)::int           AS annee,
       EXTRACT(QUARTER FROM j)::int        AS trimestre,
       EXTRACT(MONTH FROM j)::int          AS mois,
       (ARRAY['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août',
              'septembre', 'octobre', 'novembre', 'décembre'])[EXTRACT(MONTH FROM j)::int] AS nom_mois,
       TO_CHAR(j, 'YYYY-MM')               AS annee_mois
FROM generate_series(
    (SELECT DATE_TRUNC('year', MIN(date_cours)) FROM prix_journaliers),
    (SELECT DATE_TRUNC('year', MAX(date_cours)) + INTERVAL '1 year - 1 day' FROM prix_journaliers),
    INTERVAL '1 day'
) AS j;


-- Fait : une ligne par instrument et par séance
CREATE VIEW v_fait_cours AS
SELECT r.instrument_id,
       r.date_cours,
       r.cloture::double precision   AS cloture,
       r.rendement::double precision AS rendement,
       r.base_100::double precision  AS base_100,
       m.mm20::double precision      AS mm20,
       m.mm50::double precision      AS mm50,
       m.tendance,
       d.drawdown::double precision  AS drawdown
FROM v_rendements_journaliers AS r
JOIN v_moyennes_mobiles AS m ON m.instrument_id = r.instrument_id AND m.date_cours = r.date_cours
JOIN v_drawdowns AS d        ON d.instrument_id = r.instrument_id AND d.date_cours = r.date_cours;


-- Fait : une ligne par jour et par action détenue
CREATE VIEW v_fait_portefeuille AS
SELECT instrument_id,
       date_cours,
       quantite,
       investi_eur::double precision AS investi_eur,
       valeur_eur::double precision  AS valeur_eur
FROM v_portefeuille_par_action;


-- Fait : une ligne par instrument (indicateurs calculés sur tout l'historique)
CREATE VIEW v_fait_risque AS
SELECT instrument_id,
       rendement_annualise::double precision   AS rendement_annualise,
       volatilite_annualisee::double precision AS volatilite_annualisee,
       sharpe::double precision                AS sharpe,
       drawdown_max::double precision          AS drawdown_max,
       beta::double precision                  AS beta
FROM v_risque;
