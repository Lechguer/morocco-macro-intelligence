"""Composants d'interface reutilisables (cartes, filtres, tableaux, etats...)."""
from urllib.parse import quote

import dash
import pandas as pd
import plotly.graph_objects as go
from dash import dcc, html

from . import theme as t


# Textes internes des listes deroulantes Dash (anglais par defaut).
LIBELLES_LISTE = {"select_all": "Tout sélectionner", "deselect_all": "Tout désélectionner",
                  "selected_count": "{num_selected} sélectionnées", "search": "Rechercher",
                  "clear_search": "Effacer", "clear_selection": "Tout effacer",
                  "no_options_found": "Aucun résultat"}


def icone(nom, cls=""):
    """Icone monochrome (SVG Lucide, colore par currentColor via un masque CSS)."""
    return html.Span(className=f"ic {cls}".strip(), **{"aria-hidden": "true"},
                     style={"--ic": f"url({dash.get_asset_url(f'icons/{nom}.svg')})"})


def terme(texte, explication):
    """Terme economique avec infobulle accessible au clavier."""
    return html.Span(texte, className="term", tabIndex=0, title=explication,
                     **{"data-tip": explication})


def entete_page(titre, sous_titre=None, surtitre=None, droite=None):
    gauche = [html.Div(surtitre, className="eyebrow")] if surtitre else []
    gauche += [html.H1(titre)]
    if sous_titre:
        gauche.append(html.P(sous_titre, className="lede"))
    return html.Div([html.Div(gauche), droite] if droite else [html.Div(gauche)],
                    className="page-head")


def sparkline(valeurs, couleur, largeur=120, hauteur=32):
    """Mini-courbe en SVG inline (image data:), legere et nette."""
    v = [x for x in valeurs if x is not None and x == x]
    if len(v) < 2:
        return html.Div(className="spark spark-vide")
    lo, hi = min(v), max(v)
    ecart = (hi - lo) or 1
    pts = " ".join(f"{i / (len(v) - 1) * (largeur - 4) + 2:.1f},"
                   f"{hauteur - 3 - (x - lo) / ecart * (hauteur - 6):.1f}" for i, x in enumerate(v))
    dernier = pts.split(" ")[-1].split(",")
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {largeur} {hauteur}'>"
           f"<polyline fill='none' stroke='{couleur}' stroke-width='1.6' stroke-linejoin='round' "
           f"stroke-linecap='round' points='{pts}'/>"
           f"<circle cx='{dernier[0]}' cy='{dernier[1]}' r='2.4' fill='{couleur}'/></svg>")
    return html.Img(src="data:image/svg+xml;utf8," + quote(svg), className="spark", alt="")


def carte_kpi(code, nom, valeur, periode, href, spark=None, couleur=None, nom_icone="activity", info=None):
    """Carte d'indicateur compacte et cliquable : nom, valeur, periode, sparkline (zone dediee).

    Les details (definition, base de l'indice) passent dans l'infobulle `info`."""
    c = couleur or t.NAVY
    return html.A(href=href, className="kpi", title=info, children=[
        html.Div(className="kpi-head", children=[
            html.Span(icone(nom_icone), className="kpi-ic", style={"color": c, "background": c + "14"}),
            html.Span(code, className="kpi-code"),
            html.Span(nom, className="kpi-name"),
        ]),
        html.Div(className="kpi-body", children=[
            html.Div(valeur, className="kpi-value num"),
            html.Div(spark, className="kpi-spark"),
        ]),
        html.Div(periode, className="kpi-period"),
    ])


def carte(titre=None, sous_titre=None, enfants=None, actions=None, cls="", id=None):
    tete = []
    if titre or actions:
        tete = [html.Div(className="card-head", children=[
            html.Div([html.H2(titre, className="card-title"),
                      html.P(sous_titre, className="card-sub") if sous_titre else None]),
            html.Div(actions, className="card-actions") if actions else None,
        ])]
    props = {"id": id} if id else {}
    return html.Section(tete + (enfants if isinstance(enfants, list) else [enfants]),
                        className=f"card {cls}".strip(), **props)


