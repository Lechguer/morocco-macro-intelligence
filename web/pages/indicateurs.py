"""Pages des indicateurs (IPC, IPPI, IPI, ICE) : un seul modele, quatre pages."""
import dash
import pandas as pd
from dash import Input, Output, State, callback, ctx, dcc, html

from components import data, ui, theme as t

INDICATEURS = {
    "ipc": {"series": ["IPC"], "comp": "IPC", "manifeste": "IPC",
            "groupes": [("Villes", "Villes"), ("Catégories de produits", "Catégories")],
            "agregat": "Ensemble national", "vent_titre": "Par ville et par catégorie"},
    "ippi": {"series": ["IPPI"], "comp": "IPPI", "manifeste": "IPPI",
             "groupes": [("Branches", "Branches"), ("Sections", "Sections")],
             "agregat": "Industries manufacturières hors raffinage (section C)", "vent_titre": "Par branche"},
    "ipi": {"series": ["IPI"], "comp": "IPI", "manifeste": "IPI",
            "groupes": [("Branches", "Branches")],
            "agregat": "Moyenne des branches", "vent_titre": "Par branche"},
    "ice": {"series": ["ICE_EXP", "ICE_IMP"], "comp": "ICE", "manifeste": "ICE",
            "groupes": [("Exportations", "Export"), ("Importations", "Import")],
            "agregat": "Indice global (export et import)", "vent_titre": "Par groupe de produits"},
}

TITRES = {"ice": "Indice du commerce extérieur (ICE) — valeurs unitaires"}
DEFINITIONS = {"ice": "Mesure l'évolution du prix moyen (valeur unitaire) des marchandises exportées "
                      "et importées par le Maroc, trimestre par trimestre."}


def _freq(k):
    return data.SERIES[INDICATEURS[k]["series"][0]]["freq"]


def _mesures(k):
    vp = "Sur un mois" if _freq(k) == "M" else "Sur un trimestre"
    return [{"label": "Sur un an", "value": "ga"}, {"label": vp, "value": "vp"},
            {"label": "Niveau de l'indice", "value": "indice"}]


def _options_series(k):
    cfg = INDICATEURS[k]
    opts = [{"label": cfg["agregat"], "value": "AGR"}]
    c = data.composantes(cfg["comp"])
    for groupe, court in cfg["groupes"]:
        noms = c[c["groupe"] == groupe].drop_duplicates("cle").sort_values("nom")
        opts += [{"label": f"{court} · {r.nom}", "value": r.cle} for r in noms.itertuples()]
    return opts


def _series_tracees(k, choix):
    """Liste de (nom, couleur, df complete) a tracer pour la selection."""
    cfg = INDICATEURS[k]
    if choix in (None, "AGR"):
        return [(data.SERIES[c]["court"], t.COULEURS[c], data.serie(c)) for c in cfg["series"]]
    c = data.composantes(cfg["comp"])
    nom = c.loc[c["cle"] == choix, "nom"].iloc[0]
    return [(nom, t.COULEURS[cfg["series"][0]], data.serie_composante(cfg["comp"], choix))]


# ---- Blocs de la page --------------------------------------------------------------
def tete(k):
    cfg = INDICATEURS[k]
    meta = data.SERIES[cfg["series"][0]]
    s = data.serie(cfg["series"][0])
    freq = meta["freq"]
    tags = [html.Span([ui.icone("globe"), "Source : HCP"], className="tag"),
            html.Span([ui.icone("calendar"), "Mensuel" if freq == "M" else "Trimestriel"], className="tag"),
            html.Span(f"Base : {meta['base']}", className="tag"),
            html.Span(f"Dernière période : {t.periode_txt(s['date'].max(), freq)}", className="tag")]
    return html.Div(className="page-head", children=[html.Div([
        html.Div(f"Indicateurs · {meta['court'] if k != 'ice' else 'ICE'}", className="eyebrow"),
        html.H1(TITRES.get(k, meta["titre"])),
        html.P(DEFINITIONS.get(k, meta["definition"]), className="lede"),
        html.Div(tags, className="tags"),
    ])])


def chiffres(k):
    cfg = INDICATEURS[k]
    cartes = []
    for code in cfg["series"]:
        meta = data.SERIES[code]
        s = data.serie(code)
        ga = data.derniere(data.mesurer(s, "ga", meta["freq"]))
        vp = data.derniere(data.mesurer(s, "vp", meta["freq"]))
        pas = "un mois" if meta["freq"] == "M" else "un trimestre"
        prefixe = f"{meta['court']} — " if len(cfg["series"]) > 1 else ""
        cartes += [
            _stat(f"{prefixe}Variation sur un an", t.pct(ga["valeur"], signe=True),
                  f"{t.periode_txt(ga['date'], meta['freq'])} vs un an plus tôt"),
            _stat(f"{prefixe}Variation sur {pas}", t.pct(vp["valeur"], signe=True),
                  "série non désaisonnalisée" if meta["freq"] == "T" else
                  f"{t.periode_txt(vp['date'], 'M')} vs mois précédent"),
        ]
        if len(cfg["series"]) == 1:
            cartes += [_stat("Niveau de l'indice", t.nombre(ga["indice"]), f"base {meta['base']}"),
                       _stat("Périodes disponibles", str(len(s)),
                             f"de {t.periode_txt(s['date'].min(), meta['freq'])} à "
                             f"{t.periode_txt(s['date'].max(), meta['freq'])}")]
    return html.Div(cartes, className="grid grid-kpi")


