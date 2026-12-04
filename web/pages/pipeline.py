"""Pipeline et tracabilite : etapes, executions d'ingestion, origine de chaque bulletin."""
import pandas as pd
from dash import Input, Output, callback, dcc, html, register_page

from components import data, ui, theme as t

register_page(__name__, path="/pipeline", name="Pipeline et traçabilité",
              title="Morocco Macro Intelligence — Pipeline et traçabilité", order=7)

TRANSFORMATIONS = [
    ("IPC", "raw.raw_ipc", "stg_ipc", "int_ipc_mensuel · int_ipc_national", "mart_inflation · mart_lag · mart_causalite"),
    ("IPPI", "raw.raw_ippi", "stg_ippi", "int_ippi_mensuel", "mart_lag · mart_causalite"),
    ("IPI", "raw.raw_ipi", "stg_ipi", "int_ipi_trimestriel", "mart_causalite"),
    ("ICE", "raw.raw_ice", "stg_ice", "—", "mart_causalite"),
]


def etape(nom, icone, etat, lignes):
    return html.Div(className="pipe-step", children=[
        html.Div([ui.icone(icone), nom], className="pipe-head"),
        ui.statut(*etat),
        html.Div([html.Div(x) for x in lignes], className="pipe-meta"),
    ])


def diagramme():
    m = data.manifeste()
    lots = data.lots_ingestion()
    dernier = lots.iloc[0]
    taille = data.DB_PATH.stat().st_size / 1e6
    tables = data.base()["tables"]
    dbt = data.resultats_dbt()
    caus = data.causalite()
    if dbt is not None:
        r = dbt["resultats"]
        ko = int((~r["statut"].isin(["pass", "success"])).sum())
        etat_dbt = ("ok", "Réussi") if ko == 0 else ("err", f"{ko} échec(s)")
        lignes_dbt = [f"Build du {t.date_fr(dbt['genere'])}", f"{(r['type'] == 'model').sum()} modèles, "
                      f"{(r['type'] == 'test').sum()} tests"]
    else:
        etat_dbt, lignes_dbt = ("neutre", "Non disponible"), ["Résultats du dernier build", "absents ici"]
    return html.Div([
        html.Div([ui.icone("workflow"), html.Span([html.B("Dagster"), " orchestre l'ensemble : un asset par "
                  "indicateur, puis les modèles dbt, puis le rafraîchissement du site. Son historique "
                  "d'exécutions n'est pas exposé ici ; les statuts ci-dessous viennent des métadonnées du pipeline."])],
                 className="pipe-orch"),
        html.Div(className="pipe", children=[
            etape("HCP", "globe", ("ok", "Source publique"),
                  [f"{len(m)} bulletins tracés", f"{m['indicateur'].nunique()} indicateurs"]),
            etape("Ingestion", "download-cloud",
                  ("ok", "Réussie") if dernier["echecs"] == 0 else ("err", f"{dernier['echecs']} échec(s)"),
                  [f"Dernière : {t.date_fr(dernier['debut'])}", f"Formats : {dernier['formats']}"]),
            etape("DuckDB", "database", ("ok", "Lisible"),
                  [f"{t.nombre(taille, 1)} Mo", f"{len(tables)} tables et vues"]),
            etape("dbt", "layers", etat_dbt, lignes_dbt),
            etape("Analytics", "activity", ("ok", "Calculé") if caus else ("neutre", "Non calculé"),
                  [f"Calculé le {t.date_fr(pd.Timestamp(caus['date_calcul']))}" if caus else "analysis/causalite.py",
                   "Granger, Toda-Yamamoto"]),
            etape("Dash", "monitor", ("ok", "En service"), [f"Morocco Macro Intelligence v{t.VERSION}", "Ce site"]),
        ]),
    ])


