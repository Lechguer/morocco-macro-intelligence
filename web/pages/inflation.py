"""Page d'accueil : l'inflation au Maroc, mesuree par l'IPC du HCP."""

import re
from pathlib import Path

import duckdb
import pandas as pd
import plotly.graph_objects as go
from dash import html, dcc, register_page

register_page(__name__, path="/", name="Inflation", title="Inflation au Maroc")

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "hcp.duckdb"

CPI = "#B27C00"
CPI_TINT = "rgba(178,124,0,0.10)"
INK = "#1B2B2E"
INK_SOFT = "#56676A"
RULE = "#E6EBE8"

MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_NUM = {m.capitalize(): i + 1 for i, m in enumerate(MOIS_FR)}


def pct(x: float, signe: bool = False) -> str:
    """Pourcentage au format francais : 1,9 % (ou +1,9 %)."""
    texte = f"{x:+.1f}" if signe else f"{x:.1f}"
    return texte.replace(".", ",").replace("-", "−") + " %"


def mois_texte(d) -> str:
    return f"{MOIS_FR[d.month - 1]} {d.year}"


def charger():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    national = con.sql("SELECT mois, indice_ipc FROM raw.int_ipc_mensuel ORDER BY mois").df()
    detail = con.sql("""
        SELECT niveau, annee, mois, ville, division, avg(indice) AS indice
        FROM raw_mart.mart_inflation
        WHERE niveau IN ('ville', 'division') AND mois IS NOT NULL AND indice IS NOT NULL
        GROUP BY ALL
    """).df()
    con.close()
    return national, detail


def inflation_nationale(national: pd.DataFrame) -> pd.DataFrame:
    """Glissement annuel : indice du mois / indice du meme mois un an plus tot."""
    serie = national.assign(mois=pd.to_datetime(national["mois"])).set_index("mois")["indice_ipc"]
    un_an_avant = serie.copy()
    un_an_avant.index = un_an_avant.index + pd.DateOffset(years=1)
    glissement = (serie / un_an_avant.reindex(serie.index) - 1) * 100
    return pd.DataFrame({"indice": serie, "glissement": glissement}).dropna().reset_index()


def classement(detail: pd.DataFrame, niveau: str) -> list:
    """Glissement annuel par ville ou par division pour le dernier mois publie."""
    df = detail[detail["niveau"] == niveau].copy()
    df["m"] = df["mois"].map(MOIS_NUM)
    df = df.dropna(subset=["m", "annee"])  # libelles hors mois (moyennes annuelles...)
    df["date"] = pd.to_datetime(dict(year=df["annee"], month=df["m"], day=1))
    if niveau == "ville":
        df = df[df["ville"] != "Ensemble"]
        df["nom"] = df["ville"]
    else:
        # garder les 12 divisions (libelles "01 - ..."), cle = le code
        df = df[df["division"].str.match(r"^\d{2} - ")]
        df["code"] = df["division"].str[:2]
        df["nom"] = df["division"].map(lambda s: re.sub(r"\s+", " ", s[5:]).replace(",", ", ").replace(" ,", ","))
        df["nom"] = df["nom"].str.replace(r"\s+", " ", regex=True)
    cle = "code" if niveau == "division" else "nom"

    dernier = df["date"].max()
    avant = dernier - pd.DateOffset(years=1)
    a = df[df["date"] == dernier].groupby(cle).agg(nom=("nom", "first"), indice=("indice", "mean"))
    b = df[df["date"] == avant].groupby(cle)["indice"].mean()
    a["glissement"] = (a["indice"] / b - 1) * 100
    return a.dropna().sort_values("glissement", ascending=False)[["nom", "glissement"]].to_records(index=False).tolist()


def liste_classement(lignes: list):
    echelle = max(abs(g) for _, g in lignes) or 1
    items = []
    for nom, g in lignes:
        sens = "up" if g >= 0 else "down"
        largeur = f"{abs(g) / echelle * 50:.1f}%"
        items.append(html.Li([
            html.Span(nom, className="rank-name", title=nom),
            html.Span(html.Span(className=f"rank-bar {sens}", style={"width": largeur}), className="rank-track"),
            html.Span(pct(g, signe=True), className=f"rank-val {sens}"),
        ]))
    return html.Ul(items, className="rank-list")


