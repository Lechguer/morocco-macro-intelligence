from datetime import date
from pathlib import Path

import dash
from dash import html, dcc, Input, Output, State, ALL, ctx
import duckdb
import pandas as pd
import plotly.graph_objects as go
from statsmodels.tsa.stattools import grangercausalitytests

# ---- Couleurs de la maquette -------------------------------------------------
BORDEAUX = "#B27C00"   # IPC (consommation), safran
GOLD = "#6E7F2E"       # IPI, olive
TEAL = "#1F6B73"       # IPPI (production), petrole
INK = "#1B2B2E"
LINE = "#D6DDDA"
ROUGE = "#A13A2B"
MAUVE = "#7A5C8E"      # ICE

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "hcp.duckdb"

MIN_OBS = 8       # minimum d'observations pour considerer un test fiable
MAX_LAG = 4       # nombre max de trimestres de decalage teste

INDICATEURS = {
    "IPPI": {"col": "indice_ippi", "couleur": TEAL},
    "IPI": {"col": "indice_ipi", "couleur": GOLD},
    "ICE": {"col": "indice_ice", "couleur": MAUVE},
}

dash.register_page(__name__, path="/causalite", name="Analyse de causalité")


# ---- Chargement des donnees ---------------------------------------------------
def charger_donnees():
    """Charge mart_causalite et calcule les variations trimestrielles."""
    try:
        con = duckdb.connect(str(DB_PATH), read_only=True)
    except Exception:
        return None
    try:
        df = con.sql("""
            SELECT annee, trimestre, indice_ipc, indice_ippi, indice_ipi, indice_ice
            FROM raw_mart.mart_causalite
            ORDER BY annee, trimestre
        """).df()
    finally:
        con.close()

    if df is None or df.empty:
        return None

    df["periode_label"] = df["annee"].astype(str) + "T" + df["trimestre"].astype(str)
    for col in ["indice_ipc", "indice_ippi", "indice_ipi", "indice_ice"]:
        df[f"var_{col}"] = df[col].pct_change() * 100

    return df


DONNEES = charger_donnees()


