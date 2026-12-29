"""Contrôle des vues du J4 : recalcul indépendant avec pandas, sans utiliser les vues.

Lancement, depuis la racine du projet : python src/controle_risque.py
Le script se termine en erreur (code 1) si un seul contrôle échoue.
"""
import sys

import numpy as np
import pandas as pd

from db import get_engine

TOLERANCE = 1e-9
NB_SEANCES = 252
TAUX_SANS_RISQUE = 0.02


def proches(sql, attendu):
    """Vrai si les deux séries ont les mêmes index, les mêmes NULL et les mêmes valeurs."""
    sql, attendu = sql.astype(float).sort_index(), attendu.astype(float).sort_index()
    return sql.index.equals(attendu.index) and np.allclose(
        sql, attendu, rtol=TOLERANCE, atol=TOLERANCE, equal_nan=True)


def recalculer_risque(prix, instruments):
    """prix : une colonne par ticker, une ligne par date (NaN si la bourse est fermée)."""
    resultat = {}
    for ticker, indice in instruments["indice"].items():
        cours = prix[ticker].dropna()
        rendements = cours.pct_change().dropna()
        moyenne = rendements.mean() * NB_SEANCES
        volatilite = rendements.std() * np.sqrt(NB_SEANCES)
        beta = np.nan
        if pd.notna(indice):
            communs = prix[[ticker, indice]].dropna().pct_change().dropna()
            beta = communs[ticker].cov(communs[indice]) / communs[indice].var()
        resultat[ticker] = {
            "rendement_annualise": moyenne,
            "volatilite_annualisee": volatilite,
            "sharpe": (moyenne - TAUX_SANS_RISQUE) / volatilite,
            "drawdown_max": (cours / cours.cummax() - 1).min(),
            "beta": beta,
        }
    return pd.DataFrame(resultat).T


def recalculer_portefeuille(prix, taux, transactions, devises):
    """Valeur et montant investi par jour, en euros (dernier cours et dernier taux connus)."""
    dates = prix.index.union(taux.index)
    cours = prix.reindex(dates).ffill()
    taux = taux.reindex(dates).ffill()
    jours = prix.index[prix.index >= transactions["date_achat"].min()]
    valeur, investi = pd.Series(0.0, index=jours), pd.Series(0.0, index=jours)
    for t in transactions.itertuples():
        diviseur = taux if devises[t.ticker] == "USD" else pd.Series(1.0, index=dates)
        detenu = jours >= t.date_achat
        valeur += (t.quantite * cours[t.ticker] / diviseur).reindex(jours) * detenu
        investi += t.quantite * t.prix_achat / diviseur[t.date_achat] * detenu
    return valeur, investi


def main():
    engine = get_engine()
    instruments = pd.read_sql("""
        SELECT a.ticker, a.devise, a.type_instrument, r.ticker AS indice
        FROM instruments AS a
        LEFT JOIN instruments AS r ON r.instrument_id = a.indice_de_ref_id""", engine).set_index("ticker")
    prix = pd.read_sql("""
        SELECT ticker, date_cours, cloture::float AS cloture
        FROM prix_journaliers JOIN instruments USING (instrument_id)""", engine
        ).pivot(index="date_cours", columns="ticker", values="cloture")
    taux = pd.read_sql("SELECT date_cours, eur_usd::float AS eur_usd FROM taux_change", engine
        ).set_index("date_cours")["eur_usd"]
    transactions = pd.read_sql("""
        SELECT ticker, date_achat, quantite, prix_achat::float AS prix_achat
        FROM transactions JOIN instruments USING (instrument_id)""", engine)

    risque = pd.read_sql("SELECT * FROM v_risque", engine).set_index("ticker")
    positions = pd.read_sql("SELECT * FROM v_positions", engine).set_index("ticker")
    journalier = pd.read_sql("SELECT * FROM v_portefeuille_journalier", engine).set_index("date_cours").sort_index()

    attendu = recalculer_risque(prix, instruments)
    valeur, investi = recalculer_portefeuille(prix, taux, transactions, instruments["devise"])
    actions = instruments[instruments["type_instrument"] == "action"].index
    clotures_achat = pd.Series([prix.at[t.date_achat, t.ticker] for t in transactions.itertuples()])

    controles = {f"{colonne} identique à pandas": proches(risque[colonne], attendu[colonne])
                 for colonne in attendu.columns}
    controles.update({
        "bêta présent pour toutes les actions, NULL pour les indices":
            set(risque.index[risque["beta"].notna()]) == set(actions),
        "chaque action est en portefeuille": set(positions.index) == set(actions),
        "prix d'achat = clôture en base à la date d'achat":
            proches(transactions["prix_achat"], clotures_achat),
        "valeur journalière identique à pandas": proches(journalier["valeur_eur"], valeur),
        "montant investi identique à pandas": proches(journalier["investi_eur"], investi),
        "total des positions = dernière valeur journalière":
            np.isclose(positions["valeur_eur"].sum(), journalier["valeur_eur"].iloc[-1], rtol=TOLERANCE),
        "somme des poids = 100 %": np.isclose(positions["poids"].sum(), 1),
    })

    for nom, ok in controles.items():
        print(f"{'OK    ' if ok else 'ÉCHEC '} {nom}")
    nb_echecs = sum(not ok for ok in controles.values())
    print(f"\n{len(controles) - nb_echecs}/{len(controles)} contrôles réussis")
    return 1 if nb_echecs else 0


if __name__ == "__main__":
    sys.exit(main())
