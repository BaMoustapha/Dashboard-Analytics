"""
Génère un rapport PDF synthétique du dashboard (résumé + graphes + anomalies).
"""

import os
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import pandas as pd

from config import DATA_DIR, CURRENCY


class ExportService:
    def generer_rapport_pdf(self, resume: dict, df_mensuel: pd.DataFrame,
                            df_categories: pd.DataFrame, df_anomalies: pd.DataFrame) -> str:
        os.makedirs(DATA_DIR, exist_ok=True)
        filename = f"rapport_financier_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        filepath = os.path.join(DATA_DIR, filename)

        with PdfPages(filepath) as pdf:
            fig, ax = plt.subplots(figsize=(8.27, 11.69))
            ax.axis("off")
            texte = (
                f"Rapport Financier\nGénéré le {datetime.now().strftime('%d/%m/%Y %H:%M')}\n\n"
                f"Total revenus : {resume['total_revenus']:,.0f} {CURRENCY}\n"
                f"Total dépenses : {resume['total_depenses']:,.0f} {CURRENCY}\n"
                f"Solde : {resume['solde']:,.0f} {CURRENCY}\n"
                f"Nombre de transactions : {resume['nb_transactions']}\n"
                f"Anomalies détectées : {len(df_anomalies)}\n"
            )
            ax.text(0.05, 0.95, texte, fontsize=14, va="top", family="monospace")
            pdf.savefig(fig)
            plt.close(fig)

            if not df_mensuel.empty:
                fig, ax = plt.subplots(figsize=(8.27, 5))
                ax.bar(df_mensuel["mois"], df_mensuel["revenu"], label="Revenus")
                ax.bar(df_mensuel["mois"], -df_mensuel["depense"], label="Dépenses")
                ax.set_title("Revenus vs Dépenses par mois")
                ax.legend()
                plt.xticks(rotation=45)
                plt.tight_layout()
                pdf.savefig(fig)
                plt.close(fig)

            if not df_categories.empty:
                fig, ax = plt.subplots(figsize=(8.27, 5))
                ax.pie(df_categories["montant"], labels=df_categories["categorie"], autopct="%1.1f%%")
                ax.set_title("Répartition des dépenses par catégorie")
                pdf.savefig(fig)
                plt.close(fig)

        return filepath