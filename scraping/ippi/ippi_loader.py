"""
CHNO KAYDIR HAD L-FICHIER
Had l-script kaytéléchargér l-bulletins dyal IPPI w kaychargihom f la base
DuckDB. Howa l-suite dyal ippi_scraper.py: ce dernier
a préparé la liste des fichiers (data/inventaire_ippi.json), et ce
script-ci s'occupe de les récupérer et de les stocker.

COMMENT ÇA MARCHE, POUR CHAQUE BULLETIN

1) Kan9raw l'inventaire li wejjed l-scraper (pas besoin de re-parcourir
   le site du HCP).
2) On télécharge le fichier EN MÉMOIRE (rien n'est écrit sur le disque,
   comme demandé dans le cahier des charges).
3) Kan9raw le tableau dyal les indices li dakhel lfichier.
4) Kan9raw la période (mtal "2026-05") nichan mn l-en-tête dyal le tableau.
5) Anti-doublon: kan7esbo empreinte unique dyal lfichier (hash) w
   kanchoufo wach rah deja f la table _manifeste_ingestion. Ila kan deja,
   kantjawzoh (rah déjà chargé). Ila la, kankemmlo.
6) Kandkhlo kol ligne dyal le tableau f la table raw.raw_ippi.
7) Kansejjlo lfichier f _manifeste_ingestion, bach ma n3awdoch
   nchargiwh lmerra jaya.

TROIS FORMATS DE FICHIERS

Sur 6 ans, le HCP a publié dans 3 formats différents. On reconnaît le
format grâce à la "signature" (les premiers octets du fichier) :
- .docx (Word moderne) : le cas normal, lu avec python-docx.
- PDF : lu avec pdfplumber (le tableau est en page 2). Signature "%PDF".
- .doc (vieux Word d'avant 2007) : un seul cas (janvier 2023), traité via
  donnees_janvier_2023.py (données saisies à la main).

LE "FILET DE SÉCURITÉ"
Un fichier abîmé ou dans un format imprévu ne doit pas arrêter tout le
chargement. 3la had s-sabab kol bulletin kayttra f try/except: ila wa7ed
tay7, kansejjlo l-échec w KANKEMMLO m3a li ba9yin. F l-akhir, wa7ed bilan
kaywerri ch7al mn ligne tchargat w chmen fichiers 3endhom mochkil.

"""

import json
import io
import hashlib
import requests
import duckdb
from docx import Document
import pdfplumber
from scraping.common.data_lake import url_deja_traitee
from scraping.ippi import charger_janvier_2023 as jan23

SIGNATURE_OLE = b"\xd0\xcf\x11\xe0"   # ancien .doc / .xls

# dictionnaire des mois
MOIS = {
    "janvier": "01", "février": "02", "mars": "03", "avril": "04",
    "mai": "05", "juin": "06", "juillet": "07", "août": "08",
    "septembre": "09", "octobre": "10", "novembre": "11", "décembre": "12",
}


def lire_tableau(octets):

    signature = octets[:4]

    if signature == b"%PDF":
        # cas PDF : la page du tableau varie selon les bulletins (2e page
        # jusqu'a mi-2026, 3e ensuite) -> on prend le premier tableau dont
        # l'en-tete commence par "Code".
        tableau_brut = None
        with pdfplumber.open(io.BytesIO(octets)) as pdf:
            for page in pdf.pages:
                for tableau in page.extract_tables():
                    if tableau and (tableau[0][0] or "").strip().lower() == "code":
                        tableau_brut = tableau
                        break
                if tableau_brut:
                    break
        if tableau_brut is None:
            raise ValueError("Aucun tableau IPPI (en-tete 'Code') trouve dans le PDF")

        lignes = []
        for ligne in tableau_brut:
            lignes.append([(cellule or "").strip() for cellule in ligne])
        return lignes

    else:
        # cas .docx
        doc = Document(io.BytesIO(octets))
        tableau = doc.tables[0]
        lignes = []
        for row in tableau.rows:
            lignes.append([c.text.strip() for c in row.cells])
        return lignes


def charger_doc_ole(url_fichier, octets, con):
    """Ancien .doc : seul janvier 2023 est connu (donnees saisies a la main)."""
    if jan23.URL_ATTACHEMENT_ID not in url_fichier:
        raise ValueError(
            f"Fichier .doc (OLE) inattendu, non gere : {url_fichier}. "
            "Convertir en .docx ou ajouter ses donnees a la main."
        )
    empreinte = hashlib.sha256(octets).hexdigest()
    deja = con.execute(
        "SELECT 1 FROM raw._manifeste_ingestion WHERE hash_fichier = ?", [empreinte]
    ).fetchone()
    if deja is not None:
        print(f"-> {jan23.PERIODE} : deja charge, ignore.")
        return 0

    con.execute("BEGIN TRANSACTION")
    try:
        con.executemany(
            "INSERT INTO raw.raw_ippi "
            "(_source_url, _source_fichier, _hash_fichier, _format_source, "
            " _periode_publication, periode, frequence, code_secteur, secteur, indice, variation) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(url_fichier, jan23.SOURCE_FICHIER, empreinte, jan23.FORMAT_SOURCE,
              jan23.PERIODE_PUBLICATION, jan23.PERIODE, "mensuel", c, s, i, v)
             for (c, s, i, v) in jan23.LIGNES],
        )
        con.execute(
            "INSERT INTO raw._manifeste_ingestion "
            "(hash_fichier, indicateur, source_url, source_fichier, format_source, "
            " periode_publication, nb_lignes, statut) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [empreinte, "IPPI", url_fichier, jan23.SOURCE_FICHIER, jan23.FORMAT_SOURCE,
             jan23.PERIODE_PUBLICATION, len(jan23.LIGNES), "succes"],
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    print(f"-> {jan23.PERIODE} (.doc) : {len(jan23.LIGNES)} lignes chargees (donnees manuelles).")
    return len(jan23.LIGNES)