def _stat(libelle, valeur, detail):
    return html.Div(className="stat", children=[
        html.Div(libelle, className="stat-label"),
        html.Div(valeur, className="stat-value num"),
        html.Div(detail, className="stat-detail"),
    ])


def filtres(k):
    return ui.barre_filtres([
        ui.champ("Série", dcc.Dropdown(id=f"{k}-serie", options=_options_series(k), value="AGR",
                                       clearable=False, className="select-wide",
                                       labels=ui.LIBELLES_LISTE)),
        ui.champ("Mesure", ui.segmente(f"{k}-mesure", _mesures(k), "ga")),
        html.Div(className="spacer"),
        ui.bouton("Réinitialiser", f"{k}-reset", "rotate-ccw", cls="btn btn-ghost"),
    ])


def carte_graphique(k):
    return ui.carte("Évolution", None, [
        ui.chargement(dcc.Graph(id=f"{k}-graph", config=t.config_graphique(f"morocco-macro-{k}"),
                                className="chart-wrap")),
        html.Div(id=f"{k}-note", className="card-note"),
    ], cls="card-chart")


def carte_ventilation(k):
    cfg = INDICATEURS[k]
    controle = (ui.segmente(f"{k}-vent-groupe", [{"label": c, "value": g} for g, c in cfg["groupes"]],
                            cfg["groupes"][0][0]) if len(cfg["groupes"]) > 1 else
                dcc.Store(id=f"{k}-vent-groupe", data=cfg["groupes"][0][0]))
    return ui.carte(cfg["vent_titre"], None, [
        controle,
        html.Div(id=f"{k}-vent-periode", className="card-sub", style={"margin": "8px 0 6px"}),
        html.Div(id=f"{k}-vent", className="hbars-scroll"),
        html.Div([html.Span([html.Span(className="lg-pos"), "hausse"], className="lg"),
                  html.Span([html.Span(className="lg-neg"), "baisse"], className="lg")],
                 className="legend-note"),
    ])


def carte_tableau(k):
    return ui.carte("Données", "Valeurs de la série affichée, de la plus récente à la plus ancienne.", [
        html.Div(id=f"{k}-table"),
    ], actions=[ui.bouton("CSV", f"{k}-csv", "download", cls="btn"), dcc.Download(id=f"{k}-dl")])


def carte_meta(k):
    cfg = INDICATEURS[k]
    metas = [data.SERIES[c] for c in cfg["series"]]
    meta = metas[0]
    s = data.serie(cfg["series"][0])
    m = data.manifeste()
    m = m[m["indicateur"] == cfg["manifeste"]]
    m = m.assign(_p=m["periode_publication"].map(data.periode_vers_date)).sort_values(
        ["_p", "date_ingestion"], ascending=False)
    bulletins = html.Ul([html.Li([
        html.A([r.source_fichier, ui.icone("external-link")], href=r.source_url, target="_blank",
               rel="noopener", className="link"),
        html.Span(f" · {r.periode_publication} · ingéré le {t.date_fr(r.date_ingestion)}", className="muted"),
    ]) for r in m.head(4).itertuples()], className="list-plain")
    limites = sorted({x for mt in metas for x in mt["limites"]}, key=lambda x: len(x))
    return ui.carte("Métadonnées et méthodologie", None, [
        ui.metadonnees([
            ("Source", html.A(["Haut-Commissariat au Plan", ui.icone("external-link")],
                              href=meta["source"], target="_blank", rel="noopener", className="link")),
            ("Fréquence", "Mensuelle" if meta["freq"] == "M" else "Trimestrielle"),
            ("Unité", f"{meta['unite']} (sans dimension), variations en %"),
            ("Base", meta["base"]),
            ("Périmètre", " ; ".join(mt["perimetre"] for mt in metas)),
            ("Dernière période", t.periode_txt(s["date"].max(), meta["freq"])),
            ("Bulletins collectés", f"{len(m)}"),
        ]),
        html.H3("Limites", className="sub-title"),
        html.Ul([html.Li(x) for x in limites], className="list-dots"),
        html.H3("Derniers bulletins utilisés", className="sub-title"),
        bulletins,
    ])


