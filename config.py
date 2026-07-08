"""
Configuration centrale de l'application.
Toutes les constantes et chemins utilisés dans le projet sont définis ici.
"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(BASE_DIR, "data", "finance.db")

DATABASE_URL = f"sqlite:///{DB_PATH}"

ML_CONTAMINATION = 0.05
ML_RANDOM_STATE = 42
ML_N_ESTIMATORS = 150

# Catégorie exclue de la détection d'anomalies : son échelle (~12x plus élevée que les
# autres catégories de dépenses) fait que le modèle la signale presque entièrement comme
# "anomalie" à cause de la différence de montant brut, pas d'un vrai comportement suspect.
# Elle reste comptée normalement dans le dashboard (solde, graphiques), juste exclue du
# pool analysé par Isolation Forest.
ML_CATEGORIE_EXCLUE = "Salaires"

CATEGORIES_REVENU = ["Ventes", "Autre revenu"]
CATEGORIES_DEPENSE = [
    "Loyer", "Maintenance", "Fournisseur Café", "Boulangerie", "Factures",
    "Marketing", "Fournitures", "Autre", "Salaires",
]

APP_TITLE = "Dashboard Financier — Détection d'anomalies"
CURRENCY = "FCFA"