import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, URL, text


def get_engine():
    """Crée un engine SQLAlchemy à partir des identifiants du fichier .env."""
    # 1. Charger le .env dans les variables d'environnement
    load_dotenv()

    # 2. Lire les variables (os.getenv renvoie du texte, ou None si absente)
    config = {
        "DB_HOST": os.getenv("DB_HOST"),
        "DB_PORT": os.getenv("DB_PORT"),
        "DB_NAME": os.getenv("DB_NAME"),
        "DB_USER": os.getenv("DB_USER"),
        "DB_PASSWORD": os.getenv("DB_PASSWORD"),
    }

    # 3. Fail fast : s'arrêter tout de suite avec un message clair si une variable manque
    manquantes = [nom for nom, valeur in config.items() if not valeur]
    if manquantes:
        raise ValueError(f"Variable(s) manquante(s) dans .env : {', '.join(manquantes)}")

    # 4. Construire l'URL (URL.create gère les caractères spéciaux du mot de passe)
    url = URL.create(
        drivername="postgresql+psycopg2",
        username=config["DB_USER"],
        password=config["DB_PASSWORD"],
        host=config["DB_HOST"],
        port=int(config["DB_PORT"]),   # texte → entier, après la vérification
        database=config["DB_NAME"],
    )

    # 5. Créer et renvoyer l'engine (aucune connexion n'est encore ouverte ici)
    return create_engine(url)


if __name__ == "__main__":
    engine = get_engine()     # crée l'objet capable de se connecter
    with engine.connect() as conn:  # ouvre une vraie connexion (fermée automatiquement à la fin du with) 
        resultat = conn.execute(text("SELECT current_database(), version();")).fetchone()  # envoie une requête à PostgreSQL et récupère la 1re ligne
        print(resultat)