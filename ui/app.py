"""
Interface utilisateur du Dashboard Financier (Streamlit).
Point d'entrée : streamlit run ui/app.py
"""

import os
import sys
from datetime import datetime

import plotly.express as px
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import APP_TITLE, CURRENCY, CATEGORIES_REVENU, CATEGORIES_DEPENSE
from database import init_db
from services.auth_service import AuthService
from services.transaction_service import TransactionService
from services.ml_service import MLService
from services.export_service import ExportService
from models import Transaction

init_db()
auth_service = AuthService()
transaction_service = TransactionService()
ml_service = MLService()
export_service = ExportService()

st.set_page_config(page_title=APP_TITLE, layout="wide")


def formatter_montant(m: float) -> str:
    return f"{m:,.0f} {CURRENCY}".replace(",", " ")


def notifier(message: str, icone: str = "✅") -> None:
    """
    Met un message en file d'attente pour l'afficher en toast au prochain
    rechargement. Nécessaire car st.success() appelé juste avant st.rerun()
    disparaît avant que le navigateur n'ait le temps de l'afficher — st.toast()
    seul peut avoir le même souci selon le moment de l'appel, donc on passe
    par session_state pour garantir l'affichage après le rerun, pas avant.
    """
    st.session_state["toast_message"] = (message, icone)


def afficher_notification_en_attente() -> None:
    """À appeler tout en haut du script : affiche puis efface tout message
    laissé en attente par notifier() lors du passage précédent."""
    if "toast_message" in st.session_state:
        message, icone = st.session_state.pop("toast_message")
        st.toast(message, icon=icone)


def afficher_authentification():
    st.title(APP_TITLE)
    tab_connexion, tab_inscription = st.tabs(["Connexion", "Inscription"])

    with tab_connexion:
        with st.form("form_connexion"):
            email = st.text_input("Email")
            password = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter"):
                try:
                    st.session_state["utilisateur"] = auth_service.connecter(email, password)
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    with tab_inscription:
        with st.form("form_inscription"):
            nom = st.text_input("Nom complet")
            email_i = st.text_input("Email", key="email_inscription")
            password_i = st.text_input("Mot de passe", type="password", key="pwd_inscription")
            if st.form_submit_button("Créer un compte"):
                try:
                    auth_service.inscrire(nom, email_i, password_i)
                    st.success("Compte créé avec succès. Vous pouvez vous connecter.")
                except ValueError as e:
                    st.error(str(e))


