"""
Service d'authentification : inscription, connexion, hachage des mots de passe.
L'accès aux données utilisateur est directement ici (plus de UserRepository séparé) :
un service aussi simple n'avait pas besoin d'une couche d'indirection en plus.
"""

import bcrypt

from database import get_session, UtilisateurDB
from models import Utilisateur


class AuthService:
    @staticmethod
    def _hash_password(password: str) -> str:
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

    @staticmethod
    def _verify_password(password: str, password_hash: str) -> bool:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))

    def _get_by_email(self, email: str) -> Utilisateur | None:
        session = get_session()
        try:
            db_obj = session.query(UtilisateurDB).filter_by(email=email).first()
            return Utilisateur.from_db(db_obj) if db_obj else None
        finally:
            session.close()

    def inscrire(self, nom: str, email: str, password: str, role: str = "analyste") -> Utilisateur:
        if self._get_by_email(email):
            raise ValueError("Un compte existe déjà avec cet email.")
        if len(password) < 6:
            raise ValueError("Le mot de passe doit contenir au moins 6 caractères.")

        session = get_session()
        try:
            db_obj = UtilisateurDB(
                nom=nom, email=email, password_hash=self._hash_password(password), role=role,
            )
            session.add(db_obj)
            session.commit()
            session.refresh(db_obj)
            return Utilisateur.from_db(db_obj)
        finally:
            session.close()

    def connecter(self, email: str, password: str) -> Utilisateur:
        utilisateur = self._get_by_email(email)
        if not utilisateur or not self._verify_password(password, utilisateur.password_hash):
            raise ValueError("Email ou mot de passe incorrect.")
        return utilisateur