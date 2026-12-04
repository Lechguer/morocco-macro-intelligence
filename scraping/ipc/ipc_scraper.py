#!/usr/bin/env python3
"""
ipc_scraper.py — Scraping des communiqués IPC (Indices des Prix à la Consommation) du HCP.

Télécharge les fichiers .docx en mémoire, extrait les données et les insère dans DuckDB.

Usage :
    python -m src.scraping.ipc_scraper
"""

import re
import time
import hashlib
import logging
from pathlib import Path
from typing import Optional, Dict, List
from scraping.common.data_lake import url_deja_traitee, article_connu, mode_complet

import requests
from bs4 import BeautifulSoup
from docx import Document
import pdfplumber

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────

BASE_URL = "https://www.hcp.ma/Actualite-Indices-des-prix-a-la-consommation-IPC_r349.html"
DB_PATH = Path("data/hcp.duckdb")

ANNEE_MIN = 2020
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
TIMEOUT = 15
PAGINATION_STEP = 5

# ─────────────────────────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Helper functions
# ─────────────────────────────────────────────────────────────────────────────

def extract_year_from_title(title: str) -> Optional[int]:
    """Extrait l'année depuis le titre d'un communiqué IPC."""
    match = re.search(r"(19|20)\d{2}", title)
    return int(match.group(0)) if match else None