# ---- Calcul de causalite de Granger --------------------------------------------
def calculer_granger(df, annee_min=None, annee_max=None):
    """Teste IPPI, IPI, ICE comme causes possibles de l'IPC (Granger)."""
    sous_df = df
    if annee_min is not None and annee_max is not None:
        sous_df = df[(df["annee"] >= annee_min) & (df["annee"] <= annee_max)]

    resultats = []
    for nom, infos in INDICATEURS.items():
        colonne = f"var_{infos['col']}"
        paire = sous_df[["var_indice_ipc", colonne]].dropna()
        n_obs = len(paire)

        if n_obs < MIN_OBS:
            resultats.append({
                "indicateur": nom, "n_obs": n_obs, "lag_optimal": None,
                "p_value": None, "significatif": None, "sens": None,
            })
            continue

        max_lag_reel = max(1, min(MAX_LAG, n_obs // 3))
        try:
            tests = grangercausalitytests(paire, maxlag=max_lag_reel)
        except Exception:
            resultats.append({
                "indicateur": nom, "n_obs": n_obs, "lag_optimal": None,
                "p_value": None, "significatif": None, "sens": None,
            })
            continue

        meilleur_lag, meilleure_p = None, 1.0
        for lag, res in tests.items():
            p = res[0]["ssr_ftest"][1]
            if p < meilleure_p:
                meilleure_p, meilleur_lag = p, lag

        resultats.append({
            "indicateur": nom,
            "n_obs": n_obs,
            "lag_optimal": meilleur_lag,
            "p_value": meilleure_p,
            "significatif": meilleure_p < 0.05,
            "sens": f"{nom} → IPC",
        })

    resultats.sort(key=lambda r: (r["p_value"] is None, r["p_value"] or 1))
    return resultats


# ---- Composant : mini sparkline (reproduit .kpi2-spark de la maquette) --------
def sparkline(valeurs, couleur):
    """Construit une mini-courbe à partir d'une liste de valeurs numériques.
    dash.html ne supporte pas les balises SVG brutes (Svg/Polyline) : on utilise
    donc un mini-graphique Plotly sans axe, au rendu visuel équivalent.
    """
    valeurs = [v for v in valeurs if pd.notna(v)]
    if len(valeurs) < 2:
        valeurs = [0, 0]

    fig = go.Figure(go.Scatter(
        y=valeurs, mode="lines",
        line=dict(color=couleur, width=2.5),
        hoverinfo="skip",
    ))
    fig.update_layout(
        margin=dict(l=0, r=0, t=0, b=0),
        height=30,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False, fixedrange=True),
        yaxis=dict(visible=False, fixedrange=True),
        showlegend=False,
    )
    return dcc.Graph(
        figure=fig,
        config={"staticPlot": True, "displayModeBar": False},
        className="kpi2-spark",
        style={"height": "30px"},
    )


# ---- Composants : KPI --------------------------------------------------------
def carte_kpi(icone, label, valeur, tendance_texte, tendance_sub, sens, severite,
              valeurs_spark, couleur_spark):
    return html.Div(className=f"kpi2 sev-{severite}", children=[
        html.Div(className="kpi2-top", children=[
            html.Div(label, className="kpi2-label"),
        ]),
        html.Div(valeur, className="kpi2-value"),
        html.Div(className=f"kpi2-trend {sens}", children=[
            tendance_texte,
            html.Span(tendance_sub, className="kpi2-trend-sub"),
        ]),
        sparkline(valeurs_spark, couleur_spark),
        html.Div(f"Mis à jour le {date.today().strftime('%d/%m/%Y')}", className="kpi2-updated"),
    ])


def ligne_kpis(resultats, df):
    valides = [r for r in resultats if r["p_value"] is not None]
    meilleur = valides[0] if valides else None
    dernier_ipc = df["indice_ipc"].dropna().iloc[-1] if df["indice_ipc"].notna().any() else None
    var_ipc = df["var_indice_ipc"].dropna().iloc[-1] if df["var_indice_ipc"].notna().any() else None
    n_signif = sum(1 for r in resultats if r["significatif"])

    if meilleur:
        val_meilleur = meilleur["indicateur"]
        sub_meilleur = f"p={meilleur['p_value']:.3f}, lag {meilleur['lag_optimal']}"
        sev_meilleur = "low" if meilleur["significatif"] else "mid"
        couleur_meilleur = INDICATEURS.get(meilleur["indicateur"], {}).get("couleur", TEAL)
    else:
        val_meilleur, sub_meilleur, sev_meilleur, couleur_meilleur = "Aucun", "Pas assez de données", "mid", TEAL

    return html.Div(className="kpi-row", children=[
        carte_kpi("", "Indicateurs testés", str(len(resultats)),
                  "IPPI · IPI · ICE", "", "down", "low",
                  valeurs_spark=[len(resultats)] * 6, couleur_spark=TEAL),
        carte_kpi("", "Indicateur le + influent", val_meilleur, sub_meilleur, "", "down", sev_meilleur,
                  valeurs_spark=[r["p_value"] for r in resultats if r["p_value"] is not None][::-1] or [1, 1],
                  couleur_spark=couleur_meilleur),
        carte_kpi("", "Relations significatives", f"{n_signif} / {len(resultats)}",
                  "p-value < 0.05", "", "down", "low" if n_signif > 0 else "mid",
                  valeurs_spark=[n_signif] * 6, couleur_spark=TEAL),
        carte_kpi("", "IPC — dernier trimestre",
                  f"{dernier_ipc:.1f}" if dernier_ipc is not None else "—",
                  f"{var_ipc:+.1f}%" if var_ipc is not None else "—",
                  "vs trim. préc." if var_ipc is not None else "",
                  "up" if (var_ipc or 0) > 0 else "down", "mid",
                  valeurs_spark=df["indice_ipc"].tail(8).tolist(), couleur_spark=BORDEAUX),
    ])


# ---- Composant : pastilles de sélection des indicateurs (reproduit .pill) -----
def pastilles_indicateurs(indicateurs_visibles):
    pastilles = []
    for nom, infos in INDICATEURS.items():
        actif = nom in indicateurs_visibles
        pastilles.append(
            html.Span(
                nom,
                id={"type": "pastille-indicateur", "index": nom},
                n_clicks=0,
                className=f"pill{' on' if actif else ''}",
                style={"cursor": "pointer", "borderColor": infos["couleur"] if actif else None},
            )
        )
    return html.Div(pastilles, id="pastilles-indicateurs", className="filters", style={"marginBottom": "6px"})


# ---- Composants : graphique ---------------------------------------------------
def graphique_trajectoires(df, indicateurs_visibles):
    """Trajectoires comparees, base 100 = premiere periode disponible."""
    fig = go.Figure()
    x = df["periode_label"]

    serie_ipc = df["indice_ipc"]
    base_ipc = serie_ipc.dropna().iloc[0] if serie_ipc.notna().any() else None
    y_ipc = (serie_ipc / base_ipc * 100) if base_ipc else serie_ipc
    fig.add_trace(go.Scatter(x=x, y=y_ipc, name="IPC", mode="lines+markers",
                             line=dict(color=BORDEAUX, width=2.5)))

    indicateurs_insuffisants = []
    for nom, infos in INDICATEURS.items():
        if nom not in indicateurs_visibles:
            continue
        serie = df[infos["col"]]
        n_valides = serie.notna().sum()

        if n_valides < 2:
            # Pas assez de points pour tracer une courbe : on le signale
            # au lieu de laisser l'indicateur silencieusement invisible
            indicateurs_insuffisants.append(nom)
            continue

        base = serie.dropna().iloc[0]
        y = serie / base * 100
        fig.add_trace(go.Scatter(x=x, y=y, name=nom, mode="lines+markers",
                                 line=dict(color=infos["couleur"], width=2.5)))

    if indicateurs_insuffisants:
        texte = "Historique insuffisant pour tracer : " + ", ".join(indicateurs_insuffisants)
        fig.add_annotation(
            text=texte, xref="paper", yref="paper", x=0.5, y=0.5,
            showarrow=False, font=dict(color=ROUGE, size=12.5),
            align="center",
        )

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Public Sans, sans-serif", color=INK, size=12),
        margin=dict(l=10, r=10, t=20, b=40), height=340,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        xaxis=dict(showgrid=False),
        yaxis=dict(title="Indice (base 100)", gridcolor="#E6EBE8"),
    )
    return fig


