#!/usr/bin/env python3
"""
ipi_scraper.py — Scraping des communiqués IPI (Indices de Production Industrielle) du HCP.

Télécharge les fichiers .docx en mémoire, extrait les données du premier tableau
et les insère dans raw.raw_ipi.

Usage :
    python -m src.scraping.ipi_scraper
"""

import re
import time
import hashlib
import logging
from pathlib import Path
from typing import Optional, Dict, List

import requests
from bs4 import BeautifulSoup
from docx import Document
import pdfplumber
from scraping.common.data_lake import url_deja_traitee, article_connu, mode_complet

# ─────────────────────────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────────────────────────

BASE_URL = "https://www.hcp.ma/Actualite-Indices-de-la-production-industrielle-IPI_r625.html"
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
    """Extrait l'année depuis le titre d'un communiqué IPI."""
    match = re.search(r"(19|20)\d{2}", title)
    return int(match.group(0)) if match else None


def extract_trimestre_from_title(title: str) -> Optional[str]:
    """Extrait le trimestre depuis le titre d'un communiqué IPI."""
    title_lower = title.lower()
    year = extract_year_from_title(title)
    if not year:
        return None
    
    if "premier" in title_lower or "1er" in title_lower:
        return f"T1-{year}"
    elif "deuxième" in title_lower or "deuxieme" in title_lower or "2e" in title_lower:
        return f"T2-{year}"
    elif "troisième" in title_lower or "troisieme" in title_lower or "3e" in title_lower:
        return f"T3-{year}"
    elif "quatrième" in title_lower or "quatrieme" in title_lower or "4e" in title_lower:
        return f"T4-{year}"
    return f"T?-{year}"


def get_session() -> requests.Session:
    """Crée une session HTTP avec un User-Agent de navigateur."""
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    return session


def is_valid_ipi_file(filename: str) -> bool:
    """Vérifie si le fichier est un IPI valide (.docx jusqu'a T1-2026, .pdf ensuite)."""
    if not filename:
        return False
    clean_name = filename.strip().lower()
    return clean_name.startswith("ipiem") and clean_name.endswith((".docx", ".pdf"))


def fetch_paginated_news_urls(base_url: str, session: requests.Session,
                              con=None, full: bool = False) -> List[str]:
    """Parcourt les pages du site HCP et récupère les URLs des articles IPI."""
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
            
            mots_cles = ["indice de la production", "trimestre", "ipi", "ipiem"]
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
            if is_valid_ipi_file(filename):
                download_url = href if href.startswith("http") else f"https://www.hcp.ma{href}"
                log.info(f"  → Fichier FR valide : {filename}")
                return (download_url, filename)
            else:
                log.debug(f"  → Fichier ignoré (non IPI) : {filename}")
    
    log.warning(f"Aucun fichier IPI valide (.docx/.pdf) sur {article_url}")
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


# Ligne du tableau IPI dans le texte d'un PDF : "<secteur> <indice T-1 an> <indice T> <var %>"
LIGNE_IPI_PDF = re.compile(r"^(.*?)\s*(-?\d+,\d+)\s+(-?\d+,\d+)\s+(-?\d+,\d+)$")


def parse_ipi_pdf(file_content: bytes, periode: str) -> List[Dict]:
    """Parse un bulletin IPI au format PDF (publie ainsi depuis T2-2026).

    pdfplumber decoupe mal ce tableau en cellules : on lit donc le texte
    ligne par ligne, entre l'en-tete "SECTEUR ET BRANCHE" et le tableau
    suivant ("EVOLUTION TRIMESTRIELLE"). Les libelles longs sont coupes
    sur plusieurs lignes : une ligne sans chiffres qui commence par une
    minuscule complete le secteur precedent, sinon elle debute le suivant.
    """
    from io import BytesIO
    with pdfplumber.open(BytesIO(file_content)) as pdf:
        lignes = []
        for page in pdf.pages:
            lignes.extend((page.extract_text() or "").splitlines())
    rows = lignes_vers_lignes_ipi(lignes, periode)
    log.info(f"  → {len(rows)} lignes extraites du PDF")
    return rows


def lignes_vers_lignes_ipi(lignes: List[str], periode: str) -> List[Dict]:
    """Extrait les lignes du tableau IPI a partir du texte du PDF (voir parse_ipi_pdf)."""
    rows, debut_libelle, dans_tableau = [], [], False
    for ligne in (l.strip() for l in lignes):
        if ligne.upper().startswith("SECTEUR ET BRANCHE"):
            dans_tableau = True
            continue
        if not dans_tableau:
            continue
        if ligne.upper().startswith("EVOLUTION TRIMESTRIELLE"):
            break
        # en-tetes et numeros de page repetes a chaque page
        if not ligne or re.fullmatch(r"-\d+-", ligne) or ligne.upper().startswith("INDICE DE LA PRODUCTION"):
            continue

        m = LIGNE_IPI_PDF.match(ligne)
        if m:
            secteur = " ".join(debut_libelle + [m.group(1)]).strip()
            debut_libelle = []
            rows.append({
                "periode": periode,
                "secteur": secteur,
                "indice": m.group(3).replace(",", "."),
                "variation": m.group(4).replace(",", "."),
            })
        elif ligne[0].islower() and rows and not debut_libelle:
            rows[-1]["secteur"] += " " + ligne
        else:
            debut_libelle.append(ligne)

    return rows