def barre_filtres(enfants, cls=""):
    return html.Div(enfants, className=f"filter-bar {cls}".strip(), role="group")


def champ(label, controle):
    return html.Label([html.Span(label, className="field-label"), controle], className="field")


def segmente(id, options, valeur, aria=None):
    return dcc.RadioItems(id=id, options=options, value=valeur, className="seg",
                          inputClassName="seg-input", labelClassName="seg-label", inline=True,
                          persistence=True, persistence_type="session")


def bouton(texte, id, nom_icone=None, cls="btn", **props):
    contenu = [icone(nom_icone), html.Span(texte)] if nom_icone else [texte]
    return html.Button(contenu, id=id, className=cls, n_clicks=0, type="button", **props)


def statut(etat, texte):
    """etat : ok | warn | err | neutre."""
    contenu = texte if isinstance(texte, list) else [texte]
    return html.Span([html.Span(className=f"dot dot-{etat}")] + contenu, className="status")


def etat_vide(titre, texte, nom_icone="database"):
    return html.Div(className="empty", children=[
        icone(nom_icone, "empty-ic"), html.H3(titre), html.P(texte)])


def base_absente():
    return etat_vide(
        "Aucune donnée pour l'instant",
        "La base data/hcp.duckdb est introuvable. Lancez le scraping puis `dbt build` "
        "(ou `docker compose up`) pour la remplir.")


def metadonnees(items):
    """Liste de paires (libelle, valeur) : source, frequence, unite, base..."""
    return html.Dl([x for k, v in items for x in (html.Dt(k), html.Dd(v))], className="meta")


def tableau(df, colonnes, max_lignes=None, cls=""):
    """colonnes : liste de (champ, libelle, format) ; format = fonction ou None."""
    lignes = df if max_lignes is None else df.head(max_lignes)
    entete = html.Thead(html.Tr([html.Th(lib, className="num" if f else None) for _, lib, f in colonnes]))
    corps = html.Tbody([
        html.Tr([html.Td(f(r[c]) if f else r[c], className="num" if f else None) for c, _, f in colonnes])
        for _, r in lignes.iterrows()])
    return html.Div(html.Table([entete, corps], className="table"), className=f"table-wrap {cls}".strip())


def chargement(enfants):
    """Squelette affiche pendant le calcul d'une zone."""
    return dcc.Loading(enfants, custom_spinner=html.Div(className="skeleton"), delay_show=180,
                       overlay_style={"visibility": "visible", "opacity": 0.4})


def barres_horizontales(lignes, unite=" %", bornes=None, courts=None):
    """Classement : nom, barre, valeur alignee. lignes = [(nom, valeur)].

    Echelle commune a toutes les lignes (bornes = (min, max) pour la partager avec un classement plus
    long) ; le zero n'est au milieu que s'il y a des valeurs negatives, sinon la barre prend toute la largeur.
    courts : libelles abreges pour l'affichage, le nom complet reste dans l'infobulle."""
    if not lignes:
        return etat_vide("Pas de données", "Aucune composante disponible pour cette période.")
    vals = [v for _, v in lignes]
    lo, hi = bornes or (min(vals), max(vals))
    lo, hi = min(lo, 0), max(hi, 0)
    etendue = (hi - lo) or 1
    zero = -lo / etendue * 100
    items = []
    for nom, v in lignes:
        largeur = abs(v) / etendue * 100
        gauche = zero if v >= 0 else zero - largeur
        items.append(html.Li([
            html.Span((courts or {}).get(nom, nom), className="hb-name", title=nom),
            html.Span(html.Span(className=f"hb-bar {'pos' if v >= 0 else 'neg'}",
                                style={"left": f"{gauche:.1f}%", "width": f"{largeur:.1f}%"}),
                      className="hb-track", style={"--zero": f"{zero:.1f}%"}),
            html.Span(t.nombre(v, 1, signe=True) + unite.replace(" ", " "), className="hb-val num"),
        ]))
    return html.Ul(items, className="hbars")


