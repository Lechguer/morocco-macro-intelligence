from dash import Dash, html, dcc, page_container, page_registry, Input, Output
import dash

FONTS = (
    "https://fonts.googleapis.com/css2?"
    "family=Literata:opsz,wght@7..72,500;7..72,600"
    "&family=Public+Sans:wght@400;500;600;700&display=swap"
)

app = dash.Dash(__name__, use_pages=True, external_stylesheets=[FONTS],
           title="Moroccan Macro-Economic Intelligence Platform")
server = app.server


def header():
    """Header commun a toutes les pages : titre, navigation."""
    liens_navigation = [
        html.A(
            page["name"],
            href=page["path"],
            className="nav-link",
            id={"type": "nav-link", "path": page["path"]},
        )
        for page in page_registry.values()
    ]

    return html.Header([
        html.Div(className="header-top", children=[
            html.Div(className="brand", children=[
                # trois barres : production / consommation / production
                html.Div(className="brand-mark", children=[
                    html.Span(className="b1"), html.Span(className="b2"), html.Span(className="b3"),
                ]),
                html.Div(className="brand-text", children=[
                    html.Div("Moroccan Macro-Economic Intelligence", className="k2"),
                    html.Div("Prix à la consommation et à la production au Maroc", className="k1"),
                ]),
            ]),
            html.Nav(className="nav-tabs", children=liens_navigation),
        ]),
    ])


def footer():
    return html.Footer([
        html.Div("Moroccan Macro-Economic Intelligence Platform", className="f1"),
        html.Div(
            "Données : bulletins publics du Haut-Commissariat au Plan (IPC, IPPI, IPI, ICE). "
            "Projet de stage, non officiel et non affilié au HCP.",
            className="f2",
        ),
    ])


app.layout = html.Div([
    dcc.Location(id="url"),
    header(),
    html.Main(page_container),
    footer(),
])


@app.callback(
    Output({"type": "nav-link", "path": dash.ALL}, "className"),
    Input("url", "pathname"),
)
def marquer_onglet_actif(pathname):
    """Souligne l'onglet de la page affichee."""
    return [
        "nav-link active" if page["path"] == pathname else "nav-link"
        for page in page_registry.values()
    ]


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=8050,
        debug=False
    )
