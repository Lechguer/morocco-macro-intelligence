"""Analyses economiques : les etudes du projet, resumees par leur conclusion."""
import dash
from dash import html, register_page

from components import data, ui, theme as t
from components.etudes import granger, tableau_trimestriel

register_page(__name__, path="/analyses", name="Analyses économiques",
              title="Morocco Macro Intelligence — Analyses économiques", order=3)


def etude(question, reponse, badge, ton, periode, methode, liens, image):
    # illustration decorative choisie selon le sujet de l'etude
    return html.Section(className="card card-study", children=[
        html.Img(src=dash.get_asset_url(f"images/{image}"), className="study-img", alt=""),
        html.Div(className="study", children=[
        html.Div([html.Span(badge, className=f"badge badge-{ton}")]),
        html.Div(question, className="q muted", style={"fontWeight": 500, "fontSize": "13px"}),
        html.Div(reponse, className="a"),
        html.Div([html.Span([ui.icone("calendar"), periode], className="lg"),
                  html.Span([ui.icone("activity"), methode], className="lg")], className="study-meta"),
        html.Div([html.A([texte, ui.icone("arrow-right")], href=href, className="link") for texte, href in liens],
                 className="foot"),
    ])])


def etudes():
    cartes = []
    caus = data.causalite()
    if caus:
        p = caus["periode"]
        rob = sum(v < 0.05 for v in caus["ty_robustesse"].values())
        cartes.append(etude(
            "Les prix à la production précèdent-ils les prix à la consommation ?",
            "Non démontré. La corrélation reste faible à tous les décalages, et les tests ne sont "
            f"significatifs que pour {rob} réglages sur 12, sans régularité.",
            "Non concluant" if caus["verdict"] != "averee" else "Démontré",
            "warn" if caus["verdict"] != "averee" else "ok",
            f"{p['debut']} – {p['fin']} · {p['n_mois']} mois", "Corrélations, Granger, Toda-Yamamoto",
            [("Lire l'étude", "/lag")], "automotive-industry.webp"))
    df = tableau_trimestriel()
    amin, amax = int(df["annee"].min()), int(df["annee"].max())
    res = granger(df, amin, amax)
    sig = [r for r in res if r["p"] is not None and r["p"] < 0.05]
    if sig:
        r = sig[0]
        reponse = (f"{r['indicateur']} est le seul signal significatif (p = {t.nombre(r['p'], 3)}, décalage de "
                   f"{r['lag']} trimestre{'s' if r['lag'] > 1 else ''}), sur peu d'observations : à confirmer."
                   if len(sig) == 1 else
                   f"{', '.join(x['indicateur'] for x in sig)} donnent un signal significatif, sur peu d'observations.")
        badge, ton = "Signal fragile", "warn"
    else:
        reponse, badge, ton = "Aucun indicateur ne précède nettement l'IPC.", "Non concluant", "warn"
    cartes.append(etude("Quels indicateurs précèdent l'IPC d'un trimestre à l'autre ?", reponse, badge, ton,
                        f"{amin} – {amax} · trimestriel", "Test de Granger, 1 à 4 trimestres",
                        [("Lire l'étude", "/causalite")], "economic-analysis-illustration.webp"))
    dernier, villes = data.ventilation("IPC", "Villes")
    if villes:
        (haut, vh), (bas, vb) = villes[0], villes[-1]
        cartes.append(etude(
            "L'inflation est-elle la même partout au Maroc ?",
            f"Non : sur un an, les prix ont augmenté de {t.pct(vh)} à {haut} contre {t.pct(vb)} à {bas}, "
            f"soit un écart de {t.nombre(vh - vb)} points entre les {len(villes)} villes suivies.",
            "Observé", "neutre", t.periode_txt(dernier, "M"), "Variation sur un an de l'IPC par ville",
            [("Voir l'IPC par ville", "/ipc")], "casablanca-business.webp"))
    dernier, cats = data.ventilation("IPC", "Catégories de produits")
    if cats:
        (haut, vh), (bas, vb) = cats[0], cats[-1]
        cartes.append(etude(
            "Quels produits font monter les prix ?",
            f"{haut} ({t.pct(vh, signe=True)} sur un an) mène la hausse ; {bas} ferme la marche "
            f"({t.pct(vb, signe=True)}).",
            "Observé", "neutre", t.periode_txt(dernier, "M"), "Variation sur un an des 12 divisions de l'IPC",
            [("Voir l'IPC par catégorie", "/ipc")], "market-prices.webp"))
    return cartes


def layout():
    if not data.disponible():
        return html.Div([ui.entete_page("Analyses économiques"), ui.base_absente()])
    return html.Div([
        ui.entete_page("Analyses économiques",
                       "Les questions étudiées et leur réponse en une phrase. Chaque étude détaille ensuite "
                       "ses graphiques, ses tests et ses limites.", "Analyses économiques"),
        html.Div(etudes(), className="grid grid-2"),
        html.Div([ui.icone("info"), html.Span(
            "Les conclusions sont produites par des règles explicites à partir des résultats calculés ; "
            "aucune n'est rédigée automatiquement par une IA. Corrélation, causalité statistique et causalité "
            "économique sont distinguées dans chaque étude.")], className="callout callout-info section-gap"),
    ])
