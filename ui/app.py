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

st.set_page_config(page_title=APP_TITLE, layout="wide", page_icon="☕")

st.markdown(
    """
    <style>
    :root {
        --primary-color: #8B5A2B;
        --background-color: #FAF6F0;
        --secondary-background-color: #F0E6D8;
        --text-color: #3B2A1E;
    }

    html, body, [class*="stApp"] {
        background-color: var(--background-color);
        color: var(--text-color);
        font-family: sans-serif;
    }

    .stApp,
    section.main,
    div[data-testid="stAppViewContainer"],
    div[data-testid="stHeader"] {
        background-color: var(--background-color);
        color: var(--text-color);
    }

    div[data-testid="stSidebar"],
    div[data-testid="stSidebarContent"] {
        background-color: var(--secondary-background-color);
        color: var(--text-color);
    }

    h1, h2, h3, h4, h5, h6, p, label, span,
    div[data-testid="stMarkdownContainer"] {
        color: var(--text-color);
        font-family: sans-serif;
    }

    div[data-testid="stMetric"] {
        background-color: var(--secondary-background-color);
        border: 1px solid rgba(139, 90, 43, 0.22);
        border-radius: 8px;
        padding: 14px 16px;
    }

    div[data-testid="stMetricValue"] {
        color: var(--primary-color);
        font-size: 1.6rem;
    }

    button[kind="primary"],
    div[data-testid="stFormSubmitButton"] button,
    div[data-testid="stDownloadButton"] button,
    div[data-testid="stButton"] button {
        background-color: var(--primary-color);
        border-color: var(--primary-color);
        color: #FFFFFF;
    }

    button[kind="primary"]:hover,
    div[data-testid="stFormSubmitButton"] button:hover,
    div[data-testid="stDownloadButton"] button:hover,
    div[data-testid="stButton"] button:hover {
        background-color: #6F4621;
        border-color: #6F4621;
        color: #FFFFFF;
    }

    input, textarea,
    div[data-baseweb="select"] > div,
    div[data-baseweb="input"] > div,
    div[data-baseweb="textarea"] > div {
        background-color: #FFFFFF;
        color: var(--text-color);
        border-color: rgba(139, 90, 43, 0.35);
    }

    input,
    textarea,
    input[type="text"],
    input[type="password"],
    input[type="email"],
    input[type="number"],
    div[data-baseweb="input"] input,
    div[data-baseweb="textarea"] textarea {
        background-color: #FFFFFF;
        color: var(--text-color) !important;
        caret-color: var(--text-color);
        -webkit-text-fill-color: var(--text-color);
    }

    input::placeholder,
    textarea::placeholder,
    div[data-baseweb="input"] input::placeholder,
    div[data-baseweb="textarea"] textarea::placeholder {
        color: rgba(59, 42, 30, 0.58) !important;
        opacity: 1;
        -webkit-text-fill-color: rgba(59, 42, 30, 0.58);
    }

    div[data-baseweb="input"],
    div[data-baseweb="textarea"],
    div[data-baseweb="select"] {
        color: var(--text-color);
    }

    div[data-baseweb="select"] span,
    div[data-baseweb="select"] div {
        color: var(--text-color) !important;
    }

    div[data-baseweb="toast"],
    div[data-testid="stToast"],
    div[data-testid="stToast"] *,
    div[data-testid="stToastContainer"] *,
    div[data-baseweb="notification"],
    div[data-baseweb="notification"] * {
        background-color: #FFFFFF;
        color: var(--text-color) !important;
        -webkit-text-fill-color: var(--text-color);
    }

    div[data-testid="stAlert"],
    div[data-testid="stAlert"] * {
        color: var(--text-color) !important;
    }

    div[data-baseweb="tab-list"] {
        border-bottom-color: rgba(139, 90, 43, 0.22);
    }

    button[data-baseweb="tab"] {
        color: var(--text-color);
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: var(--primary-color);
        border-bottom-color: var(--primary-color);
    }

    div[data-testid="stProgress"] div[role="progressbar"] > div {
        background-color: var(--primary-color);
    }

    </style>
    """,
    unsafe_allow_html=True,
)


