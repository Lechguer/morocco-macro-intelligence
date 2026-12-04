"""Acces aux donnees pour toutes les pages : une seule lecture de DuckDB, en cache.

Le cache est indexe sur la date de modification de data/hcp.duckdb : apres un
nouveau `dbt build`, la page suivante relit la base sans redemarrer le serveur.
Rien n'est invente ici : les valeurs manquantes restent identifiees (statut
"interpole") et les pages les affichent comme telles.
"""
import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
DB_PATH = RACINE / "data" / "hcp.duckdb"
RUN_RESULTS = RACINE / "dbt" / "hcp" / "target" / "run_results.json"
CAUSALITE = RACINE / "web" / "assets" / "donnees_causalite.json"

HCP = "https://www.hcp.ma"


class DonneesIndisponibles(Exception):
    """La base n'existe pas encore ou ne peut pas etre lue."""


# ---- Catalogue des series principales ----------------------------------------
SERIES = {
    "IPC": {
        "court": "IPC", "page": "/ipc", "freq": "M", "icone": "shopping-cart",
        "nom": "Prix à la consommation",
        "titre": "Indice des prix à la consommation (IPC)",
        "definition": "Mesure l'évolution des prix des biens et services achetés par les ménages. "
                      "Sa variation sur un an est le taux d'inflation.",
        "unite": "Indice", "base": "2017 = 100",
        "perimetre": "National (ensemble des 18 villes suivies)",
        "source": f"{HCP}/Actualite-Indices-des-prix-a-la-consommation-IPC_r349.html",
        "limites": [
            "Le bulletin de décembre est publié comme bulletin annuel : l'indice de décembre est "
            "repris de ce bulletin (décembre 2020 n'est pas disponible).",
            "Les mois sans bulletin collecté sont interpolés (log-linéaire) et affichés en pointillé.",
        ],
    },
    "IPPI": {
        "court": "IPPI", "page": "/ippi", "freq": "M", "icone": "factory",
        "nom": "Prix à la production",
        "titre": "Indice des prix à la production industrielle, énergétique et minière (IPPIEM)",
        "definition": "Mesure l'évolution des prix de vente des produits industriels à la sortie "
                      "des usines, hors taxes. Un signal en amont des prix à la consommation.",
        "unite": "Indice", "base": "2018 = 100",
        "perimetre": "Section C : industries manufacturières hors raffinage de pétrole",
        "source": f"{HCP}/Actualite-Indices-des-prix-a-la-production-industrielle-IPPI_r354.html",
        "limites": [
            "L'indice affiché est celui des industries manufacturières hors raffinage (section C), "
            "l'agrégat principal publié par le HCP.",
            "Les valeurs les plus récentes peuvent être provisoires et révisées le mois suivant.",
        ],
    },
    "IPI": {
        "court": "IPI", "page": "/ipi", "freq": "T", "icone": "gauge",
        "nom": "Production industrielle",
        "titre": "Indice de la production industrielle, énergétique et minière (IPIEM)",
        "definition": "Mesure l'évolution des volumes produits par l'industrie, l'énergie et les mines, "
                      "trimestre par trimestre.",
        "unite": "Indice", "base": "non précisée dans les données collectées",
        "perimetre": "Moyenne non pondérée des branches publiées",
        "source": f"{HCP}/Actualite-Indices-de-la-production-industrielle-IPI_r625.html",
        "limites": [
            "Le niveau agrégé est la moyenne simple des indices de branche : les pondérations "
            "officielles ne sont pas publiées dans les bulletins collectés.",
            "Série forte saisonnalité (pic au 4e trimestre) : comparer un trimestre au même "
            "trimestre de l'année précédente.",
            "Historique collecté à partir du 2e trimestre 2022.",
        ],
    },
    "ICE_EXP": {
        "court": "ICE export", "page": "/ice", "freq": "T", "icone": "ship",
        "nom": "Commerce extérieur — export",
        "titre": "Indice du commerce extérieur (ICE) — valeurs unitaires à l'exportation",
        "definition": "Mesure l'évolution du prix moyen (valeur unitaire) des marchandises exportées.",
        "unite": "Indice", "base": "2019 = 100",
        "perimetre": "Indice global des exportations",
        "source": f"{HCP}/Indices-du-commerce-exterieur-ICE_r358.html",
        "limites": ["Une valeur unitaire reflète à la fois les prix et la composition des échanges."],
    },
    "ICE_IMP": {
        "court": "ICE import", "page": "/ice", "freq": "T", "icone": "ship",
        "nom": "Commerce extérieur — import",
        "titre": "Indice du commerce extérieur (ICE) — valeurs unitaires à l'importation",
        "definition": "Mesure l'évolution du prix moyen (valeur unitaire) des marchandises importées.",
        "unite": "Indice", "base": "2019 = 100",
        "perimetre": "Indice global des importations",
        "source": f"{HCP}/Indices-du-commerce-exterieur-ICE_r358.html",
        "limites": ["Une valeur unitaire reflète à la fois les prix et la composition des échanges."],
    },
}

