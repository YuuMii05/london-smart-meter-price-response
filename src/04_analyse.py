"""ÉTAPE 4 · ANALYSER
Question : quand le prix de l'électricité passe à « High », les foyers au tarif
dynamique consomment-ils vraiment moins ?

Méthode : les foyers au tarif standard vivent les mêmes demi-heures (même météo,
même heure, même jour) mais paient toujours le même prix. Ils servent de témoin.
  ratio(tarif)  = conso moyenne Dynamique / conso moyenne Standard, sur ces demi-heures
  effet(tarif)  = ratio(tarif) / ratio(Normal) - 1
Un effet de -10 % en High veut dire : 10 % de moins que ce qu'on attendait.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from config import ENTREPOT, RESULTATS, session_spark

COULEURS = {"Standard": "#8a8f98", "Dynamique": "#2b6cb0"}


def tableau_effet(conso):
    t = conso.pivot(index="tarif", columns="groupe", values="kwh_moyen")
    t["ratio_dyn_std"] = t["Dynamique"] / t["Standard"]
    t["effet_pct"] = (t["ratio_dyn_std"] / t.loc["Normal", "ratio_dyn_std"] - 1) * 100
    t = t.reindex([x for x in ["Low", "Normal", "High"] if x in t.index])
    return t.rename(columns={"Standard": "kwh_moyen_standard",
                             "Dynamique": "kwh_moyen_dynamique"})


def graphique_effet(t):
    fig, ax = plt.subplots(figsize=(7, 4.2))
    couleurs = ["#38a169" if v > 0 else "#e53e3e" if v < 0 else "#8a8f98"
                for v in t["effet_pct"]]
    barres = ax.bar(t.index, t["effet_pct"], color=couleurs, width=0.55)
    ax.axhline(0, color="black", linewidth=0.8)
    ax.margins(y=0.18)
    for b, v in zip(barres, t["effet_pct"]):
        ax.annotate(f"{v:+.1f} %", (b.get_x() + b.get_width() / 2, v),
                    ha="center", va="bottom" if v >= 0 else "top",
                    xytext=(0, 4 if v >= 0 else -4), textcoords="offset points",
                    fontsize=12, fontweight="bold")
    ax.set_title("Écart de consommation des foyers au tarif dynamique\n"
                 "par rapport au groupe témoin (2013)", fontsize=12)
    ax.set_ylabel("Écart par rapport à l'attendu (%)")
    ax.set_xlabel("Niveau de prix annoncé la veille")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(RESULTATS / "graphique_effet_prix.png", dpi=160)
    plt.close(fig)


def graphique_profil(profil):
    jours = profil[profil["jour_high"]]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for groupe, d in jours.groupby("groupe"):
        d = d.sort_values("demi_heure")
        ax.plot(d["demi_heure"] / 2, d["kwh_moyen"], label=groupe,
                color=COULEURS.get(groupe), linewidth=2)
    ax.set_xticks(range(0, 25, 3))
    ax.set_xlabel("Heure de la journée")
    ax.set_ylabel("kWh moyen par demi-heure")
    ax.set_title("Profil d'une journée où un prix High a été annoncé (2013)")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(RESULTATS / "graphique_profil_jours_high.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    print("== ÉTAPE 4 · ANALYSE ==")
    spark = session_spark("04_analyse")
    RESULTATS.mkdir(parents=True, exist_ok=True)

    # Les tables analytiques sont petites : on peut les ramener côté Python.
    conso = spark.read.parquet(str(ENTREPOT / "conso_par_tarif")).toPandas()   # ACTION
    profil = spark.read.parquet(str(ENTREPOT / "profil_journalier")).toPandas()
    mois = spark.read.parquet(str(ENTREPOT / "conso_par_mois")).toPandas()

    print("\nConsommation moyenne (kWh par demi-heure) :")
    print(conso.sort_values(["tarif", "groupe"]).to_string(index=False))

    t = tableau_effet(conso)
    t.round(4).to_csv(RESULTATS / "resultat_final.csv")
    graphique_effet(t)
    graphique_profil(profil)
    mois.sort_values(["groupe", "mois"]).to_csv(RESULTATS / "conso_par_mois.csv", index=False)

    acorn_dir = ENTREPOT / "conso_par_tarif_acorn"
    if acorn_dir.exists():
        acorn = spark.read.parquet(str(acorn_dir)).toPandas()
        lignes = []
        for a, d in acorn.groupby("acorn_groupe"):
            if {"Standard", "Dynamique"} <= set(d["groupe"]) and "High" in set(d["tarif"]):
                e = tableau_effet(d.drop(columns="acorn_groupe"))
                lignes.append((a, round(e.loc["High", "effet_pct"], 1)))
        if lignes:
            print("\nEffet du prix High par catégorie sociale (ACORN) :")
            for a, v in lignes:
                print(f"  {a:<15} {v:+.1f} %")
            with open(RESULTATS / "effet_high_par_acorn.csv", "w", encoding="utf-8") as f:
                f.write("acorn_groupe,effet_high_pct\n")
                f.writelines(f"{a},{v}\n" for a, v in lignes)

    print("\nRÉSULTAT")
    print(t[["kwh_moyen_standard", "kwh_moyen_dynamique", "effet_pct"]].round(3).to_string())
    if "High" in t.index:
        e = t.loc["High", "effet_pct"]
        sens = "moins" if e < 0 else "plus"
        print(f"\nQuand le prix est High, les foyers au tarif dynamique consomment "
              f"{abs(e):.1f} % de {sens} que prévu.")
    if "Low" in t.index:
        e = t.loc["Low", "effet_pct"]
        sens = "plus" if e > 0 else "moins"
        print(f"Quand le prix est Low, ils consomment {abs(e):.1f} % de {sens} que prévu.")
    print(f"\nFichiers écrits dans {RESULTATS}")
    spark.stop()