def formatter_montant(m: float) -> str:
    """Format complet, utilisé quand la place ne manque pas (tableaux, listes)."""
    return f"{m:,.0f} {CURRENCY}".replace(",", " ")


def formatter_montant_court(m: float) -> str:
    """
    Format abrégé pour les cartes KPI : évite que la devise complète (FCFA) soit
    tronquée visuellement quand la carte est étroite (4 colonnes côte à côte).
    """
    signe = "-" if m < 0 else ""
    m = abs(m)
    if m >= 1_000_000:
        return f"{signe}{m/1_000_000:,.1f} M {CURRENCY}"
    if m >= 1_000:
        return f"{signe}{m/1_000:,.0f} k {CURRENCY}"
    return f"{signe}{m:,.0f} {CURRENCY}"


def notifier(message: str, icone: str = "✅") -> None:
    st.session_state["toast_message"] = (message, icone)


def afficher_notification_en_attente() -> None:
    if "toast_message" in st.session_state:
        message, icone = st.session_state.pop("toast_message")
        st.toast(message, icon=icone)


def afficher_authentification():
    st.title(f"☕ {APP_TITLE}")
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


def afficher_barre_laterale(utilisateur):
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
                nb, avertissements = transaction_service.importer_fichier(fichier, utilisateur_id=utilisateur.id)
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


def obtenir_top_depenses(df, n: int = 5):
    if hasattr(transaction_service, "top_depenses"):
        return transaction_service.top_depenses(df, n=n)

    colonnes = ["date", "categorie", "montant", "description"]
    if df.empty:
        return df.reindex(columns=colonnes)

    depenses = df[df["type"] == "depense"]
    return depenses.nlargest(n, "montant")[colonnes]