def graphique(infl: pd.DataFrame) -> go.Figure:
    dernier = infl.iloc[-1]
    fig = go.Figure()
    fig.add_hline(y=0, line_color=INK_SOFT, line_width=1)
    fig.add_trace(go.Scatter(
        x=infl["mois"], y=infl["glissement"], mode="lines",
        line=dict(color=CPI, width=2.5), fill="tozeroy", fillcolor=CPI_TINT,
        hovertemplate="%{x|%B %Y}<br>%{y:.1f} % sur un an<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=[dernier["mois"]], y=[dernier["glissement"]], mode="markers+text",
        marker=dict(color=CPI, size=9), text=[pct(dernier["glissement"])],
        textposition="middle right", textfont=dict(color=CPI, size=14, family="Public Sans"),
        hoverinfo="skip",
    ))
    fig.update_layout(
        height=380, margin=dict(l=8, r=60, t=10, b=30), showlegend=False,
        plot_bgcolor="#FFFFFF", paper_bgcolor="#FFFFFF",
        font=dict(family="Public Sans, sans-serif", color=INK, size=13),
        hoverlabel=dict(bgcolor=INK, font_color="#FFFFFF", font_family="Public Sans"),
        xaxis=dict(showgrid=False, ticks="outside", tickcolor=RULE, linecolor=RULE),
        yaxis=dict(gridcolor=RULE, zeroline=False, ticksuffix=" %", title=None),
    )
    return fig


def chiffre(label, valeur, detail=None, sens=None):
    enfants = [
        html.Div(html.Span(label, className="kpi2-label"), className="kpi2-top"),
        html.Div(valeur, className="kpi2-value"),
    ]
    if detail:
        enfants.append(html.Div(detail, className=f"kpi2-trend {sens or ''}".strip()))
    return html.Div(enfants, className="kpi2")


def layout():
    try:
        national, detail = charger()
    except duckdb.Error:
        return html.Div([
            html.H1("Aucune donnée pour l'instant"),
            html.P("Lancez le scraping puis dbt build pour remplir la base data/hcp.duckdb."),
        ], className="view-head")

    infl = inflation_nationale(national)
    der, prec = infl.iloc[-1], infl.iloc[-2]
    pic = infl.loc[infl["glissement"].idxmax()]
    ecart = der["glissement"] - prec["glissement"]
    villes = classement(detail, "ville")
    divisions = classement(detail, "division")

    hausse = "plus élevés" if der["glissement"] >= 0 else "plus bas"
    titre = (f"En {mois_texte(der['mois'])}, les prix à la consommation au Maroc étaient "
             f"{pct(abs(der['glissement']))} {hausse} qu'un an plus tôt.")
    lede = (f"L'inflation a culminé à {pct(pic['glissement'])} en {mois_texte(pic['mois'])}. "
            f"Cette page suit l'indice des prix à la consommation (IPC) publié chaque mois par le HCP, "
            f"au niveau national, par ville et par catégorie de produits.")

    return html.Div([
        html.Div(html.Div([html.H1(titre), html.P(lede)]), className="view-head"),

        html.Div([
            chiffre("Inflation sur un an", pct(der["glissement"]),
                    f"{pct(ecart, signe=True).replace(' %', ' pt')} par rapport au mois précédent",
                    "up" if ecart > 0 else "down"),
            chiffre("Indice IPC national", f"{der['indice']:.1f}".replace(".", ","),
                    f"base 100 en 2017, {mois_texte(der['mois'])}"),
            chiffre("Pic depuis 2020", pct(pic["glissement"]), mois_texte(pic["mois"])),
            chiffre("Mois disponibles", str(len(national)),
                    f"d'{mois_texte(pd.to_datetime(national['mois'].iloc[0]))} à {mois_texte(der['mois'])}"),
        ], className="kpi-row"),

        html.Div([
            html.H3("Inflation sur un an, IPC national"),
            html.P("Variation de l'indice par rapport au même mois de l'année précédente.", className="sub"),
            dcc.Graph(figure=graphique(infl), config={"displayModeBar": False}),
        ], className="panel"),

        html.Div([
            html.Div([
                html.H3("Par ville"),
                html.P(f"Inflation sur un an en {mois_texte(der['mois'])}, des plus fortes hausses aux plus faibles.",
                       className="sub"),
                liste_classement(villes),
            ], className="panel"),
            html.Div([
                html.H3("Par catégorie de produits"),
                html.P(f"Les {len(divisions)} divisions de l'IPC disponibles, inflation sur un an en {mois_texte(der['mois'])}.",
                       className="sub"),
                liste_classement(divisions),
            ], className="panel"),
        ], className="grid-2 grid-even"),
    ])