ICE_GROUPES = {
    "ice_global": "Indice global",
    "alimentation": "Alimentation",
    "energie": "Énergie",
    "produits_bruts_origine": "Produits bruts d'origine animale et végétale",
    "produits_bruts_mineraux": "Produits bruts d'origine minérale",
    "demi_produits": "Demi-produits",
    "produits_finis_equipement": "Produits finis d'équipement industriel",
    "produits_finis_equipement_agri": "Produits finis d'équipement agricole",
    "produits_finis_consommation": "Produits finis de consommation",
}

MESURES = {
    "ga": "Variation sur un an (%)",
    "vp": "Variation sur la période (%)",
    "indice": "Niveau de l'indice",
}

MOIS_NUM = {m: i + 1 for i, m in enumerate(
    ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet",
     "Août", "Septembre", "Octobre", "Novembre", "Décembre"])}

ALIAS_BRANCHES = {
    "Industrie de l'habillement": "Industrie d'habillement",
    "Réparation et installation de machines et d'équipements":
        "Réparation et installation de machines et équipements",
    "Autres industries manufacturés": "Autres industries manufacturières",
}


def propre(s):
    s = (s or "").replace("’", "'").replace("\xa0", " ")
    s = re.sub(r"\s+", " ", s).replace(" ;", ";").replace(" ,", ",").strip()
    return ALIAS_BRANCHES.get(s, s)


MOIS_MIN = {m.lower(): i for m, i in MOIS_NUM.items()}
MOIS_MIN.update({"aout": 8, "fevrier": 2, "decembre": 12})


def periode_vers_date(p):
    """'Août-2026', 'Septembre 2022', 'T2-2022' -> Timestamp (NaT si non reconnu)."""
    p = (p or "").strip()
    m = re.match(r"^T([1-4])\D+(\d{4})", p)
    if m:
        return _trim(m.group(2), m.group(1))
    m = re.match(r"^([A-Za-zÀ-ÿ]+)\W+(\d{4})", p)
    if m and m.group(1).lower() in MOIS_MIN:
        return pd.Timestamp(year=int(m.group(2)), month=MOIS_MIN[m.group(1).lower()], day=1)
    m = re.search(r"(\d{4})\D*$", p)
    return pd.Timestamp(year=int(m.group(1)), month=12, day=1) if m else pd.NaT


def _trim(annee, t):
    return pd.Timestamp(year=int(annee), month=3 * int(t) - 2, day=1)


# ---- Lecture unique de la base ---------------------------------------------------
@lru_cache(maxsize=2)
def _lire(mtime):
    try:
        con = duckdb.connect(str(DB_PATH), read_only=True)
    except duckdb.Error as e:
        raise DonneesIndisponibles(str(e)) from e
    try:
        q = lambda s: con.sql(s).df()
        b = {
            "ipc": q("select mois, indice_ipc as indice from raw.int_ipc_mensuel"),
            "ipc_dec": q("""
                select make_date(cast(split_part(periode, '-', 2) as integer), 12, 1) as mois,
                       max(try_cast(replace(indice, ',', '.') as double)) as indice
                from raw.raw_ipc
                where lower(trim(division)) = 'ensemble' and periode like 'Ann%'
                  and nullif(trim(indice_moyen_5_mois), '') is null
                group by 1"""),
            "ipc_detail": q("""
                select niveau, annee, mois, ville, division, avg(indice) as indice
                from raw_mart.mart_inflation
                where niveau in ('ville', 'division') and mois is not null and indice is not null
                group by all"""),
            "ippi": q("""select mois, code_secteur as code, secteur, avg(indice)::double as indice,
                                bool_or(est_provisoire) as provisoire, max(_date_ingestion) as ing
                         from raw_staging.stg_ippi group by all"""),
            "ipi": q("select periode, secteur, avg(indice) as indice from raw_staging.stg_ipi group by all"),
            "ipi_agr": q("select annee, trimestre, indice_ipi as indice from raw.int_ipi_trimestriel"),
            "ice": q("select annee, trimestre, flux, groupement, avg(indice)::double as indice "
                     "from raw_staging.stg_ice group by all"),
            "trimestriel": q("select * from raw_mart.mart_causalite order by annee, trimestre"),
            "manifeste": q("select * from raw._manifeste_ingestion"),
            "tables": q("select table_schema, table_name, table_type from information_schema.tables"),
        }
    except duckdb.Error as e:
        raise DonneesIndisponibles(str(e)) from e
    finally:
        con.close()
    return b


