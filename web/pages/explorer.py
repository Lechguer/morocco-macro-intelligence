"""Data Explorer : comparer plusieurs series (principales ou composantes)."""
import dash
import numpy as np
import pandas as pd
from dash import Input, Output, State, callback, dcc, html, register_page

from components import data, ui, theme as t

register_page(__name__, path="/explorer", name="Data Explorer", title="Morocco Macro Intelligence — Data Explorer", order=2)

GROUPES_COURTS = {"Villes": "Ville", "Catégories de produits": "Catégorie", "Branches": "Branche",
                  "Sections": "Section", "Exportations": "Export", "Importations": "Import"}
MAX_SERIES = 6
DEFAUT = ["S:IPC", "S:IPPI"]


def catalogue():
    opts = [{"label": f"{m['court']} · {m['nom']} (série principale)", "value": f"S:{c}"}
            for c, m in data.SERIES.items()]
    for indic in ("IPC", "IPPI", "IPI", "ICE"):
        c = data.composantes(indic).drop_duplicates("cle").sort_values(["groupe", "nom"])
        opts += [{"label": f"{indic} · {GROUPES_COURTS.get(r.groupe, r.groupe)} · {r.nom}",
                  "value": f"C:{indic}|{r.cle}"} for r in c.itertuples()]
    return opts


def charger(valeur):
    """-> (nom, freq, base, serie complete)."""
    if valeur.startswith("S:"):
        code = valeur[2:]
        m = data.SERIES[code]
        return m["court"], m["freq"], m["base"], data.serie(code)
    indic, cle = valeur[2:].split("|", 1)
    c = data.composantes(indic)
    nom = c.loc[c["cle"] == cle, "nom"].iloc[0]
    code = {"IPC": "IPC", "IPPI": "IPPI", "IPI": "IPI", "ICE": "ICE_EXP"}[indic]
    m = data.SERIES[code]
    prefixe = indic if indic != "ICE" else ("ICE export" if cle.startswith("exp") else "ICE import")
    return f"{prefixe} · {nom}", m["freq"], m["base"], data.serie_composante(indic, cle)


def trimestrialiser(s):
    """Moyenne trimestrielle d'une serie mensuelle ; interpole si un mois l'est."""
    d = s.assign(q=s["date"].dt.to_period("Q").dt.start_time, i=s["statut"].eq("interpolé"))
    g = d.groupby("q").agg(indice=("indice", "mean"), n=("indice", "count"), i=("i", "any")).reset_index()
    g = g[g["n"] == 3]  # trimestres complets seulement
    return pd.DataFrame({"date": g["q"], "indice": g["indice"],
                         "statut": np.where(g["i"], "interpolé", "observé")})


