-- Taux de change EUR/USD (J4). À lancer une fois, avant l'ingestion. Ne supprime rien.
-- Table à part : un taux n'est ni une action ni un indice.
CREATE TABLE IF NOT EXISTS taux_change (
    date_cours date PRIMARY KEY,
    eur_usd NUMERIC(12,6) NOT NULL CHECK (eur_usd > 0)      -- 1 EUR = eur_usd USD
);
