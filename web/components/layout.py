"""Sidebar et header communs a toutes les pages."""
import dash
from dash import dcc, html

from . import data, theme as t
from .ui import icone

# Entrees principales. Un groupe (sous-menu retractable) a une liste d'enfants (chemin, libelle).
NAVIGATION = [
    {"id": "ov", "libelle": "Vue d'ensemble", "icone": "layout-dashboard", "chemin": "/"},
    {"id": "ind", "libelle": "Indicateurs", "icone": "chart-column", "enfants": [
        ("/ipc", "IPC — Consommation"),
        ("/ippi", "IPPI — Prix industriels"),
        ("/ipi", "IPI — Production"),
        ("/ice", "ICE — Commerce extérieur"),
    ]},
    {"id": "ex", "libelle": "Data Explorer", "icone": "chart-line", "chemin": "/explorer"},
    {"id": "an", "libelle": "Analyses économiques", "icone": "file-text", "enfants": [
        ("/analyses", "Toutes les analyses"),
        ("/lag", "Corrélations et décalages"),
        ("/causalite", "Tests de causalité"),
    ]},
    {"id": "qa", "libelle": "Qualité des données", "icone": "shield-check", "chemin": "/qualite",
     "aussi": ["/pipeline"]},
    {"id": "ap", "libelle": "À propos", "icone": "info", "chemin": "/methodologie"},
]

# Chemins des liens, dans l'ordre du DOM (pour le callback de navigation).
LIENS = []
for _e in NAVIGATION:
    LIENS += [c for c, _ in _e["enfants"]] if "enfants" in _e else [_e["chemin"]]
GROUPES = [e["id"] for e in NAVIGATION if "enfants" in e]
SOUS_LIENS = {c for e in NAVIGATION for c, _ in e.get("enfants", [])}


def entree_active(pathname):
    """(chemin du lien actif, id du groupe actif ou None) pour une URL."""
    for e in NAVIGATION:
        if "enfants" in e:
            if any(pathname == c for c, _ in e["enfants"]):
                return pathname, e["id"]
        elif pathname == e["chemin"] or pathname in e.get("aussi", []):
            return e["chemin"], None
    return "/", None


def _lien(chemin, libelle, nom_icone=None, cls="nav-link"):
    contenu = ([icone(nom_icone)] if nom_icone else []) + [html.Span(libelle, className="nav-label")]
    return dcc.Link(contenu, href=chemin, id={"type": "nav", "path": chemin}, className=cls, title=libelle)


def sidebar():
    items = []
    for e in NAVIGATION:
        if "enfants" in e:
            items.append(html.Details(id={"type": "navgrp", "id": e["id"]}, className="nav-group", children=[
                html.Summary([icone(e["icone"]), html.Span(e["libelle"], className="nav-label"),
                              icone("chevron-down", "nav-chev")], className="nav-link nav-summary",
                             title=e["libelle"]),
                html.Div([_lien(c, lib, cls="nav-link nav-sub") for c, lib in e["enfants"]],
                         className="nav-children"),
            ]))
        else:
            items.append(_lien(e["chemin"], e["libelle"], e["icone"]))
    return html.Aside(id="sidebar", className="sidebar", **{"aria-label": "Navigation principale"}, children=[
        html.Div(className="brand", children=[
            html.Img(src=dash.get_asset_url("logo.png"), className="brand-logo", alt=""),
            html.Div(["Morocco ", html.Span("Macro", className="brand-accent"), " Intelligence"],
                     className="brand-name", title=t.MARQUE),
        ]),
        html.Nav(items, className="nav"),
        html.Div(className="sidebar-foot", children=[
            html.Div(["Données publiques ", html.A("HCP", href=data.HCP, target="_blank", rel="noopener"),
                      f" · v{t.VERSION}"], className="foot-source"),
            html.Div("Projet indépendant, non affilié au HCP.", className="foot-note"),
        ]),
    ])


