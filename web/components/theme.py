"""Design tokens cote Python : couleurs des series, theme Plotly, formats francais.

Les memes valeurs existent en CSS dans assets/01-tokens.css : les garder alignees.
"""
import plotly.graph_objects as go
import plotly.io as pio

VERSION = "0.2.0"
MARQUE = "Morocco Macro Intelligence"
BASELINE = "Understanding Morocco through data"

NAVY = "#0F1B2D"
ACCENT = "#C1272D"
TEXT = "#0F1B2D"
TEXT_2 = "#64748B"
MUTED = "#94A3B8"
BORDER = "#E2E8F0"
GRID = "#EEF2F6"
SURFACE = "#FFFFFF"
SUCCESS = "#15803D"
ERROR = "#DC2626"
WARNING = "#D97706"

# Une couleur fixe par serie, sur tout le site (contraste >= 3:1 sur blanc).
COULEURS = {
    "IPC": "#C1272D",
    "IPPI": "#1F4E79",
    "IPI": "#B7791F",
    "ICE_EXP": "#0E7C86",
    "ICE_IMP": "#6B4E9B",
}
# Palette pour les composantes (villes, branches...) dans l'explorateur.
PALETTE = ["#C1272D", "#1F4E79", "#B7791F", "#0E7C86", "#6B4E9B",
           "#475569", "#2F855A", "#B0476B", "#3B82B6", "#8C6D1F"]

FONT = "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif"

pio.templates["mmi"] = go.layout.Template(layout=go.Layout(
    font=dict(family=FONT, size=12, color=TEXT_2),
    colorway=PALETTE,
    paper_bgcolor=SURFACE,
    plot_bgcolor=SURFACE,
    margin=dict(l=4, r=12, t=6, b=4),
    hovermode="x unified",
    hoverlabel=dict(bgcolor=SURFACE, bordercolor=BORDER, align="left",
                    font=dict(family=FONT, size=12.5, color=TEXT)),
    legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0,
                font=dict(size=12, color=TEXT_2), bgcolor="rgba(0,0,0,0)", itemwidth=36),
    xaxis=dict(showgrid=False, linecolor=BORDER, ticks="outside", tickcolor=BORDER,
               ticklen=4, zeroline=False, title=None, automargin=True,
               unifiedhovertitle=dict(text="%{x|%B %Y}")),  # titre de survol en francais
    yaxis=dict(gridcolor=GRID, gridwidth=1, zeroline=False, linecolor="rgba(0,0,0,0)",
               ticks="", title=None, automargin=True),
    bargap=0.35,
))
pio.templates.default = "mmi"

# Barre d'outils Plotly : seulement l'export PNG (fonction reelle, utile).
def config_graphique(nom_fichier="morocco-macro"):
    return {
        "displaylogo": False,
        "locale": "fr",  # enregistree dans assets/plotly-fr.js
        "modeBarButtonsToRemove": ["zoom2d", "pan2d", "select2d", "lasso2d", "zoomIn2d",
                                   "zoomOut2d", "autoScale2d", "resetScale2d",
                                   "hoverClosestCartesian", "hoverCompareCartesian",
                                   "toggleSpikelines"],
        "toImageButtonOptions": {"format": "png", "filename": nom_fichier, "scale": 2},
    }


CONFIG_STATIQUE = {"displayModeBar": False}

MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_COURT = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.",
              "août", "sept.", "oct.", "nov.", "déc."]


def nombre(x, dec=1, signe=False):
    """1234.5 -> '1 234,5' ; signe=True -> '+1,2' / '−1,2'."""
    if x is None or x != x:
        return "—"
    t = f"{x:+,.{dec}f}" if signe else f"{x:,.{dec}f}"
    return t.replace(",", " ").replace(".", ",").replace("-", "−")


def pct(x, dec=1, signe=False):
    return "—" if x is None or x != x else nombre(x, dec, signe) + " %"


def periode_txt(d, freq):
    """Libelle d'une periode : 'octobre 2026' ou 'T2 2026'."""
    if d is None:
        return "—"
    if freq == "T":
        return f"T{(d.month - 1) // 3 + 1} {d.year}"
    return f"{MOIS_FR[d.month - 1]} {d.year}"


def date_fr(d):
    return f"{d.day:02d}/{d.month:02d}/{d.year}" if d is not None else "—"
