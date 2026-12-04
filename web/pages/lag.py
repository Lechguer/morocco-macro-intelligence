from datetime import date
from pathlib import Path
import json

import dash
from dash import html, dcc, Input, Output
import duckdb
import plotly.graph_objects as go

BORDEAUX = "#B27C00"   # IPC (consommation), safran
GOLD = "#B27C00"       # mise en avant (decalage retenu)
MUTED = "#BAC5C2"
TEAL = "#1F6B73"       # IPPI (production), petrole
INK = "#1B2B2E"
LINE = "#D6DDDA"

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "hcp.duckdb"

LAG_COLS = {
    0: "variation_ippi",
    1: "var_ippi_lag_1", 2: "var_ippi_lag_2", 3: "var_ippi_lag_3",
    4: "var_ippi_lag_4", 5: "var_ippi_lag_5", 6: "var_ippi_lag_6",
}
DECALAGE_MAX = 12

dash.register_page(__name__, path="/lag", name="Décalage prix")


def ajouter_mois(d, n):
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, 1)


CHEMIN_CAUS = Path(__file__).resolve().parent.parent / "assets" / "donnees_causalite.json"


def charger_causalite():
    try:
        return json.loads(CHEMIN_CAUS.read_text(encoding="utf-8"))
    except Exception:
        return None


CAUS = charger_causalite()


def charger_donnees():
    try:
        con = duckdb.connect(str(DB_PATH), read_only=True)
    except Exception:
        return None
    try:
        selects = ", ".join(f"corr(variation_ipc, {c}) AS lag_{k}" for k, c in LAG_COLS.items())
        ligne_corr = con.sql(f"SELECT {selects} FROM raw_mart.mart_lag").fetchone()
        corrs = {k: ligne_corr[i] for i, k in enumerate(LAG_COLS)}
        dernier = con.sql("SELECT mois, indice_ippi, variation_ippi, indice_ipc, variation_ipc "
                          "FROM raw_mart.mart_lag ORDER BY mois DESC LIMIT 1").fetchone()
        serie_ippi = con.sql("SELECT mois, indice_ippi FROM raw.int_ippi_mensuel ORDER BY mois").fetchall()
        serie_ipc = con.sql("SELECT mois, indice_ipc FROM raw.int_ipc_mensuel ORDER BY mois").fetchall()
        meta = con.sql("SELECT count(*), min(mois), max(mois) FROM raw_mart.mart_lag").fetchone()
    finally:
        con.close()
    n_obs, debut, fin, n_interp = meta[0], meta[1], meta[2], 0
    if CAUS is not None:
        # meme base que le tableau des tests : serie complete (decembres recuperes,
        # mois manquants interpoles), decalages 0 a 12
        corrs = {int(k): v for k, v in CAUS["correlations"].items()}
        p = CAUS["periode"]
        n_obs, n_interp = p["n_mois"], CAUS["n_mois_interpoles"]
        debut, fin = (date(int(x[3:]), int(x[:2]), 1) for x in (p["debut"], p["fin"]))
    corrs_valides = {k: v for k, v in corrs.items() if v is not None}
    if not corrs_valides or dernier is None:
        return None
    meilleur_lag = max(corrs_valides, key=corrs_valides.get)
    return {"corrs": corrs, "meilleur_lag": meilleur_lag, "corr_max": corrs_valides[meilleur_lag],
            "mois": dernier[0], "indice_ippi": float(dernier[1]), "var_ippi": float(dernier[2]),
            "indice_ipc": float(dernier[3]), "var_ipc": float(dernier[4]),
            "serie_ippi": serie_ippi, "serie_ipc": serie_ipc,
            "n_obs": n_obs, "n_interp": n_interp, "debut": debut, "fin": fin}


DONNEES = charger_donnees()

VERDICTS = {
    "averee": "Causalité IPPI → IPC avérée",
    "faible_non_robuste": "Causalité non démontrée — indices faibles et non robustes",
    "non_demontree": "Aucune causalité IPPI → IPC détectée",
}


