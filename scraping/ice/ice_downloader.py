import requests
from bs4 import BeautifulSoup
import os
import hashlib
import json
import io
import zipfile
from scraping.common.data_lake import mode_complet

FICHIERS_ICE = [
    {
        "nom": "ice_importations_trimestriel",
        "url": "https://www.hcp.ma/Indice-du-commerce-exterieur-ICE-des-importations-trimestriel-Base-2019_a3544.html",
    },
    {
        "nom": "ice_exportations_trimestriel",
        "url": "https://www.hcp.ma/Indice-du-commerce-exterieur-ICE-des-exportations-trimestriel-Base-2019_a3546.html",
    },
    {
        "nom": "ice_importations_annuel",
        "url": "https://www.hcp.ma/Indice-du-commerce-exterieur-ICE-des-importations-annuel-Base-2019_a3545.html",
    },
    {
        "nom": "ice_exportations_annuel",
        "url": "https://www.hcp.ma/Indice-du-commerce-exterieur-ICE-des-exportations-annuel-Base-2019_a3547.html",
    },
]

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def trouver_lien_fichier(page_url):
    """Trouve le lien 'le fichier de donnees' (export Google Sheets) sur la page."""
    resp = requests.get(page_url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    for a in soup.find_all("a", href=True):
        texte = a.get_text(strip=True).lower()
        if "fichier de donn" in texte:
            return a["href"]
    return None


def empreinte_xlsx(octets):
    """Ignore les metadonnees ZIP volatiles d'un XLSX exporte par Google."""
    empreinte = hashlib.sha256()
    try:
        with zipfile.ZipFile(io.BytesIO(octets)) as archive:
            noms = sorted(
                nom for nom in archive.namelist()
                if not nom.startswith("docProps/")
                and nom != "xl/calcChain.xml"
            )
            for nom in noms:
                empreinte.update(nom.encode("utf-8"))
                empreinte.update(archive.read(nom))
    except (zipfile.BadZipFile, OSError):
        return hashlib.sha256(octets).digest()
    return empreinte.digest()

def telecharger_fichier(url_export, nom, download_dir):
    """Telecharge le XLSX uniquement s'il a change (ETag/Last-Modified)."""
    if "format=" not in url_export:
        separateur = "&" if "?" in url_export else "?"
        url_export = f"{url_export}{separateur}format=xlsx"

    chemin = os.path.join(download_dir, f"{nom}.xlsx")
    chemin_cache = f"{chemin}.http.json"
    entetes = dict(HEADERS)

    if os.path.exists(chemin) and os.path.exists(chemin_cache) and not mode_complet():
        try:
            with open(chemin_cache, encoding="utf-8") as f:
                cache = json.load(f)
            if cache.get("etag"):
                entetes["If-None-Match"] = cache["etag"]
            if cache.get("last_modified"):
                entetes["If-Modified-Since"] = cache["last_modified"]
        except (OSError, ValueError):
            cache = {}

    resp = requests.get(url_export, headers=entetes, timeout=30)
    if resp.status_code == 304:
        print("  Aucun nouveau fichier : le serveur confirme que le XLSX est inchange.")
        return chemin
    resp.raise_for_status()

    if os.path.exists(chemin) and not mode_complet():
        with open(chemin, "rb") as f:
            contenu_precedent = f.read()
        if empreinte_xlsx(contenu_precedent) == empreinte_xlsx(resp.content):
            print("  Donnees ICE inchangees, lecture et chargement evites.")
            with open(chemin_cache, "w", encoding="utf-8") as f:
                json.dump({
                    "etag": resp.headers.get("ETag"),
                    "last_modified": resp.headers.get("Last-Modified"),
                }, f)
            return chemin

    with open(chemin, "wb") as f:
        f.write(resp.content)
    with open(chemin_cache, "w", encoding="utf-8") as f:
        json.dump({
            "etag": resp.headers.get("ETag"),
            "last_modified": resp.headers.get("Last-Modified"),
        }, f)
    return chemin


def run():
    print("=" * 60)
    print("TELECHARGEMENT ICE")
    print("=" * 60)

    download_dir = os.path.abspath("data/raw")
    os.makedirs(download_dir, exist_ok=True)

    succes = 0
    for fichier in FICHIERS_ICE:
        print(f"\nTraitement : {fichier['nom']}")
        lien = trouver_lien_fichier(fichier["url"])

        if not lien:
            print("  Lien du fichier introuvable sur la page.")
            continue

        print(f"  Lien trouve : {lien[:80]}...")
        chemin = telecharger_fichier(lien, fichier["nom"], download_dir)
        taille = os.path.getsize(chemin)
        print(f"  Telecharge : {chemin} ({taille} octets)")
        succes += 1

    print("\n" + "=" * 30)
    print(f"Telecharges : {succes}/{len(FICHIERS_ICE)}")
    print("=" * 30)


if __name__ == "__main__":
    run()