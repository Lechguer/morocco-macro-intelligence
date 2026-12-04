import requests
from bs4 import BeautifulSoup
import pandas as pd
import os
import re
import time

BASE_URL = "https://www.hcp.ma"
ICE_URL = "https://www.hcp.ma/Indices-du-commerce-exterieur-ICE_r358.html"

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

def get_all_article_links():
    """Récupère tous les liens des articles ICE"""
    all_links = []
    pages = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50]

    for start in pages:
        url = ICE_URL if start == 0 else f"{ICE_URL}?start={start}"
        print(f"📄 Scan page (start={start})...")
        
        response = requests.get(url, headers=headers)
        if response.status_code != 200:
            print(f"   Erreur {response.status_code}")
            continue

        soup = BeautifulSoup(response.content, 'html.parser')

        for a in soup.find_all('a', href=True):
            href = a['href']
            if ('commerce-exterieur' in href.lower() or 
                'indices-du-commerce' in href.lower() or
                'indice-du-commerce' in href.lower()) and '_a' in href:
                full_url = BASE_URL + href if not href.startswith('http') else href
                if full_url not in all_links and full_url != ICE_URL:
                    all_links.append(full_url)

        time.sleep(0.5)

    print(f"\n {len(all_links)} articles trouvés au total")
    return all_links

def extract_annee_trimestre(url, texte):
    """Extrait l'année et le trimestre depuis l'URL et le texte"""
    annee = None
    trimestre = None

    match_annee = re.search(r'(\d{4})', url)
    if match_annee:
        a = int(match_annee.group(1))
        if 2013 <= a <= 2026:
            annee = a

    if 'premier' in url.lower() or 'first' in url.lower():
        trimestre = 1
    elif 'deuxieme' in url.lower() or 'deuxi' in url.lower():
        trimestre = 2
    elif 'troisieme' in url.lower() or 'troisi' in url.lower():
        trimestre = 3
    elif 'quatrieme' in url.lower() or 'quatri' in url.lower():
        trimestre = 4

    if not trimestre:
        match_t = re.search(
            r'(premier|deuxi[eè]me|troisi[eè]me|quatri[eè]me).{0,10}trimestre.{0,10}(\d{4})',
            texte, re.IGNORECASE
        )
        if match_t:
            mots = {'premier': 1, 'deuxième': 2, 'deuxieme': 2,
                    'troisième': 3, 'troisieme': 3, 'quatrième': 4, 'quatrieme': 4}
            trimestre = mots.get(match_t.group(1).lower())
            if match_t.group(2):
                annee = int(match_t.group(2))

    return annee, trimestre

def scrape_article(url):
    """Scrape un article ICE et extrait les données"""
    response = requests.get(url, headers=headers)
    if response.status_code != 200:
        return None

    soup = BeautifulSoup(response.content, 'html.parser')
    texte = soup.get_text()

    annee, trimestre = extract_annee_trimestre(url, texte)

    match_imp = re.search(
        r'importation.{0,30}(hausse|baisse).{0,10}(\d+[,\.]\d+)%',
        texte, re.IGNORECASE
    )
    if match_imp:
        signe = 1 if match_imp.group(1).lower() == 'hausse' else -1
        var_import = signe * float(match_imp.group(2).replace(',', '.'))
    else:
        var_import = None

    match_exp = re.search(
        r'exportation.{0,30}(hausse|baisse).{0,10}(\d+[,\.]\d+)%',
        texte, re.IGNORECASE
    )
    if match_exp:
        signe = 1 if match_exp.group(1).lower() == 'hausse' else -1
        var_export = signe * float(match_exp.group(2).replace(',', '.'))
    else:
        var_export = None

    match_val_imp = re.search(
        r'importation.{0,100}s\'est.{0,20}(?:établi|fixé).{0,10}(?:à|a)\s+(\d{2,3}[,\.]\d)',
        texte, re.IGNORECASE
    )
    ice_import = float(match_val_imp.group(1).replace(',', '.')) if match_val_imp else None

    match_val_exp = re.search(
        r'exportation.{0,100}s\'est.{0,20}(?:établi|fixé).{0,10}(?:à|a)\s+(\d{2,3}[,\.]\d)',
        texte, re.IGNORECASE
    )
    ice_export = float(match_val_exp.group(1).replace(',', '.')) if match_val_exp else None

    titre = soup.find('h1') or soup.find('h2')
    periode = titre.get_text().strip()[:100] if titre else f"T{trimestre} {annee}"

    return {
        'periode': periode,
        'annee': annee,
        'trimestre': trimestre,
        'variation_importations': var_import,
        'variation_exportations': var_export,
        'ice_importations': ice_import,
        'ice_exportations': ice_export,
        'url': url
    }

def run():
    print("=" * 55)
    print("   SCRAPER ICE - Haut Commissariat au Plan")
    print("   Période : 2020 - 2026")          # ← changé
    print("=" * 55)

    links = get_all_article_links()

    # ← changé : 2020 → 2027
    links_filtres = [l for l in links if any(str(y) in l for y in range(2020, 2027))]
    print(f" Après filtre 2020-2026 : {len(links_filtres)} articles\n")  # ← changé

    if not links_filtres:
        print(" Aucun article trouvé pour 2020-2026")  # ← changé
        return

    resultats = []
    for i, url in enumerate(links_filtres):
        print(f"[{i+1}/{len(links_filtres)}] {url[-70:]}")
        data = scrape_article(url)
        if data:
            resultats.append(data)
            print(f"    T{data['trimestre']} {data['annee']} | "
                  f"Var.Import={data['variation_importations']}% | "
                  f"Var.Export={data['variation_exportations']}%")
        else:
            print(f"    Données non trouvées")
        time.sleep(0.5)

    if not resultats:
        print(" Aucune donnée collectée")
        return

    os.makedirs('data/raw', exist_ok=True)
    df = pd.DataFrame(resultats)
    df = df.sort_values(['annee', 'trimestre'])
    df.to_csv('data/raw/ice_data.csv', index=False, encoding='utf-8')

    print(f"\n{'='*55}")
    print(f" RÉSUMÉ FINAL :")
    print(f"   Total articles  : {len(df)}")
    print(f"   Années couvertes: {df['annee'].min()} → {df['annee'].max()}")  # ← affichera 2020→2026
    print(f"   Avec var.import : {df['variation_importations'].notna().sum()}")
    print(f"   Avec var.export : {df['variation_exportations'].notna().sum()}")
    print(f"\n Sauvegardé dans data/raw/ice_data.csv")

if __name__ == "__main__":
    run()