def onglet_dashboard(df, resume):
    ligne1 = st.columns(2)
    ligne1[0].metric("Total revenus", formatter_montant_court(resume["total_revenus"]))
    ligne1[1].metric("Total dépenses", formatter_montant_court(resume["total_depenses"]))
    ligne2 = st.columns(2)
    ligne2[0].metric("Solde", formatter_montant_court(resume["solde"]))
    ligne2[1].metric("Transactions", resume["nb_transactions"])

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
                color_discrete_map={"revenu": "#8B5A2B", "depense": "#C97B4A"},
            )
            st.plotly_chart(fig, use_container_width=True)

    with col_droite:
        st.subheader("Répartition des dépenses par catégorie")
        df_categories = transaction_service.repartition_par_categorie(df, "depense")
        if not df_categories.empty:
            fig = px.pie(
                df_categories, names="categorie", values="montant",
                color_discrete_sequence=px.colors.sequential.Brwnyl,
            )
            st.plotly_chart(fig, use_container_width=True)

    st.subheader("Évolution du solde cumulé")
    df_solde = transaction_service.solde_cumule(df)
    if not df_solde.empty:
        df_solde = df_solde.copy()
        fig = px.line(
            df_solde, x="date", y="solde_cumule", labels={"solde_cumule": f"Solde ({CURRENCY})"},
            color_discrete_sequence=["#8B5A2B"], markers=True,
        )
        fig.update_traces(line=dict(width=3), marker=dict(size=8))
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    col_ratio, col_top = st.columns([1, 2])

    with col_ratio:
        st.subheader("Ratio dépenses / revenus")
        if resume["total_revenus"] > 0:
            ratio = resume["total_depenses"] / resume["total_revenus"] * 100
            st.metric("Part des revenus dépensée", f"{ratio:.1f} %")
            st.progress(min(int(ratio), 100))
        else:
            st.info("Pas encore de revenus enregistrés.")

    with col_top:
        st.subheader("Top 5 des plus grosses dépenses")
        df_top = obtenir_top_depenses(df, n=5)
        if not df_top.empty:
            df_top_affiche = df_top.copy()
            df_top_affiche["montant"] = df_top_affiche["montant"].apply(formatter_montant)
            st.dataframe(df_top_affiche, use_container_width=True, hide_index=True)

    st.divider()

    st.subheader("Toutes les transactions")
    st.dataframe(
        df[["date", "montant", "type", "categorie", "description"]].sort_values("date", ascending=False),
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

    df_mensuel = transaction_service.revenus_depenses_par_mois(df)
    df_categories = transaction_service.repartition_par_categorie(df, "depense")
    df_anomalies = ml_service.liste_anomalies(df)
    if st.button("📄 Générer le rapport PDF"):
        chemin = export_service.generer_rapport_pdf(resume, df_mensuel, df_categories, df_anomalies)
        with open(chemin, "rb") as f:
            st.download_button("Télécharger le rapport", f, file_name=os.path.basename(chemin))


def onglet_detection(df):
    with st.spinner("Analyse des anomalies en cours..."):
        df = ml_service.detecter_anomalies(df)

    df_anomalies = ml_service.liste_anomalies(df)

    if df_anomalies.empty:
        st.success("Aucune anomalie détectée sur les transactions actuelles.")
    else:
        st.warning(f"{len(df_anomalies)} transaction(s) atypique(s) détectée(s).")

    fig = px.scatter(
        df, x="date", y="montant", color="est_anomalie",
        color_discrete_map={True: "#C0392B", False: "#8B5A2B"},
        hover_data=["categorie", "description"], title="Visualisation des anomalies",
    )
    fig.update_traces(marker=dict(size=9, opacity=0.85))
    st.plotly_chart(fig, use_container_width=True)

    if not df_anomalies.empty:
        st.dataframe(
            df_anomalies[["date", "montant", "type", "categorie", "description", "score_anomalie"]],
            use_container_width=True,
        )


def onglet_prevision(df):
    if st.button("Calculer la prévision"):
        with st.spinner("Calcul de la prévision en cours..."):
            resultat = ml_service.previsions_ventes(df)

        if resultat is None:
            st.warning("Pas assez d'historique de ventes pour établir une prévision (minimum 4 mois).")
        else:
            historique = resultat["historique"]
            previsions = resultat["previsions"]

            fig = px.line(
                x=list(historique.index) + list(previsions.index),
                y=list(historique.values) + list(previsions.values),
                labels={"x": "Mois", "y": f"Ventes ({CURRENCY})"},
                color_discrete_sequence=["#8B5A2B"],
            )
            fig.add_vline(x=historique.index[-1], line_dash="dot", line_color="gray")
            st.plotly_chart(fig, use_container_width=True)

            colonnes = st.columns(len(previsions))
            for index, ((mois, valeur), colonne) in enumerate(zip(previsions.items(), colonnes), start=1):
                with colonne:
                    st.metric(
                        label=f"Mois {index} - {mois.strftime('%Y-%m')}",
                        value=formatter_montant(valeur),
                    )


def afficher_dashboard():
    utilisateur = st.session_state["utilisateur"]
    afficher_barre_laterale(utilisateur)

    st.title(f"☕ {APP_TITLE}")

    df = transaction_service.get_dataframe(utilisateur_id=utilisateur.id)
    if df.empty:
        nb_rattachees = transaction_service.rattacher_transactions_orphelines(utilisateur.id)
        if nb_rattachees:
            notifier(f"{nb_rattachees} ancienne(s) transaction(s) récupérée(s).")
            st.rerun()

    if df.empty:
        st.info("Aucune transaction pour le moment. Importez un fichier ou ajoutez-en une.")
        return

    resume = transaction_service.resume_global(df)

    tab_dashboard, tab_detection, tab_prevision = st.tabs(
        ["📊 Dashboard", "🔴 Détection d'anomalies", "📈 Prévision"]
    )

    with tab_dashboard:
        onglet_dashboard(df, resume)

    with tab_detection:
        onglet_detection(df)

    with tab_prevision:
        onglet_prevision(df)


def main():
    afficher_notification_en_attente()
    if "utilisateur" not in st.session_state:
        afficher_authentification()
    else:
        afficher_dashboard()


if __name__ == "__main__":
    main()
