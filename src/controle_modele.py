"""Contrôle du modèle en étoile lu par Power BI (sql/07_vues_powerbi.sql).

Lancement, depuis la racine du projet : python src/controle_modele.py
Le script se termine en erreur (code 1) si un seul contrôle échoue.
"""
import sys

import numpy as np
import pandas as pd

from db import get_engine


def main():
    engine = get_engine()

    def lire(table):
        return pd.read_sql(f"SELECT * FROM {table}", engine)

    instruments, dates = lire("v_dim_instrument"), lire("v_dim_date")
    cours, portefeuille, risque = lire("v_fait_cours"), lire("v_fait_portefeuille"), lire("v_fait_risque")
    nb_prix = pd.read_sql("SELECT COUNT(*) AS n FROM prix_journaliers", engine)["n"].iloc[0]
    total = lire("v_portefeuille_journalier").set_index("date_cours").astype(float).sort_index()
    par_jour = portefeuille.groupby("date_cours")[["investi_eur", "valeur_eur"]].sum().sort_index()
    jours = pd.to_datetime(dates["date_jour"])

    controles = {
        "dim_instrument : clé unique": instruments["instrument_id"].is_unique,
        "dim_date : clé unique": jours.is_unique,
        "dim_date : aucun jour manquant": (jours.max() - jours.min()).days + 1 == len(jours),
        f"fait_cours : {nb_prix} lignes, comme prix_journaliers": len(cours) == nb_prix,
        "fait_risque : une ligne par instrument": sorted(risque["instrument_id"]) == sorted(instruments["instrument_id"]),
        "fait_portefeuille : une ligne par jour et par action":
            not portefeuille.duplicated(["instrument_id", "date_cours"]).any(),
        "aucun fait sans instrument": all(
            f["instrument_id"].isin(instruments["instrument_id"]).all() for f in (cours, portefeuille, risque)),
        "aucun fait sans date": all(
            f["date_cours"].isin(dates["date_jour"]).all() for f in (cours, portefeuille)),
        "somme par action = total du portefeuille, chaque jour":
            par_jour.index.equals(total.index)
            and np.allclose(par_jour, total[["investi_eur", "valeur_eur"]], rtol=1e-9),
    }

    for nom, ok in controles.items():
        print(f"{'OK    ' if ok else 'ÉCHEC '} {nom}")
    nb_echecs = sum(not ok for ok in controles.values())
    print(f"\n{len(controles) - nb_echecs}/{len(controles)} contrôles réussis")
    return 1 if nb_echecs else 0


if __name__ == "__main__":
    sys.exit(main())
