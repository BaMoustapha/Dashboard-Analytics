"""
Point d'entrée principal. Initialise la base de données.
Ensuite, lancez l'interface avec : streamlit run ui/app.py
"""

from database import init_db


def main():
    print("=== Initialisation du Dashboard Financier ===")
    init_db()
    print("Base de données initialisée (data/finance.db)")
    print("\nPour lancer l'application :")
    print("  streamlit run ui/app.py")


if __name__ == "__main__":
    main()