def charger_un_bulletin(note, con):
    url_fichier = note["fichier"]

    # anti-doublon EN AMONT : si cette URL est deja ingeree avec
    # succes, on ne telecharge meme pas le fichier.
    if url_deja_traitee(con, url_fichier):
        print(f"-> deja traite (URL connue), telechargement evite.")
        return 0

    # telechargement uniquement si l'URL est nouvelle
    octets = requests.get(url_fichier).content
    # cas particulier : ancien .doc (OLE), illisible par python-docx
    if octets[:4] == SIGNATURE_OLE:
        return charger_doc_ole(url_fichier, octets, con)

    # 2) obtenir le tableau, quel que soit le format (.docx ou PDF)
    tableau = lire_tableau(octets)

    # 3) lire la période dans l'en-tête (colonne 3 : "Mai\n2026")
    morceaux = tableau[0][3].split()          
    nom_mois = morceaux[0]
    annee = morceaux[1]
    periode = f"{annee}-{MOIS[nom_mois.lower()]}"

    # 4) anti-doublon : ce fichier est-il déjà au manifeste ?
    empreinte = hashlib.sha256(octets).hexdigest()
    deja = con.execute(
        "SELECT 1 FROM raw._manifeste_ingestion WHERE hash_fichier = ?",
        [empreinte],
    ).fetchone()
    if deja is not None:
        print(f"→ {periode} : déjà chargé, ignoré.")
        return 0

    # 5) lire les lignes de données (on saute l'en-tête)
    lignes = []
    for cellules in tableau[1:]:               
        lignes.append({
            "code":      cellules[0],
            "secteur":   cellules[1],
            "indice":    cellules[3],
            "variation": cellules[4],
        })

    fmt = "pdf" if octets[:4] == b"%PDF" else "docx"
    nom_fichier = f"ippiem_{periode}_fr.{fmt}"
    periode_pub = f"{nom_mois} {annee}"

    # 6) insérer les lignes dans raw_ippi
    for l in lignes:
        con.execute(
            "INSERT INTO raw.raw_ippi "
            "(periode, frequence, code_secteur, secteur, indice, variation, "
            " _source_url, _source_fichier, _hash_fichier, _format_source, _periode_publication) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [periode, "mensuel", l["code"], l["secteur"], l["indice"], l["variation"],
             url_fichier, nom_fichier, empreinte, fmt, periode_pub],
        )

    # 7) enregistrer le fichier dans le manifeste
    con.execute(
        "INSERT INTO raw._manifeste_ingestion "
        "(hash_fichier, indicateur, source_url, source_fichier, format_source, "
        " periode_publication, nb_lignes, statut) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [empreinte, "IPPI", url_fichier, nom_fichier, fmt,
         periode_pub, len(lignes), "succes"],
    )
    print(f"→ {periode} : {len(lignes)} lignes chargées.")
    return len(lignes)


def charger():
    with open("data/inventaire_ippi.json", encoding="utf-8") as f:
        notes = json.load(f)

    con = duckdb.connect("data/hcp.duckdb")

    urls_chargees = {
        ligne[0] for ligne in con.execute(
            "SELECT source_url FROM raw._manifeste_ingestion "
            "WHERE indicateur = 'IPPI' AND statut = 'succes'"
        ).fetchall()
        if ligne[0]
    }
    notes_a_charger = [
        note for note in notes
        if not note.get("fichier") or note["fichier"] not in urls_chargees
    ]
    print(
        f"Bulletins deja charges : {len(notes) - len(notes_a_charger)} ; "
        f"a traiter : {len(notes_a_charger)}"
    )

    total_lignes = 0
    echecs = []

    for i, note in enumerate(notes_a_charger):
        print(f"[{i+1}/{len(notes_a_charger)}] {note['annee']}", end="  ")
        try:
            total_lignes += charger_un_bulletin(note, con)
        except Exception as erreur:
            print(f"→ ÉCHEC : {erreur}")
            echecs.append({"url": note["url"], "erreur": str(erreur)})

    con.close()

    print("\n===== BILAN =====")
    print("Lignes chargees au total :", total_lignes)
    print("Fichiers en echec :", len(echecs))
    for e in echecs:
        print("  -", e["url"], "|", e["erreur"])
    if echecs:
        raise RuntimeError(
            f"Chargement IPPI incomplet : {len(echecs)} fichier(s) en echec."
        )


if __name__ == "__main__":
    charger()