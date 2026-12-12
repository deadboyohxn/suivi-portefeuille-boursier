from sqlalchemy import text
from db import get_engine
import yfinance as yf          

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


if __name__ == "__main__":
    df = download_prices("AIR.PA", "2026-11-01")
    print(df.head())
    print(df.dtypes)
    print(f"{len(df)} lignes")


