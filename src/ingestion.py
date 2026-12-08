from sqlalchemy import text
from db import get_engine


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


if __name__ == "__main__":
    engine = get_engine()
    instruments = get_instruments(engine)

    for instrument_id, ticker in instruments:
        derniere_date = get_last_date(engine, instrument_id)          # appelle ta nouvelle fonction
        print(f"{ticker} : dernière date en base = {derniere_date}")

    print(f"Total : {len(instruments)} instruments")