"""Crée (ou recrée) toutes les vues SQL. Ne touche à aucune table.

Lancement, depuis la racine du projet : python src/creer_vues.py
"""
from pathlib import Path

from db import get_engine

DOSSIER_SQL = Path(__file__).resolve().parent.parent / "sql"


def creer_vues(engine):
    """Exécute les fichiers sql/*_vues_*.sql, dans l'ordre, en une seule transaction (tout ou rien)."""
    fichiers = sorted(DOSSIER_SQL.glob("*_vues_*.sql"))
    with engine.begin() as conn:
        # no_parameters : un éventuel % dans le SQL reste un simple caractère
        conn.execution_options(no_parameters=True)
        for fichier in fichiers:
            conn.exec_driver_sql(fichier.read_text(encoding="utf-8"))
    return [fichier.name for fichier in fichiers]


if __name__ == "__main__":
    print(f"Vues créées à partir de : {', '.join(creer_vues(get_engine()))}")