def base():
    if not DB_PATH.exists():
        raise DonneesIndisponibles("data/hcp.duckdb est introuvable")
    return _lire(DB_PATH.stat().st_mtime)


def disponible():
    try:
        base()
        return True
    except DonneesIndisponibles:
        return False


# ---- Series : completion et statut -------------------------------------------------
def completer(df, freq, statut_existant=None):
    """Range complete de periodes ; les trous sont interpoles (log-lineaire) et marques."""
    df = df.dropna(subset=["indice"]).groupby("date", as_index=False)["indice"].mean().sort_values("date")
    if df.empty:
        return pd.DataFrame(columns=["date", "indice", "statut"])
    pas = "MS" if freq == "M" else "QS"
    dates = pd.date_range(df["date"].min(), df["date"].max(), freq=pas)
    s = df.set_index("date")["indice"].reindex(dates)
    statut = pd.Series(np.where(s.isna(), "interpolé", "observé"), index=dates)
    if statut_existant is not None:
        statut.update(statut_existant.reindex(dates).dropna())
    s = np.exp(np.log(s).interpolate(limit_area="inside"))
    return pd.DataFrame({"date": dates, "indice": s.values, "statut": statut.values})


@lru_cache(maxsize=32)
def _serie(code, mtime):
    b = base()
    if code == "IPC":
        obs = b["ipc"].rename(columns={"mois": "date"})
        obs["date"] = pd.to_datetime(obs["date"])
        dec = b["ipc_dec"].rename(columns={"mois": "date"})
        dec["date"] = pd.to_datetime(dec["date"])
        dec = dec[~dec["date"].isin(obs["date"].dropna()) & (dec["date"] >= obs["date"].min())]
        statut = pd.Series("annuel", index=dec["date"])
        return completer(pd.concat([obs, dec]), "M", statut)
    if code == "IPPI":
        df = b["ippi"][b["ippi"]["code"] == "C"].rename(columns={"mois": "date"})
        df["date"] = pd.to_datetime(df["date"])
        return completer(df[["date", "indice"]], "M")
    if code == "IPI":
        df = b["ipi_agr"].copy()
        df["date"] = [_trim(a, t) for a, t in zip(df["annee"], df["trimestre"])]
        return completer(df[["date", "indice"]], "T")
    flux = "exportation" if code == "ICE_EXP" else "importation"
    df = b["ice"][(b["ice"]["groupement"] == "ice_global") & (b["ice"]["flux"] == flux)].copy()
    df["date"] = [_trim(a, t) for a, t in zip(df["annee"], df["trimestre"])]
    return completer(df[["date", "indice"]], "T")


def serie(code):
    base()
    return _serie(code, DB_PATH.stat().st_mtime).copy()


def mesurer(df, mesure, freq):
    """Ajoute 'valeur' et 'interp' (vrai si la valeur depend d'un point interpole)."""
    df = df.copy()
    interp = df["statut"].eq("interpolé")
    if mesure == "indice":
        df["valeur"], df["interp"] = df["indice"], interp
        return df
    lag = (12 if freq == "M" else 4) if mesure == "ga" else 1
    # decalage par date (et non par ligne) pour ne jamais comparer des periodes non contigues
    pas = pd.DateOffset(months=lag * (1 if freq == "M" else 3))
    avant = df.set_index("date")[["indice", "statut"]]
    avant.index = avant.index + pas
    avant = avant.reindex(df["date"])
    df["valeur"] = (df["indice"].values / avant["indice"].values - 1) * 100
    df["interp"] = interp.values | avant["statut"].eq("interpolé").values
    return df