# ---- mise en page interne : titre de section + séparateur --------------------
def titre_section(texte):
    return html.Div(texte, style={
        "fontFamily": "'Literata', serif", "fontSize": "20px", "fontWeight": 600,
        "color": INK, "margin": "36px 0 14px 0",
    })


# ---- KPI ---------------------------------------------------------------------
def carte_kpi(label, valeur, tendance, sens, severite):
    return html.Div(className=f"kpi2 sev-{severite}", children=[
        html.Div(className="kpi2-top", children=[html.Div(label, className="kpi2-label")]),
        html.Div(valeur, className="kpi2-value"),
        html.Div(tendance, className=f"kpi2-trend {sens}"),
    ])


def ligne_kpis():
    if DONNEES is None:
        return html.Div("Données indisponibles : impossible de lire raw_mart.mart_lag.",
                        className="note")
    k = DONNEES
    sens = lambda x: "up" if x > 0 else "down"
    SEUIL = 0.5
    if k["corr_max"] >= SEUIL:
        val_lag, sub_lag = f"{k['meilleur_lag']} mois", f"corrélation {k['corr_max']:.2f}"
    else:
        val_lag = "Non concluant"
        sub_lag = f"corrélation faible (max {k['corr_max']:.2f}, lag {k['meilleur_lag']})"
    force = ("très forte" if abs(k["corr_max"]) >= 0.8 else "forte" if abs(k["corr_max"]) >= 0.6
             else "modérée" if abs(k["corr_max"]) >= 0.4 else "faible")
    return html.Div(className="kpi-row", children=[
        carte_kpi("Décalage estimé", val_lag, sub_lag, "down", "mid"),
        carte_kpi(f"Corrélation (lag {k['meilleur_lag']})", f"{k['corr_max']:.2f}", force, "down", "low"),
        carte_kpi("IPPI — dernier mois", f"{k['indice_ippi']:.1f}",
                  f"{k['var_ippi']:+.1f}% vs mois préc.", sens(k["var_ippi"]), "mid"),
        carte_kpi("IPC — dernier mois", f"{k['indice_ipc']:.1f}",
                  f"{k['var_ipc']:+.1f}% vs mois préc.", sens(k["var_ipc"]), "mid"),
    ])


# ---- graphiques --------------------------------------------------------------
def graphique_series(decalage=0):
    d = DONNEES
    ipc_x = [r[0] for r in d["serie_ipc"]]
    ipc_y = [None if r[1] is None else float(r[1]) for r in d["serie_ipc"]]
    ippi_x = [ajouter_mois(r[0], decalage) for r in d["serie_ippi"]]
    ippi_y = [None if r[1] is None else float(r[1]) for r in d["serie_ippi"]]
    nom_ippi = "IPPI" if decalage == 0 else f"IPPI (décalé {decalage} mois)"
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=ipc_x, y=ipc_y, name="IPC", mode="lines",
                             line=dict(color=BORDEAUX, width=2.5)))
    fig.add_trace(go.Scatter(x=ippi_x, y=ippi_y, name=nom_ippi, mode="lines",
                             line=dict(color=TEAL, width=2.5)))
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Public Sans, sans-serif", color=INK, size=12),
                      margin=dict(l=10, r=10, t=20, b=40), height=300, hovermode="x unified",
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
                      xaxis=dict(showgrid=False),
                      yaxis=dict(title="Indice (base 100)", gridcolor="#E6EBE8"))
    return fig


def graphique_correlation_lag():
    d = DONNEES
    lags = list(d["corrs"].keys())
    vals = [d["corrs"][k] for k in lags]
    couleurs = [GOLD if k == d["meilleur_lag"] else MUTED for k in lags]
    fig = go.Figure(go.Bar(
        x=[str(k) for k in lags], y=[None if v is None else round(v, 3) for v in vals],
        marker_color=couleurs, text=["" if v is None else f"{v:.2f}" for v in vals],
        textposition="outside", textfont=dict(family="Public Sans, sans-serif", size=12),
        hovertemplate="Décalage %{x} mois<br>Corrélation %{y:.2f}<extra></extra>"))
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Public Sans, sans-serif", color=INK, size=12),
                      margin=dict(l=10, r=10, t=20, b=44), height=370, bargap=0.4,
                      xaxis=dict(title="Décalage (mois)", showgrid=False),
                      yaxis=dict(title="Corrélation", zeroline=True, zerolinecolor=LINE,
                                 gridcolor="#E6EBE8"))
    return fig