def afficher_dashboard():
    utilisateur = st.session_state["utilisateur"]

    with st.sidebar:
        st.write(f"Connecté en tant que **{utilisateur.nom}**")
        st.caption(utilisateur.role)
        if st.button("Se déconnecter"):
            del st.session_state["utilisateur"]
            st.rerun()

        st.divider()
        st.subheader("Importer des transactions")
        fichier = st.file_uploader("Fichier CSV ou Excel", type=["csv", "xlsx"])
        if fichier is not None and st.button("Importer"):
            try:
                nb, avertissements = transaction_service.importer_fichier(fichier)
                notifier(f"{nb} transaction(s) importée(s).")
                for a in avertissements:
                    st.warning(a)
                st.rerun()
            except ValueError as e:
                st.error(str(e))

        st.divider()
        st.subheader("Ajouter une transaction")
        with st.form("form_ajout_transaction"):
            date = st.date_input("Date")
            type_t = st.selectbox("Type", ["depense", "revenu"])
            categorie = st.selectbox("Catégorie", CATEGORIES_REVENU if type_t == "revenu" else CATEGORIES_DEPENSE)
            montant = st.number_input("Montant", min_value=1.0, step=1000.0)
            description = st.text_input("Description")
            if st.form_submit_button("Ajouter"):
                t = Transaction(
                    date=datetime.combine(date, datetime.min.time()), montant=montant,
                    type=type_t, categorie=categorie, description=description,
                    utilisateur_id=utilisateur.id,
                )
                transaction_service.create(t)
                notifier("Transaction ajoutée.")
                st.rerun()

    st.title(APP_TITLE)

    df = transaction_service.get_dataframe()

    if df.empty:
        st.info("Aucune transaction pour le moment. Importez un fichier ou ajoutez-en une.")
        return

    with st.spinner("Analyse des anomalies en cours..."):
        df = ml_service.detecter_anomalies(df)

    resume = transaction_service.resume_global(df)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total revenus", formatter_montant(resume["total_revenus"]))
    col2.metric("Total dépenses", formatter_montant(resume["total_depenses"]))
    col3.metric("Solde", formatter_montant(resume["solde"]))
    col4.metric("Transactions", resume["nb_transactions"])

    st.divider()

    col_gauche, col_droite = st.columns(2)

    with col_gauche:
        st.subheader("Revenus vs Dépenses par mois")
        df_mensuel = transaction_service.revenus_depenses_par_mois(df)
        if not df_mensuel.empty:
            df_fondu = df_mensuel.melt(
                id_vars="mois", value_vars=["revenu", "depense"],
                var_name="type", value_name="montant",
            )
            fig = px.bar(
                df_fondu, x="mois", y="montant", color="type", barmode="group",
                labels={"montant": f"Montant ({CURRENCY})", "mois": "Mois", "type": "Type"},
            )
            st.plotly_chart(fig, use_container_width=True)

    with col_droite:
        st.subheader("Répartition des dépenses par catégorie")
        df_categories = transaction_service.repartition_par_categorie(df, "depense")
        if not df_categories.empty:
            fig = px.pie(df_categories, names="categorie", values="montant")
            st.plotly_chart(fig, use_container_width=True)

    st.subheader("Évolution du solde cumulé")
    df_solde = transaction_service.solde_cumule(df)
    if not df_solde.empty:
        fig = px.line(df_solde, x="date", y="solde_cumule", labels={"solde_cumule": f"Solde ({CURRENCY})"})
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    st.subheader("🔴 Transactions suspectes détectées (Isolation Forest)")
    df_anomalies = ml_service.liste_anomalies(df)

    if df_anomalies.empty:
        st.success("Aucune anomalie détectée sur les transactions actuelles.")
    else:
        st.warning(f"{len(df_anomalies)} transaction(s) atypique(s) détectée(s).")
        fig = px.scatter(
            df, x="date", y="montant", color="est_anomalie",
            color_discrete_map={True: "red", False: "steelblue"},
            hover_data=["categorie", "description"], title="Visualisation des anomalies",
        )
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(
            df_anomalies[["date", "montant", "type", "categorie", "description", "score_anomalie"]],
            use_container_width=True,
        )

    st.divider()

    st.subheader("Toutes les transactions")
    st.dataframe(
        df[["date", "montant", "type", "categorie", "description", "est_anomalie"]].sort_values("date", ascending=False),
        use_container_width=True,
    )

    with st.expander("✏️ Modifier ou supprimer une transaction"):
        options = {
            f"#{row.id} — {row.date.date()} — {row.categorie} — {formatter_montant(row.montant)}": row.id
            for row in df.itertuples()
        }
        choix = st.selectbox("Sélectionner une transaction", list(options.keys()))
        transaction_id = options[choix]
        actuelle = df[df["id"] == transaction_id].iloc[0]

        with st.form("form_modifier_transaction"):
            nouvelle_date = st.date_input("Date", value=actuelle["date"].date())
            nouveau_type = st.selectbox("Type", ["depense", "revenu"], index=["depense", "revenu"].index(actuelle["type"]))
            options_categorie = CATEGORIES_REVENU if nouveau_type == "revenu" else CATEGORIES_DEPENSE
            index_categorie = options_categorie.index(actuelle["categorie"]) if actuelle["categorie"] in options_categorie else 0
            nouvelle_categorie = st.selectbox("Catégorie", options_categorie, index=index_categorie)
            nouveau_montant = st.number_input("Montant", min_value=1.0, value=float(actuelle["montant"]), step=1000.0)
            nouvelle_description = st.text_input("Description", value=actuelle["description"] or "")

            col_modifier, col_supprimer = st.columns(2)
            with col_modifier:
                if st.form_submit_button("💾 Enregistrer les modifications"):
                    t = Transaction(
                        id=int(transaction_id),
                        date=datetime.combine(nouvelle_date, datetime.min.time()),
                        montant=nouveau_montant, type=nouveau_type,
                        categorie=nouvelle_categorie, description=nouvelle_description,
                    )
                    transaction_service.update(t)
                    notifier("Transaction modifiée.", icone="✏️")
                    st.rerun()
            with col_supprimer:
                if st.form_submit_button("🗑️ Supprimer cette transaction"):
                    transaction_service.delete(int(transaction_id))
                    notifier("Transaction supprimée.", icone="🗑️")
                    st.rerun()

    with st.expander("📈 Prévision des ventes (bonus)"):
        st.caption(
            "Fiabilité validée par backtest, pas supposée : les 2 premiers mois sont "
            "fiables, au-delà la prévision devient une simple tendance indicative."
        )
        if st.button("Calculer la prévision"):
            with st.spinner("Calcul de la prévision en cours..."):
                resultat = ml_service.previsions_ventes(df)

            if resultat is None:
                st.warning("Pas assez d'historique de ventes pour établir une prévision (minimum 4 mois).")
            else:
                historique = resultat["historique"]
                previsions = resultat["previsions"]
                nb_fiables = resultat["nb_mois_fiables"]

                fig = px.line(
                    x=list(historique.index) + list(previsions.index),
                    y=list(historique.values) + list(previsions.values),
                    labels={"x": "Mois", "y": f"Ventes ({CURRENCY})"},
                )
                fig.add_vline(x=historique.index[-1], line_dash="dot", line_color="gray")
                st.plotly_chart(fig, use_container_width=True)

                for i, (mois, valeur) in enumerate(previsions.items(), start=1):
                    etiquette = "✅ fiable" if i <= nb_fiables else "⚠️ tendance indicative seulement"
                    st.write(f"**{mois.strftime('%Y-%m')}** : {formatter_montant(valeur)} — {etiquette}")

    if st.button("📄 Générer le rapport PDF"):
        chemin = export_service.generer_rapport_pdf(resume, df_mensuel, df_categories, df_anomalies)
        with open(chemin, "rb") as f:
            st.download_button("Télécharger le rapport", f, file_name=os.path.basename(chemin))


def main():
    afficher_notification_en_attente()
    if "utilisateur" not in st.session_state:
        afficher_authentification()
    else:
        afficher_dashboard()


if __name__ == "__main__":
    main()