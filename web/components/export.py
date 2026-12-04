"""Bouton Exporter du header : le jeu de donnees de reference de chaque page (CSV)."""
import pandas as pd

from . import data


def _series(codes, periode):
    lignes = []
    for code in codes:
        meta = data.SERIES[code]
        s = data.serie(code)
        ga = data.mesurer(s, "ga", meta["freq"])
        vp = data.mesurer(s, "vp", meta["freq"])
        d = pd.DataFrame({
            "serie": meta["court"], "date": s["date"].dt.date, "indice": s["indice"].round(3),
            "variation_periode_pct": vp["valeur"].round(3), "variation_un_an_pct": ga["valeur"].round(3),
            "statut": s["statut"], "frequence": "mensuelle" if meta["freq"] == "M" else "trimestrielle",
            "base": meta["base"],
        })
        lignes.append(data.filtrer(d.assign(date=pd.to_datetime(d["date"])), periode))
    out = pd.concat(lignes)
    out["date"] = out["date"].dt.date
    return out


def _composantes(indic, periode):
    c = data.composantes(indic)
    c = data.filtrer(c, periode)
    c["date"] = c["date"].dt.date
    return c[["date", "groupe", "nom", "indice"]]


def donnees_page(pathname, periode):
    p = pathname or "/"
    if p in ("/", "/explorer"):
        return _series(list(data.SERIES), periode), "series-principales"
    if p == "/ipc":
        return pd.concat([_series(["IPC"], periode),
                          _composantes("IPC", periode).assign(serie="IPC")]), "ipc"
    if p == "/ippi":
        return pd.concat([_series(["IPPI"], periode),
                          _composantes("IPPI", periode).assign(serie="IPPI")]), "ippi"
    if p == "/ipi":
        return pd.concat([_series(["IPI"], periode),
                          _composantes("IPI", periode).assign(serie="IPI")]), "ipi"
    if p == "/ice":
        return pd.concat([_series(["ICE_EXP", "ICE_IMP"], periode),
                          _composantes("ICE", periode).assign(serie="ICE")]), "ice"
    if p in ("/lag", "/analyses"):
        return _series(["IPC", "IPPI"], periode), "ipc-ippi"
    if p == "/causalite":
        return _series(list(data.SERIES), periode), "series-causalite"
    if p in ("/qualite", "/pipeline", "/methodologie"):
        m = data.manifeste().sort_values("date_ingestion", ascending=False)
        return m, "manifeste-ingestion"
    return None, None
