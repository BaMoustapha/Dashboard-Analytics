"""
Classes métier (POO) : Transaction et Utilisateur.

Ces classes sont volontairement séparées des classes SQLAlchemy (TransactionDB,
UtilisateurDB dans database.py) : elles contiennent les règles business
(ex : un montant doit être positif) indépendamment de la façon dont c'est stocké.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Transaction:
    date: datetime
    montant: float
    type: str  # "revenu" ou "depense"
    categorie: str
    description: str = ""
    id: Optional[int] = None
    utilisateur_id: Optional[int] = None

    def __post_init__(self):
        if self.type not in ("revenu", "depense"):
            raise ValueError("Le type doit être 'revenu' ou 'depense'")
        if self.montant <= 0:
            raise ValueError("Le montant doit être strictement positif")

    @property
    def montant_signe(self) -> float:
        """Positif si revenu, négatif si dépense — utile pour calculer un solde."""
        return self.montant if self.type == "revenu" else -self.montant

    def to_dict(self) -> dict:
        return {
            "id": self.id, "date": self.date, "montant": self.montant,
            "type": self.type, "categorie": self.categorie,
            "description": self.description,
        }

    @staticmethod
    def from_db(db_obj) -> "Transaction":
        return Transaction(
            id=db_obj.id, date=db_obj.date, montant=db_obj.montant,
            type=db_obj.type, categorie=db_obj.categorie,
            description=db_obj.description, utilisateur_id=db_obj.utilisateur_id,
        )


@dataclass
class Utilisateur:
    nom: str
    email: str
    password_hash: str
    role: str = "analyste"
    id: Optional[int] = None

    @staticmethod
    def from_db(db_obj) -> "Utilisateur":
        return Utilisateur(
            id=db_obj.id, nom=db_obj.nom, email=db_obj.email,
            password_hash=db_obj.password_hash, role=db_obj.role,
        )