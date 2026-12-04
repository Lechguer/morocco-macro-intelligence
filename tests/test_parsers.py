"""Tests des fonctions de parsing des scrapers, sans reseau ni base."""

import io
import zipfile

import pytest
from docx import Document

from scraping.ice.ice_downloader import empreinte_xlsx
from scraping.ipc.ipc_scraper import classify_frequency, is_valid_ipc_file, parse_ipc_from_memory
from scraping.ipi.ipi_scraper import (
    extract_trimestre_from_title, is_valid_ipi_file, lignes_vers_lignes_ipi, parse_ipi_from_memory,
)
from scraping.ippi.ippi_loader import lire_tableau


@pytest.mark.parametrize("titre, attendu", [
    ("Indice des prix à la consommation : Mai 2026", ("mensuel", "Mai-2026")),
    ("IPC du mois de février 2025", ("mensuel", "Février-2025")),
    ("IPC aout 2024", ("mensuel", "Août-2024")),
    ("Indice des prix à la consommation, année 2023", ("annuel", "Année-2023")),
    ("Bilan annuel des prix", ("annuel", "Année-?")),
    ("Note sans mois 2022", ("mensuel", "??-2022")),
])
def test_classify_frequency(titre, attendu):
    assert classify_frequency(titre) == attendu


@pytest.mark.parametrize("titre, attendu", [
    ("Indice de la production industrielle du premier trimestre 2025", "T1-2025"),
    ("IPI du deuxième trimestre 2024", "T2-2024"),
    ("IPI du troisieme trimestre 2023", "T3-2023"),
    ("IPI du quatrième trimestre 2022", "T4-2022"),
    ("IPI trimestriel 2021", "T?-2021"),
    ("IPI sans annee", None),
])
def test_extract_trimestre_from_title(titre, attendu):
    assert extract_trimestre_from_title(titre) == attendu


@pytest.mark.parametrize("nom, attendu", [
    ("IPC_mai_2026.docx", True),
    ("  ipc-2025.DOCX ", True),
    ("IPC_Octobre 2026_Fr.pdf", True),
    ("IPC_mai_2026.xlsx", False),
    ("rapport.docx", False),
    ("", False),
    (None, False),
])
def test_is_valid_ipc_file(nom, attendu):
    assert is_valid_ipc_file(nom) is attendu


@pytest.mark.parametrize("nom, attendu", [
    ("ipiem_T1_2025.docx", True),
    ("IPI_T1_2025.docx", False),
    ("IPIEM_T2 2026_Fr.pdf", True),
    ("ipiem_T1_2025.xlsx", False),
])
def test_is_valid_ipi_file(nom, attendu):
    assert is_valid_ipi_file(nom) is attendu


def _xlsx(contenu_feuille: bytes, date_creation: bytes) -> bytes:
    """Construit un faux XLSX (archive ZIP) avec des metadonnees variables."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", contenu_feuille)
        archive.writestr("docProps/core.xml", date_creation)
    return tampon.getvalue()


def test_empreinte_xlsx_ignore_les_metadonnees():
    a = _xlsx(b"<data>1</data>", b"2026-01-01")
    b = _xlsx(b"<data>1</data>", b"2026-06-30")
    assert empreinte_xlsx(a) == empreinte_xlsx(b)


def test_empreinte_xlsx_detecte_un_changement_de_donnees():
    a = _xlsx(b"<data>1</data>", b"2026-01-01")
    b = _xlsx(b"<data>2</data>", b"2026-01-01")
    assert empreinte_xlsx(a) != empreinte_xlsx(b)


def test_empreinte_xlsx_accepte_un_fichier_non_zip():
    assert empreinte_xlsx(b"pas un zip") == empreinte_xlsx(b"pas un zip")


def test_lire_tableau_docx():
    doc = Document()
    tableau = doc.add_table(rows=2, cols=3)
    for i, valeurs in enumerate([("C", "Industries manufacturières", "117,6"),
                                 ("10", " Industries alimentaires ", "126,5")]):
        for j, valeur in enumerate(valeurs):
            tableau.cell(i, j).text = valeur
    tampon = io.BytesIO()
    doc.save(tampon)

    assert lire_tableau(tampon.getvalue()) == [
        ["C", "Industries manufacturières", "117,6"],
        ["10", "Industries alimentaires", "126,5"],
    ]


def _docx(lignes) -> bytes:
    doc = Document()
    tableau = doc.add_table(rows=len(lignes), cols=len(lignes[0]))
    for i, valeurs in enumerate(lignes):
        for j, valeur in enumerate(valeurs):
            tableau.cell(i, j).text = valeur
    tampon = io.BytesIO()
    doc.save(tampon)
    return tampon.getvalue()


def test_ipi_docx_prend_l_indice_de_la_periode_pas_celui_de_l_annee_precedente():
    contenu = _docx([
        ["SECTEUR ET BRANCHE", "1er trimestre 2025", "1er trimestre 2026", "Var %"],
        ["Industries extractives", "128,2", "125,8", "-1,9"],
    ])
    lignes = parse_ipi_from_memory(contenu, "T1-2026")
    assert lignes == [{"periode": "T1-2026", "secteur": "Industries extractives",
                       "indice": "125.8", "variation": "-1.9"}]


def test_ipi_pdf_lignes_et_libelles_sur_plusieurs_lignes():
    texte = [
        "Texte du communique avec 4,5% de baisse",
        "SECTEUR ET BRANCHE 2ème trimestre 2025 2ème trimestre 2026 Var %",
        "Industries extractives 144,6 103,0 -28,8",
        "Industrie du cuir et de la chaussure (à l’exception de l’habillement",
        "68,1 71,2 4,6",
        "en cuir)",
        "-2-",
        "INDICE DE LA PRODUCTION INDUSTRIELLE, ENERGETIQUE ET MINIERE - (base 100 : 2015)",
        "Métallurgie 95,6 106,7 11,6",
        "EVOLUTION TRIMESTRIELLE DE L’INDICE DE LA PRODUCTION PAR SECTEUR",
        "1er trim. 128,2 120,2 136,6",
    ]
    lignes = lignes_vers_lignes_ipi(texte, "T2-2026")
    assert [(l["secteur"], l["indice"], l["variation"]) for l in lignes] == [
        ("Industries extractives", "103.0", "-28.8"),
        ("Industrie du cuir et de la chaussure (à l’exception de l’habillement en cuir)", "71.2", "4.6"),
        ("Métallurgie", "106.7", "11.6"),
    ]


def test_ipc_docx_tableau_mensuel():
    contenu = _docx([
        ["Divisions de produits", "Indices mensuels", "Indices mensuels", "Indices mensuels"],
        ["Divisions de produits", "Juin 2026", "Juillet 2026", "Var.%"],
        ["Produits alimentaires", "128,0", "125,6", "-1,9"],
    ])
    lignes = parse_ipc_from_memory(contenu, "Juillet-2026")
    assert len(lignes) == 1
    assert lignes[0]["division"] == "Produits alimentaires"
    assert (lignes[0]["indice"], lignes[0]["variation_mensuelle"]) == ("125.6", "-1.9")
