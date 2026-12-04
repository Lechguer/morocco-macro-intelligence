from __future__ import annotations
import argparse
import os
from pathlib import Path
import duckdb

DATA_DIR = Path("data")
DB_PATH = DATA_DIR / "hcp.duckdb"
SCHEMA = "raw"

COLONNES_META = """
        _source_url VARCHAR,
        _source_fichier VARCHAR,
        _hash_fichier VARCHAR,
        _format_source VARCHAR,
        _periode_publication VARCHAR,
        _date_ingestion TIMESTAMP DEFAULT now()::TIMESTAMP
        """
"""Donc ces colonnes ne portent aucune donnée économique. 
Elles répondent à une seule question : « d’où vient cette ligne, et comment est-elle arrivée là ? » """

#DDL des tables brutes
DDL_TABLES = {

    # IPC — mensuel
    "raw_ipc": f"""
        CREATE TABLE IF NOT EXISTS raw.raw_ipc (
            _row_id BIGINT PRIMARY KEY DEFAULT nextval('raw.seq_ipc'),
            {COLONNES_META},
            periode                    VARCHAR,
            division                   VARCHAR,
            ville                      VARCHAR,   -- 'National' | nom de ville
            indice                     VARCHAR,
            variation_mensuelle        VARCHAR,   -- (Avril->Mai)
            variation_annuelle         VARCHAR,   -- (Mai N-1->Mai N)
            indice_moyen_5_mois        VARCHAR,
            variation_moyenne_5_mois   VARCHAR
        );
    """,

    # IPPI — mensuel + trimestriel
    "raw_ippi": f"""
        CREATE TABLE IF NOT EXISTS raw.raw_ippi (
            _row_id BIGINT PRIMARY KEY DEFAULT nextval('raw.seq_ippi'),
            {COLONNES_META},
            periode       VARCHAR,
            frequence     VARCHAR,   -- 'mensuel' | 'trimestriel'
            code_secteur  VARCHAR,   -- 'B','C','D','E' (sections) | '06'..'36' (branches)
            secteur       VARCHAR,
            indice        VARCHAR,
            variation     VARCHAR
        );
    """,

    # IPI — trimestriel
    "raw_ipi": f"""
        CREATE TABLE IF NOT EXISTS raw.raw_ipi (
            _row_id BIGINT PRIMARY KEY DEFAULT nextval('raw.seq_ipi'),
            {COLONNES_META},
            periode       VARCHAR,
            secteur       VARCHAR,
            indice        VARCHAR,
            variation     VARCHAR
        );
    """,

    # ICE — trimestriel
    "raw_ice": f"""
        CREATE TABLE IF NOT EXISTS raw.raw_ice (
            _row_id BIGINT PRIMARY KEY DEFAULT nextval('raw.seq_ice'),
            {COLONNES_META},
            periode      VARCHAR,  
            flux         VARCHAR,   -- 'importation' | 'exportation'
            type_indice  VARCHAR,  -- 'valeur' | 'volume' | 'prix'
            groupement   VARCHAR,   -- branche ou groupement d'utilisation
            indice       VARCHAR,
            variation    VARCHAR
        );
    """,

    # Manifeste — un enregistrement par fichier traité (clé = hash).
    # Sert le contrôle d'idempotence avant chaque chargement.
    "_manifeste_ingestion": """
        CREATE TABLE IF NOT EXISTS raw._manifeste_ingestion (
            hash_fichier         VARCHAR PRIMARY KEY,
            indicateur           VARCHAR,   -- 'IPC' | 'IPPI' | 'IPI' | 'ICE'
            source_url           VARCHAR,
            source_fichier       VARCHAR,
            format_source        VARCHAR,
            periode_publication  VARCHAR,
            nb_lignes            BIGINT,
            statut               VARCHAR,    -- 'succes' | 'echec'
            date_ingestion       TIMESTAMP  DEFAULT now()::TIMESTAMP
        );
    """,
}


