"""Etude : les prix a la production precedent-ils les prix a la consommation ?

Trois niveaux de lecture : conclusion, visualisation, details scientifiques.
Les resultats statistiques viennent de analysis/causalite.py (donnees_causalite.json).
"""
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, callback, dcc, html, register_page

from components import data, ui, theme as t

register_page(__name__, path="/lag", name="Corrélations et décalages",
              title="Morocco Macro Intelligence — Corrélations et décalages", order=4)

VERDICTS = {
    "averee": ("Transmission démontrée", "ok",
               "Les prix à la production aident à prévoir les prix à la consommation, de façon robuste."),
    "faible_non_robuste": ("Non concluant", "warn",
                           "Non démontré : aucun décalage fiable entre prix à la production et prix à la consommation."),
    "non_demontree": ("Non démontré", "warn",
                      "Aucun lien détecté entre prix à la production et prix à la consommation."),
}


def fmt_p(p):
    return "p < 0,001" if p < 0.001 else f"p = {t.nombre(p, 3)}"


def conclusion(caus):
    p = caus["periode"]
    corr = {int(k): v for k, v in caus["correlations"].items()}
    lag_max = max(corr, key=corr.get)
    badge, ton, phrase = VERDICTS.get(caus["verdict"], ("—", "neutre", ""))
    rob = caus["ty_robustesse"]
    n_sig = sum(v < 0.05 for v in rob.values())
    return ui.carte(None, None, [
        html.Div("Niveau 1 — Conclusion", className="level"),
        html.Div(className="conclusion", children=[
            html.Div([
                html.Div("Les prix à la production précèdent-ils les prix à la consommation ?", className="q"),
                html.Div(phrase, className="a"),
                html.P([
                    f"Sur {p['n_mois']} mois ({p['debut']}–{p['fin']}), la ",
                    ui.terme("corrélation", "Mesure entre −1 et 1 de la tendance de deux séries à varier "
                                            "ensemble. Elle ne dit rien du sens de la relation."),
                    f" entre les variations mensuelles de l'IPPI et de l'IPC reste faible à tous les "
                    f"décalages testés (au plus {t.nombre(corr[lag_max], 2)}, à {lag_max} mois). Les tests de ",
                    ui.terme("causalité au sens de Granger", "Une série « cause » l'autre au sens de Granger si "
                             "son passé améliore la prévision de l'autre. C'est un lien prédictif, pas un "
                             "mécanisme économique."),
                    f" sont significatifs pour {n_sig} réglages sur 12, sans régularité : le résultat n'est "
                    "pas robuste.",
                ], className="d"),
            ]),
            html.Span(badge, className=f"badge badge-{ton}"),
        ]),
        html.Div([ui.icone("info"), html.Span(
            "Corrélation, causalité statistique et causalité économique sont trois choses différentes : "
            "ce résultat ne permet de conclure ni dans un sens ni dans l'autre.")],
            className="callout callout-info", style={"marginTop": "14px"}),
    ])


def figure_series(decalage):
    fig = ui.figure_base(hauteur=300)
    ipc = data.mesurer(data.serie("IPC"), "indice", "M")
    ippi = data.mesurer(data.serie("IPPI"), "indice", "M")
    ippi = ippi.assign(date=ippi["date"] + pd.DateOffset(months=decalage))
    ui.tracer_serie(fig, ipc, "IPC", t.COULEURS["IPC"], "M")
    nom = "IPPI" if decalage == 0 else f"IPPI décalé de {decalage} mois"
    ui.tracer_serie(fig, ippi, nom, t.COULEURS["IPPI"], "M", legende_interp=False)
    fig.update_layout(yaxis=dict(title=dict(text="Indice", font=dict(size=11))))
    return fig


