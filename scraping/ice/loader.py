import duckdb
import pandas as pd
import os
import hashlib
from pathlib import Path

DB_PATH = "data/hcp.duckdb"

def get_connection():
    return duckdb.connect(DB_PATH)

def hash_fichier(filepath):
    return hashlib.md5(open(filepath, 'rb').read()).hexdigest()

def fichier_deja_charge(conn, hash_f):
    result = conn.execute(
        "SELECT COUNT(*) FROM raw._manifeste_ingestion WHERE hash_fichier = ?",
        [hash_f]
    ).fetchone()[0]
    return result > 0

def inserer_ice(conn, filepath, flux):
    if not os.path.exists(filepath):
        print(f"  Fichier non trouvé : {filepath}")
        return 0

    hash_f = hash_fichier(filepath)
    nom_fichier = Path(filepath).name

    if fichier_deja_charge(conn, hash_f):
        print(f"  Deja charge (inchange) : {nom_fichier}")
        return 0

    # Le fichier est nouveau OU a change depuis le dernier chargement reussi
    # (hash different). On retire uniquement les anciennes lignes issues de
    # CE fichier precis (pas toute la table), pour eviter les doublons si le
    # HCP a mis a jour le fichier consolide (ex: ajout d'un nouveau trimestre).
    conn.execute(
        "DELETE FROM raw.raw_ice WHERE _source_fichier = ? AND flux = ?",
        [nom_fichier, flux]
    )

    print(f" Chargement {nom_fichier} (flux={flux})...")
    df = pd.read_csv(filepath)

    nb_lignes = 0
    secteurs = [
        'alimentation', 'energie', 'produits_bruts_origine',
        'produits_bruts_mineraux', 'demi_produits',
        'produits_finis_equipement', 'produits_finis_equipement_agri',
        'produits_finis_consommation', 'ice_global'
    ]

    for _, row in df.iterrows():
        annee = str(int(row['annee'])) if not pd.isna(row['annee']) else ''
        trim = str(int(row['num_trimestre'])) if not pd.isna(row['num_trimestre']) else ''
        periode = f"{annee}T{trim}" if annee and trim else str(row.get('trimestre', ''))

        for groupement in secteurs:
            indice = row.get(groupement)
            if indice is not None and str(indice) != 'nan':
                conn.execute("""
                    INSERT INTO raw.raw_ice (
                        _source_url,
                        _source_fichier,
                        _hash_fichier,
                        _format_source,
                        _periode_publication,
                        periode,
                        flux,
                        type_indice,
                        groupement,
                        indice,
                        variation
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    'https://www.hcp.ma',
                    nom_fichier,
                    hash_f,
                    'xlsx',
                    annee,
                    periode,
                    flux,
                    'valeur_unitaire',
                    groupement,
                    str(round(float(indice), 1)),
                    None
                ])
                nb_lignes += 1

    conn.execute("""
        INSERT INTO raw._manifeste_ingestion (
            hash_fichier, indicateur, source_url, source_fichier,
            format_source, periode_publication, nb_lignes, statut
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, [hash_f, 'ICE', 'https://www.hcp.ma', nom_fichier,
          'xlsx', '2020-2026', nb_lignes, 'succes'])

    print(f"   {nb_lignes} lignes insérées")
    return nb_lignes

def run():
    print("=" * 55)
    print("   CHARGEMENT DONNÉES ICE → raw.raw_ice")
    print("=" * 55)

    conn = get_connection()

    

    total = 0
    total += inserer_ice(conn, 'data/raw/ice_importations_trimestriel.csv', 'importation')
    total += inserer_ice(conn, 'data/raw/ice_exportations_trimestriel.csv', 'exportation')

    # Vérification
    count = conn.execute("SELECT COUNT(*) FROM raw.raw_ice").fetchone()[0]
    print(f"\n RÉSUMÉ :")
    print(f"   Total lignes dans raw.raw_ice : {count}")

    print(f"\n Par flux :")
    rows = conn.execute("""
        SELECT flux, COUNT(*) as nb 
        FROM raw.raw_ice 
        GROUP BY flux
    """).fetchall()
    for r in rows:
        print(f"   {r[0]} : {r[1]} lignes")

    print(f"\n Aperçu :")
    rows = conn.execute("""
        SELECT _row_id, periode, flux, groupement, indice, type_indice
        FROM raw.raw_ice 
        ORDER BY periode, flux
        LIMIT 5
    """).fetchall()
    for r in rows:
        print(f"   {r}")

    conn.close()
    print(f"\n Chargement terminé !")

if __name__ == "__main__":
    run()