"""Données saisies à la main : IPPI janvier 2023.

Le HCP a publié ce bulletin en ancien format .doc (OLE), illisible par
python-docx. Les 31 lignes ont été recopiées ici ; ippi_loader.py les
utilise automatiquement quand il reconnaît ce fichier.
"""

URL_ATTACHEMENT_ID = "2425894"          # identifiant dans /attachment/2425894/
SOURCE_FICHIER = "ippiem_2023-01_fr.doc"
FORMAT_SOURCE = "doc"
PERIODE_PUBLICATION = "Janvier 2023"
PERIODE = "2023-01"

LIGNES = [
    ("B",  "Industries extractives",                                         "100,4*", "0,0"),
    ("06", "Extraction d'hydrocarbures",                                     "100,0*", "0,0"),
    ("07", "Extraction de minerais métalliques",                             "100,0*", "0,0"),
    ("08", "Autres industries extractives",                                  "100,4*", "0,0"),
    ("C",  "Industries manufacturières hors raffinage de pétrole",           "117,6",  "0,3"),
    ("10", "Industries alimentaires",                                        "126,5",  "0,2"),
    ("11", "Fabrication de boissons",                                        "105,0",  "0,0"),
    ("12", "Fabrication de produits à base de tabac",                        "116,7",  "8,4"),
    ("13", "Fabrication de textiles",                                        "115,8",  "0,6"),
    ("14", "Industrie d'habillement",                                        "108,2",  "0,8"),
    ("15", "Industrie du cuir et de la chaussure (à l'exception de l'habillement en cuir)", "106,3", "0,0"),
    ("16", "Travail du bois et fabrication d'articles en bois et en liège, à l'exception des meubles; fabrication d'articles en vannerie et sparterie", "118,3", "0,0"),
    ("17", "Industrie du papier et du carton",                               "109,1",  "0,0"),
    ("18", "Imprimerie et reproduction d'enregistrements",                   "100,4",  "0,0"),
    ("20", "Industrie chimique",                                             "137,8",  "0,4"),
    ("21", "Industrie pharmaceutique",                                       "99,1",   "0,0"),
    ("22", "Fabrication de produits en caoutchouc et en plastique",          "100,9",  "0,1"),
    ("23", "Fabrication d'autres produits minéraux non métalliques",         "105,7",  "0,6"),
    ("24", "Métallurgie",                                                    "120,0",  "-1,4"),
    ("25", "Fabrication de produits métalliques, à l'exclusion des machines et des équipements", "103,8", "0,9"),
    ("26", "Fabrication de produits informatiques, électroniques et optiques", "102,7", "0,0"),
    ("27", "Fabrication d'équipements électriques",                          "114,3",  "-0,2"),
    ("28", "Fabrication de machines et équipements n.c.a.",                  "104,3",  "0,0"),
    ("29", "Industrie automobile",                                          "106,5",  "0,9"),
    ("30", "Fabrication d'autres matériels de transport",                   "100,0",  "0,0"),
    ("31", "Fabrication de meubles",                                        "105,0",  "0,0"),
    ("32", "Autres industries manufacturières",                            "117,9",  "0,9"),
    ("D",  "Production et distribution d'électricité",                      "100,0",  "0,0"),
    ("35", "Production et distribution d'électricité",                      "100,0",  "0,0"),
    ("E",  "Production et distribution d'eau",                              "100,0",  "0,0"),
    ("36", "Production et distribution d'eau",                              "100,0",  "0,0"),
]

assert len(LIGNES) == 31