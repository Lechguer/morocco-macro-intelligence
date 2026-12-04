"""Etude : quels indicateurs precedent l'IPC a l'echelle trimestrielle ? (Granger)

Calcul en direct sur raw_mart.mart_causalite, filtrable par periode.
"""
import dash
import pandas as pd
from dash import Input, Output, callback, dcc, html, register_page
from components import data, ui, theme as t
from components.etudes import INDICATEURS, MAX_LAG, MIN_OBS, granger, tableau_trimestriel

register_page(__name__, path="/causalite", name="Tests de causalité",
              title="Morocco Macro Intelligence — Tests de causalité", order=5)

def periodes(df):
    amin, amax = int(df["annee"].min()), int(df["annee"].max())
    opts = [{"label": f"{amin}–{amax} (tout)", "value": f"{amin}-{amax}"}]
    for n in (3, 5):
        if amax - n + 1 > amin:
            opts.append({"label": f"{amax - n + 1}–{amax} ({n} ans)", "value": f"{amax - n + 1}-{amax}"})
    return opts


def layout():
    if not data.disponible():
        return html.Div([ui.entete_page("Tests de causalité"), ui.base_absente()])
    df = tableau_trimestriel()
    opts = periodes(df)
    return html.Div([
        ui.entete_page("Tests de causalité",
                       "Quels indicateurs précèdent l'évolution de l'IPC d'un trimestre à l'autre ?",
                       "Analyses économiques · Étude"),
        html.Div(id="ca-conclusion"),
        html.Div("Niveau 2 — Visualisation", className="level section-gap"),
        ui.barre_filtres([
            ui.champ("Période testée", dcc.Dropdown(id="ca-periode", options=opts, value=opts[0]["value"],
                                                    clearable=False, searchable=False, className="select-mid")),
            ui.champ("Indicateurs affichés", dcc.Checklist(
                id="ca-indic", options=[{"label": k, "value": k} for k in INDICATEURS], value=list(INDICATEURS),
                className="chips chips-causal", inputClassName="chip-input", labelClassName="chip-label")),
        ]),
        html.Div(className="grid grid-main", children=[
            ui.carte("Trajectoires comparées", "Indices trimestriels, base 100 au premier trimestre affiché.",
                     [ui.chargement(dcc.Graph(id="ca-graph", config=t.config_graphique("morocco-macro-trajectoires"),
                                              className="chart-wrap")),
                      html.Div(id="ca-note", className="card-note")]),
            ui.carte("Résultat par indicateur", "p-value du test de Granger (plus elle est petite, plus le lien "
                     "prédictif est net ; seuil : 0,05).", [html.Div(id="ca-resultats")]),
        ]),
        html.Div("Niveau 3 — Détails scientifiques", className="level section-gap"),
        html.Details(className="acc", open=True, children=[
            html.Summary("Résultats détaillés"), html.Div(id="ca-details", className="acc-body")]),
        html.Details(className="acc", children=[
            html.Summary("Méthode et hypothèses"),
            html.Div(className="acc-body", children=[html.Ul([
                html.Li("Données trimestrielles (raw_mart.mart_causalite) : IPC et IPPI moyennés par trimestre, "
                        "IPI moyen des branches, ICE global des exportations."),
                html.Li("Variable testée : variation d'un trimestre à l'autre de chaque indice (séries stationnaires)."),
                html.Li(f"Test de Granger (F) de chaque indicateur vers l'IPC, de 1 à {MAX_LAG} trimestres de "
                        "décalage ; on retient le décalage à la p-value la plus faible."),
                html.Li(f"Pas de test sous {MIN_OBS} observations communes."),
            ])])]),
        html.Details(className="acc", children=[
            html.Summary("Limites"),
            html.Div(className="acc-body", children=[html.Ul([
                html.Li("Peu d'observations (de l'ordre de 15 à 25 trimestres) : les tests ont peu de puissance."),
                html.Li("Retenir le meilleur des décalages testés augmente le risque de faux positif."),
                html.Li("Les variations trimestrielles ne sont pas désaisonnalisées (IPI en particulier)."),
                html.Li("Causalité au sens de Granger = lien prédictif, pas mécanisme économique."),
            ])])]),
    ])


