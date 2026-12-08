"""ÉTAPE 2 · TRAITER AVEC SPARK
Lit les CSV bruts, nettoie, garde l'année 2013, ajoute les colonnes de temps,
joint le calendrier des prix, puis écrit la zone propre en Parquet.
"""
import time

from pyspark.sql import functions as F

from config import RAW_LCL, RAW_TARIFS, PROPRE, ANNEE, session_spark


def normaliser_colonnes(df):
    """Les en-têtes d'origine contiennent des espaces et des symboles
    (ex. 'KWH/hh (per half hour) ') : on leur donne des noms simples."""
    noms = {}
    for c in df.columns:
        k = c.strip().lower()
        if k.startswith("lclid"):
            noms[c] = "id_foyer"
        elif k.startswith("stdortou"):
            noms[c] = "type_tarif"
        elif k.startswith("datetime"):
            noms[c] = "date_heure_txt"
        elif k.startswith("kwh"):
            noms[c] = "kwh_txt"
        elif k == "acorn_grouped":
            noms[c] = "acorn_groupe"
    for ancien, nouveau in noms.items():
        df = df.withColumnRenamed(ancien, nouveau)
    return df


if __name__ == "__main__":
    print("== ÉTAPE 2 · TRAITEMENT ==")
    debut = time.time()
    spark = session_spark("02_traitement")

    # --- Lecture (transformation : rien n'est encore calculé) ---
    brut = spark.read.csv(str(RAW_LCL / "*.csv"), header=True)
    brut = normaliser_colonnes(brut)
    nb_fichiers = len(list(RAW_LCL.glob("*.csv")))
    print(f"Fichiers lus : {nb_fichiers}")
    print(f"Partitions Spark : {brut.rdd.getNumPartitions()}"
          f"  (maxPartitionBytes = {spark.conf.get('spark.sql.files.maxPartitionBytes')})")
    print("Colonnes :", brut.columns)

    nb_brut = brut.count()                     # ACTION : premier vrai calcul
    print(f"Lignes brutes : {nb_brut:,}".replace(",", " "))

    # --- Nettoyage ---
    propre = (brut
        .withColumn("kwh", F.trim("kwh_txt").cast("double"))          # 'Null' -> null
        .withColumn("ts", F.to_timestamp(F.substring("date_heure_txt", 1, 19),
                                         "yyyy-MM-dd HH:mm:ss"))
        .filter(F.year("ts") == ANNEE)                                 # l'année du test
        .filter(F.col("kwh").isNotNull() & (F.col("kwh") >= 0))
        .dropDuplicates(["id_foyer", "ts"])
        .withColumn("groupe", F.when(F.trim("type_tarif") == "ToU", "Dynamique")
                               .otherwise("Standard")))

    # --- Colonnes de temps ---
    propre = (propre
        .withColumn("date", F.to_date("ts"))
        .withColumn("mois", F.month("ts"))
        .withColumn("demi_heure", F.hour("ts") * 2 + (F.minute("ts") / 30).cast("int"))
        .withColumn("jour_semaine", F.date_format("ts", "E"))
        .withColumn("saison", F.when(F.col("mois").isin(12, 1, 2), "Hiver")
                               .when(F.col("mois").isin(3, 4, 5), "Printemps")
                               .when(F.col("mois").isin(6, 7, 8), "Été")
                               .otherwise("Automne")))

    # --- Jointure avec le calendrier des prix (petite table -> diffusée) ---
    tarifs = (spark.read.csv(str(RAW_TARIFS), header=True)
              .withColumn("ts", F.to_timestamp("ts", "yyyy-MM-dd HH:mm:ss"))
              .select("ts", "tarif"))
    jours_high = (tarifs.filter(F.col("tarif") == "High")
                  .select(F.to_date("ts").alias("date")).distinct()
                  .withColumn("jour_high", F.lit(True)))

    propre = (propre
        .join(F.broadcast(tarifs), on="ts", how="left")
        .join(F.broadcast(jours_high), on="date", how="left")
        .withColumn("tarif_trouve", F.col("tarif").isNotNull())
        .withColumn("tarif", F.coalesce("tarif", F.lit("Normal")))
        .withColumn("jour_high", F.coalesce("jour_high", F.lit(False))))

    colonnes = ["id_foyer", "groupe", "ts", "date", "mois", "demi_heure",
                "jour_semaine", "saison", "tarif", "tarif_trouve", "jour_high", "kwh"]
    if "acorn_groupe" in propre.columns:
        colonnes.insert(2, "acorn_groupe")
    propre = propre.select(*colonnes)

    # --- Écriture de la zone propre, rangée par mois ---
    (propre.write.mode("overwrite")
        .partitionBy("mois")
        .parquet(str(PROPRE)))                  # ACTION : tout le calcul tourne ici

    # --- Contrôles (relus depuis le Parquet : rapide) ---
    verif = spark.read.parquet(str(PROPRE))
    nb_propre = verif.count()
    print(f"Lignes après nettoyage (année {ANNEE}) : {nb_propre:,}".replace(",", " "))
    print("Foyers par groupe :")
    verif.groupBy("groupe").agg(F.countDistinct("id_foyer").alias("foyers")).show()
    part = verif.agg(F.avg(F.col("tarif_trouve").cast("int"))).first()[0]
    print(f"Demi-heures trouvées dans le calendrier des prix : {part:.1%}")
    if part < 0.5:
        print("ATTENTION : peu de correspondances, vérifier le format des dates des tarifs.")
    print(f"Durée : {time.time() - debut:.0f} s")
    spark.stop()
