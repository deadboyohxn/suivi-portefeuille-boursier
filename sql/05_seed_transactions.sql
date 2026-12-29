-- Achats simulés (J4). À lancer une fois, après l'ingestion.
-- Le prix d'achat n'est pas saisi : c'est la clôture en base à la date d'achat.
-- Réexécutable : n'insère rien si la table contient déjà des transactions.
INSERT INTO transactions (instrument_id, date_achat, quantite, prix_achat)
SELECT i.instrument_id, a.date_achat, a.quantite, p.cloture
FROM (VALUES
    ('AAPL',   DATE '2023-03-15', 10),
    ('MC.PA',  DATE '2023-06-15', 2),
    ('NVDA',   DATE '2023-09-14', 40),
    ('BNP.PA', DATE '2023-11-15', 30),
    ('KO',     DATE '2024-02-15', 30),
    ('SAN.PA', DATE '2024-05-15', 20),
    ('JPM',    DATE '2024-09-16', 8),
    ('AIR.PA', DATE '2025-01-15', 10),
    ('AAPL',   DATE '2025-04-15', 5),       -- renforcement
    ('NVDA',   DATE '2025-11-17', 10)       -- renforcement
) AS a (ticker, date_achat, quantite)
JOIN instruments AS i ON i.ticker = a.ticker
JOIN prix_journaliers AS p ON p.instrument_id = i.instrument_id
                          AND p.date_cours = a.date_achat
WHERE NOT EXISTS (SELECT 1 FROM transactions);
