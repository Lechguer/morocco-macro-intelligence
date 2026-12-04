"""Morocco Macro Intelligence : point d'entree de l'application Dash."""
from datetime import datetime

import dash
from dash import ALL, Dash, Input, Output, State, dcc, html, page_container

from components import theme as t  # enregistre le theme Plotly "mmi"
from components.export import donnees_page
from components.layout import GROUPES, LIENS, SOUS_LIENS, entree_active, header, sidebar

FONTS = "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap"

app = Dash(__name__, use_pages=True, external_stylesheets=[FONTS],
           title=t.MARQUE,
           suppress_callback_exceptions=True)
server = app.server


def layout():
    # fonction : le header relit la date de derniere ingestion a chaque chargement
    return html.Div(id="shell", className="shell", children=[
        dcc.Location(id="url", refresh="callback-nav"),
        dcc.Store(id="sidebar-etat", storage_type="local", data=False),
        dcc.Store(id="nav-mobile"),
        html.A("Aller au contenu", href="#contenu", className="skip-link"),
        sidebar(),
        html.Div(className="nav-backdrop", id="nav-backdrop", n_clicks=0),
        html.Div(className="main", children=[
            header(),
            html.Main(page_container, id="contenu", className="content", tabIndex=-1),
        ]),
        html.Div(id="toast", className="toast", role="status", **{"aria-live": "polite"}),
    ])


app.layout = layout

# Sidebar : reduite/ouverte sur desktop (etat memorise), panneau coulissant sur mobile.
app.clientside_callback(
    """
    function(n, reduit) {
        const ctx = window.dash_clientside.callback_context;
        const shell = document.getElementById('shell');
        let r = !!reduit;
        if (ctx.triggered.length && ctx.triggered[0].prop_id === 'sidebar-toggle.n_clicks') {
            if (window.innerWidth < 900) {
                shell.classList.toggle('nav-open');
                return window.dash_clientside.no_update;
            }
            r = !r;
        }
        shell.classList.toggle('collapsed', r);
        return r;
    }
    """,
    Output("sidebar-etat", "data"),
    Input("sidebar-toggle", "n_clicks"),
    State("sidebar-etat", "data"),
)

# Fermer le panneau mobile apres un changement de page ou un clic sur le fond.
app.clientside_callback(
    "function(p, n){ const s=document.getElementById('shell'); if(s){s.classList.remove('nav-open');} return null; }",
    Output("nav-mobile", "data"),
    Input("url", "pathname"),
    Input("nav-backdrop", "n_clicks"),
)


@app.callback(
    Output({"type": "nav", "path": ALL}, "className"),
    Output({"type": "navgrp", "id": ALL}, "open"),
    Output({"type": "navgrp", "id": ALL}, "className"),
    Input("url", "pathname"),
)
def navigation(pathname):
    actif, groupe = entree_active(pathname or "/")
    liens = [("nav-link nav-sub" if c in SOUS_LIENS else "nav-link") + (" active" if c == actif else "")
             for c in LIENS]
    ouverts = [g == groupe for g in GROUPES]
    classes = ["nav-group has-active" if g == groupe else "nav-group" for g in GROUPES]
    return liens, ouverts, classes


# Recherche du header : choisir un resultat ouvre la page, puis le champ se vide.
@app.callback(
    Output("url", "pathname"),
    Output("recherche", "value"),
    Input("recherche", "value"),
    prevent_initial_call=True,
)
def rechercher(chemin):
    if not chemin:
        raise dash.exceptions.PreventUpdate
    return chemin, None


@app.callback(
    Output("export-download", "data"),
    Output("toast", "children"),
    Output("toast", "className"),
    Input("export-btn", "n_clicks"),
    State("url", "pathname"),
    State("periode-globale", "value"),
    prevent_initial_call=True,
)
def exporter(n, pathname, periode):
    if not n:
        raise dash.exceptions.PreventUpdate
    try:
        df, nom = donnees_page(pathname, periode)
    except Exception:  # base absente ou lecture impossible
        df, nom = None, None
    if df is None or df.empty:
        return dash.no_update, "Rien à exporter : aucune donnée disponible sur cette page.", \
            f"toast show warn t{n % 2}"
    fichier = f"morocco-macro_{nom}_{datetime.now():%Y%m%d}.csv"
    return (dcc.send_data_frame(df.to_csv, fichier, index=False, encoding="utf-8-sig"),
            f"Export prêt : {fichier} ({len(df)} lignes)", f"toast show ok t{n % 2}")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8050, debug=False)
