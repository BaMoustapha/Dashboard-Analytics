"""
Couche base de données : définit le schéma (SQLAlchemy) et gère la connexion.

Fusionné en un seul fichier (au lieu de database/models.py + database/db_manager.py)
car pour la taille de ce projet, séparer schéma et connexion en deux fichiers
n'apportait pas de bénéfice réel — juste plus de fichiers à ouvrir.
"""

import os
from datetime import datetime

from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, create_engine
from sqlalchemy.orm import relationship, declarative_base, sessionmaker

from config import DATABASE_URL, DATA_DIR

Base = declarative_base()


# --- Schéma des tables ---
class UtilisateurDB(Base):
    __tablename__ = "utilisateurs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nom = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), default="analyste")
    date_creation = Column(DateTime, default=datetime.utcnow)

    transactions = relationship("TransactionDB", back_populates="utilisateur")


class TransactionDB(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(DateTime, nullable=False)
    montant = Column(Float, nullable=False)
    type = Column(String(10), nullable=False)  # "revenu" | "depense"
    categorie = Column(String(50), nullable=False)
    description = Column(String(255), default="")

    utilisateur_id = Column(Integer, ForeignKey("utilisateurs.id"), nullable=True)
    utilisateur = relationship("UtilisateurDB", back_populates="transactions")


# --- Connexion (fonctions simples, pas de classe Singleton) ---
os.makedirs(DATA_DIR, exist_ok=True)
_engine = create_engine(DATABASE_URL, echo=False)
_SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)


def init_db():
    """Crée les tables si elles n'existent pas déjà. À appeler une fois au démarrage."""
    Base.metadata.create_all(_engine)


def get_session():
    """Retourne une nouvelle session SQLAlchemy prête à l'emploi."""
    return _SessionLocal()