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


if __name__ == "__main__":
    engine = get_engine()
    instruments = get_instruments(engine)

    for instrument_id, ticker in instruments:
        print(f"id :{instrument_id} ; nom du ticker : {ticker} " )          # affiche l'id et le ticker sur une ligne

    print(f"Total : {len(instruments)} instrument")              # affiche le nombre total d'instruments (indice : len)