def creer_data_lake(reset: bool = False) -> None:
    """Crée le dossier data/, la base DuckDB et le schéma raw complet."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA};")
 
        if reset:
            # 🔥 RESET COMPLET : supprime tout et recommence à 1
            for table in DDL_TABLES:
                con.execute(f"DROP TABLE IF EXISTS {SCHEMA}.{table};")
            con.execute(f"DROP SEQUENCE IF EXISTS {SCHEMA}.seq_ipc;")
            con.execute(f"DROP SEQUENCE IF EXISTS {SCHEMA}.seq_ippi;")
            con.execute(f"DROP SEQUENCE IF EXISTS {SCHEMA}.seq_ipi;")
            con.execute(f"DROP SEQUENCE IF EXISTS {SCHEMA}.seq_ice;")

            con.execute(f"CREATE SEQUENCE {SCHEMA}.seq_ipc START 1;")
            con.execute(f"CREATE SEQUENCE {SCHEMA}.seq_ippi START 1;")
            con.execute(f"CREATE SEQUENCE {SCHEMA}.seq_ipi START 1;")
            con.execute(f"CREATE SEQUENCE {SCHEMA}.seq_ice START 1;")
            print(f"🔁 Réinitialisation complète : tables et séquence")
        else:
            # 🔥 NORMAL : crée la séquence seulement si elle n'existe pas
            con.execute(f"CREATE SEQUENCE IF NOT EXISTS {SCHEMA}.seq_ipc START 1;")
            con.execute(f"CREATE SEQUENCE IF NOT EXISTS {SCHEMA}.seq_ippi START 1;")
            con.execute(f"CREATE SEQUENCE IF NOT EXISTS {SCHEMA}.seq_ipi START 1;")
            con.execute(f"CREATE SEQUENCE IF NOT EXISTS {SCHEMA}.seq_ice START 1;")
            print(f"✅ Séquence conservée (si existante)")

        # Création des tables
        for ddl in DDL_TABLES.values():
            con.execute(ddl)
 
        afficher_schema(con)

    finally:
        con.close()
 
 
def afficher_schema(con: duckdb.DuckDBPyConnection) -> None:
    tables = con.execute(
        """
        SELECT table_name 
        FROM information_schema.tables
        WHERE table_schema = ?
        ORDER BY table_name
        """,
        [SCHEMA],
    ).fetchall()  #renvoi [("raw_ipc",),("raw_ipi",),...]
 
    print(f"Base   : {DB_PATH.resolve()}")
    print(f"Schema : {SCHEMA}  ->  {len(tables)} table(s)\n")
    for (table,) in tables: #(table,)=("raw_ipc",),("raw_ipi",),...
        colonnes = con.execute(
            """
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = ? AND table_name = ?
            ORDER BY ordinal_position
            """,
            [SCHEMA, table],
        ).fetchall()
        print(f"  {SCHEMA}.{table}")
        for nom, typ in colonnes:
            print(f"      {nom:<22} {typ}")
        print()

def url_deja_traitee(con: duckdb.DuckDBPyConnection, source_url: str) -> bool:
    """Retourne True si cette URL a deja ete ingeree avec succes.

    Le filtre statut='succes' garantit qu'un fichier tombe en echec
    sera re-tente au prochain lancement, et non ignore definitivement.
    """
    resultat = con.execute(
        "SELECT 1 FROM raw._manifeste_ingestion "
        "WHERE source_url = ? AND statut = 'succes' LIMIT 1",
        [source_url],
    ).fetchone()
    return resultat is not None
 
 
def mode_complet() -> bool:
    """True si l'utilisateur force un rescrape complet (python -m scraping.run --full).

    Par defaut le scraping est INCREMENTAL : premier lancement = tout,
    lancements suivants = uniquement les documents pas encore ingeres.
    """
    return os.environ.get("HCP_FULL_REFRESH", "").lower() in ("1", "true", "yes")


def article_connu(con, article_url: str, annee_min: int, extraire_annee) -> bool:
    """True si on n'a plus rien a faire pour cet article.

    - deja ingere avec succes (manifeste), ou
    - anterieur a annee_min (jamais ingere, donc jamais au manifeste, mais
      inutile de le re-visiter a chaque run).
    """
    annee = extraire_annee(article_url)
    if annee and annee < annee_min:
        return True
    return url_deja_traitee(con, article_url)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Cree la couche de stockage brute DuckDB du pipeline HCP."
    )
    parser.add_argument(
        "--reset", action="store_true", help="Repartir d'une base vide (dev)."
    )
    args = parser.parse_args()
    creer_data_lake(reset=args.reset)
 