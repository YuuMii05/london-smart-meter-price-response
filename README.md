# Les foyers consomment-ils moins quand l'électricité devient chère ?

Projet final Big Data · L3 GLSI · ESGITECH · enseignante : Manar Zmerli
**Maram Bougossa** (projet réalisé seule : collecte, traitement Spark, stockage, analyse, présentation)

Chaîne de données Spark de bout en bout sur les compteurs électriques intelligents de Londres (2013).

## La question

En 2013, environ 1 100 foyers londoniens ont reçu un **tarif dynamique** : chaque jour, on leur annonçait le prix du lendemain, demi-heure par demi-heure : **High** (67,20 p/kWh), **Normal** (11,76 p/kWh) ou **Low** (3,99 p/kWh). Les autres foyers payaient un **prix fixe** (14,228 p/kWh).

> Quand le prix passe à High, les foyers au tarif dynamique consomment-ils vraiment moins ?

C'est la question que se pose un fournisseur d'électricité avant de généraliser ce type de tarif.

**Méthode.** Les foyers au prix fixe vivent les mêmes demi-heures (même heure, même météo) sans signal de prix : ils servent de **groupe témoin**.
`effet = (conso dynamique / conso standard pendant les demi-heures High) ÷ (le même rapport pendant les demi-heures Normal) − 1`

## Les données

| | |
|---|---|
| Source | [London Datastore : SmartMeter Energy Use Data in London Households](https://data.london.gov.uk/dataset/smartmeter-energy-use-data-in-london-households) (UK Power Networks, Low Carbon London) |
| Jeu complet | 167 millions de relevés (un par demi-heure et par foyer, 2011 à 2014), environ 5 600 foyers, ~760 Mo compressés, découpés en 168 fichiers CSV |
| Partie traitée | **20 fichiers sur 168**, pris à intervalles réguliers (un tous les 8), puis **l'année 2013 seulement** (l'année de l'expérience tarifaire) |
| Fichier joint | `Tariffs.xlsx` : le calendrier des prix High / Normal / Low de 2013 |

Problèmes rencontrés dans les données : en-têtes avec espaces et symboles (`KWH/hh (per half hour) `), valeurs `Null` en texte dans la colonne de consommation, dates écrites avec 7 décimales, calendrier des prix au format Excel (illisible par Spark).

## L'architecture

```
London Datastore ──► 01 collecte ──► data/raw/          CSV bruts (zone brute)
                                         │
                     02 traitement (Spark) : nettoyage, filtre 2013, colonnes de temps,
                                         │  jointure diffusée avec le calendrier des prix
                                         ▼
                                     data/processed/    Parquet rangé par mois (zone propre)
                                         │
                     03 stockage (Spark) : agrégats + mesure CSV vs Parquet
                                         ▼
                                     data/warehouse/    petites tables Parquet (zone analytique)
                                         │
                     04 analyse : calcul de l'effet, graphiques
                                         ▼
                                     resultats/         resultat_final.csv + graphiques
```

**Pourquoi Parquet et pas MongoDB ?** Notre besoin est d'*analyser en masse* (des millions de lignes lues pour produire quelques moyennes), pas de *servir une application* qui lirait un relevé en quelques millisecondes. Le format colonne de Parquet ne lit que les colonnes utiles et compresse beaucoup mieux que le CSV ; une base de données n'apporterait rien ici.

## Lancer le projet

### Le plus simple : GitHub Codespaces
1. Sur la page du dépôt : **Code → Codespaces → Create codespace on main**.
2. Attendre l'installation automatique (Python, Java 17, PySpark).
3. Dans le terminal :
```bash
bash run_pipeline.sh
```

### Sur sa propre machine
Prérequis : Python 3.10+, Java 11 ou 17, environ 4 Go d'espace disque.
```bash
pip install -r requirements.txt
bash run_pipeline.sh
```
Ou étape par étape, **dans cet ordre** (chaque étape lit ce que la précédente a écrit) :
```bash
cd src
python 01_collecte.py      # télécharge le ZIP et les tarifs, extrait 20 fichiers dans data/raw/
python 02_traitement.py    # Spark : nettoie, joint, écrit data/processed/ (Parquet)
python 03_stockage.py      # Spark : tables analytiques dans data/warehouse/ + CSV vs Parquet
python 04_analyse.py       # la réponse, resultats/resultat_final.csv et les graphiques
```

**Où mettre les données ?** Nulle part : `01_collecte.py` les télécharge lui-même dans `data/downloads/`. Si vous avez déjà le ZIP, posez-le sous le nom `data/downloads/Partitioned_LCL_Data.zip` (et `Tariffs.xlsx` à côté) : il ne sera pas retéléchargé. Les données ne sont pas dans le dépôt (`data/` est ignoré par git).

## Les résultats

Après exécution, le dossier `resultats/` contient :
- `resultat_final.csv` : la consommation moyenne des deux groupes par niveau de prix, et l'effet en %
- `graphique_effet_prix.png` : l'effet des prix High et Low
- `graphique_profil_jours_high.png` : la journée type quand un prix High est annoncé
- `csv_vs_parquet.csv` : tailles et temps de lecture comparés
- `conso_par_mois.csv`, `effet_high_par_acorn.csv` (selon les données)

## Ce que chaque chapitre du cours devient ici

| Chapitre | Dans ce projet |
|---|---|
| 1 · Big Data | 167 M de lignes au total ; un traitement ligne par ligne en Python pur serait très long |
| 2 · Systèmes distribués | les fichiers sont découpés en partitions traitées en parallèle (`02_traitement.py` affiche leur nombre) |
| 4 · Spark Core | transformations décrites puis une **action** qui déclenche tout : `count()`, puis `write.parquet()` (lignes marquées `# ACTION`) |
| 5 · Spark SQL et formats | jointure **diffusée** (`F.broadcast`) avec la petite table des tarifs ; taille et temps CSV contre Parquet |
| 6 · NoSQL et CAP | Parquet choisi : besoin analytique, pas d'application à servir |
| 7 · Pipelines | `run_pipeline.sh` lance les 4 étapes dans l'ordre et s'arrête à la première erreur ; écritures en `overwrite`, donc chaque étape peut être relancée sans doublon |