def figure_correlations(caus):
    corr = {int(k): v for k, v in caus["correlations"].items()}
    lag_max = max(corr, key=corr.get)
    fig = ui.figure_base(hauteur=300)
    fig.add_trace(go.Bar(
        x=list(corr), y=list(corr.values()),
        marker_color=[t.COULEURS["IPPI"] if k == lag_max else "#CBD5E1" for k in corr],
        text=[t.nombre(v, 2) for v in corr.values()], textposition="outside", cliponaxis=False,
        textfont=dict(size=11, color=t.TEXT_2),
        hovertemplate="Décalage de %{x} mois : corrélation %{y:.2f}<extra></extra>"))
    fig.update_layout(hovermode="closest", showlegend=False,
                      xaxis=dict(title=dict(text="Décalage de l'IPPI (mois)", font=dict(size=11)), dtick=1),
                      yaxis=dict(range=[min(0, min(corr.values()) - .05), 1], dtick=.25))
    fig.add_hline(y=0.5, line_dash="dot", line_color=t.MUTED,
                  annotation_text="seuil indicatif d'une corrélation forte (0,5)",
                  annotation_position="top left", annotation_font=dict(size=10, color=t.TEXT_2))
    return fig


def visualisation(caus):
    return html.Div([
        html.Div("Niveau 2 — Visualisation", className="level section-gap"),
        html.Div(className="grid grid-2", children=[
            ui.carte("IPPI et IPC dans le temps",
                     "Décalez l'IPPI vers la droite : si les prix à la production précédaient ceux à la "
                     "consommation, les courbes se superposeraient.", [
                         html.Div([html.Span("Décalage de l'IPPI : ", className="field-label"),
                                   html.Span(id="lag-val", className="num")], className="slider-head"),
                         dcc.Slider(id="lag-slider", min=0, max=12, step=1, value=0,
                                    marks={i: str(i) for i in range(0, 13, 2)}, updatemode="drag"),
                         dcc.Graph(id="lag-series", config=t.config_graphique("morocco-macro-ipc-ippi")),
                     ]),
            ui.carte("Corrélation selon le décalage",
                     "Corrélation entre la variation mensuelle de l'IPC et celle de l'IPPI décalée de 0 à 12 mois.",
                     [dcc.Graph(figure=figure_correlations(caus),
                                config=t.config_graphique("morocco-macro-correlations")),
                      html.Div("La barre colorée est le décalage le plus corrélé ; aucune ne dépasse "
                               "le seuil d'une corrélation forte.", className="card-note")]),
        ]),
    ])


