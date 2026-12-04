"""
run.py - Point d'entree unique du composant de scraping HCP.

Lance les scrapers des indicateurs en sequence, chacun dans un
sous-processus isole. Ne gere aucune planification : execute une
passe et sort. La frequence d'execution est du ressort de
l'orchestrateur (Dagster).

Mode par defaut : INCREMENTAL. Le 1er lancement (base vide) recupere tout ;
les suivants ne traitent que les documents pas encore ingeres.

Usage :
    python -m scraping.run            # incremental
    python -m scraping.run --full     # rescrape complet force
"""

import os
import sys
import subprocess
import argparse

# Chaque indicateur = liste ordonnee de modules a lancer en sous-processus.
# IPPI est en deux temps (scraper d'inventaire, puis loader).
PIPELINES = {
    "IPPI": ["scraping.ippi.ippi_scraper", "scraping.ippi.ippi_loader"],
    "IPC":  ["scraping.ipc.ipc_scraper"],
    "IPI":  ["scraping.ipi.ipi_scraper"],
    # ICE : chaine confirmee par Chaymae (downloader -> reader -> loader).
    # NB : loader.py fait un full refresh (DELETE puis rechargement complet),
    #      donc ICE n'est PAS idempotent comme les 3 autres. Assume car
    #      fichiers petits ; a valider par Laila.
    "ICE":  ["scraping.ice.ice_downloader",
             "scraping.ice.excel_ice_reader",
             "scraping.ice.loader"],
}

def lancer_module(module: str, dry_run: bool = False) -> int:
    """Lance un module en sous-processus. Retourne son code de sortie.

    En dry_run, affiche le module sans l'executer (retourne 0).
    """
    print(f"    -> {module}")
    if dry_run:
        return 0
    resultat = subprocess.run([sys.executable, "-m", module])
    return resultat.returncode


def lancer_pipeline(nom: str, modules: list, dry_run: bool = False) -> bool:
    """Lance les modules d'un indicateur en sequence.

    Retourne True si tout a reussi. Interrompt la sequence des le
    premier echec (utile pour IPPI : pas de loader si le scraper
    d'inventaire a echoue).
    """
    print(f"\n=== {nom} ===")
    for module in modules:
        code = lancer_module(module, dry_run=dry_run)
        if code != 0:
            print(f"    ECHEC ({module}, code={code}) -> arret de {nom}")
            return False
    print(f"    OK : {nom}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Point d'entree du scraping HCP.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Affiche ce qui serait lance, sans rien executer.",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Force un rescrape complet (par defaut : incremental, "
             "seulement les nouveaux documents).",
    )
    args = parser.parse_args()
    if args.full:
        os.environ["HCP_FULL_REFRESH"] = "1"   # herite par les sous-processus

    print("=" * 55)
    titre = "SCRAPING HCP - passe complete"
    if args.dry_run:
        titre += " (DRY-RUN)"
    print(f"  {titre}")
    print("=" * 55)

    echecs = []
    for nom, modules in PIPELINES.items():
        if not lancer_pipeline(nom, modules, dry_run=args.dry_run):
            echecs.append(nom)

    print("\n" + "=" * 55)
    if echecs:
        print(f"  Termine avec echecs : {', '.join(echecs)}")
        print("=" * 55)
        return 1
    print("  Termine : tous les indicateurs OK")
    print("=" * 55)
    return 0


if __name__ == "__main__":
    sys.exit(main())
