"""Calculs d'etudes partages entre pages (test de Granger trimestriel)."""
import contextlib
import io

import pandas as pd
from statsmodels.tsa.stattools import grangercausalitytests

from . import data, theme as t

MIN_OBS = 8   # en dessous, pas de test
MAX_LAG = 4   # decalage maximal teste, en trimestres
INDICATEURS = {
    "IPPI": {"col": "indice_ippi", "couleur": t.COULEURS["IPPI"], "nom": "Prix à la production"},
    "IPI": {"col": "indice_ipi", "couleur": t.COULEURS["IPI"], "nom": "Production industrielle"},
    "ICE": {"col": "indice_ice", "couleur": t.COULEURS["ICE_EXP"], "nom": "Prix à l'export"},
}


def tableau_trimestriel():
    df = data.trimestriel()
    df["date"] = [pd.Timestamp(year=int(a), month=3 * int(q) - 2, day=1) for a, q in zip(df["annee"], df["trimestre"])]
    for col in ["indice_ipc", "indice_ippi", "indice_ipi", "indice_ice"]:
        df[col] = df[col].astype(float)
        df[f"var_{col}"] = df[col].pct_change(fill_method=None) * 100
    return df


def granger(df, annee_min, annee_max):
    sous = df[(df["annee"] >= annee_min) & (df["annee"] <= annee_max)]
    resultats = []
    for nom, info in INDICATEURS.items():
        paire = sous[["var_indice_ipc", f"var_{info['col']}"]].dropna()
        r = {"indicateur": nom, "n_obs": len(paire), "lag": None, "p": None}
        if len(paire) >= MIN_OBS:
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    tests = grangercausalitytests(paire, maxlag=max(1, min(MAX_LAG, len(paire) // 3)))
                lag, p = min(((k, v[0]["ssr_ftest"][1]) for k, v in tests.items()), key=lambda x: x[1])
                r.update(lag=lag, p=float(p))
            except Exception:
                pass
        resultats.append(r)
    return sorted(resultats, key=lambda r: (r["p"] is None, r["p"] or 1))