# ---- bandeau, synthèse, méthode, tableau -------------------------------------
def bandeau_provisoire():
    if CAUS is None:
        return None
    verdict = VERDICTS.get(CAUS["verdict"], CAUS["verdict"])
    return html.Div(className="note", children=[
        html.B("Analyse provisoire. "),
        f"{verdict}. Basée sur {CAUS['periode']['n_mois']} mois "
        f"({CAUS['periode']['debut']}–{CAUS['periode']['fin']}), dont "
        f"{CAUS['n_mois_interpoles']} mois IPC interpolés. Recalculée le {CAUS['date_calcul']}.",
    ])


def boite_synthese():
    k = DONNEES
    deb, fin = f"{k['debut']:%m/%Y}", f"{k['fin']:%m/%Y}"
    if k["corr_max"] >= 0.5:
        court = f"un décalage d'environ {k['meilleur_lag']} mois (corrélation {k['corr_max']:.2f})"
    else:
        court = f"aucun décalage net (corrélation max {k['corr_max']:.2f})"
    return html.Div(className="summary-box", children=[
        html.P([
            "Sur ", html.B(f"{k['n_obs']} mois"),
            f" ({deb} – {fin}"
            + (f", dont {k['n_interp']} interpolés" if k["n_interp"] else "")
            + f"), l'analyse mois-à-mois (0 à {max(k['corrs'])} mois) indique ",
            html.B(court),
            ". L'alignement visuel apparent vers ~10 mois s'explique par la tendance "
            "inflationniste commune : les tests de causalité (Granger, Toda-Yamamoto) "
            "ne mettent en évidence ",
            html.B("aucune transmission IPPI→IPC robuste"), ".",
        ]),
    ])


def note_methodo():
    return html.Div(className="methodo", children=[
        html.B("Méthode. "),
        "Corrélation de Pearson entre la variation mensuelle de l'IPC et celle de l'IPPI "
        "décalée de 0 à 12 mois ; test de Granger sur séries stationnarisées ; test de "
        "Toda-Yamamoto sur les niveaux. Décembre récupéré des bulletins annuels IPC. "
        "Source : indices HCP (IPPI, IPC national).",
    ])


def fmt_p(p):
    return "p < 0,001" if p < 0.001 else f"p = {p:.3f}"