def debut_periode(periode, date_max):
    ans = {"10a": 10, "5a": 5, "3a": 3, "1a": 1}.get(periode)
    return None if ans is None else date_max - pd.DateOffset(years=ans)


def filtrer(df, periode, date_max=None):
    if df.empty:
        return df
    debut = debut_periode(periode, date_max if date_max is not None else df["date"].max())
    return df if debut is None else df[df["date"] > debut]


def derniere(df_mesure):
    """Derniere valeur observee (non interpolee) d'une serie mesuree."""
    ok = df_mesure.dropna(subset=["valeur"])
    ok = ok[~ok["interp"]]
    return None if ok.empty else ok.iloc[-1]


# ---- Composantes (villes, divisions, branches, groupements) ----------------------
@lru_cache(maxsize=8)
def _composantes(indic, mtime):
    """Format long : date, groupe, cle, nom, indice."""
    b = base()
    if indic == "IPC":
        d = b["ipc_detail"].copy()
        d["m"] = d["mois"].map(MOIS_NUM)
        d = d.dropna(subset=["m", "annee"])
        d["date"] = pd.to_datetime(dict(year=d["annee"].astype(int), month=d["m"].astype(int), day=1))
        villes = d[(d["niveau"] == "ville") & (d["ville"] != "Ensemble")].assign(
            groupe="Villes", cle=lambda x: "V:" + x["ville"], nom=lambda x: x["ville"])
        div = d[(d["niveau"] == "division") & d["division"].str.match(r"^\d{2} - ")].copy()
        div["cle"] = "D:" + div["division"].str[:2]
        div["nom"] = div["division"].str[5:].map(propre)
        div["groupe"] = "Catégories de produits"
        out = pd.concat([villes, div])
    elif indic == "IPPI":
        d = b["ippi"].copy()
        d["date"] = pd.to_datetime(d["mois"])
        d["nom"] = d["secteur"].map(propre)
        # libelle le plus recent par code (les bulletins changent la typographie)
        libelle = d.sort_values("date").groupby("code")["nom"].last()
        d["nom"] = d["code"].map(libelle)
        d["cle"] = "S:" + d["code"]
        d["groupe"] = np.where(d["code"].str.isalpha(), "Sections", "Branches")
        out = d
    elif indic == "IPI":
        d = b["ipi"].copy()
        d["date"] = [_trim(p[-4:], p[1]) for p in d["periode"]]
        d["nom"] = d["secteur"].map(propre)
        d["cle"] = "B:" + d["nom"]
        d["groupe"] = "Branches"
        out = d
    else:
        d = b["ice"].copy()
        d["date"] = [_trim(a, t) for a, t in zip(d["annee"], d["trimestre"])]
        d["nom"] = d["groupement"].map(ICE_GROUPES).fillna(d["groupement"])
        d["groupe"] = np.where(d["flux"] == "exportation", "Exportations", "Importations")
        d["cle"] = d["flux"].str[:3] + ":" + d["groupement"]
        out = d
    out = out.groupby(["date", "groupe", "cle", "nom"], as_index=False)["indice"].mean()
    return out


def composantes(indic):
    base()
    return _composantes(indic, DB_PATH.stat().st_mtime).copy()


def serie_composante(indic, cle):
    c = composantes(indic)
    d = c[c["cle"] == cle][["date", "indice"]]
    freq = "M" if indic in ("IPC", "IPPI") else "T"
    return completer(d, freq)


def ventilation(indic, groupe):
    """Variation sur un an par composante, a la derniere periode commune du groupe."""
    c = composantes(indic)
    c = c[c["groupe"] == groupe]
    if c.empty:
        return None, []
    freq = "M" if indic in ("IPC", "IPPI") else "T"
    dernier = c["date"].max()
    avant = dernier - pd.DateOffset(years=1)
    a = c[c["date"] == dernier].groupby("cle").agg(nom=("nom", "first"), indice=("indice", "mean"))
    p = c[c["date"] == avant].groupby("cle")["indice"].mean()
    a["ga"] = (a["indice"] / p - 1) * 100
    a = a.dropna().sort_values("ga", ascending=False)
    if indic == "ICE":
        a = a[~a.index.str.endswith("ice_global")]
    return dernier, list(zip(a["nom"], a["ga"]))


