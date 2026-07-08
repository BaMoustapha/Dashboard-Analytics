
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from config import ML_CONTAMINATION, ML_RANDOM_STATE, ML_N_ESTIMATORS, ML_CATEGORIE_EXCLUE


class MLService:
    def __init__(self):
        self.model = IsolationForest(
            n_estimators=ML_N_ESTIMATORS,
            contamination=ML_CONTAMINATION,
            random_state=ML_RANDOM_STATE,
        )
        self.scaler = StandardScaler()

    def _construire_features(self, df: pd.DataFrame) -> pd.DataFrame:
        features = pd.DataFrame(index=df.index)
        features["montant"] = df["montant"]
        features["jour_semaine"] = pd.to_datetime(df["date"]).dt.dayofweek

        moyenne_categorie = df.groupby("categorie")["montant"].transform("mean")
        ecart_type_categorie = df.groupby("categorie")["montant"].transform("std").fillna(1)
        features["ecart_categorie"] = (df["montant"] - moyenne_categorie) / ecart_type_categorie.replace(0, 1)

        return features

    def detecter_anomalies(self, df: pd.DataFrame) -> pd.DataFrame:

        df = df.copy()
        df["est_anomalie"] = False
        df["score_anomalie"] = np.nan

        analysable = df[(df["type"] == "depense") & (df["categorie"] != ML_CATEGORIE_EXCLUE)]

        if len(analysable) < 10:
            return df

        features = self._construire_features(analysable)
        features_scaled = self.scaler.fit_transform(features)

        predictions = self.model.fit_predict(features_scaled)  # -1 = anomalie, 1 = normal
        scores = self.model.decision_function(features_scaled)

        df.loc[analysable.index, "est_anomalie"] = predictions == -1
        df.loc[analysable.index, "score_anomalie"] = scores

        return df

    def liste_anomalies(self, df: pd.DataFrame) -> pd.DataFrame:
        if "est_anomalie" not in df.columns:
            return pd.DataFrame()
        return df[df["est_anomalie"]].sort_values("score_anomalie")

    def previsions_ventes(self, df: pd.DataFrame, horizon: int = 3, nb_mois_fiables: int = 2):
        
        serie = df[df["type"] == "revenu"].set_index("date")["montant"].resample("MS").sum()
        nb_mois = len(serie)

        if nb_mois < 4:
            return None

        utiliser_saisonnalite = nb_mois >= 24  # il faut >24 mois pour 2 cycles annuels complets
        modele = ExponentialSmoothing(
            serie, trend="add",
            seasonal="add" if utiliser_saisonnalite else None,
            seasonal_periods=12 if utiliser_saisonnalite else None,
        ).fit()

        previsions = modele.forecast(horizon)

        return {
            "historique": serie,
            "previsions": previsions,
            "nb_mois_fiables": min(nb_mois_fiables, horizon),
            "saisonnalite_utilisee": utiliser_saisonnalite,
        }