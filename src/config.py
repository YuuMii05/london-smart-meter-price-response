"""Réglages communs aux quatre étapes : chemins et session Spark."""
from pathlib import Path

# Racine du projet = le dossier qui contient src/
RACINE = Path(__file__).resolve().parent.parent

# Les trois zones de stockage
RAW = RACINE / "data" / "raw"              # zone brute : les CSV tels quels
RAW_LCL = RAW / "lcl"                      # les fichiers de relevés
RAW_TARIFS = RAW / "tarifs.csv"            # le calendrier des prix 2013
PROPRE = RACINE / "data" / "processed" / "lectures_2013"   # zone propre (Parquet)
ENTREPOT = RACINE / "data" / "warehouse"   # zone analytique (petites tables Parquet)
RESULTATS = RACINE / "resultats"

# Source des données (London Datastore, UK Power Networks)
URL_ZIP = ("https://data.london.gov.uk/download/vqm0d/"
           "04feba67-f1a3-4563-98d0-f3071e3d56d1/Partitioned%20LCL%20Data.zip")
URL_TARIFS = ("https://data.london.gov.uk/download/vqm0d/"
              "14855047-44c2-4856-8a48-e5649200e6ce/Tariffs.xlsx")

# Échantillon : 20 fichiers sur 168, pris à intervalles réguliers
N_FICHIERS = 20
ANNEE = 2013   # l'année de l'expérience tarifaire


def session_spark(nom):
    from pyspark.sql import SparkSession
    spark = (SparkSession.builder
             .appName(nom)
             .master("local[*]")
             .config("spark.driver.memory", "4g")
             .config("spark.sql.session.timeZone", "UTC")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def taille_dossier(chemin):
    """Taille totale en octets d'un fichier ou d'un dossier."""
    p = Path(chemin)
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def mo(octets):
    return f"{octets / 1024 / 1024:,.1f} Mo".replace(",", " ")