def details(caus):
    ty, g, rob = caus["toda_yamamoto"], caus["granger"], caus["ty_robustesse"]
    g_sig = [int(k) for k, v in g.items() if v < 0.05]
    rob_sig = [int(k) for k, v in rob.items() if v < 0.05]
    corr = {int(k): v for k, v in caus["correlations"].items()}
    lag_max = max(corr, key=corr.get)
    synthese = pd.DataFrame([
        ("Corrélation des variations (0–12 mois)", f"max {t.nombre(corr[lag_max], 2)} à {lag_max} mois",
         ("Faible", "neutre")),
        ("Granger sur les variations mensuelles (1–12 retards)",
         f"significatif aux retards {g_sig}" if g_sig else f"aucun retard significatif (p min {t.nombre(min(g.values()), 2)})",
         ("Significatif", "ok") if g_sig else ("Non significatif", "neutre")),
        ("Toda-Yamamoto IPPI → IPC (niveaux)", f"{fmt_p(ty['ippi_vers_ipc'])}, {ty['p_aic']} retards (AIC)",
         ("Significatif", "ok") if ty["ippi_vers_ipc"] < 0.05 else ("Non significatif", "neutre")),
        ("Toda-Yamamoto IPC → IPPI (sens inverse)", fmt_p(ty["ipc_vers_ippi"]),
         ("Significatif", "ok") if ty["ipc_vers_ippi"] < 0.05 else ("Non significatif", "neutre")),
        ("Robustesse : Toda-Yamamoto pour 1 à 12 retards", f"{len(rob_sig)} réglages significatifs sur 12 : {rob_sig}",
         ("Non robuste", "warn") if len(rob_sig) < 9 else ("Robuste", "ok")),
    ], columns=["test", "resultat", "verdict"])
    synthese["verdict"] = [html.Span(v, className=f"badge badge-{c}") for v, c in synthese["verdict"]]
    par_retard = pd.DataFrame({"retard": list(range(1, 13)),
                               "granger": [g[str(k)] for k in range(1, 13)],
                               "ty": [rob[str(k)] for k in range(1, 13)]})
    fp = lambda x: ("< 0,001" if x < 0.001 else t.nombre(x, 3)) + (" *" if x < 0.05 else "")
    p = caus["periode"]
    return html.Div([
        html.Div("Niveau 3 — Détails scientifiques", className="level section-gap"),
        html.Details(className="acc", open=True, children=[
            html.Summary("Résultats des tests"),
            html.Div(className="acc-body", children=[
                ui.tableau(synthese, [("test", "Test", None), ("resultat", "Résultat", None),
                                      ("verdict", "Lecture", None)]),
            ])]),
        html.Details(className="acc", children=[
            html.Summary("p-values par nombre de retards"),
            html.Div(className="acc-body", children=[
                html.P("* : significatif au seuil de 5 %. Plus la p-value est petite, plus l'effet est net.",
                       className="muted", style={"marginBottom": "8px"}),
                ui.tableau(par_retard, [("retard", "Retards (mois)", lambda x: str(x)),
                                        ("granger", "Granger (variations)", fp),
                                        ("ty", "Toda-Yamamoto IPPI → IPC", fp)], cls="table-scroll"),
            ])]),
        html.Details(className="acc", children=[
            html.Summary("Méthode et hypothèses"),
            html.Div(className="acc-body", children=[html.Ul([
                html.Li(f"Données mensuelles de {p['debut']} à {p['fin']} ({p['n_mois']} mois) : IPC national "
                        "(base 2017) et IPPI des industries manufacturières hors raffinage (base 2018)."),
                html.Li(f"Décembre est repris du bulletin annuel IPC ({caus['n_decembres_recuperes']} mois) ; "
                        f"{caus['n_mois_interpoles']} mois manquants sont interpolés (log-linéaire)."),
                html.Li("Corrélation de Pearson entre la variation mensuelle de l'IPC et celle de l'IPPI décalée."),
                html.Li("Granger : test F sur les variations mensuelles (séries rendues stationnaires), 1 à 12 retards."),
                html.Li(f"Toda-Yamamoto : VAR sur les niveaux (log), retards choisis par AIC ({ty['p_aic']}), "
                        f"d_max = {ty['d_max']} ; test de Wald sur les retards de la variable causale."),
                html.Li("Robustesse : le même test répété pour 1 à 12 retards. Un résultat robuste resterait "
                        "significatif quel que soit le réglage."),
                html.Li(f"Calcul : analysis/causalite.py, le {caus['date_calcul']}."),
            ])])]),
        html.Details(className="acc", children=[
            html.Summary("Limites"),
            html.Div(className="acc-body", children=[html.Ul([
                html.Li(f"{p['n_mois']} observations : peu pour un modèle à 12 retards, qui frôle le "
                        "surajustement (d'où les résultats significatifs dans les deux sens)."),
                html.Li("Les pondérations officielles des branches de l'IPPI ne sont pas utilisées."),
                html.Li("Une causalité au sens de Granger est un lien prédictif, pas une preuve de mécanisme économique."),
            ])])]),
    ])


def layout():
    if not data.disponible():
        return html.Div([ui.entete_page("Corrélations et décalages"), ui.base_absente()])
    caus = data.causalite()
    if caus is None:
        return html.Div([ui.entete_page("Corrélations et décalages"), ui.etat_vide(
            "Analyse non calculée", "Lancez `python analysis/causalite.py` après `dbt build`.", "activity")])
    return html.Div([
        ui.entete_page("Corrélations et décalages",
                       "Étude de la transmission des prix à la production (IPPI) vers les prix à la consommation (IPC).",
                       "Analyses économiques · Étude"),
        conclusion(caus),
        visualisation(caus),
        details(caus),
    ])


@callback(Output("lag-series", "figure"), Output("lag-val", "children"), Input("lag-slider", "value"))
def maj_series(decalage):
    return figure_series(decalage or 0), f"{decalage or 0} mois"