def historique():
    lots = data.lots_ingestion().reset_index(drop=True)
    lots["num"] = [f"Ingestion #{len(lots) - i}" for i in range(len(lots))]
    lots["date"] = lots["debut"].map(lambda d: f"{t.date_fr(d)} {d:%H:%M}")
    lots["duree"] = [_duree((f - d).total_seconds()) for d, f in zip(lots["debut"], lots["fin"])]
    lots["etat"] = [ui.statut("ok", "Réussie") if e == 0 else ui.statut("err", f"{e} échec(s)")
                    for e in lots["echecs"]]
    return ui.tableau(lots, [("num", "Exécution", None), ("date", "Début", None), ("duree", "Durée", None),
                             ("bulletins", "Bulletins", str), ("lignes", "Lignes", lambda x: t.nombre(x, 0)),
                             ("indicateurs", "Indicateurs", None), ("formats", "Formats", None),
                             ("etat", "Statut", None)])


def _duree(s):
    s = int(s)
    return f"{s // 3600} h {s % 3600 // 60:02d} min" if s >= 3600 else f"{s // 60} min {s % 60:02d} s"


def layout():
    if not data.disponible():
        return html.Div([ui.entete_page("Pipeline et traçabilité"), ui.base_absente()])
    m = data.manifeste()
    trans = pd.DataFrame(TRANSFORMATIONS, columns=["ind", "raw", "stg", "int", "mart"])
    return html.Div([
        ui.entete_page("Pipeline et traçabilité",
                       "Du bulletin publié par le HCP au graphique affiché : chaque étape et l'origine de chaque valeur.",
                       "Qualité des données"),
        ui.carte("Chaîne de traitement", None, [diagramme()]),
        ui.carte("Dernières exécutions d'ingestion",
                 "Reconstituées depuis le manifeste d'ingestion (une ligne par fichier ingéré) : une exécution "
                 "commence après 20 minutes sans fichier.", [historique()], cls="section-gap"),
        ui.carte("Transformations dbt", "Des données brutes (texte) aux tables d'analyse.", [
            ui.tableau(trans, [("ind", "Indicateur", None), ("raw", "Brut (raw)", None),
                               ("stg", "Staging : typage, nettoyage", None),
                               ("int", "Intermédiaire : une ligne par période", None),
                               ("mart", "Marts : tables d'analyse", None)])], cls="section-gap"),
        ui.carte("Origine des données", "Chaque bulletin HCP ingéré : période, fichier source, empreinte et date.", [
            ui.barre_filtres([ui.champ("Indicateur", dcc.Dropdown(
                id="pl-ind", options=[{"label": "Tous", "value": "tous"}] +
                [{"label": i, "value": i} for i in sorted(m["indicateur"].unique())],
                value="tous", clearable=False, searchable=False, className="select-mid"))], cls="filter-bar-flat"),
            html.Div(id="pl-table"),
        ], cls="section-gap"),
    ])


@callback(Output("pl-table", "children"), Input("pl-ind", "value"))
def tracabilite(ind):
    m = data.manifeste()
    if ind and ind != "tous":
        m = m[m["indicateur"] == ind]
    m = m.assign(_p=m["periode_publication"].map(data.periode_vers_date)).sort_values(
        ["_p", "date_ingestion"], ascending=False)
    m["fichier"] = [html.A(f, href=u, target="_blank", rel="noopener") for f, u in zip(m["source_fichier"], m["source_url"])]
    m["empreinte"] = [html.Code(h[:12], title=h) for h in m["hash_fichier"]]
    m["ingere"] = m["date_ingestion"].map(t.date_fr)
    m["etat"] = [ui.statut("ok" if s == "succes" else "err", "Succès" if s == "succes" else s) for s in m["statut"]]
    return ui.tableau(m, [("indicateur", "Indicateur", None), ("periode_publication", "Période", None),
                          ("fichier", "Fichier source", None), ("format_source", "Format", None),
                          ("nb_lignes", "Lignes", str), ("empreinte", "Empreinte SHA-256", None),
                          ("ingere", "Ingéré le", None), ("etat", "Statut", None)], cls="table-scroll")