def construire(k):
    def layout():
        if not data.disponible():
            return html.Div([ui.entete_page(data.SERIES[INDICATEURS[k]["series"][0]]["titre"]),
                             ui.base_absente()])
        return html.Div([
            tete(k),
            chiffres(k),
            html.Div(className="section-gap", children=[filtres(k)]),
            html.Div(className="grid grid-main", children=[carte_graphique(k), carte_ventilation(k)]),
            html.Div(className="grid grid-2 section-gap", children=[carte_tableau(k), carte_meta(k)]),
        ])
    return layout


def _donnees(k, choix, mesure, periode):
    freq = _freq(k)
    sortie = []
    tracees = _series_tracees(k, choix)
    date_max = max(s["date"].max() for _, _, s in tracees)
    for nom, couleur, s in tracees:
        m = data.filtrer(data.mesurer(s, mesure, freq), periode, date_max)
        sortie.append((nom, couleur, m))
    return sortie


def enregistrer(k):
    freq = _freq(k)
    meta = data.SERIES[INDICATEURS[k]["series"][0]]
    dash.register_page(f"pages.ind_{k}", path=f"/{k}", name=meta["court"] if k != "ice" else "ICE",
                       title=f"Morocco Macro Intelligence — {meta['court'] if k != 'ice' else 'ICE'}",
                       layout=construire(k), order=1)

    @callback(Output(f"{k}-serie", "value"), Output(f"{k}-mesure", "value"),
              Input(f"{k}-reset", "n_clicks"), prevent_initial_call=True)
    def reinitialiser(n):
        if not n:
            raise dash.exceptions.PreventUpdate
        return "AGR", "ga"

    @callback(Output(f"{k}-graph", "figure"), Output(f"{k}-table", "children"), Output(f"{k}-note", "children"),
              Input(f"{k}-serie", "value"), Input(f"{k}-mesure", "value"), Input("periode-globale", "value"))
    def maj(choix, mesure, periode):
        unite = " %" if mesure != "indice" else ""
        fig = ui.figure_base(hauteur=330, unite_y=unite or None)
        series = _donnees(k, choix, mesure, periode)
        interp_vu = False
        for nom, couleur, m in series:
            a = ui.tracer_serie(fig, m, nom, couleur, freq, unite, legende_interp=not interp_vu)
            interp_vu = interp_vu or a
        if mesure != "indice":
            fig.add_hline(y=0, line_color=t.BORDER, line_width=1)
        nom, _, m = series[0]
        libelle = {"ga": "Sur un an", "vp": "Sur la période", "indice": "Indice"}[mesure]
        tables = [ui.tableau_serie(m, freq, unite, libelle=libelle)] if len(series) == 1 else [
            html.Div([html.Div(n, className="table-caption"),
                      ui.tableau_serie(mm, freq, unite, 8, libelle=libelle, cls="table-scroll-sm")])
            for n, _, mm in series]
        notes = []
        if mesure == "vp" and freq == "T":
            notes.append("Série non désaisonnalisée : la variation d'un trimestre à l'autre reflète "
                         "surtout la saisonnalité. Préférez la variation sur un an.")
        if interp_vu:
            notes.append("Pointillé : période sans bulletin collecté, interpolée (log-linéaire).")
        return fig, tables, " ".join(notes)

    @callback(Output(f"{k}-vent", "children"), Output(f"{k}-vent-periode", "children"),
              Input(f"{k}-vent-groupe", "value" if len(INDICATEURS[k]["groupes"]) > 1 else "data"))
    def maj_ventilation(groupe):
        dernier, lignes = data.ventilation(INDICATEURS[k]["comp"], groupe)
        if dernier is None:
            return ui.etat_vide("Pas de données", "Aucune composante disponible."), ""
        return ui.barres_horizontales(lignes), f"Variation sur un an, {t.periode_txt(dernier, freq)}."

    @callback(Output(f"{k}-dl", "data"), Output("toast", "children", allow_duplicate=True),
              Output("toast", "className", allow_duplicate=True),
              Input(f"{k}-csv", "n_clicks"), State(f"{k}-serie", "value"), State(f"{k}-mesure", "value"),
              prevent_initial_call=True)
    def csv(n, choix, mesure):
        if not n:
            raise dash.exceptions.PreventUpdate
        lignes = []
        for nom, _, m in _donnees(k, choix, mesure, "tout"):
            d = m.dropna(subset=["valeur"])
            lignes.append(pd.DataFrame({"serie": nom, "periode": [t.periode_txt(x, freq) for x in d["date"]],
                                        "date": d["date"].dt.date, "indice": d["indice"].round(3),
                                        data.MESURES[mesure]: d["valeur"].round(3),
                                        "interpole": d["interp"]}))
        df = pd.concat(lignes)
        fichier = f"morocco-macro_{k}_{mesure}.csv"
        return (dcc.send_data_frame(df.to_csv, fichier, index=False, encoding="utf-8-sig"),
                f"Export prêt : {fichier} ({len(df)} lignes)", f"toast show ok t{n % 2}")


for _k in INDICATEURS:
    enregistrer(_k)
