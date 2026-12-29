import logging
from datetime import date, timedelta

import yfinance as yf
from sqlalchemy import text

from db import get_engine

DATE_DEBUT = "2019-01-01"   # date de départ du 1er chargement

def get_instruments(engine):
    """Renvoie la liste des (instrument_id, ticker) présents dans la table instruments."""
    requete = text("""
        SELECT instrument_id , ticker
        FROM instruments 
        ORDER BY instrument_id 
    """)

    with engine.connect() as conn:
        lignes = conn.execute(requete).all()

    return lignes




def get_last_date(engine, instrument_id):
        """Renvoie la dernière date_cours en base pour cet instrument, ou None s'il n'a aucun prix."""
        requete = text("""
            SELECT MAX(date_cours)
            FROM prix_journaliers
            WHERE instrument_id = :instrument_id
        """)

        with engine.connect() as conn:
            derniere_date = conn.execute(requete, {"instrument_id": instrument_id}).scalar()

        return derniere_date




def download_prices(ticker, start):
    """Télécharge les cours journaliers d'un ticker depuis start, au format de prix_journaliers."""
    df = yf.Ticker(ticker).history(start=start, auto_adjust=True)

    if df.empty:                          # 1. rien de nouveau → on renvoie tel quel
        return df

    df = df.reset_index()                 # 2. la date passe de l'index à une colonne

    df = df.rename(columns={              # 3. noms yfinance → noms de ta table
        "Date": "date_cours",
        "Close": "cloture",
        "Open": "ouverture",
        "High": "plus_haut",
        "Low": "plus_bas",
        "Volume": "volume",

    })

    df["date_cours"] = df["date_cours"].dt.date              # 4. garder uniquement le jour

    df = df[[  "date_cours", "ouverture", "plus_haut", "plus_bas", "cloture", "volume"]]                      # 5. garder seulement les colonnes de ta table

    df = df.dropna(subset=["cloture"])          # 6. supprimer les lignes sans clôture

    return df


def insert_prices(engine, df):
    """Insère les cours dans prix_journaliers, ignore les doublons, renvoie le nb de lignes insérées."""
    requete = text("""
        INSERT INTO prix_journaliers (instrument_id, date_cours, ouverture, plus_haut, plus_bas, cloture, volume)
        VALUES (:instrument_id, :date_cours, :ouverture, :plus_haut, :plus_bas, :cloture, :volume)
        ON CONFLICT (instrument_id, date_cours) DO NOTHING
    """)

    lignes = df.to_dict("records")         # DataFrame → liste de dictionnaires

    with engine.begin() as conn:            # transaction : commit si OK, rollback sinon
        resultat = conn.execute(requete, lignes)

    return resultat.rowcount


def update_taux_change(engine):
    """Ajoute les taux EUR/USD manquants dans taux_change, renvoie le nb de lignes insérées."""
    with engine.connect() as conn:
        derniere_date = conn.execute(text("SELECT MAX(date_cours) FROM taux_change")).scalar()
    start = DATE_DEBUT if derniere_date is None else derniere_date + timedelta(days=1)

    df = download_prices("EURUSD=X", start)
    if not df.empty:
        # le marché des changes tourne presque 24 h/24 : le taux du jour n'est pas définitif
        df = df[df["date_cours"] < date.today()]
    if df.empty:
        return 0

    requete = text("""
        INSERT INTO taux_change (date_cours, eur_usd)
        VALUES (:date_cours, :cloture)
        ON CONFLICT (date_cours) DO NOTHING
    """)
    with engine.begin() as conn:
        resultat = conn.execute(requete, df[["date_cours", "cloture"]].to_dict("records"))
    return resultat.rowcount


def main():
    """Charge ou met à jour les cours de tous les instruments, puis le taux EUR/USD."""
    engine = get_engine()
    resume = {}        # ticker → nb de lignes insérées
    echecs = []        # tickers en erreur

    for instrument_id, ticker in get_instruments(engine):                       # la liste des instruments
        try:
            derniere_date = get_last_date(engine, instrument_id)                       # ta fonction de l'étape 3
            start = DATE_DEBUT if derniere_date is None else  derniere_date + timedelta(days=1)    # DATE_DEBUT ou le lendemain

            df = download_prices(ticker, start)                                        # ta fonction de l'étape 4
            if df.empty:
                logging.info(f"{ticker} : déjà à jour")
                resume[ticker] = 0
                continue

            df["instrument_id"] = instrument_id
            nb = insert_prices(engine, df)                                    # ta fonction de l'étape 5
            resume[ticker] = nb
            logging.info(f"{ticker} : {nb} lignes insérées (depuis {start})")
 
        except Exception:
            logging.exception(f"{ticker} : échec")
            echecs.append(ticker)

    try:
        resume["EUR/USD"] = update_taux_change(engine)
        logging.info(f"EUR/USD : {resume['EUR/USD']} lignes insérées")
    except Exception:
        logging.exception("EUR/USD : échec")
        echecs.append("EUR/USD")

    logging.info(f"Terminé : {sum(resume.values())} lignes insérées au total")
    if echecs:
        logging.warning(f"Tickers en échec : {echecs}")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    main()


