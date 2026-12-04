"""Recalcule l'analyse IPPI -> IPC et ecrit web/assets/donnees_causalite.json.

Usage (apres `dbt build`) :  python analysis/causalite.py

Series mensuelles d'avril 2020 (nouvelle base IPC) au dernier mois commun :
  - IPC  : raw.int_ipc_mensuel ; les decembres viennent du bulletin annuel
           ("Annee-XXXX", ligne du tableau mensuel) ; les mois restants
           manquants sont interpoles lineairement sur le log de l'indice.
  - IPPI : raw.int_ippi_mensuel.
Tests :
  - correlation entre variations IPC(t) et IPPI(t-k), k = 0..12 ;
  - Granger sur les variations mensuelles, retards 1..12 ;
  - Toda-Yamamoto sur les niveaux (log) : VAR(p + d_max), p choisi par AIC,
    test de Wald sur les p premiers retards de la variable causale ;
    robustesse : meme test pour p = 1..12.
"""
import contextlib
import io
import json
import warnings
from datetime import datetime
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.api import VAR
from statsmodels.tsa.stattools import grangercausalitytests

warnings.filterwarnings("ignore")

RACINE = Path(__file__).resolve().parent.parent
BASE = RACINE / "data" / "hcp.duckdb"
SORTIE = RACINE / "web" / "assets" / "donnees_causalite.json"
DEBUT = pd.Timestamp("2020-04-01")
RETARDS = range(1, 13)
D_MAX = 2


def charger():
    con = duckdb.connect(str(BASE), read_only=True)
    ipc = con.sql("select mois, indice_ipc from raw.int_ipc_mensuel").df()
    decembres = con.sql("""
        select make_date(cast(split_part(periode, '-', 2) as integer), 12, 1) as mois,
               max(try_cast(replace(indice, ',', '.') as double)) as indice_ipc
        from raw.raw_ipc
        where lower(trim(division)) = 'ensemble' and periode like 'Ann%'
          and nullif(trim(indice_moyen_5_mois), '') is null
        group by 1
    """).df()
    ippi = con.sql("select mois, cast(indice_ippi as double) as indice_ippi "
                   "from raw.int_ippi_mensuel").df()
    con.close()
    for d in (ipc, decembres, ippi):
        d["mois"] = pd.to_datetime(d["mois"])
    return ipc.set_index("mois")["indice_ipc"], decembres, ippi.set_index("mois")["indice_ippi"]


def series():
    ipc, decembres, ippi = charger()
    fin = min(ipc.index.max(), ippi.index.max())
    mois = pd.date_range(DEBUT, fin, freq="MS")
    ipc = ipc.reindex(mois)
    dec = decembres.set_index("mois")["indice_ipc"].reindex(mois)
    n_dec = int((ipc.isna() & dec.notna()).sum())
    ipc = ipc.fillna(dec)
    n_interp = int(ipc.isna().sum())
    ipc = np.exp(np.log(ipc).interpolate(limit_direction="both"))
    ippi = ippi.reindex(mois).interpolate(limit_direction="both")
    return pd.DataFrame({"ipc": ipc, "ippi": ippi}), n_dec, n_interp


def wald_ty(niveaux, cause, effet, p):
    """p-valeur du test de Wald Toda-Yamamoto : `cause` -> `effet`."""
    res = VAR(niveaux[[effet, cause]]).fit(p + D_MAX, trend="c")
    noms = [f"L{i}.{cause}" for i in range(1, p + 1)]
    coefs = res.params[effet]
    idx = [list(coefs.index).index(n) for n in noms]
    b = coefs.values[idx]
    k = len(coefs)
    j = list(res.names).index(effet)
    cov = res.cov_params().values[j * k:(j + 1) * k, j * k:(j + 1) * k][np.ix_(idx, idx)]
    w = float(b @ np.linalg.solve(cov, b))
    return round(float(stats.chi2.sf(w, p)), 4)


def main():
    df, n_dec, n_interp = series()
    niveaux = np.log(df)
    # variations mensuelles en % : series stationnaires (une differenciation),
    # sans deuxieme differenciation qui effacerait le signal d'inflation
    var = niveaux.diff().dropna() * 100

    correlations = {str(k): round(float(var["ipc"].corr(var["ippi"].shift(k))), 3) for k in range(13)}

    with contextlib.redirect_stdout(io.StringIO()):  # le test imprime ses tableaux
        gr = grangercausalitytests(var[["ipc", "ippi"]], maxlag=max(RETARDS))
    granger = {str(k): round(float(gr[k][0]["ssr_ftest"][1]), 4) for k in RETARDS}

    p_aic = max(1, int(VAR(niveaux).select_order(maxlags=max(RETARDS)).aic))
    ty = {
        "p_aic": p_aic,
        "d_max": D_MAX,
        "ippi_vers_ipc": wald_ty(niveaux, "ippi", "ipc", p_aic),
        "ipc_vers_ippi": wald_ty(niveaux, "ipc", "ippi", p_aic),
    }
    robustesse = {str(p): wald_ty(niveaux, "ippi", "ipc", p) for p in RETARDS}

    part_sig = sum(x < 0.05 for x in robustesse.values()) / len(robustesse)
    if ty["ippi_vers_ipc"] < 0.05 and part_sig >= 0.75:
        verdict = "averee"
    elif ty["ippi_vers_ipc"] < 0.05 or part_sig > 0 or min(granger.values()) < 0.05:
        verdict = "faible_non_robuste"
    else:
        verdict = "non_demontree"

    resultat = {
        "date_calcul": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "periode": {
            "debut": df.index[0].strftime("%m/%Y"),
            "fin": df.index[-1].strftime("%m/%Y"),
            "n_mois": len(df),
        },
        "n_decembres_recuperes": n_dec,
        "n_mois_interpoles": n_interp,
        "ordre_differenciation_granger": 1,
        "correlations": correlations,
        "granger": granger,
        "toda_yamamoto": ty,
        "ty_robustesse": robustesse,
        "verdict": verdict,
    }
    SORTIE.write_text(json.dumps(resultat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(resultat, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
