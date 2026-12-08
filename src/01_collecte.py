"""ÉTAPE 1 · COLLECTER
Télécharge le ZIP des 168 fichiers et le calendrier des tarifs,
puis pose un échantillon de 20 fichiers dans la zone brute (data/raw).
Pas de Spark ici : on ne fait que copier des fichiers.
"""
import re
import shutil
import urllib.error
import urllib.request
import zipfile

import pandas as pd

from config import (RAW, RAW_LCL, RAW_TARIFS, URL_ZIP, URL_TARIFS,
                    N_FICHIERS, taille_dossier, mo)

TELECHARGEMENTS = RAW.parent / "downloads"


def telecharger(url, destination):
    if destination.exists():
        print(f"  déjà présent : {destination.name} ({mo(destination.stat().st_size)})")
        return
    print(f"  téléchargement de {destination.name} ...")
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url) as r, open(destination, "wb") as f:
            shutil.copyfileobj(r, f, length=1024 * 1024)
    except urllib.error.HTTPError as e:
        destination.unlink(missing_ok=True)
        raise SystemExit(
            f"\nLe site a refusé le téléchargement automatique (HTTP {e.code}).\n"
            f"Téléchargez le fichier depuis un navigateur :\n  {url}\n"
            f"puis posez-le ici, sous ce nom exact :\n  {destination}\n")
    print(f"  ok ({mo(destination.stat().st_size)})")


def numero(nom):
    """LCL-June2015v2_37.csv -> 37 (pour trier les fichiers dans l'ordre)."""
    nums = re.findall(r"(\d+)\.csv$", nom)
    return int(nums[0]) if nums else 0


def extraire_echantillon(zip_path):
    RAW_LCL.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        csvs = sorted([m for m in z.namelist() if m.lower().endswith(".csv")], key=numero)
        print(f"  le ZIP contient {len(csvs)} fichiers CSV")
        # Un fichier tous les len/N : on couvre des foyers différents
        # (les fichiers sont rangés par identifiant de foyer).
        pas = max(1, len(csvs) // N_FICHIERS)
        choisis = csvs[::pas][:N_FICHIERS]
        for m in choisis:
            cible = RAW_LCL / m.split("/")[-1]
            if not cible.exists():
                with z.open(m) as src, open(cible, "wb") as dst:
                    shutil.copyfileobj(src, dst, length=1024 * 1024)
        print(f"  {len(choisis)} fichiers extraits dans {RAW_LCL}")


def convertir_tarifs(xlsx_path):
    """Spark ne lit pas l'Excel : on convertit le calendrier en CSV (ts, tarif)."""
    t = pd.read_excel(xlsx_path)
    col_tarif = col_date = None
    for c in t.columns:
        valeurs = set(t[c].dropna().astype(str).str.strip().str.capitalize().unique())
        if valeurs and valeurs <= {"High", "Low", "Normal"}:
            col_tarif = c
        elif col_date is None and pd.to_datetime(t[c], errors="coerce").notna().mean() > 0.9:
            col_date = c
    if col_tarif is None or col_date is None:
        raise ValueError(f"Colonnes du fichier des tarifs non reconnues : {list(t.columns)}")
    sortie = pd.DataFrame({
        "ts": pd.to_datetime(t[col_date]).dt.strftime("%Y-%m-%d %H:%M:%S"),
        "tarif": t[col_tarif].astype(str).str.strip().str.capitalize(),
    })
    sortie.to_csv(RAW_TARIFS, index=False)
    print(f"  calendrier des tarifs : {len(sortie)} demi-heures")
    print("  " + sortie["tarif"].value_counts().to_string().replace("\n", "\n  "))


if __name__ == "__main__":
    print("== ÉTAPE 1 · COLLECTE ==")
    zip_path = TELECHARGEMENTS / "Partitioned_LCL_Data.zip"
    xlsx_path = TELECHARGEMENTS / "Tariffs.xlsx"
    telecharger(URL_ZIP, zip_path)
    telecharger(URL_TARIFS, xlsx_path)
    extraire_echantillon(zip_path)
    convertir_tarifs(xlsx_path)
    print(f"\nZone brute : {mo(taille_dossier(RAW_LCL))} de CSV")
