"""ÉTAPE 3 · STOCKER
Construit les tables analytiques (petites, en Parquet) à partir de la zone propre,
et mesure ce que le passage CSV -> Parquet a changé (taille et temps de lecture).
"""
import csv
import time

from pyspark.sql import functions as F

from config import (RAW_LCL, PROPRE, ENTREPOT, RESULTATS, ANNEE,
                    session_spark, taille_dossier, mo)


def chrono(fonction):
    debut = time.time()
    fonction()
    return time.time() - debut


if __name__ == "__main__":
    print("== ÉTAPE 3 · STOCKAGE ==")
    spark = session_spark("03_stockage")
    RESULTATS.mkdir(parents=True, exist_ok=True)
    lectures = spark.read.parquet(str(PROPRE))

    # Table 1 : consommation moyenne par groupe et par niveau de prix
    (lectures.groupBy("groupe", "tarif")
        .agg(F.avg("kwh").alias("kwh_moyen"),
             F.count("*").alias("nb_releves"),
             F.countDistinct("id_foyer").alias("nb_foyers"))
        .write.mode("overwrite").parquet(str(ENTREPOT / "conso_par_tarif")))

    # Table 2 : profil d'une journée (par demi-heure), jours avec ou sans prix High
    (lectures.groupBy("groupe", "jour_high", "demi_heure")
        .agg(F.avg("kwh").alias("kwh_moyen"))
        .write.mode("overwrite").parquet(str(ENTREPOT / "profil_journalier")))

    # Table 3 : consommation moyenne par groupe et par mois (saisonnalité)
    (lectures.groupBy("groupe", "mois")
        .agg(F.avg("kwh").alias("kwh_moyen"))
        .write.mode("overwrite").parquet(str(ENTREPOT / "conso_par_mois")))

    # Table 4 (si disponible) : même calcul que la table 1, par catégorie sociale ACORN
    if "acorn_groupe" in lectures.columns:
        (lectures.groupBy("acorn_groupe", "groupe", "tarif")
            .agg(F.avg("kwh").alias("kwh_moyen"),
                 F.countDistinct("id_foyer").alias("nb_foyers"))
            .write.mode("overwrite").parquet(str(ENTREPOT / "conso_par_tarif_acorn")))

    print("Tables analytiques écrites dans", ENTREPOT)

    # --- Chapitre 5 : CSV contre Parquet ---
    t_csv = taille_dossier(RAW_LCL)
    t_parquet = taille_dossier(PROPRE)
    t_entrepot = taille_dossier(ENTREPOT)

    def requete_parquet():
        spark.read.parquet(str(PROPRE)).groupBy("groupe").agg(F.avg("kwh")).collect()

    def requete_csv_moyenne():
        brut = spark.read.csv(str(RAW_LCL / "*.csv"), header=True)
        kwh = [c for c in brut.columns if c.strip().lower().startswith("kwh")][0]
        typ = [c for c in brut.columns if c.strip().lower().startswith("stdortou")][0]
        dt = [c for c in brut.columns if c.strip().lower().startswith("datetime")][0]
        (brut.filter(F.substring(F.col(dt), 1, 4) == str(ANNEE))).groupBy(typ).agg(F.avg(F.trim(F.col(kwh)).cast("double"))).collect()

    duree_csv = chrono(requete_csv_moyenne)
    duree_parquet = chrono(requete_parquet)

    lignes = [
        ("Zone brute (CSV, toutes années)", mo(t_csv)),
        (f"Zone propre (Parquet, année {ANNEE}, colonnes ajoutées)", mo(t_parquet)),
        ("Tables analytiques (Parquet)", mo(t_entrepot)),
        ("Même moyenne par groupe, lue sur le CSV", f"{duree_csv:.1f} s"),
        ("Même moyenne par groupe, lue sur le Parquet", f"{duree_parquet:.1f} s"),
    ]
    print("\nCSV contre Parquet")
    for nom, val in lignes:
        print(f"  {nom:<55} {val}")
    with open(RESULTATS / "csv_vs_parquet.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([("mesure", "valeur"), *lignes])
    spark.stop()