PERIODES = [
    {"label": "Tout l'historique", "value": "tout"},
    {"label": "5 dernières années", "value": "5a"},
    {"label": "3 dernières années", "value": "3a"},
    {"label": "12 derniers mois", "value": "1a"},
]

# Recherche : pages et indicateurs, avec des mots-cles (champ "search" des options Dash).
RECHERCHE = [
    ("/", "Vue d'ensemble", "accueil tableau de bord kpi"),
    ("/ipc", "IPC — Prix à la consommation", "inflation prix consommation villes catégories"),
    ("/ippi", "IPPI — Prix à la production industrielle", "prix industriels production usine branches"),
    ("/ipi", "IPI — Production industrielle", "production industrie branches trimestriel"),
    ("/ice", "ICE — Commerce extérieur", "export import commerce valeurs unitaires"),
    ("/explorer", "Data Explorer", "comparer séries explorer"),
    ("/analyses", "Analyses économiques", "études analyses"),
    ("/lag", "Corrélations et décalages", "transmission ippi ipc délai corrélation lag"),
    ("/causalite", "Tests de causalité", "granger causalité"),
    ("/qualite", "Qualité des données", "couverture fraîcheur tests dbt"),
    ("/pipeline", "Pipeline et traçabilité", "ingestion bulletins sources lignage"),
    ("/methodologie", "À propos et méthodologie", "sources méthode équipe"),
]


def fraicheur():
    """Pastille discrete : date de derniere ingestion et etat de fraicheur des series (metadonnees reelles)."""
    if not data.disponible():
        return html.Span([html.Span(className="dot dot-neutre"), html.Span("Aucune donnée", className="fresh-txt")],
                         className="fresh")
    retard, cov = data.fraicheur()
    derniere = data.derniere_ingestion()
    periodes = ", ".join(f"{r.nom} {t.periode_txt(r.fin, r.freq)}" for r in cov.itertuples())
    etat = ("Toutes les séries sont à jour." if not retard else
            "En retard : " + ", ".join(f"{n} ({a} j)" for n, a in retard) + ".")
    return dcc.Link(href="/qualite", className="fresh", title=(
        f"Dernière ingestion réussie : {t.date_fr(derniere)}. Dernières périodes : {periodes}. {etat} "
        "Cliquer pour le détail."), children=[
        html.Span(className=f"dot dot-{'ok' if not retard else 'warn'}"),
        html.Span(f"{'À jour' if not retard else 'Données en retard'} · {t.date_fr(derniere)}", className="fresh-txt"),
    ])


def header():
    return html.Header(className="topbar", children=[
        html.Button(icone("panel-left"), id="sidebar-toggle", className="icon-btn", n_clicks=0,
                    title="Réduire ou ouvrir la navigation", **{"aria-label": "Basculer la navigation"}),
        html.Div(className="search", children=[
            icone("search", "search-ic"),
            dcc.Dropdown(id="recherche", className="search-select", clearable=True, searchable=True,
                         placeholder="Rechercher un indicateur ou une page…",
                         options=[{"label": lib, "value": c, "search": f"{lib} {mots}"}
                                  for c, lib, mots in RECHERCHE],
                         labels={"no_options_found": "Aucun résultat", "search": "Rechercher",
                                 "clear_search": "Effacer", "clear_selection": "Effacer"}),
        ]),
        html.Div(className="topbar-right", children=[
            fraicheur(),
            dcc.Dropdown(id="periode-globale", options=PERIODES, value="tout", clearable=False,
                         searchable=False, className="period-select", persistence=True,
                         persistence_type="session"),
            html.Button([icone("download"), html.Span("Exporter", className="btn-label")],
                        id="export-btn", className="btn btn-primary", n_clicks=0, type="button",
                        title="Télécharger les données de cette page (CSV)"),
            dcc.Download(id="export-download"),
        ]),
    ])