# ---- Metadonnees du pipeline ------------------------------------------------------
def trimestriel():
    """Table trimestrielle IPC / IPPI / IPI / ICE (mart_causalite)."""
    return base()["trimestriel"].copy()


def manifeste():
    m = base()["manifeste"].copy()
    m["date_ingestion"] = pd.to_datetime(m["date_ingestion"])
    return m


def derniere_ingestion():
    try:
        m = manifeste()
    except DonneesIndisponibles:
        return None
    ok = m[m["statut"] == "succes"]
    return None if ok.empty else ok["date_ingestion"].max()


def lots_ingestion():
    """Executions d'ingestion reconstituees depuis le manifeste (qui trace chaque fichier) :
    une nouvelle execution commence apres plus de 20 minutes sans fichier ingere."""
    m = manifeste().sort_values("date_ingestion")
    m["execution"] = (m["date_ingestion"].diff() > pd.Timedelta(minutes=20)).cumsum()
    g = m.groupby("execution").agg(
        debut=("date_ingestion", "min"), fin=("date_ingestion", "max"),
        bulletins=("hash_fichier", "count"), lignes=("nb_lignes", "sum"),
        indicateurs=("indicateur", lambda s: ", ".join(sorted(set(s)))),
        formats=("format_source", lambda s: ", ".join(sorted(set(s)))),
        echecs=("statut", lambda s: int((s != "succes").sum())),
    ).reset_index().sort_values("debut", ascending=False)
    return g


@lru_cache(maxsize=2)
def _run_results(mtime):
    r = json.loads(RUN_RESULTS.read_text(encoding="utf-8"))
    lignes = []
    for x in r.get("results", []):
        uid = x.get("unique_id", "")
        lignes.append({"type": uid.split(".")[0], "nom": uid.split(".")[-1] if uid.startswith("model") else
                       ".".join(uid.split(".")[2:3]), "statut": x.get("status"),
                       "duree": x.get("execution_time", 0.0)})
    gen = r.get("metadata", {}).get("generated_at")
    return {"genere": pd.to_datetime(gen).tz_convert(None) if gen else None,
            "resultats": pd.DataFrame(lignes), "duree": r.get("elapsed_time")}


def resultats_dbt():
    """Resultats du dernier `dbt build` (fichier local ; absent dans l'image Docker web)."""
    if not RUN_RESULTS.exists():
        return None
    try:
        return _run_results(RUN_RESULTS.stat().st_mtime)
    except (ValueError, KeyError, TypeError):
        return None


def causalite():
    try:
        return json.loads(CAUSALITE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def couverture():
    """Couverture et completude de chaque serie principale."""
    lignes = []
    for code, meta in SERIES.items():
        s = serie(code)
        if s.empty:
            continue
        n = len(s)
        interp = int(s["statut"].eq("interpolé").sum())
        lignes.append({
            "code": code, "nom": meta["court"], "freq": meta["freq"],
            "debut": s["date"].min(), "fin": s["date"].max(), "attendues": n,
            "presentes": n - interp, "interpolees": interp,
            "annuel": int(s["statut"].eq("annuel").sum()),
            "completude": (n - interp) / n * 100,
        })
    return pd.DataFrame(lignes)


# Fraicheur : ecart maximal (jours) entre aujourd'hui et le debut de la derniere periode publiee,
# selon le rythme de publication du HCP. Utilise par la page Qualite et l'indicateur du header.
SEUIL_JOURS = {"M": 100, "T": 280}


def fraicheur():
    """(series en retard [(nom, age en jours)], couverture) d'apres les dernieres periodes en base."""
    cov = couverture()
    retard = [(r.nom, (datetime.now() - r.fin.to_pydatetime()).days) for r in cov.itertuples()
              if (datetime.now() - r.fin.to_pydatetime()).days > SEUIL_JOURS[r.freq]]
    return retard, cov


def age_jours(d):
    return None if d is None else (datetime.now() - pd.Timestamp(d).to_pydatetime()).days