def parse_ipi_from_memory(file_content: bytes, periode: str) -> List[Dict]:
    """
    Parse un bulletin IPI (.docx ou .pdf) et extrait le PREMIER tableau.
    """
    if file_content[:4] == b"%PDF":
        return parse_ipi_pdf(file_content, periode)

    rows = []
    
    try:
        from io import BytesIO
        doc = Document(BytesIO(file_content))
    except Exception as e:
        log.error(f"Erreur lecture du document en mémoire : {e}")
        return rows
    
    if not doc.tables:
        return rows
    
    # 🔥 Prendre UNIQUEMENT le premier tableau
    table = doc.tables[0]
    log.info("  → Extraction du premier tableau uniquement")
    
    # Détecter la ligne de début des données
    start_row = 0
    
    for row_idx, row in enumerate(table.rows):
        cells = [cell.text.strip().lower() for cell in row.cells]
        cell_text = ' '.join(cells)
        
        header_keywords = ["secteur", "indice", "variation", "trimestre", "production", "industrielle"]
        is_header = any(keyword in cell_text for keyword in header_keywords)
        has_number = any(c.isdigit() for c in cell_text)
        
        if has_number and not is_header:
            start_row = row_idx
            break
    
    if start_row == 0:
        start_row = 1
    
    # Vérifier la première ligne
    if start_row < len(table.rows):
        first_row_cells = [cell.text.strip().lower() for cell in table.rows[start_row].cells]
        if any("secteur" in cell for cell in first_row_cells):
            start_row += 1
    
    # Extraire les données
    for row_idx in range(start_row, len(table.rows)):
        row = table.rows[row_idx]
        cells = [cell.text.strip() for cell in row.cells]
        
        if len(cells) < 2:
            continue
        
        first_col = cells[0] if len(cells) > 0 else ""
        if not first_col.strip():
            continue
        
        if "source" in first_col.lower():
            continue
        
        # Vérifier que la ligne contient des nombres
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
        
        secteur = first_col.strip()
        indice = ""
        variation = ""
        
        # Structure typique : [Secteur, Indice, Variation]
        # ou [Secteur, Indice_T-1 an, Indice_T, Variation] : l'indice de la
        # periode est la 3e colonne (la 2e est celui de l'annee precedente).
        if len(cells) == 2:
            indice = clean_val(cells[1]) if len(cells) > 1 else ""
        elif len(cells) == 3:
            indice = clean_val(cells[1]) if len(cells) > 1 else ""
            variation = clean_val(cells[2]) if len(cells) > 2 else ""
        elif len(cells) >= 4:
            indice = clean_val(cells[2])
            variation = clean_val(cells[3])
        
        # Ignorer les en-têtes
        if secteur.lower() in ["secteur", "indice", "variation", "trimestre"]:
            continue
        
        if not secteur or (not indice and not variation):
            continue
        
        rows.append({
            "periode": periode,
            "secteur": secteur,
            "indice": indice,
            "variation": variation
        })
    
    log.info(f"  → {len(rows)} lignes extraites du document en mémoire")
    return rows


def main():
    log.info("=" * 60)
    log.info("IPI Scraper — Démarrage")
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
        
        # Période
        periode = extract_trimestre_from_title(title)
        if not periode:
            periode = f"T?-{year}" if year else "T?-?"
        log.info(f"  → Période : {periode}")
        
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
                
                ipi_rows = parse_ipi_from_memory(file_content, periode)
                
                if not ipi_rows:
                    log.warning(f"  → Aucune donnée extraite")
                    statut_manifeste = "echec"
                else:
                    total_parsed += len(ipi_rows)
                    
                    values = []
                    params = []
                    for row in ipi_rows:
                        values.append("(?, ?, ?, ?, ?, ?, ?, ?, ?)")
                        params.extend([
                            article_url,          # _source_url
                            filename,             # _source_fichier
                            sha256_hash,          # _hash_fichier
                            fmt,                  # _format_source
                            periode,              # _periode_publication
                            periode,              # periode
                            row["secteur"],       # secteur
                            row["indice"],        # indice
                            row["variation"]      # variation
                        ])
                    
                    insert_sql = f"""
                        INSERT INTO raw.raw_ipi (
                            _source_url, _source_fichier, _hash_fichier, _format_source,
                            _periode_publication, periode, secteur, indice, variation
                        )
                        VALUES {','.join(values)}
                    """
                    con.execute(insert_sql, params)
                    log.info(f"  → {len(ipi_rows)} lignes insérées dans raw.raw_ipi")
                
                con.execute("""
                    INSERT INTO raw._manifeste_ingestion (
                        hash_fichier, indicateur, source_url, source_fichier, format_source,
                        periode_publication, nb_lignes, statut
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    sha256_hash,
                    "IPI",
                    article_url,
                    filename,
                    fmt,
                    periode,
                    len(ipi_rows),
                    statut_manifeste
                ])
                log.info(f"  → Manifeste mis à jour (statut={statut_manifeste})")
                
            except Exception as e:
                log.error(f"  → Erreur BDD : {e}")
                import traceback
                traceback.print_exc()
        else:
            ipi_rows = parse_ipi_from_memory(file_content, periode)
            if ipi_rows:
                total_parsed += len(ipi_rows)
    
    if con:
        con.commit()
        con.close()
        log.info("BDD fermée.")
    
    log.info("\n" + "=" * 60)
    log.info(f"IPI Scraper — Terminé")
    log.info(f"Lignes extraites : {total_parsed}")
    log.info("=" * 60)


if __name__ == "__main__":
    main()