def get_session() -> requests.Session:
    """Crée une session HTTP avec un User-Agent de navigateur."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    return session

def fetch_paginated_news_urls(base_url: str, session: requests.Session,
                              con=None, full: bool = False) -> List[str]:
    """Parcourt les pages du site HCP et récupère les URLs des articles IPC."""
    news_urls = []
    start = 0
    consecutive_old = 0
    
    while True:
        url = f"{base_url}?start={start}" if start > 0 else base_url
        log.info(f"Récupération : {url}")
        
        try:
            resp = session.get(url, timeout=TIMEOUT)
            resp.raise_for_status()
        except Exception as e:
            log.error(f"Erreur HTTP : {e}")
            break
        
        soup = BeautifulSoup(resp.text, "lxml")
        article_links = []
        
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if not re.search(r"_a\d+\.html$", href):
                continue

            lien_texte = a.get_text(strip=True).lower()
            if not lien_texte:
                continue
            mots_cles = ["indice des prix", "consommation", "ipc"]
            if not any(mot in lien_texte for mot in mots_cles):
                continue

            full_url = href if href.startswith("http") else f"https://www.hcp.ma{href}"
            article_links.append(full_url)
        
        if not article_links:
            log.info("Aucun communiqué trouvé, fin de pagination.")
            break

        # MODE INCREMENTAL : le site liste du plus recent au plus ancien.
        # Des qu'une page ne contient QUE des articles deja traites, tout
        # ce qui suit l'est aussi -> inutile de continuer a paginer.
        if con is not None and not full and all(
            article_connu(con, u, ANNEE_MIN, extract_year_from_title)
            for u in article_links
        ):
            log.info("Page entierement deja traitee, fin de pagination (mode incremental).")
            break

        page_has_recent = False
        for article_url in article_links:
            if article_url not in news_urls:
                news_urls.append(article_url)
                year = extract_year_from_title(article_url)
                if year and year >= ANNEE_MIN:
                    page_has_recent = True
                elif not year:
                    page_has_recent = True
        
        if not page_has_recent:
            consecutive_old += 1
            if consecutive_old >= 2:
                log.info("Deux pages sans communiqués récents, arrêt.")
                break
        else:
            consecutive_old = 0
        
        start += PAGINATION_STEP
        time.sleep(1)
        
        if start > 500:
            log.warning("Limite de pagination (500), arrêt.")
            break
    
    log.info(f"Total communiqués : {len(news_urls)}")
    return news_urls

def is_valid_ipc_file(filename: str) -> bool:
    """Vérifie si le fichier est un IPC valide (.docx jusqu'a juillet 2026, .pdf ensuite)."""
    if not filename:
        return False
    clean_name = filename.strip().lower()
    return clean_name.startswith("ipc") and clean_name.endswith((".docx", ".pdf"))

def extract_download_url_fr(article_url: str, session: requests.Session) -> Optional[tuple[str, str]]:
    """Extrait le lien de téléchargement FR."""
    try:
        resp = session.get(article_url, timeout=TIMEOUT)
        resp.raise_for_status()
    except Exception as e:
        log.error(f"Erreur : {article_url} : {e}")
        return None
    
    soup = BeautifulSoup(resp.text, "lxml")
    
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "/attachment/" in href:
            filename = a.get_text(strip=True) or a.get("title", "")
            if is_valid_ipc_file(filename):
                download_url = href if href.startswith("http") else f"https://www.hcp.ma{href}"
                log.info(f"  → Fichier FR valide : {filename}")
                return (download_url, filename)
            else:
                log.info(f"  → Fichier ignoré (non IPC) : {filename}")
    
    log.warning(f"Aucun fichier IPC valide (.docx/.pdf) sur {article_url}")
    return None

def download_file_in_memory(url: str, session: requests.Session) -> Optional[bytes]:
    """Télécharge un fichier en mémoire sans le sauvegarder sur disque."""
    try:
        resp = session.get(url, timeout=TIMEOUT * 2)
        resp.raise_for_status()
        log.info(f"  ✓ Téléchargé en mémoire : {len(resp.content)} octets")
        return resp.content
    except Exception as e:
        log.error(f"  ✗ Erreur téléchargement {url} : {e}")
        return None

def classify_frequency(title: str) -> tuple[str, str]:
    """Classe la fréquence (mensuel/annuel) depuis le titre."""
    title_lower = title.lower()
    
    # Annuel
    if re.search(r"année\s+\d{4}", title_lower) or re.search(r"annuel", title_lower):
        year = extract_year_from_title(title)
        return ("annuel", f"Année-{year if year else '?'}")
    
    # Mensuel
    month_map = {
        "janvier": "Janvier", "février": "Février", "fevrier": "Février",
        "mars": "Mars", "avril": "Avril", "mai": "Mai", "juin": "Juin",
        "juillet": "Juillet", "aout": "Août", "août": "Août",
        "septembre": "Septembre", "octobre": "Octobre",
        "novembre": "Novembre", "décembre": "Décembre", "decembre": "Décembre"
    }
    
    for month_fr, month_clean in month_map.items():
        if month_fr in title_lower:
            year = extract_year_from_title(title)
            return ("mensuel", f"{month_clean}-{year if year else '?'}")
    
    year = extract_year_from_title(title)
    return ("mensuel", f"??-{year if year else '?'}")

def lire_tableaux(file_content: bytes) -> List[List[List[str]]]:
    """Retourne les tableaux du bulletin (.docx ou .pdf) : tableau -> lignes -> cellules.

    Dans un PDF, les cellules fusionnees valent None (au lieu d'etre
    repetees comme dans un .docx) : on les remplace par "".
    """
    from io import BytesIO
    if file_content[:4] == b"%PDF":
        with pdfplumber.open(BytesIO(file_content)) as pdf:
            return [
                [[(cellule or "").strip() for cellule in ligne] for ligne in tableau]
                for page in pdf.pages
                for tableau in page.extract_tables()
            ]
    doc = Document(BytesIO(file_content))
    return [
        [[cell.text.strip() for cell in row.cells] for row in table.rows]
        for table in doc.tables
    ]


def parse_ipc_from_memory(file_content: bytes, periode: str) -> List[Dict]:
    """Parse un bulletin IPC (.docx ou .pdf) et extrait TOUS les tableaux."""
    rows = []

    try:
        tables = lire_tableaux(file_content)
    except Exception as e:
        log.error(f"Erreur lecture du document en mémoire : {e}")
        return rows

    if not tables:
        return rows
    
    # ─────────────────────────────────────────────────────────────────────────────
    # Fonctions de nettoyage (en haut du fichier)
    # ─────────────────────────────────────────────────────────────────────────────

    def is_header_value(value: str) -> bool:
        """Détecte si une valeur est un en-tête."""
        if not value:
            return False

        value_lower = value.lower().strip()

        # 1. Mois (tous)
        mois_list = [
            "janvier", "février", "fevrier", "mars", "avril", "mai", "juin",
            "juillet", "aout", "août", "septembre", "octobre", "novembre", 
            "décembre", "decembre"
        ]
        if value_lower in mois_list:
            return True

        # 2. Mois + Année
        if re.match(r'^(janvier|février|fevrier|mars|avril|mai|juin|juillet|aout|août|septembre|octobre|novembre|décembre|decembre)\s+\d{4}$', value_lower):
            return True

        # 3. Année seule
        if re.match(r'^(19|20)\d{2}$', value_lower):
            return True

        # 4. "Var" et variantes
        if value_lower in ["var", "var.", "var.%", "variation"]:
            return True

        # 5. Mots-clés d'en-tête
        header_keywords = ["indice", "villes", "divisions", "évolution", "source", "moyen"]
        if value_lower in header_keywords:
            return True

        return False
    
   # Liste des noms de villes pour la détection
    villes_list = [
        "agadir", "casablanca", "fès", "fes", "kénitra", "kenitra", 
        "marrakech", "oujda", "rabat", "tétouan", "tetouan", "meknès", 
        "meknes", "tanger", "laâyoune", "laayoune", "dakhla", "guelmim", 
        "settat", "safi", "beni-mellal", "al-hoceima", "errachidia"
    ]
    
    for table_idx, table in enumerate(tables):
        log.info(f"  → Traitement du tableau {table_idx + 1}")
        
        # Détecter si c'est un tableau de villes
        is_ville_table = False
        for row_idx, row in enumerate(table):
            cells = [cell.lower() for cell in row]
            if cells:
                first_cell = cells[0]
                if any(ville in first_cell for ville in villes_list):
                    is_ville_table = True
                    break
        
        # Trouver la ligne de début des données
        start_row = 0
        for row_idx, row in enumerate(table):
            cells = [cell.lower() for cell in row]
            cell_text = ' '.join(cells)
            
            # Si la ligne contient des nombres, c'est probablement le début des données
            has_number = any(c.isdigit() for c in cell_text)
            
            # Mots-clés d'en-tête
            header_keywords = [
                "indice", "variation", "villes", "divisions", "évolution", "source", "var.%",
                "janvier", "février", "fevrier", "mars", "avril", "mai", "juin", 
                "juillet", "aout", "août", "septembre", "octobre", "novembre", "décembre", "decembre"
            ]
            
            is_header = any(keyword in cell_text for keyword in header_keywords)
            
            # Si on a des nombres ET que ce n'est pas un en-tête
            if has_number and not is_header:
                start_row = row_idx
                break
            
        
        for row_idx in range(start_row, len(table)):
            cells = table[row_idx]
            
            if len(cells) < 3:
                continue
            
            first_col = cells[0] if len(cells) > 0 else ""
            first_col_clean = first_col.strip()
            
            # Ignorer les lignes vides ou "Source"
            if not first_col_clean or "source" in first_col_clean.lower():
                continue
            
            # Garder "Ensemble" (= IPC national global) ; ignorer seulement les en-têtes
            if first_col_clean.lower() in ["villes", "divisions", "divisions de produits"]:
                continue
            
            # Vérifier que la ligne contient des données
            has_number = False
            for cell in cells[1:]:
                cell_clean = cell.replace(',', '.').replace(' ', '').replace('%', '')
                if cell_clean and any(c.isdigit() for c in cell_clean):
                    has_number = True
                    break
            
            if not has_number:
                continue
            
            def clean_val(val: str) -> str:
                if not val:
                    return ""
                val = val.replace(" ", "").replace(",", ".")
                if val.endswith("%"):
                    val = val[:-1]
                return val
            
            first_col_lower = first_col_clean.lower()
            
            # 🔥 IGNORER LES EN-TÊTES
            if first_col_lower in ["divisions de produits", "villes"]:
                continue
            
            if is_ville_table:
                # ──────────────────────────────────────────────────────────
                # TABLEAU DES VILLES
                # ──────────────────────────────────────────────────────────
                division = ""
                ville = first_col_clean
                
                indice = clean_val(cells[2]) if len(cells) > 2 else ""
                variation_mensuelle = clean_val(cells[3]) if len(cells) > 3 else ""
                variation_annuelle = ""
                indice_moyen_5_mois = clean_val(cells[5]) if len(cells) > 5 else ""
                variation_moyenne_5_mois = clean_val(cells[6]) if len(cells) > 6 else ""
                
                # 🔥 Ignorer les en-têtes de villes
                if ville.lower() in ["villes"]:
                    continue
                
            else:
                # ──────────────────────────────────────────────────────────
                # TABLEAU DES DIVISIONS
                # ──────────────────────────────────────────────────────────
                division = first_col_clean
                ville = ""
                
                if len(cells) == 4:
                    # Tableau 1 : [Division, Avril, Mai, Var%]
                    indice = clean_val(cells[2]) if len(cells) > 2 else ""
                    variation_mensuelle = clean_val(cells[3]) if len(cells) > 3 else ""
                    variation_annuelle = ""
                    indice_moyen_5_mois = ""
                    variation_moyenne_5_mois = ""
                    
                elif len(cells) >= 6:
                    # Tableau 2 : [Division, Mai2025, Mai2026, Var%, 2025, 2026, Var%]
                    indice = clean_val(cells[2]) if len(cells) > 2 else ""
                    variation_mensuelle = clean_val(cells[3]) if len(cells) > 3 else ""
                    indice_moyen_5_mois = clean_val(cells[5]) if len(cells) > 5 else ""
                    variation_moyenne_5_mois = clean_val(cells[6]) if len(cells) > 6 else ""
                    variation_annuelle = ""
                    
                else:
                    # Tableau générique
                    indice = clean_val(cells[1]) if len(cells) > 1 else ""
                    variation_mensuelle = clean_val(cells[2]) if len(cells) > 2 else ""
                    variation_annuelle = clean_val(cells[3]) if len(cells) > 3 else ""
                    indice_moyen_5_mois = clean_val(cells[4]) if len(cells) > 4 else ""
                    variation_moyenne_5_mois = clean_val(cells[5]) if len(cells) > 5 else ""
            
            
            
            #verifier est ce que l'indice n'est pas un chiffre
            

            # Dans le code
            if is_header_value(indice):
                continue

            if is_header_value(variation_mensuelle):
                continue

            if is_header_value(variation_annuelle):
                continue

            if is_header_value(indice_moyen_5_mois):
                continue

            if is_header_value(variation_moyenne_5_mois):
                continue
            if not division and not ville:
                continue
            
            rows.append({
                "periode": periode,
                "division": division,
                "ville": ville,
                "indice": indice,
                "variation_mensuelle": variation_mensuelle,
                "variation_annuelle": variation_annuelle,
                "indice_moyen_5_mois": indice_moyen_5_mois,
                "variation_moyenne_5_mois": variation_moyenne_5_mois
            })
    
    log.info(f"  → Total : {len(rows)} lignes extraites du document en mémoire")
    return rows

def main():
    log.info("=" * 60)
    log.info("IPC Scraper — Démarrage")
    log.info("=" * 60)
    
    session = get_session()
    total_parsed = 0
    full = mode_complet()
    log.info("Mode : %s", "COMPLET (--full)" if full else "incremental (nouveaux documents seulement)")

    # Connexion BDD
    try:
        from scraping.common.data_lake import DB_PATH as DB_PATH_MGR, creer_data_lake
        import duckdb
        if not DB_PATH_MGR.exists():
            log.info("Création de la BDD...")
            creer_data_lake()
        con = duckdb.connect(str(DB_PATH_MGR))
        log.info(f"DuckDB connected to {DB_PATH_MGR}")
    except ImportError as e:
        log.error(f"Impossible d'importer duckdb_manager : {e}")
        con = None
    
    article_urls = fetch_paginated_news_urls(BASE_URL, session, con=con, full=full)

    if not article_urls:
        log.info("Rien de nouveau a traiter.")
        if con:
            con.close()
        return

    for article_url in article_urls:
        log.info(f"\nTraitement : {article_url}")

        # anti-doublon EN AMONT : URL d'article deja ingeree avec succes ?
        # On evite ainsi la requete de la page ET le telechargement du fichier.
        if con is not None and url_deja_traitee(con, article_url):
            log.info("  -> deja traite (URL connue), ignore.")
            continue

        # Titre
        try:
            resp = session.get(article_url, timeout=TIMEOUT)
            soup = BeautifulSoup(resp.text, "lxml")
            title_tag = soup.find("h1") or soup.find("title")
            title = title_tag.get_text(strip=True) if title_tag else ""
            log.info(f"  → Titre : {title[:80]}...")
        except Exception:
            title = ""
        
        # Année
        year = extract_year_from_title(title)
        if year and year < ANNEE_MIN:
            log.info(f"  → Antérieur à {ANNEE_MIN} ({year}), ignoré.")
            continue
        
        # Fréquence & période
        frequency, periode = classify_frequency(title)
        log.info(f"  → Fréquence : {frequency}, Période : {periode}")
        
        # Téléchargement en mémoire
        download_info = extract_download_url_fr(article_url, session)
        if not download_info:
            continue

        download_url, filename = download_info
        file_content = download_file_in_memory(download_url, session)
        if not file_content:
            continue

        sha256_hash = hashlib.sha256(file_content).hexdigest()
        fmt = "pdf" if file_content[:4] == b"%PDF" else "docx"
        log.info(f"  → SHA256 : {sha256_hash[:16]}...")
        
        # BDD
        statut_manifeste = "succes"
        if con:
            try:
                existing = con.execute(
                    "SELECT hash_fichier FROM raw._manifeste_ingestion WHERE hash_fichier = ?",
                    [sha256_hash]
                ).fetchone()
                
                if existing:
                    log.info(f"  → Déjà ingéré, skip.")
                    continue
                
                ipc_rows = parse_ipc_from_memory(file_content, periode)
                
                if not ipc_rows:
                    log.warning(f"  → Aucune donnée extraite")
                    statut_manifeste = "echec"
                else:
                    total_parsed += len(ipc_rows)
                    
                    values = []
                    params = []
                    for row in ipc_rows:
                        values.append("(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
                        params.extend([
                            article_url, filename, sha256_hash, fmt, periode,
                            row["periode"], row["division"], row["ville"],
                            row["indice"], row["variation_mensuelle"],
                            row["variation_annuelle"], row["indice_moyen_5_mois"],
                            row["variation_moyenne_5_mois"]
                        ])
                    
                    insert_sql = f"""
                        INSERT INTO raw.raw_ipc (
                            _source_url, _source_fichier, _hash_fichier, _format_source, _periode_publication,
                            periode, division, ville, indice, variation_mensuelle, variation_annuelle,
                            indice_moyen_5_mois, variation_moyenne_5_mois
                        )
                        VALUES {','.join(values)}
                    """
                    con.execute(insert_sql, params)
                    log.info(f"  → {len(ipc_rows)} lignes insérées dans raw.raw_ipc")
                
                con.execute("""
                    INSERT INTO raw._manifeste_ingestion (
                        hash_fichier, indicateur, source_url, source_fichier, format_source,
                        periode_publication, nb_lignes, statut
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    sha256_hash, "IPC", article_url, filename, fmt,
                    periode, len(ipc_rows), statut_manifeste
                ])
                log.info(f"  → Manifeste mis à jour (statut={statut_manifeste})")
                
            except Exception as e:
                log.error(f"  → Erreur BDD : {e}")
                import traceback
                traceback.print_exc()
        else:
            ipc_rows = parse_ipc_from_memory(file_content, periode)
            if ipc_rows:
                total_parsed += len(ipc_rows)
    
    if con:
        con.commit()
        con.close()
        log.info("BDD fermée.")
    
    log.info("\n" + "=" * 60)
    log.info(f"IPC Scraper — Terminé")
    log.info(f"Lignes extraites : {total_parsed}")
    log.info("=" * 60)

if __name__ == "__main__":
    main()