# ---- Composant : tableau de synthese -------------------------------------------
def tableau_synthese(resultats):
    lignes = []
    for r in resultats:
        if r["p_value"] is None:
            lignes.append(html.Tr([
                html.Td(r["indicateur"]),
                html.Td("—"), html.Td("—"),
                html.Td("Données insuffisantes", className="tag neg"),
                html.Td(f"n={r['n_obs']}"),
            ]))
            continue

        tag_class = "tag pos" if r["significatif"] else "tag neg"
        tag_texte = "Causalité détectée" if r["significatif"] else "Non concluant"
        lignes.append(html.Tr([
            html.Td(r["indicateur"]),
            html.Td(f"{r['lag_optimal']} trimestre(s)"),
            html.Td(f"{r['p_value']:.4f}"),
            html.Td(html.Span(tag_texte, className=tag_class)),
            html.Td(r["sens"]),
        ]))

    return html.Table(className="hcp", children=[
        html.Tr([
            html.Th("Indicateur"), html.Th("Lag optimal"), html.Th("p-value"),
            html.Th("Relation causale"), html.Th("Sens"),
        ]),
        *lignes,
    ])


# ---- Composant : resume automatique --------------------------------------------
def boite_synthese(resultats):
    valides = [r for r in resultats if r["significatif"]]
    if valides:
        meilleur = valides[0]
        texte = [
            "L'analyse de causalité de Granger identifie ",
            html.B(f"{meilleur['indicateur']}"),
            f" comme le facteur le plus influent sur l'IPC, avec un décalage optimal de ",
            html.B(f"{meilleur['lag_optimal']} trimestre(s)"),
            f" et une p-value de {meilleur['p_value']:.4f}. ",
        ]
        if len(valides) > 1:
            autres = ", ".join(r["indicateur"] for r in valides[1:])
            texte.append(f"D'autres relations significatives ont aussi été détectées : {autres}.")
    else:
        texte = [
            "Aucune relation de causalité statistiquement significative n'a été détectée "
            "sur la période sélectionnée. Cela peut refléter un historique encore limité "
            "pour certains indicateurs (IPPI notamment).",
        ]

    return html.Div(className="summary-box", children=[
        html.P(texte),
    ])