# ---- Graphiques ----------------------------------------------------------------
def tracer_serie(fig, df, nom, couleur, freq, unite="", legende_interp=True, marqueurs=None):
    """Ligne continue pour les valeurs observees, pointillee pour les valeurs interpolees.

    df : colonnes date, valeur, interp (voir data.mesurer)."""
    df = df.dropna(subset=["valeur"])
    if df.empty:
        return False
    etiquette = [t.periode_txt(d, freq) for d in df["date"]]
    obs = df["valeur"].where(~df["interp"])
    # segment pointille : points interpoles + leurs voisins observes pour relier la ligne
    autour = df["interp"] | df["interp"].shift(1, fill_value=False) | df["interp"].shift(-1, fill_value=False)
    pointille = df["valeur"].where(autour)
    mode = "lines+markers" if (marqueurs if marqueurs is not None else freq == "T") else "lines"
    # Titre du survol unifie : le mois, ou le trimestre si le graphique n'a que des series trimestrielles.
    meta = dict(fig.layout.meta or {})
    if freq == "M":
        meta["mensuel"] = True
        fig.update_xaxes(unifiedhovertitle_text="%{x|%B %Y}")
    elif not meta.get("mensuel"):
        fig.update_xaxes(unifiedhovertitle_text="T%{x|%q} %{x|%Y}")
    fig.update_layout(meta=meta)
    # une serie trimestrielle sur un graphique mensuel rappelle sa periode dans sa ligne
    quand = " · %{customdata[0]}" if freq == "T" and meta.get("mensuel") else ""
    fig.add_trace(go.Scatter(
        x=df["date"], y=obs, name=nom, mode=mode, connectgaps=False, legendgroup=nom,
        line=dict(color=couleur, width=1.8), marker=dict(size=4, color=couleur), hoverinfo="skip"))
    if df["interp"].any():
        fig.add_trace(go.Scatter(
            x=df["date"], y=pointille, name="Valeur interpolée", mode="lines", legendgroup="interp",
            showlegend=legende_interp, line=dict(color=couleur, width=1.5, dash="dot"),
            connectgaps=False, hoverinfo="skip"))
    # Survol : une seule source par serie (toutes les periodes), sinon le survol unifie affiche
    # le point observe voisin quand le mois survole est interpole. Mode lignes invisibles :
    # pas de marge ajoutee aux axes.
    statut = ["  <i>(interpolé)</i>" if i else "" for i in df["interp"]]
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["valeur"], name=nom, mode="lines", showlegend=False, legendgroup=nom,
        line=dict(width=0, color="rgba(0,0,0,0)"), customdata=list(zip(etiquette, statut)),
        hovertemplate=(f"<span style='color:{couleur}'>━</span> {nom}{quand} : "
                       f"<b>%{{y:,.1f}}{unite}</b>%{{customdata[1]}}<extra></extra>")))
    return bool(df["interp"].any())


def figure_base(hauteur=320, unite_y=None):
    fig = go.Figure()
    fig.update_layout(height=hauteur, separators=", ", yaxis=dict(ticksuffix=unite_y or ""),
                      legend=dict(groupclick="toggleitem"))
    return fig


def tableau_serie(df, freq, unite_valeur="", max_lignes=24, libelle="Valeur", cls="table-scroll"):
    d = df.dropna(subset=["valeur"]).sort_values("date", ascending=False).copy()
    d["periode"] = [t.periode_txt(x, freq) for x in d["date"]]
    d["statut_txt"] = [("Interpolé" if i else ("Bulletin annuel" if s == "annuel" else "Observé"))
                       for i, s in zip(d["interp"], d.get("statut", pd.Series("observé", index=d.index)))]
    colonnes = [("periode", "Période", None), ("indice", "Indice", lambda x: t.nombre(x, 1))]
    if libelle != "Indice":
        colonnes.append(("valeur", libelle, lambda x: t.nombre(x, 2) + unite_valeur))
    colonnes.append(("statut_txt", "Statut", None))
    return tableau(d, colonnes, max_lignes=max_lignes, cls=cls)
