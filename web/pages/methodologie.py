"""Sources et methodologie : d'ou viennent les donnees et comment elles sont calculees."""
from dash import html, register_page

from components import data, ui, theme as t

register_page(__name__, path="/methodologie", name="Sources et méthodologie",
              title="Morocco Macro Intelligence — Sources et méthodologie", order=8)


def fiche(code):
    m = data.SERIES[code]
    return html.Section(className="card", children=[
        html.Div([html.Span(className="kpi-dot", style={"background": t.COULEURS[code]}),
                  html.Span(m["court"], className="kpi-code")], className="kpi-head"),
        html.H3(m["titre"], style={"margin": "8px 0 6px", "fontSize": "14px"}),
        html.P(m["definition"], className="muted", style={"fontSize": "13px"}),
        ui.metadonnees([("Fréquence", "Mensuelle" if m["freq"] == "M" else "Trimestrielle"),
                        ("Base", m["base"]), ("Périmètre", m["perimetre"]),
                        ("Source", html.A(["hcp.ma", ui.icone("external-link")], href=m["source"],
                                          target="_blank", rel="noopener", className="link"))]),
    ], style={"display": "flex", "flexDirection": "column", "gap": "4px"})


def layout():
    return html.Div([
        ui.entete_page("Sources et méthodologie",
                       "D'où viennent les chiffres, comment ils sont transformés et ce qu'ils ne disent pas.",
                       "À propos"),
        html.Div([ui.icone("alert-triangle"), html.Span(
            "Morocco Macro Intelligence est un projet de stage indépendant. Il réutilise les bulletins publics du "
            "Haut-Commissariat au Plan (HCP) mais n'est ni une publication officielle, ni affilié au HCP. "
            "En cas d'écart, les bulletins du HCP font foi.")], className="callout"),
        html.Div("Les indicateurs", className="level section-gap"),
        html.Div([fiche(c) for c in ("IPC", "IPPI", "IPI", "ICE_EXP")], className="grid grid-2"),
        html.Div(className="grid grid-2 section-gap", children=[
            ui.carte("Chaîne de traitement", None, [html.Div(className="prose", children=[
                html.Ul([
                    html.Li([html.B("Collecte : "), "les scrapers lisent les pages du HCP et téléchargent les "
                             "bulletins (.docx, .pdf, .xlsx). Seuls les nouveaux bulletins sont traités, "
                             "repérés par leur URL et leur empreinte SHA-256."]),
                    html.Li([html.B("Stockage brut : "), "chaque valeur est enregistrée telle quelle (texte) dans "
                             "DuckDB, avec sa source, son fichier et sa date d'ingestion."]),
                    html.Li([html.B("Transformation (dbt) : "), "typage et nettoyage (staging), une ligne par "
                             "période (intermediate), tables d'analyse (marts), contrôlés par des tests automatiques."]),
                    html.Li([html.B("Analyse : "), "tests statistiques dans analysis/causalite.py et dans la page "
                             "Tests de causalité."]),
                    html.Li([html.B("Orchestration : "), "Dagster enchaîne les étapes ; Docker Compose permet "
                             "de tout lancer en une commande."]),
                ])])]),
            ui.carte("Règles de calcul", None, [html.Div(className="prose", children=[html.Ul([
                html.Li([html.B("Variation sur un an : "), "valeur d'une période / même période un an plus tôt − 1. "
                         "Pour l'IPC, c'est le taux d'inflation."]),
                html.Li([html.B("Variation sur la période : "), "par rapport au mois (ou trimestre) précédent, "
                         "uniquement si les deux périodes se suivent."]),
                html.Li([html.B("Base 100 : "), "chaque série divisée par sa valeur à la première période commune "
                         "aux séries comparées."]),
                html.Li([html.B("Valeurs manquantes : "), "interpolées de façon log-linéaire entre deux valeurs "
                         "publiées, affichées en pointillé et signalées dans les exports. Jamais d'extrapolation."]),
                html.Li([html.B("Décembre (IPC) : "), "repris du bulletin annuel, où le HCP publie le mois de décembre."]),
                html.Li([html.B("Hausse et baisse : "), "affichées en couleurs neutres ; leur interprétation dépend "
                         "de l'indicateur."]),
            ])])]),
        ]),
        ui.carte("Limites connues", None, [html.Div(className="prose", children=[html.Ul([
            html.Li("L'IPI agrégé est une moyenne simple des branches : les pondérations officielles ne figurent pas "
                    "dans les bulletins collectés."),
            html.Li("L'historique commence en 2020 (2022 pour l'IPI) : les tests statistiques portent sur peu d'observations."),
            html.Li("Les séries trimestrielles ne sont pas désaisonnalisées."),
            html.Li("Les valeurs les plus récentes de l'IPPI peuvent être provisoires et révisées."),
            html.Li("Les photographies du site sont des illustrations générées par IA, purement décoratives : "
                    "elles ne représentent ni des données ni des lieux documentés."),
        ])])], cls="section-gap"),
        ui.carte("Équipe", None, [html.Div(className="prose", children=[
            html.P("Projet réalisé pendant un stage, sous l'encadrement de Mme Laila."),
            html.Ul([html.Li([html.B("Zakaria"), " — IPPI (prix à la production industrielle)"]),
                     html.Li([html.B("Abdellah"), " — IPC et IPI"]),
                     html.Li([html.B("Chaimae"), " — ICE (commerce extérieur)"])]),
        ])], cls="section-gap"),
    ])
