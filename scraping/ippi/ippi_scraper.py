"""
CHNO KAYDIR HAD L-FICHIER
Had l-script kayjma3 la liste dyal ga3 l-bulletins dyal IPPI (l'indice
dyal les prix f lproduction industrielle) li kaynchorhom lHCP, mn
Janvier 2020 hetta daba — teqriban 77 bulletin.

Mazal makaytéléchargérch les fichiers: ghir kaywejjed "inventaire", ya3ni
la liste dyal les adresses fin ghadi tl9a kol bulletin. Le téléchargement
kaydiro lscript lakhor (ippi_loader.py).

COMMENT ÇA MARCHE, EN 3 TEMPS

    1) Le HCP publie ses bulletins sur une page "Actualité", comme un blog :
    une liste de notes, la plus récente en haut. Cette liste est découpée
    en pages (page 1, 2, 3...). Le script parcourt ces pages une par une
    et s'arrête dès qu'il atteint une note d'avant 2020.

    2) Pour chaque note, il garde l'adresse de sa page et son année.

    3) Il entre ensuite dans la page de chaque note pour y trouver le lien
    du fichier Word en français (le bouton "Télécharger").

À la fin, il enregistre tout dans data/inventaire_ippi.json : pour chaque
mois, son année, l'adresse de sa page, et le lien de son fichier.

CHI PIÈGES F SITE DYAL HCP (bach tfhem chi khtiyarat f l-code)
- Les pages kaytbe3o b ?start=0, 5, 10... (5 notes f kol page).
- Les titres ne sont pas réguliers : le mois "d'Avril" s'écrit avec une
  apostrophe, certains vieux titres ajoutent "(BASE 100: 2018)", parfois
  l'année est collée au mois. On lit donc l'année comme le PREMIER groupe
  de 4 chiffres du titre.
- Kol note 3endha fichier français W fichier Arabe. Smiyt lfichier
  français kattbeddel mn chher lchher (_Fr.docx, (version Fr), (Fr).docx...).
  3iwad ma n9elbo 3la "fr", kan7tafdo b lfichier li ma kaysalich b "ar" —
  hadi a7san w fiha ti9a ktar.

MODE INCREMENTAL (nouveau)
    - 1er lancement (pas d'inventaire sur disque) : tout est scrape.
    - Lancements suivants : on relit data/inventaire_ippi.json, on ne
      parcourt les pages de liste que jusqu'a la 1re page ne contenant que
      des notes deja connues (liste = du plus recent au plus ancien), et on
      n'ouvre que les pages des NOUVELLES notes (ou de celles dont le
      fichier n'avait pas ete trouve).
    - Rescrape complet force : HCP_FULL_REFRESH=1 (ou run.py --full).

"""

import json
import os
import re
import requests
from bs4 import BeautifulSoup

adresse_base = "https://www.hcp.ma/Actualite-Indices-des-prix-a-la-production-industrielle-IPPI_r354.html?start="
CHEMIN_INVENTAIRE = "data/inventaire_ippi.json"
ANNEE_MIN = 2020


def charger_inventaire_existant():
    """Retourne {url_note: note} depuis le JSON, ou {} s'il n'existe pas."""
    if not os.path.exists(CHEMIN_INVENTAIRE):
        return {}
    try:
        with open(CHEMIN_INVENTAIRE, encoding="utf-8") as f:
            return {n["url"]: n for n in json.load(f)}
    except (OSError, ValueError, KeyError):
        return {}


def lister_notes(connues, full):
    """Parcourt les pages de liste ; s'arrete aux notes deja connues."""
    notes = []
    numero_page = 0
    while True:
        url = adresse_base + str(numero_page * 5)
        soup = BeautifulSoup(requests.get(url).text, "html.parser")

        stop = False
        notes_page = []
        for lien in soup.find_all("a"):
            titre = lien.get_text().strip()
            if "du mois d" in titre:
                annee = int(re.findall(r"\d{4}", titre)[0])
                if annee < ANNEE_MIN:
                    stop = True
                else:
                    notes_page.append({"annee": annee, "url": lien.get("href")})
        notes.extend(notes_page)
        print("Page", numero_page + 1, "lue —", len(notes), "notes vues")

        # incremental : page 100 % connue (fichier deja trouve) -> la suite l'est aussi
        if (not full and notes_page and not stop and
                all(n["url"] in connues and connues[n["url"]].get("fichier")
                    for n in notes_page)):
            print("Page deja entierement connue, fin de pagination (mode incremental).")
            break
        if stop:
            break
        numero_page += 1
    return notes


def trouver_fichier_fr(url_note):
    soup = BeautifulSoup(requests.get("https://www.hcp.ma" + url_note).text, "html.parser")
    for lien in soup.find_all("a"):
        href = lien.get("href")
        if href and "/attachment/" in href:
            fin = lien.get_text().strip().lower().rstrip(").docx ")
            if not fin.endswith("ar"):
                return href
    return None


def main():
    full = os.environ.get("HCP_FULL_REFRESH", "").lower() in ("1", "true", "yes")
    existants = {} if full else charger_inventaire_existant()
    print("Mode :", "COMPLET" if full or not existants else "incremental",
          f"({len(existants)} notes deja en inventaire)")

    vues = lister_notes(existants, full)

    # pour chaque note vue : reutiliser le fichier connu, sinon aller le chercher
    resultat, manquants, nouvelles = [], [], 0
    for i, note in enumerate(vues):
        connue = existants.get(note["url"])
        if connue and connue.get("fichier"):
            note["fichier"] = connue["fichier"]
        else:
            note["fichier"] = trouver_fichier_fr(note["url"])
            nouvelles += 1
            print(f"{i+1}/{len(vues)}  {note['annee']}  {note['fichier']}")
        if note["fichier"] is None:
            manquants.append(note["url"])
        resultat.append(note)

    # conserver les notes plus anciennes deja inventoriees (non revues car pagination arretee)
    vues_urls = {n["url"] for n in resultat}
    resultat += [n for u, n in existants.items() if u not in vues_urls]

    os.makedirs(os.path.dirname(CHEMIN_INVENTAIRE), exist_ok=True)
    with open(CHEMIN_INVENTAIRE, "w", encoding="utf-8") as f:
        json.dump(resultat, f, ensure_ascii=False, indent=2)

    print("---")
    print(f"Nouvelles notes traitees : {nouvelles}")
    print("Introuvables :", manquants)
    print("Inventaire sauvegarde :", len(resultat), "notes")


if __name__ == "__main__":
    main()