# ---- Composant : cartes d'alerte (reproduit .alerts-row de la maquette) -------
def carte_alerte(icone, titre, categorie, valeur, impact, type_alerte):
    return html.Div(className=f"alert-card {type_alerte}", children=[
        html.Div(icone, className="alert-icon"),
        html.Div(className="alert-body", children=[
            html.Div(titre, className="alert-title"),
            html.Div(categorie, className="alert-cat"),
            html.Div([
                valeur,
                html.Span(impact, className="alert-impact"),
            ], className="alert-val"),
        ]),
    ])


def ligne_alertes(resultats, df):
    cartes = []

    # Alerte 1 : plus forte variation (en valeur absolue) sur le dernier trimestre,
    # tous indicateurs (hors IPC) confondus
    plus_forte_var, plus_fort_nom = None, None
    for nom, infos in INDICATEURS.items():
        col = f"var_{infos['col']}"
        derniere = df[col].dropna().iloc[-1] if col in df and df[col].notna().any() else None
        if derniere is not None and (plus_forte_var is None or abs(derniere) > abs(plus_forte_var)):
            plus_forte_var, plus_fort_nom = derniere, nom

    if plus_forte_var is not None:
        impact = "Impact élevé" if abs(plus_forte_var) > 10 else "Impact modéré"
        cartes.append(carte_alerte(
            "⚠", "Variation marquée", plus_fort_nom,
            f"{plus_forte_var:+.1f}%", impact,
            "warn" if plus_forte_var < 0 else "ok",
        ))

    # Alerte 2 : meilleure relation de causalité confirmée (si significative)
    valides = [r for r in resultats if r["significatif"]]
    if valides:
        meilleur = valides[0]
        cartes.append(carte_alerte(
            "✓", "Corrélation causale confirmée", f"{meilleur['indicateur']} → IPC",
            f"p = {meilleur['p_value']:.3f}", "",
            "ok",
        ))
    else:
        cartes.append(carte_alerte(
            "ℹ", "Aucune causalité significative", "sur la période sélectionnée",
            "—", "",
            "warn",
        ))

    return html.Div(cartes, className="alerts-row")


# ---- Layout de la page ---------------------------------------------------------
annee_min_dispo = int(DONNEES["annee"].min()) if DONNEES is not None else 2020
annee_max_dispo = int(DONNEES["annee"].max()) if DONNEES is not None else 2026


def options_periode(annee_min, annee_max):
    """Construit les options du menu déroulant de période (ex. '2020 – 2026')."""
    options = [{"label": f"{annee_min} – {annee_max} (tout)", "value": f"{annee_min}-{annee_max}"}]
    for nb_annees in (2, 3, 5):
        debut = annee_max - nb_annees + 1
        if debut > annee_min:
            options.append({
                "label": f"{debut} – {annee_max} ({nb_annees} dernières années)",
                "value": f"{debut}-{annee_max}",
            })
    return options