def tableau_causalite():
    if CAUS is None:
        return None
    ty, g, rob, corr = CAUS["toda_yamamoto"], CAUS["granger"], CAUS["ty_robustesse"], CAUS["correlations"]
    g_sig = [int(k) for k, v in g.items() if v < 0.05]
    rob_sig = [int(k) for k, v in rob.items() if v < 0.05]
    cmax = max(corr.values(), key=abs)
    clag = max(corr, key=lambda k: abs(corr[k]))
    lignes = [
        ("Corrélation mensuelle (0–12 mois)", f"max {cmax:.2f} au lag {clag}", "faible"),
        ("Granger (séries stationnarisées)",
         (f"significatif aux lags {g_sig}" if g_sig else f"aucun lag significatif (p min {min(g.values()):.2f})"),
         "significatif" if g_sig else "non significatif"),
        ("Toda-Yamamoto — IPPI → IPC (niveaux)",
         f"{fmt_p(ty['ippi_vers_ipc'])} (retards {ty['p_aic']})",
         "significatif" if ty["ippi_vers_ipc"] < 0.05 else "non significatif"),
        ("Toda-Yamamoto — robustesse (balayage des retards)",
         f"{len(rob_sig)} retards significatifs sur 12, dispersés", "non robuste"),
        ("Toda-Yamamoto — IPC → IPPI (sens inverse)",
         fmt_p(ty['ipc_vers_ippi']),
         "significatif" if ty["ipc_vers_ippi"] < 0.05 else "non significatif"),
    ]
    couleurs = {"significatif": GOLD, "non robuste": "#8A5F00", "non significatif": TEAL, "faible": TEAL}
    th = {"textAlign": "left", "padding": "8px 10px", "borderBottom": f"2px solid {LINE}",
          "fontSize": "12.5px",
          "color": "#56676A", "fontWeight": 600}
    td = {"padding": "9px 10px", "borderBottom": f"1px solid {LINE}", "fontSize": "13px"}
    entete = html.Tr([html.Th("Test", style=th), html.Th("Résultat", style=th), html.Th("Verdict", style=th)])
    corps = [html.Tr([
        html.Td(t, style={**td, "fontWeight": 600, "color": INK}),
        html.Td(r, style={**td, "color": "#56676A"}),
        html.Td(v, style={**td, "fontWeight": 600, "color": couleurs.get(v, INK)}),
    ]) for t, r, v in lignes]
    return html.Div(className="panel", children=[
        html.H3("Tests de causalité IPPI → IPC"),
        html.P(VERDICTS.get(CAUS["verdict"], CAUS["verdict"]), className="sub",
               style={"fontWeight": 600, "color": INK}),
        html.Table([html.Thead(entete), html.Tbody(corps)],
                   style={"width": "100%", "borderCollapse": "collapse", "marginTop": "6px"}),
    ])


def panneau_courbes():
    return html.Div(className="panel", children=[
        html.H3("IPPI et IPC dans le temps"),
        html.P("Fais glisser l'IPPI vers la droite pour trouver le décalage où sa courbe "
               "se cale le mieux sur celle de l'IPC.", className="sub"),
        html.Div(style={"margin": "4px 4px 14px 4px"}, children=[
            html.Div("Décalage de l'IPPI (mois)",
                     style={"fontSize": "12.5px", "fontWeight": "600", "color": INK, "marginBottom": "6px"}),
            dcc.Slider(id="slider-decalage", min=0, max=DECALAGE_MAX, step=1, value=0,
                       marks={i: str(i) for i in range(0, DECALAGE_MAX + 1, 2)},
                       tooltip={"placement": "bottom", "always_visible": False}),
        ]),
        dcc.Graph(id="graph-series", figure=graphique_series(0), config={"displayModeBar": False}),
    ])


# ---- assemblage de la page ---------------------------------------------------
def page_lag():
    contenu = [html.Div(className="view-head", children=[
        html.Div([
            html.H1("Décalage prix production → consommation"),
            html.P("Analyse du délai entre variation de l'IPPI et répercussion sur l'IPC "
                   "(test de causalité de Granger)."),
        ]),
    ])]

    if DONNEES is None:
        contenu.append(ligne_kpis())
        return html.Section(className="view", children=contenu)

    if CAUS is not None:
        contenu.append(bandeau_provisoire())

    contenu.append(titre_section("Vue d'ensemble"))
    contenu.append(boite_synthese())
    contenu.append(ligne_kpis())

    contenu.append(titre_section("Évolution dans le temps et corrélation"))
    contenu.append(html.Div(className="grid-2", children=[
        panneau_courbes(),
        html.Div(className="panel", children=[
            html.H3("Corrélation par décalage"),
            html.P("Corrélation entre la variation mensuelle de l'IPC et celle de l'IPPI "
                   f"décalée de 0 à {max(DONNEES['corrs'])} mois. La barre safran est le décalage retenu.",
                   className="sub"),
            dcc.Graph(figure=graphique_correlation_lag(), config={"displayModeBar": False}),
        ]),
    ]))

    if CAUS is not None:
        contenu.append(titre_section("Tests de causalité"))
        contenu.append(tableau_causalite())

    contenu.append(note_methodo())
    return html.Section(className="view", children=contenu)


layout = page_lag()


@dash.callback(Output("graph-series", "figure"), Input("slider-decalage", "value"))
def maj_courbes(decalage):
    return graphique_series(decalage)