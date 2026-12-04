"""Vue d'ensemble : banniere, les quatre indicateurs, leur evolution, l'analyse principale."""
import dash
from dash import Input, Output, callback, dcc, html, register_page

from components import data, ui, theme as t

register_page(__name__, path="/", name="Vue d'ensemble", title=f"{t.MARQUE} — Vue d'ensemble", order=0)

SERIES_OPTIONS = ["IPC", "IPPI", "IPI", "ICE_EXP", "ICE_IMP"]
TOP_VENTILATION = 6
# Libelles abreges des divisions de l'IPC pour le classement compact (nom officiel en infobulle).
COURTS = {
    "Logements, eau, électricité et autres combustibles": "Logement, eau, énergie",
    "Meubles, articles de ménages et entretien courant du foyer": "Équipement du foyer",
    "Produits alimentaires et boissons non alcoolisées": "Alimentation et boissons",
    "Articles d'habillements et chaussures": "Habillement et chaussures",
    "Boissons alcoolisées et tabac": "Alcool et tabac",
}


# ---- Banniere ------------------------------------------------------------------
def banniere():
    return html.Section(className="hero", children=[
        html.Div(className="hero-text", children=[
            html.H1(["L'économie du ", html.Span("Maroc", className="accent"), " en un coup d'œil"]),
            html.P("Explorez les indicateurs et comprenez les tendances économiques."),
        ]),
        html.Div(className="hero-img", **{"aria-hidden": "true"}),
    ])


# ---- Cartes KPI ---------------------------------------------------------------
# code serie, libelle, nom court, page, icone, points de la sparkline (3 ans pour toutes les series)
KPI = [
    ("IPC", "IPC", "Inflation", "/ipc", "shopping-cart", 36),
    ("IPPI", "IPPI", "Prix industriels", "/ippi", "factory", 36),
    ("IPI", "IPI", "Production industrielle", "/ipi", "gauge", 12),
    ("ICE_EXP", "ICE", "Prix à l'export", "/ice", "ship", 12),
]


def cartes_kpi():
    cartes = []
    for code, libelle, nom, href, ic, n in KPI:
        meta = data.SERIES[code]
        ga = data.mesurer(data.serie(code), "ga", meta["freq"])
        d = data.derniere(ga)
        spark = ui.sparkline(ga.dropna(subset=["valeur"])["valeur"].tail(n).tolist(), t.COULEURS[code])
        info = f"{meta['titre']}. Base {meta['base']}. Variation sur un an ; cliquez pour le détail."
        cartes.append(ui.carte_kpi(
            libelle, nom, t.pct(d["valeur"], signe=code != "IPC"),
            f"{t.periode_txt(d['date'], meta['freq'])} · sur un an",
            href, spark, t.COULEURS[code], ic, info))
    return html.Div(cartes, className="grid grid-kpi")


# ---- Graphique principal ---------------------------------------------------------
def figure_evolution(codes, mesure, periode):
    fig = ui.figure_base(unite_y=" %" if mesure == "ga" else None)
    fig.update_layout(showlegend=False, height=None, autosize=True)
    if not codes:
        fig.add_annotation(text="Sélectionnez au moins une série", showarrow=False,
                           xref="paper", yref="paper", x=.5, y=.5, font=dict(color=t.TEXT_2))
        return fig, None
    series = {c: data.serie(c) for c in codes}
    date_max = max(s["date"].max() for s in series.values())
    note = None
    mesurees = {}
    for c, s in series.items():
        freq = data.SERIES[c]["freq"]
        m = data.mesurer(s, "ga" if mesure == "ga" else "indice", freq)
        mesurees[c] = data.filtrer(m, periode, date_max).dropna(subset=["valeur"])
    if mesure == "b100":
        debut = max(m["date"].min() for m in mesurees.values() if not m.empty)
        for c, m in mesurees.items():
            m = m[m["date"] >= debut]
            mesurees[c] = m.assign(valeur=m["valeur"] / m["valeur"].iloc[0] * 100) if not m.empty else m
        note = f"Base 100 = {t.periode_txt(debut, 'M')}"
    for c, m in mesurees.items():
        meta = data.SERIES[c]
        ui.tracer_serie(fig, m, meta["court"], t.COULEURS[c], meta["freq"], " %" if mesure == "ga" else "")
    if mesure == "ga":
        fig.add_hline(y=0, line_color=t.BORDER, line_width=1)
    if mesure == "b100":
        fig.add_hline(y=100, line_color=t.BORDER, line_width=1, line_dash="dot")
    return fig, note


def carte_evolution():
    return html.Section(className="card card-chart-main", children=[
        html.Div(className="chart-head", children=[
            html.H2("Évolution des indicateurs", className="card-title",
                    title="Variation sur un an : chaque période comparée à la même période de l'année précédente."),
            ui.segmente("ov-mesure", [{"label": "Sur un an", "value": "ga"},
                                      {"label": "Base 100", "value": "b100"}], "ga"),
        ]),
        html.Div(className="chart-tools", children=[
            dcc.Checklist(id="ov-series", value=["IPC", "IPPI"], className="chips chips-series",
                          inputClassName="chip-input", labelClassName="chip-label",
                          persistence=True, persistence_type="session",
                          options=[{"label": data.SERIES[c]["court"], "value": c} for c in SERIES_OPTIONS]),
            html.Span([html.Span(className="lg-dot"), "interpolé", html.Span(id="ov-note", className="chart-note")],
                      className="lg chart-lg",
                      title="Pointillé : mois sans bulletin collecté, valeur interpolée (log-linéaire)."),
        ]),
        # le graphique remplit la hauteur restante de la carte (hauteur de carte fixe sur desktop)
        html.Div(className="chart-fill", children=dcc.Loading(
            dcc.Graph(id="ov-graph", config={**t.config_graphique("morocco-macro-evolution"), "responsive": True},
                      style={"height": "100%"}),
            custom_spinner=html.Div(className="skeleton"), delay_show=180, parent_style={"height": "100%"},
            overlay_style={"visibility": "visible", "opacity": 0.4})),
    ])


