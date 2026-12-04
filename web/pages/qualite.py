"""Qualite des donnees : couverture, completude, fraicheur, tests dbt (metadonnees reelles)."""
from datetime import datetime

import pandas as pd
from dash import html, register_page

from components import data, ui, theme as t

register_page(__name__, path="/qualite", name="Qualité des données",
              title="Morocco Macro Intelligence — Qualité des données", order=6)

SEUIL_JOURS = data.SEUIL_JOURS  # seuils de fraicheur, partages avec le header


def kv(valeur, libelle, detail=None):
    return html.Div(className="stat", children=[
        html.Div(libelle, className="stat-label"), html.Div(valeur, className="stat-value num"),
        html.Div(detail, className="stat-detail") if detail else None])


def fraicheur(fin, freq):
    age = (datetime.now() - fin.to_pydatetime()).days
    ok = age <= SEUIL_JOURS[freq]
    return ui.statut("ok" if ok else "warn", "À jour" if ok else f"En retard ({age} j)")


def layout():
    if not data.disponible():
        return html.Div([ui.entete_page("Qualité des données"), ui.base_absente()])
    m = data.manifeste()
    cov = data.couverture()
    dbt = data.resultats_dbt()
    derniere = data.derniere_ingestion()
    completude = cov["presentes"].sum() / cov["attendues"].sum() * 100

    if dbt is not None:
        tests = dbt["resultats"][dbt["resultats"]["type"] == "test"]
        ok = int(tests["statut"].isin(["pass"]).sum())
        val_dbt, det_dbt = f"{ok}/{len(tests)}", f"tests réussis, build du {t.date_fr(dbt['genere'])}"
    else:
        val_dbt, det_dbt = "—", "résultats non disponibles dans ce déploiement"

    chiffres = html.Div(className="grid grid-3", children=[
        kv(f"{m['indicateur'].nunique()} indicateurs", "Sources",
           f"{len(m)} bulletins HCP tracés dans le manifeste"),
        kv(t.date_fr(derniere), "Dernière ingestion réussie",
           f"il y a {data.age_jours(derniere)} jour(s)" if derniere is not None else None),
        kv(f"{t.periode_txt(cov['debut'].min(), 'M')} → {t.periode_txt(cov['fin'].max(), 'M')}",
           "Couverture temporelle", "toutes séries confondues"),
        kv(t.pct(completude), "Complétude", "périodes publiées / périodes attendues"),
        kv(str(int(cov["interpolees"].sum())), "Valeurs interpolées",
           f"{int(cov['annuel'].sum())} décembre(s) repris du bulletin annuel IPC"),
        kv(val_dbt, "Tests dbt", det_dbt),
    ])

    cov_aff = cov.assign(
        freq_txt=cov["freq"].map({"M": "Mensuelle", "T": "Trimestrielle"}),
        debut_txt=[t.periode_txt(d, f) for d, f in zip(cov["debut"], cov["freq"])],
        fin_txt=[t.periode_txt(d, f) for d, f in zip(cov["fin"], cov["freq"])],
        etat=[fraicheur(d, f) for d, f in zip(cov["fin"], cov["freq"])])
    tableau_cov = ui.tableau(cov_aff, [
        ("nom", "Série", None), ("freq_txt", "Fréquence", None), ("debut_txt", "Début", None),
        ("fin_txt", "Dernière période", None), ("attendues", "Attendues", str), ("presentes", "Publiées", str),
        ("interpolees", "Interpolées", str), ("completude", "Complétude", lambda x: t.pct(x)),
        ("etat", "Fraîcheur", None)])

    manquants = data.serie("IPC")
    manquants = manquants[manquants["statut"] == "interpolé"]["date"]
    tags = html.Div([html.Span(t.periode_txt(d, "M"), className="tag") for d in manquants], className="tags")

    if dbt is not None:
        res = dbt["resultats"].copy()
        res["etat"] = [ui.statut("ok" if s in ("pass", "success") else "err", s) for s in res["statut"]]
        res["type_txt"] = res["type"].map({"test": "Test", "model": "Modèle"}).fillna(res["type"])
        bloc_dbt = ui.tableau(res.sort_values(["type", "nom"]), [
            ("type_txt", "Type", None), ("nom", "Nom", None), ("etat", "Statut", None),
            ("duree", "Durée (s)", lambda x: t.nombre(x, 2))], cls="table-scroll")
    else:
        bloc_dbt = ui.etat_vide("Résultats dbt indisponibles",
                                "Le fichier dbt/hcp/target/run_results.json n'est pas présent ici "
                                "(par exemple dans l'image Docker du site). Lancez `dbt build` en local.", "layers")

    return html.Div([
        ui.entete_page("Qualité des données",
                       "Ce que contient réellement la base : couverture, trous, fraîcheur et contrôles automatiques.",
                       "Qualité des données"),
        chiffres,
        ui.carte("Couverture par série",
                 f"Fraîcheur : à jour si la dernière période a commencé il y a moins de {SEUIL_JOURS['M']} jours "
                 f"(série mensuelle) ou {SEUIL_JOURS['T']} jours (trimestrielle), selon le rythme de publication du HCP.",
                 [tableau_cov], cls="section-gap"),
        html.Div(className="grid grid-2 section-gap", children=[
            ui.carte("Mois IPC sans bulletin collecté",
                     "Interpolés dans les graphiques (pointillés) et signalés dans les exports.",
                     [tags if len(manquants) else ui.etat_vide("Aucun trou", "Toutes les périodes sont publiées.")]),
            ui.carte("Contrôles dbt", "Tests de non-nullité, d'unicité, de valeurs admises et de cohérence.",
                     [bloc_dbt]),
        ]),
    ])