def layout():
    if not data.disponible():
        return html.Div([ui.entete_page("Data Explorer"), ui.base_absente()])
    annees = sorted({d.year for c in data.SERIES for d in data.serie(c)["date"]})
    return html.Div([
        ui.entete_page("Data Explorer", "Comparez les séries publiées par le HCP : séries principales, "
                       "villes, catégories de produits, branches industrielles et groupes de produits échangés.",
                       "Indicateurs"),
        ui.barre_filtres([
            ui.champ("Séries (6 au maximum)", dcc.Dropdown(
                id="ex-series", options=catalogue(), value=DEFAUT, multi=True, clearable=False,
                className="select-series", placeholder="Choisir des séries…", labels=ui.LIBELLES_LISTE)),
        ], cls="filter-bar-top"),
        ui.barre_filtres([
            ui.champ("Mesure", ui.segmente("ex-mesure", [
                {"label": "Sur un an", "value": "ga"}, {"label": "Sur la période", "value": "vp"},
                {"label": "Niveau", "value": "indice"}], "ga")),
            ui.champ("Normalisation", ui.segmente("ex-norm", [
                {"label": "Aucune", "value": "aucune"}, {"label": "Base 100", "value": "b100"}], "aucune")),
            ui.champ("Fréquence", ui.segmente("ex-freq", [
                {"label": "D'origine", "value": "native"}, {"label": "Trimestrielle", "value": "T"}], "native")),
            ui.champ("Période", html.Div(dcc.RangeSlider(
                id="ex-annees", min=annees[0], max=annees[-1], step=1, value=[annees[0], annees[-1]],
                marks={a: str(a) for a in annees}, allowCross=False, updatemode="mouseup"),
                className="range-wrap")),
            html.Div(className="spacer"),
            ui.bouton("Réinitialiser", "ex-reset", "rotate-ccw", cls="btn btn-ghost"),
        ]),
        html.Div(id="ex-alerte"),
        ui.carte(None, None, [
            ui.chargement(dcc.Graph(id="ex-graph", config=t.config_graphique("morocco-macro-explorer"),
                                    className="chart-wrap")),
            html.Div(id="ex-note", className="card-note"),
        ], cls="card-chart"),
        ui.carte("Tableau de données", "Une ligne par période, une colonne par série (valeurs affichées).",
                 [html.Div(id="ex-table")], cls="section-gap",
                 actions=[ui.bouton("Exporter CSV", "ex-csv", "download"), dcc.Download(id="ex-dl")]),
    ])


def preparer(valeurs, mesure, norm, freq_choisie, annees):
    """Series mesurees et filtrees, pretes a tracer."""
    sortie, alertes = [], []
    freqs, bases = set(), set()
    for v in (valeurs or [])[:MAX_SERIES]:
        nom, freq, base, s = charger(v)
        if freq_choisie == "T" and freq == "M":
            s, freq = trimestrialiser(s), "T"
        freqs.add(freq)
        bases.add(base)
        m = data.mesurer(s, mesure, freq)
        m = m[(m["date"].dt.year >= annees[0]) & (m["date"].dt.year <= annees[1])].dropna(subset=["valeur"])
        sortie.append((nom, freq, m))
    if mesure == "indice" and norm == "b100" and sortie:
        debut = max(m["date"].min() for _, _, m in sortie if not m.empty)
        sortie = [(n, f, m[m["date"] >= debut].assign(
            valeur=lambda x: x["valeur"] / x["valeur"].iloc[0] * 100) if not m[m["date"] >= debut].empty else m)
            for n, f, m in sortie]
        alertes.append(("info", f"Base 100 = {t.periode_txt(debut, 'M')}, première période commune aux séries."))
    if mesure == "indice" and norm == "aucune" and len(bases) > 1:
        alertes.append(("warn", "Ces indices n'ont pas la même année de base : leurs niveaux ne sont pas "
                                "comparables. Activez « Base 100 » ou comparez les variations."))
    if len(freqs) > 1 and mesure == "vp":
        alertes.append(("warn", "Séries mensuelles et trimestrielles mélangées : une variation sur un mois "
                                "n'est pas comparable à une variation sur un trimestre. Passez en fréquence "
                                "trimestrielle ou comparez les variations sur un an."))
    if valeurs and len(valeurs) > MAX_SERIES:
        alertes.append(("warn", f"Seules les {MAX_SERIES} premières séries sont affichées."))
    return sortie, alertes


@callback(Output("ex-annees", "value"), Input("periode-globale", "value"), State("ex-annees", "min"),
          State("ex-annees", "max"))
def suivre_periode(periode, amin, amax):
    ans = {"10a": 10, "5a": 5, "3a": 3, "1a": 1}.get(periode)
    return [amin, amax] if ans is None else [max(amin, amax - ans + 1), amax]


@callback(Output("ex-series", "value"), Output("ex-mesure", "value"), Output("ex-norm", "value"),
          Output("ex-freq", "value"), Input("ex-reset", "n_clicks"), prevent_initial_call=True)