@callback(Output("ov-graph", "figure"), Output("ov-note", "children"),
          Input("ov-series", "value"), Input("ov-mesure", "value"), Input("periode-globale", "value"))
def maj_evolution(codes, mesure, periode):
    fig, note = figure_evolution(codes or [], mesure, periode)
    return fig, (f" · {note}" if note else "")


# ---- Ventilation ------------------------------------------------------------------
def carte_ventilation():
    return html.Section(className="card card-vent", children=[
        html.H2("Inflation par ville et par catégorie", className="card-title"),
        html.Div(className="vent-tools", children=[
            ui.segmente("ov-vent", [{"label": "Villes", "value": "Villes"},
                                    {"label": "Catégories", "value": "Catégories de produits"}], "Villes"),
            html.Span(id="ov-vent-periode", className="card-sub"),
        ]),
        html.Div(id="ov-vent-liste", className="vent-list"),
        html.A(id="ov-vent-lien", href="/ipc", className="link card-foot-link"),
    ])


@callback(Output("ov-vent-liste", "children"), Output("ov-vent-periode", "children"),
          Output("ov-vent-lien", "children"), Input("ov-vent", "value"))
def maj_ventilation(groupe):
    dernier, lignes = data.ventilation("IPC", groupe)
    quoi = "des villes" if groupe == "Villes" else "des catégories"
    lien = [f"Classement complet {quoi} ({len(lignes)})", ui.icone("arrow-right")]
    if dernier is None:
        return ui.etat_vide("Pas de données", "Ventilation indisponible."), "", lien
    # echelle commune avec le classement complet (memes bornes que les 18 villes ou 12 categories)
    vals = [v for _, v in lignes]
    return (ui.barres_horizontales(lignes[:TOP_VENTILATION], bornes=(min(vals), max(vals)), courts=COURTS),
            f"Sur un an, {t.periode_txt(dernier, 'M')} · {min(TOP_VENTILATION, len(lignes))} premières sur {len(lignes)}", lien)


# ---- Analyse principale ------------------------------------------------------------
def carte_analyse():
    caus = data.causalite()
    if caus:
        p = caus["periode"]
        verdict, ton = {"averee": ("Démontré", "ok"), "faible_non_robuste": ("Non concluant", "warn"),
                        "non_demontree": ("Non démontré", "warn")}.get(caus["verdict"], ("—", "neutre"))
        texte = (f"Sur {p['n_mois']} mois ({p['debut']}–{p['fin']}), aucune transmission robuste des prix "
                 "industriels vers les prix à la consommation : les tests donnent des signaux faibles, "
                 "qui changent selon les réglages.")
    else:
        verdict, ton = "Non calculé", "neutre"
        texte = "Résultats non disponibles : lancer analysis/causalite.py après dbt build."
    return html.Section(className="card card-insight", children=[
        html.Div(className="card-head-row", children=[
            html.H2("Analyses & insights", className="card-title"),
            html.A(["Voir toutes les analyses", ui.icone("arrow-right")], href="/analyses", className="link"),
        ]),
        html.Div(className="insight-row", children=[
            html.Img(src=dash.get_asset_url("images/automotive-industry.webp"), className="insight-img", alt=""),
            html.Div(className="insight-body", children=[
                html.Span(verdict, className=f"badge badge-{ton}"),
                html.H3("Les prix industriels se transmettent-ils aux prix à la consommation ?"),
                html.P(texte),
                html.A(["Lire l'analyse", ui.icone("arrow-right")], href="/lag", className="link"),
            ]),
        ]),
    ])


# ---- Qualite des donnees -----------------------------------------------------------
def carte_qualite():
    cov = data.couverture()
    derniere = data.derniere_ingestion()
    dbt = data.resultats_dbt()
    completude = cov["presentes"].sum() / cov["attendues"].sum() * 100
    chiffres = [(t.pct(completude, 0), "Complétude des séries"),
                (t.date_fr(derniere), "Dernière ingestion réussie")]
    if dbt is not None:
        tests = dbt["resultats"][dbt["resultats"]["type"] == "test"]
        chiffres.append((f"{int(tests['statut'].isin(['pass']).sum())}/{len(tests)}", "Tests dbt réussis"))
    return html.Section(className="card card-quality", children=[
        html.Div(className="card-head-row", children=[
            html.H2("Qualité des données", className="card-title"),
            ui.statut("ok" if derniere is not None else "neutre", "Source : HCP"),
        ]),
        html.Div([html.Div([html.Div(v, className="q-value num"), html.Div(l, className="q-label")],
                           className="q-item") for v, l in chiffres], className="q-grid"),
        html.P(f"{len(data.manifeste())} bulletins tracés · {int(cov['interpolees'].sum())} valeurs interpolées",
               className="card-sub"),
        html.Div(className="q-links", children=[
            html.A(["Détails", ui.icone("arrow-right")], href="/qualite", className="link"),
            html.A(["Pipeline et traçabilité", ui.icone("arrow-right")], href="/pipeline", className="link"),
        ]),
    ])


def layout():
    if not data.disponible():
        return html.Div([banniere(), ui.base_absente()])
    return html.Div(className="overview", children=[
        banniere(),
        cartes_kpi(),
        html.Div(className="grid grid-main grid-charts", children=[carte_evolution(), carte_ventilation()]),
        html.Div(className="grid grid-main", children=[carte_analyse(), carte_qualite()]),
    ])
