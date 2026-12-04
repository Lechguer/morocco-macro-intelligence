import pandas as pd
import os

def read_trimestriel(filepath, type_ice):
    """Lit un fichier Excel ICE trimestriel"""
    print(f" Lecture : {filepath}")
    
    df = pd.read_excel(filepath, sheet_name=0, header=None)
    
    # Les headers sont à la ligne 20, données à partir de 22
    headers = df.iloc[20].tolist()
    data = df.iloc[22:].copy()
    data.columns = range(len(data.columns))
    
    # Colonne 1 = Trimestre, dernière colonne = valeur globale ICE
    resultats = []
    for _, row in data.iterrows():
        trimestre = str(row[1]).strip()
        if pd.isna(row[1]) or trimestre == 'nan':
            continue
        
        # Extraire année et numéro trimestre
        # Format : "2021T1" → annee=2021, trimestre=1
        if len(trimestre) == 6 and 'T' in trimestre:
            annee = int(trimestre[:4])
            trim = int(trimestre[5])
            
            # Filtre 2021-2025
            if 2020 <= annee <= 2026:
                # Valeur ICE globale = dernière colonne non nulle
                valeur = row[10] if not pd.isna(row[10]) else None
                
                # Secteurs détaillés
                resultats.append({
                    'trimestre': trimestre,
                    'annee': annee,
                    'num_trimestre': trim,
                    'alimentation': row[2] if not pd.isna(row[2]) else None,
                    'energie': row[3] if not pd.isna(row[3]) else None,
                    'produits_bruts_origine': row[4] if not pd.isna(row[4]) else None,
                    'produits_bruts_mineraux': row[5] if not pd.isna(row[5]) else None,
                    'demi_produits': row[6] if not pd.isna(row[6]) else None,
                    'produits_finis_equipement': row[7] if not pd.isna(row[7]) else None,
                    'produits_finis_equipement_agri': row[8] if not pd.isna(row[8]) else None,
                    'produits_finis_consommation': row[9] if not pd.isna(row[9]) else None,
                    'ice_global': valeur,
                    'type': type_ice
                })
    
    df_result = pd.DataFrame(resultats)
    print(f"   {len(df_result)} lignes extraites ({annee if resultats else 'N/A'})")
    return df_result

def read_annuel(filepath, type_ice):
    """Lit un fichier Excel ICE annuel"""
    print(f" Lecture : {filepath}")
    
    df = pd.read_excel(filepath, sheet_name=0, header=None)
    
    resultats = []
    for idx in range(20, len(df)):
        row = df.iloc[idx]
        annee_val = str(row[1]).strip() if not pd.isna(row[1]) else ''
        
        if annee_val.isdigit() and 2020 <= int(annee_val) <= 2026:
            annee = int(annee_val)
            valeur = row[10] if not pd.isna(row[10]) else None
            
            resultats.append({
                'annee': annee,
                'alimentation': row[2] if not pd.isna(row[2]) else None,
                'energie': row[3] if not pd.isna(row[3]) else None,
                'produits_bruts_origine': row[4] if not pd.isna(row[4]) else None,
                'produits_bruts_mineraux': row[5] if not pd.isna(row[5]) else None,
                'demi_produits': row[6] if not pd.isna(row[6]) else None,
                'produits_finis_equipement': row[7] if not pd.isna(row[7]) else None,
                'produits_finis_equipement_agri': row[8] if not pd.isna(row[8]) else None,
                'produits_finis_consommation': row[9] if not pd.isna(row[9]) else None,
                'ice_global': valeur,
                'type': type_ice
            })
    
    df_result = pd.DataFrame(resultats)
    print(f"   {len(df_result)} lignes extraites")
    return df_result

def run():
    print("=" * 55)
    print("   LECTEUR EXCEL ICE - Données HCP")
    print("   Période : 2020 - 2026")
    print("=" * 55)

    os.makedirs('data/raw', exist_ok=True)

    from scraping.common.data_lake import mode_complet

    def a_jour(xlsx, csv):
        """CSV deja genere a partir de ce xlsx (plus recent que lui) ?"""
        return (not mode_complet() and os.path.exists(csv)
                and os.path.exists(xlsx)
                and os.path.getmtime(csv) >= os.path.getmtime(xlsx))

    # (nom, lecteur, flux) -> uniquement les fichiers dont le xlsx a change
    taches = [
        ("ice_importations_trimestriel", read_trimestriel, 'importation'),
        ("ice_exportations_trimestriel", read_trimestriel, 'exportation'),
        ("ice_importations_annuel",      read_annuel,      'importation'),
        ("ice_exportations_annuel",      read_annuel,      'exportation'),
    ]
    for nom, lecteur, flux in taches:
        xlsx, csv = f'data/raw/{nom}.xlsx', f'data/raw/{nom}.csv'
        if a_jour(xlsx, csv):
            print(f"   {nom} : inchange, conversion ignoree")
            continue
        lecteur(xlsx, flux).to_csv(csv, index=False)

    print(f"\n{'='*55}")
    print(" ICE : conversion terminee (CSV dans data/raw/)")

if __name__ == "__main__":
    run()
