"""Contrôle des vues SQL : comptages attendus et recalcul indépendant avec pandas.

Lancement, depuis la racine du projet : python src/controle_indicateurs.py
Le script se termine en erreur (code 1) si un seul contrôle échoue.
"""
import sys

import pandas as pd

from db import get_engine

TOLERANCE = 1e-9    # écart relatif accepté (arrondis des float)


def lire(engine, requete):
    """Lit une requête et la trie par instrument et par date."""
    df = pd.read_sql(requete, engine)
    return df.sort_values(["instrument_id", "date_cours"]).reset_index(drop=True)


def recalculer(prix):
    """Recalcule tous les indicateurs avec pandas, sans utiliser les vues."""
    clotures = prix.groupby("instrument_id")["cloture"]
    return pd.DataFrame({
        "rendement": clotures.pct_change(),
        "base_100": prix["cloture"] / clotures.transform("first") * 100,
        "mm20": clotures.transform(lambda s: s.rolling(20).mean()),
        "mm50": clotures.transform(lambda s: s.rolling(50).mean()),
    })


def identiques(sql, attendu):
    """Vrai si les NULL sont aux mêmes lignes et si les valeurs sont égales à la tolérance près."""
    if len(sql) != len(attendu) or not (sql.isna() == attendu.isna()).all():
        return False
    ecart = (sql - attendu).abs()
    return bool((ecart.dropna() <= TOLERANCE * attendu.abs().clip(lower=1).dropna()).all())


def main():
    engine = get_engine()
    prix = lire(engine, "SELECT instrument_id, date_cours, cloture FROM prix_journaliers")
    rendements = lire(engine, "SELECT * FROM v_rendements_journaliers")
    moyennes = lire(engine, "SELECT * FROM v_moyennes_mobiles")

    prix["cloture"] = prix["cloture"].astype(float)
    attendu = recalculer(prix)

    n = len(prix)
    nb_instruments = prix["instrument_id"].nunique()

    controles = {
        "Des prix sont présents en base": n > 0,
        f"v_rendements_journaliers : {n} lignes": len(rendements) == n,
        f"v_moyennes_mobiles : {n} lignes": len(moyennes) == n,
        f"rendement : {nb_instruments} NULL (1 par instrument)":
            rendements["rendement"].isna().sum() == nb_instruments,
        f"mm20 : {n - 19 * nb_instruments} valeurs":
            moyennes["mm20"].notna().sum() == n - 19 * nb_instruments,
        f"mm50 : {n - 49 * nb_instruments} valeurs":
            moyennes["mm50"].notna().sum() == n - 49 * nb_instruments,
        "rendement identique à pandas": identiques(rendements["rendement"].astype(float), attendu["rendement"]),
        "base_100 identique à pandas": identiques(rendements["base_100"].astype(float), attendu["base_100"]),
        "mm20 identique à pandas": identiques(moyennes["mm20"].astype(float), attendu["mm20"]),
        "mm50 identique à pandas": identiques(moyennes["mm50"].astype(float), attendu["mm50"]),
    }

    for nom, ok in controles.items():
        print(f"{'OK    ' if ok else 'ÉCHEC '} {nom}")

    nb_echecs = sum(not ok for ok in controles.values())
    print(f"\n{len(controles) - nb_echecs}/{len(controles)} contrôles réussis")
    return 1 if nb_echecs else 0


if __name__ == "__main__":
    sys.exit(main())