def reinitialiser(n):
    if not n:
        raise dash.exceptions.PreventUpdate
    return DEFAUT, "ga", "aucune", "native"


@callback(Output("ex-graph", "figure"), Output("ex-table", "children"), Output("ex-alerte", "children"),
          Output("ex-note", "children"),
          Input("ex-series", "value"), Input("ex-mesure", "value"), Input("ex-norm", "value"),
          Input("ex-freq", "value"), Input("ex-annees", "value"))
def maj(valeurs, mesure, norm, freq, annees):
    series, alertes = preparer(valeurs, mesure, norm, freq, annees)
    unite = "" if mesure == "indice" else " %"
    fig = ui.figure_base(hauteur=420, unite_y=unite or None)
    interp_vu = False
    for i, (nom, f, m) in enumerate(series):
        a = ui.tracer_serie(fig, m, nom, t.PALETTE[i % len(t.PALETTE)], f, unite, legende_interp=not interp_vu)
        interp_vu = interp_vu or a
    if not series:
        fig.add_annotation(text="Sélectionnez au moins une série", showarrow=False, xref="paper",
                           yref="paper", x=.5, y=.5, font=dict(color=t.TEXT_2))
    elif mesure != "indice":
        fig.add_hline(y=0, line_color=t.BORDER, line_width=1)
    fig.update_layout(legend=dict(y=1.02))
    blocs = [html.Div([ui.icone("alert-triangle" if k == "warn" else "info"), html.Span(txt)],
                      className="callout" if k == "warn" else "callout callout-info") for k, txt in alertes]
    note = ("Pointillé : période sans bulletin collecté, interpolée. "
            "Survolez le graphique pour lire les valeurs ; l'icône appareil photo exporte l'image (PNG).")
    return fig, tableau_large(series, unite), html.Div(blocs, className="stack callouts") if blocs else None, note


def large(series):
    if not series:
        return pd.DataFrame()
    cols = []
    for nom, f, m in series:
        cols.append(m.set_index("date")["valeur"].rename(nom))
    df = pd.concat(cols, axis=1).sort_index(ascending=False)
    freqs = {f for _, f, _ in series}
    df.insert(0, "Période", [t.periode_txt(d, "T" if freqs == {"T"} else "M") for d in df.index])
    return df


def tableau_large(series, unite):
    df = large(series)
    if df.empty:
        return ui.etat_vide("Aucune série sélectionnée", "Choisissez une ou plusieurs séries ci-dessus.")
    colonnes = [("Période", "Période", None)] + [
        (c, c, lambda x: t.nombre(x, 2) + (unite if x == x else "")) for c in df.columns[1:]]
    return ui.tableau(df.reset_index(drop=True), colonnes, max_lignes=36, cls="table-scroll")


@callback(Output("ex-dl", "data"), Output("toast", "children", allow_duplicate=True),
          Output("toast", "className", allow_duplicate=True),
          Input("ex-csv", "n_clicks"), State("ex-series", "value"), State("ex-mesure", "value"),
          State("ex-norm", "value"), State("ex-freq", "value"), State("ex-annees", "value"),
          prevent_initial_call=True)
def exporter(n, valeurs, mesure, norm, freq, annees):
    if not n:
        raise dash.exceptions.PreventUpdate
    series, _ = preparer(valeurs, mesure, norm, freq, annees)
    df = large(series)
    if df.empty:
        return dash.no_update, "Rien à exporter : aucune série sélectionnée.", f"toast show warn t{n % 2}"
    df = df.reset_index().rename(columns={"index": "date"})
    df["date"] = pd.to_datetime(df["date"]).dt.date
    fichier = f"morocco-macro_explorer_{mesure}.csv"
    return (dcc.send_data_frame(df.to_csv, fichier, index=False, encoding="utf-8-sig"),
            f"Export prêt : {fichier} ({len(df)} lignes)", f"toast show ok t{n % 2}")
