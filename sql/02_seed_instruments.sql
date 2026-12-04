-- 1.les indices de référence
INSERT INTO instruments (ticker, nom, type_instrument, secteur, place, devise, indice_de_ref_id)
VALUES 
    ('^GSPC', 'S&P 500', 'indice', NULL, NULL, 'USD', NULL),
    ('^FCHI', 'CAC 40', 'indice', NULL, NULL, 'EUR', NULL);

-- 2.les actions en récupérant l'ID de leur indice de référence
INSERT INTO instruments (ticker, nom, type_instrument, secteur, place, devise, indice_de_ref_id)
VALUES 
    ('AAPL', 'Apple', 'action', 'Technologie', 'Nasdaq', 'USD', (SELECT instrument_id FROM instruments WHERE ticker = '^GSPC')),
    ('NVDA', 'NVIDIA', 'action', 'Technologie', 'Nasdaq', 'USD', (SELECT instrument_id FROM instruments WHERE ticker = '^GSPC')),
    ('KO', 'Coca-Cola', 'action', 'Consommation', 'NYSE', 'USD', (SELECT instrument_id FROM instruments WHERE ticker = '^GSPC')),
    ('JPM', 'JPMorgan Chase', 'action', 'Banque', 'NYSE', 'USD', (SELECT instrument_id FROM instruments WHERE ticker = '^GSPC')),
    ('SAN.PA', 'Sanofi', 'action', 'Santé', 'Euronext Paris', 'EUR', (SELECT instrument_id FROM instruments WHERE ticker = '^FCHI')),
    ('MC.PA', 'LVMH', 'action', 'Luxe', 'Euronext Paris', 'EUR', (SELECT instrument_id FROM instruments WHERE ticker = '^FCHI')),
    ('AIR.PA', 'Airbus', 'action', 'Aéronautique', 'Euronext Paris', 'EUR', (SELECT instrument_id FROM instruments WHERE ticker = '^FCHI')),
    ('BNP.PA', 'BNP Paribas', 'action', 'Banque', 'Euronext Paris', 'EUR', (SELECT instrument_id FROM instruments WHERE ticker = '^FCHI'));
    