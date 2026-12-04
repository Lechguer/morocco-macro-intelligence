import os
import sys
from pathlib import Path
import subprocess

from dagster import Definitions, asset, AssetExecutionContext, in_process_executor
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets

# ---- Config generale ---------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Rend le package "scraping" importable, sans changer le dossier de travail
# au chargement (ca casserait la resolution du chemin de definitions.py par Dagster).
sys.path.insert(0, str(PROJECT_ROOT))

# Evite les erreurs d'encodage Windows dans les sous-processus lances par run.py
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from scraping.run import PIPELINES, lancer_pipeline  # reutilise le code de Zakaria


# ---- dbt -----------------------------------------------------------------------
DBT_PROJECT_DIR = PROJECT_ROOT / "dbt" / "hcp"

# Genere un profiles.yml portable, avec un chemin calcule dynamiquement
# (fonctionne sur n'importe quelle machine, pas seulement la mienne).
DBT_PROFILES_DIR = PROJECT_ROOT / "orchestration" / ".dbt_profile"
DBT_PROFILES_DIR.mkdir(exist_ok=True)

duckdb_path = str(PROJECT_ROOT / "data" / "hcp.duckdb").replace("\\", "/")
profil_contenu = f"""hcp:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: "{duckdb_path}"
      schema: raw
      threads: 4
"""
(DBT_PROFILES_DIR / "profiles.yml").write_text(profil_contenu, encoding="utf-8")
os.environ["DBT_PROFILES_DIR"] = str(DBT_PROFILES_DIR)

dbt_project = DbtProject(project_dir=str(DBT_PROJECT_DIR))
# DbtProject.prepare_if_dev() cree un DbtCliResource sans transmettre notre
# profiles_dir personnalise. Parse explicitement avec le profil genere ci-dessus
# afin de creer/actualiser le manifeste avant que dbt_assets ne le charge.
subprocess.run(
    [
        "dbt",
        "parse",
        "--project-dir",
        str(DBT_PROJECT_DIR),
        "--profiles-dir",
        str(DBT_PROFILES_DIR),
    ],
    cwd=PROJECT_ROOT,
    check=True,
)
dbt_resource = DbtCliResource(project_dir=dbt_project, profiles_dir=str(DBT_PROFILES_DIR))


@dbt_assets(manifest=dbt_project.manifest_path)
def hcp_dbt_assets(context, dbt: DbtCliResource):
    yield from dbt.cli(["build"], context=context).stream()


# ---- Scraping : un asset par indicateur, reutilise le run.py de Zakaria --------
# Le os.chdir se fait ICI, au moment de l'execution de chaque asset (pas au
# chargement du fichier), pour que les sous-processus "python -m scraping.xxx"
# trouvent bien le module, sans perturber le chargement de definitions.py.

@asset(key=["raw", "raw_database_init"], group_name="scraping")
def raw_database_init(context: AssetExecutionContext):
    """Cree le schema DuckDB avant le lancement parallele des scrapers."""
    os.chdir(PROJECT_ROOT)
    from scraping.common.data_lake import creer_data_lake

    creer_data_lake()


@asset(key=["raw", "raw_ice"], group_name="scraping", deps=[raw_database_init])
def raw_ice(context: AssetExecutionContext):
    os.chdir(PROJECT_ROOT)
    ok = lancer_pipeline("ICE", PIPELINES["ICE"])
    if not ok:
        raise Exception("Echec du pipeline ICE")


@asset(key=["raw", "raw_ipc"], group_name="scraping", deps=[raw_database_init])
def raw_ipc(context: AssetExecutionContext):
    os.chdir(PROJECT_ROOT)
    ok = lancer_pipeline("IPC", PIPELINES["IPC"])
    if not ok:
        raise Exception("Echec du pipeline IPC")


@asset(key=["raw", "raw_ippi"], group_name="scraping", deps=[raw_database_init])
def raw_ippi(context: AssetExecutionContext):
    os.chdir(PROJECT_ROOT)
    ok = lancer_pipeline("IPPI", PIPELINES["IPPI"])
    if not ok:
        raise Exception("Echec du pipeline IPPI")


@asset(key=["raw", "raw_ipi"], group_name="scraping", deps=[raw_database_init])
def raw_ipi(context: AssetExecutionContext):
    os.chdir(PROJECT_ROOT)
    ok = lancer_pipeline("IPI", PIPELINES["IPI"])
    if not ok:
        raise Exception("Echec du pipeline IPI")

@asset(deps=[hcp_dbt_assets], group_name="web")
def web_app_refresh(context: AssetExecutionContext):
    os.chdir(PROJECT_ROOT)

    context.log.info("Reconstruction de l'image Docker web (avec les donnees a jour)...")
    subprocess.run(
        ["docker", "build", "-f", "web/Dockerfile", "-t", "mmi-web", "."],
        check=True,
    )

    context.log.info("Redemarrage du conteneur web...")
    subprocess.run(["docker", "rm", "-f", "mmi-web"], check=False)
    subprocess.run(
        ["docker", "run", "-d", "--name", "mmi-web", "-p", "8050:8050", "mmi-web"],
        check=True,
    )
    context.log.info("Web app relancee sur http://localhost:8050")
# ---- Regroupement de toutes les definitions ------------------------------------
defs = Definitions(
    assets=[hcp_dbt_assets, raw_database_init, raw_ice, raw_ipc, raw_ippi, raw_ipi, web_app_refresh],
    resources={"dbt": dbt_resource},
    executor=in_process_executor,
)