def conclusion(resultats, annee_min, annee_max):
    sig = [r for r in resultats if r["p"] is not None and r["p"] < 0.05]
    if sig:
        r = sig[0]
        reponse = (f"{r['indicateur']} précède l'IPC au sens de Granger sur {annee_min}–{annee_max} "
                   f"(décalage de {r['lag']} trimestre{'s' if r['lag'] > 1 else ''}, p = {t.nombre(r['p'], 3)}).")
        badge, ton = "Signal statistique", "ok"
        autres = [x["indicateur"] for x in sig[1:]]
        detail = (f"Résultat obtenu sur {r['n_obs']} trimestres seulement : à confirmer sur un historique plus long. "
                  + (f"Autres indicateurs significatifs : {', '.join(autres)}. " if autres else "")
                  + "Il s'agit d'un lien prédictif, pas d'une preuve de mécanisme économique.")
    else:
        reponse = f"Aucun indicateur ne précède nettement l'IPC sur {annee_min}–{annee_max}."
        badge, ton = "Non concluant", "warn"
        detail = ("Aucun test n'est significatif au seuil de 5 %. Avec peu de trimestres disponibles, "
                  "l'absence de résultat ne prouve pas l'absence de lien.")
    return ui.carte(None, None, [
        html.Div("Niveau 1 — Conclusion", className="level"),
        html.Div(className="conclusion", children=[
            html.Div([html.Div("Quels indicateurs précèdent l'IPC d'un trimestre à l'autre ?", className="q"),
                      html.Div(reponse, className="a"), html.P(detail, className="d")]),
            html.Span(badge, className=f"badge badge-{ton}"),
        ])])


def liste_resultats(resultats):
    items = []
    for r in resultats:
        if r["p"] is None:
            badge = html.Span("Données insuffisantes", className="badge badge-neutre")
            valeur = f"{r['n_obs']} trimestres"
        else:
            badge = html.Span("Significatif" if r["p"] < 0.05 else "Non significatif",
                              className=f"badge badge-{'ok' if r['p'] < 0.05 else 'neutre'}")
            valeur = f"p = {t.nombre(r['p'], 3)} · {r['lag']} trim."
        items.append(html.Li([
            html.Span(className="kpi-dot", style={"background": INDICATEURS[r["indicateur"]]["couleur"]}),
            html.Div([html.Div(f"{r['indicateur']} → IPC", className="res-name"),
                      html.Div(INDICATEURS[r["indicateur"]]["nom"], className="muted")]),
            html.Div([html.Div(valeur, className="num res-val"), badge], className="res-right"),
        ], className="res-item"))
    return html.Ul(items, className="res-list")


@callback(Output("ca-conclusion", "children"), Output("ca-graph", "figure"), Output("ca-resultats", "children"),
          Output("ca-details", "children"), Output("ca-note", "children"),
          Input("ca-periode", "value"), Input("ca-indic", "value"))
def maj(periode, visibles):
    if not data.disponible():
        raise dash.exceptions.PreventUpdate
    df = tableau_trimestriel()
    annee_min, annee_max = (int(x) for x in periode.split("-"))
    res = granger(df, annee_min, annee_max)
    sous = df[(df["annee"] >= annee_min) & (df["annee"] <= annee_max)]

    fig = ui.figure_base(hauteur=320)
    absents = []
    for nom, col, couleur in [("IPC", "indice_ipc", t.COULEURS["IPC"])] + [
            (k, v["col"], v["couleur"]) for k, v in INDICATEURS.items() if k in (visibles or [])]:
        s = sous[["date", col]].dropna()
        if len(s) < 2:
            absents.append(nom)
            continue
        m = pd.DataFrame({"date": s["date"], "valeur": s[col] / s[col].iloc[0] * 100, "interp": False})
        ui.tracer_serie(fig, m, nom, couleur, "T")
    fig.add_hline(y=100, line_color=t.BORDER, line_dash="dot")
    note = (f"Historique insuffisant pour tracer : {', '.join(absents)}." if absents else
            "Base 100 : premier trimestre disponible pour chaque série sur la période.")

    det = pd.DataFrame([{
        "ind": f"{r['indicateur']} → IPC", "n": r["n_obs"],
        "lag": f"{r['lag']} trimestre(s)" if r["lag"] else "—",
        "p": t.nombre(r["p"], 4) if r["p"] is not None else "—",
        "lecture": ("Significatif (5 %)" if r["p"] < 0.05 else "Non significatif") if r["p"] is not None
        else "Données insuffisantes"} for r in res])
    details = ui.tableau(det, [("ind", "Relation testée", None), ("n", "Trimestres", lambda x: str(x)),
                               ("lag", "Meilleur décalage", None), ("p", "p-value", lambda x: x),
                               ("lecture", "Lecture", None)])
    return conclusion(res, annee_min, annee_max), fig, liste_resultats(res), details, note