def contenu_page():
    if DONNEES is None:
        return html.Div(
            "Données indisponibles : impossible de lire raw_mart.mart_causalite.",
            className="note",
        )

    resultats_init = calculer_granger(DONNEES)

    return html.Div(className="page-causalite", children=[
        html.Div(className="view-head", children=[
            html.Div([
                html.H1("Analyse de causalité entre les indicateurs économiques"),
                html.P(
                    "Comparaison de l'IPC, l'IPPI, l'IPI et l'ICE pour identifier "
                    "les facteurs qui accompagnent l'inflation (test de causalité de Granger)."
                ),
            ]),
            html.Div(
                className="filtre-annees-wrap",
                style={"paddingTop": "6px"},
                children=[
                    dcc.Dropdown(
                        id="filtre-annees",
                        options=options_periode(annee_min_dispo, annee_max_dispo),
                        value=f"{annee_min_dispo}-{annee_max_dispo}",
                        clearable=False,
                        searchable=False,
                        style={"minWidth": "180px"},
                    ),
                ],
            ),
        ]),


        html.Div(id="zone-synthese"),
        html.Div(id="zone-kpis"),

        html.Div(className="grid-2", children=[
            html.Div(className="panel", children=[
                html.H3("Trajectoires comparées (base 100)"),
                html.P("Cliquez sur une pastille pour afficher/masquer un indicateur.", className="sub"),
                dcc.Store(id="etat-indicateurs", data=list(INDICATEURS.keys())),
                pastilles_indicateurs(list(INDICATEURS.keys())),
                dcc.Graph(id="graph-trajectoires", config={"displayModeBar": False}),
            ]),
            html.Div(className="panel", children=[
                html.H3("Synthèse des tests de causalité"),
                html.P(
                    "p-value < 0.05 : relation de causalité de Granger détectée.",
                    className="sub",
                ),
                html.Div(id="zone-tableau"),
            ]),
        ]),

        html.Div(id="zone-alertes"),

    ])


layout = contenu_page()


# ---- Callback : clic sur une pastille -> met à jour la liste des indicateurs visibles
@dash.callback(
    Output("etat-indicateurs", "data"),
    Output("pastilles-indicateurs", "children"),
    Input({"type": "pastille-indicateur", "index": ALL}, "n_clicks"),
    State("etat-indicateurs", "data"),
    prevent_initial_call=True,
)
def toggle_pastille(n_clicks_list, indicateurs_visibles):
    declencheur = ctx.triggered_id
    if declencheur is None:
        return indicateurs_visibles, pastilles_indicateurs(indicateurs_visibles)

    nom = declencheur["index"]
    if nom in indicateurs_visibles:
        indicateurs_visibles = [i for i in indicateurs_visibles if i != nom]
    else:
        indicateurs_visibles = indicateurs_visibles + [nom]

    return indicateurs_visibles, pastilles_indicateurs(indicateurs_visibles)


# ---- Callback : filtre periode + indicateurs -> recalcule tout ----------------
@dash.callback(
    Output("zone-synthese", "children"),
    Output("zone-kpis", "children"),
    Output("zone-tableau", "children"),
    Output("graph-trajectoires", "figure"),
    Output("zone-alertes", "children"),
    Input("filtre-annees", "value"),
    Input("etat-indicateurs", "data"),
)
def maj_page(periode, indicateurs_visibles):
    annee_min, annee_max = (int(x) for x in periode.split("-"))
    df_filtre = DONNEES[(DONNEES["annee"] >= annee_min) & (DONNEES["annee"] <= annee_max)]

    resultats = calculer_granger(DONNEES, annee_min, annee_max)

    return (
        boite_synthese(resultats),
        ligne_kpis(resultats, df_filtre),
        tableau_synthese(resultats),
        graphique_trajectoires(df_filtre, indicateurs_visibles or []),
        ligne_alertes(resultats, df_filtre),
    )