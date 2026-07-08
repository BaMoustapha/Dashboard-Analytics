

from typing import List, Tuple
import pandas as pd

from database import get_session, TransactionDB
from models import Transaction

COLONNES_ATTENDUES = ["date", "montant", "type", "categorie", "description"]


class TransactionService:
    # ---------- CRUD ----------

    def create(self, transaction: Transaction) -> Transaction:
        session = get_session()
        try:
            db_obj = TransactionDB(
                date=transaction.date, montant=transaction.montant,
                type=transaction.type, categorie=transaction.categorie,
                description=transaction.description,
                utilisateur_id=transaction.utilisateur_id,
            )
            session.add(db_obj)
            session.commit()
            session.refresh(db_obj)
            return Transaction.from_db(db_obj)
        finally:
            session.close()

    def get_all(self, utilisateur_id: int | None = None) -> List[Transaction]:
        session = get_session()
        try:
            query = session.query(TransactionDB)
            if utilisateur_id is not None:
                query = query.filter(TransactionDB.utilisateur_id == utilisateur_id)
            rows = query.order_by(TransactionDB.date.desc()).all()
            return [Transaction.from_db(r) for r in rows]
        finally:
            session.close()

    def rattacher_transactions_orphelines(self, utilisateur_id: int) -> int:
        session = get_session()
        try:
            rows = session.query(TransactionDB).filter(TransactionDB.utilisateur_id.is_(None)).all()
            for row in rows:
                row.utilisateur_id = utilisateur_id
            session.commit()
            return len(rows)
        finally:
            session.close()

    def update(self, transaction: Transaction) -> bool:
        session = get_session()
        try:
            db_obj = session.get(TransactionDB, transaction.id)
            if not db_obj:
                return False
            db_obj.date = transaction.date
            db_obj.montant = transaction.montant
            db_obj.type = transaction.type
            db_obj.categorie = transaction.categorie
            db_obj.description = transaction.description
            session.commit()
            return True
        finally:
            session.close()

    def delete(self, transaction_id: int) -> bool:
        session = get_session()
        try:
            db_obj = session.get(TransactionDB, transaction_id)
            if not db_obj:
                return False
            session.delete(db_obj)
            session.commit()
            return True
        finally:
            session.close()

    # ---------- Import de fichiers (CSV/Excel) ----------

    def importer_fichier(self, filepath_or_buffer, utilisateur_id: int | None = None) -> Tuple[int, List[str]]:
        """Pipeline complet : lecture -> nettoyage -> insertion en base."""
        nom = getattr(filepath_or_buffer, "name", str(filepath_or_buffer))
        df = pd.read_excel(filepath_or_buffer) if nom.endswith((".xlsx", ".xls")) else pd.read_csv(filepath_or_buffer)

        df_propre, avertissements = self._nettoyer(df)

        session = get_session()
        try:
            db_objs = [
                TransactionDB(
                    date=row["date"].to_pydatetime(), montant=float(row["montant"]),
                    type=row["type"], categorie=row["categorie"], description=row["description"],
                    utilisateur_id=utilisateur_id,
                )
                for _, row in df_propre.iterrows()
            ]
            session.bulk_save_objects(db_objs)
            session.commit()
            return len(db_objs), avertissements
        finally:
            session.close()

    def _nettoyer(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """Nettoyage Pandas : colonnes manquantes, doublons, types invalides."""
        avertissements = []
        manquantes = [c for c in COLONNES_ATTENDUES if c not in df.columns]
        if manquantes:
            raise ValueError(f"Colonnes manquantes dans le fichier : {manquantes}")

        df = df.copy()
        avant = len(df)
        df = df.drop_duplicates()
        if len(df) < avant:
            avertissements.append(f"{avant - len(df)} doublon(s) supprimé(s).")

        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        invalides = df["date"].isna().sum()
        if invalides:
            avertissements.append(f"{invalides} ligne(s) avec date invalide ignorée(s).")
        df = df.dropna(subset=["date"])

        df["montant"] = pd.to_numeric(df["montant"], errors="coerce")
        invalides_montant = df["montant"].isna().sum()
        if invalides_montant:
            avertissements.append(f"{invalides_montant} ligne(s) avec montant invalide ignorée(s).")
        df = df.dropna(subset=["montant"])
        df = df[df["montant"] > 0]

        df["type"] = df["type"].str.lower().str.strip()
        df = df[df["type"].isin(["revenu", "depense"])]
        df["categorie"] = df["categorie"].fillna("Autre").str.strip()
        df["description"] = df["description"].fillna("")

        return df.reset_index(drop=True), avertissements

    # ---------- Statistiques (Pandas) ----------

    def get_dataframe(self, utilisateur_id: int | None = None) -> pd.DataFrame:
        transactions = self.get_all(utilisateur_id=utilisateur_id)
        if not transactions:
            return pd.DataFrame(columns=["id", "date", "montant", "type", "categorie", "description", "utilisateur_id"])
        return pd.DataFrame([t.to_dict() for t in transactions])

    def resume_global(self, df: pd.DataFrame) -> dict:
        if df.empty:
            return {"total_revenus": 0, "total_depenses": 0, "solde": 0, "nb_transactions": 0}
        total_revenus = df.loc[df["type"] == "revenu", "montant"].sum()
        total_depenses = df.loc[df["type"] == "depense", "montant"].sum()
        return {
            "total_revenus": float(total_revenus), "total_depenses": float(total_depenses),
            "solde": float(total_revenus - total_depenses), "nb_transactions": len(df),
        }

    def revenus_depenses_par_mois(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return pd.DataFrame(columns=["mois", "revenu", "depense"])
        df = df.copy()
        df["mois"] = pd.to_datetime(df["date"]).dt.to_period("M").astype(str)
        pivot = df.groupby(["mois", "type"])["montant"].sum().unstack(fill_value=0).reset_index()
        for col in ["revenu", "depense"]:
            if col not in pivot.columns:
                pivot[col] = 0
        return pivot.sort_values("mois")

    def repartition_par_categorie(self, df: pd.DataFrame, type_filtre: str = "depense") -> pd.DataFrame:
        if df.empty:
            return pd.DataFrame(columns=["categorie", "montant"])
        sous_df = df[df["type"] == type_filtre]
        return sous_df.groupby("categorie")["montant"].sum().sort_values(ascending=False).reset_index()

    def solde_cumule(self, df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            return pd.DataFrame(columns=["date", "solde_cumule"])
        df = df.copy().sort_values("date")
        df["montant_signe"] = df.apply(lambda r: r["montant"] if r["type"] == "revenu" else -r["montant"], axis=1)
        df["solde_cumule"] = df["montant_signe"].cumsum()
        return df[["date", "solde_cumule"]]

    def top_depenses(self, df: pd.DataFrame, n: int = 5) -> pd.DataFrame:
        """Les n plus grosses dépenses individuelles, toutes catégories confondues."""
        if df.empty:
            return pd.DataFrame(columns=["date", "categorie", "montant", "description"])
        depenses = df[df["type"] == "depense"]
        return depenses.nlargest(n, "montant")[["date", "categorie", "montant", "description"]]
