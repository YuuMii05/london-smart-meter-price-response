# Les Londoniens consomment-ils moins quand l’électricité devient chère ?

> **Quand on annonce à un foyer que l’électricité sera chère demain soir, consomme-t-il vraiment moins ?**
> Une chaîne de données Spark de bout en bout, 20 millions de relevés de compteurs londoniens, un groupe témoin, et une réponse chiffrée.

En 2013, environ 1 100 foyers de Londres ont testé un **tarif dynamique** : chaque jour, on leur annonçait le prix de l’électricité du lendemain, demi-heure par demi-heure. Les autres payaient un prix fixe.
Ce projet fait passer leurs relevés de compteurs dans une chaîne **Spark** (collecte → traitement → stockage Parquet → analyse) pour mesurer si les foyers réagissent vraiment au prix.

### [**Voir le site de présentation des résultats →**](https://yuumii05.github.io/london-smart-meter-price-response/)

*Projet réalisé par **Maram Bougossa** dans le cadre du cours de Big Data · L3 GLSI · ESGITECH · enseignante : Manar Zmerli.*

### Présentation

| | |
|---|---|
| **Diapositives (PowerPoint, vidéo intégrée)** | [`presentation/presentation.pptx`](presentation/presentation.pptx) |
| **Diapositives (PDF)** | [`presentation/presentation.pdf`](presentation/presentation.pdf) |
| **Vidéo de démonstration** (2 min 59) | [`presentation/demo.mp4`](presentation/demo.mp4) |
| **Site de présentation** | https://yuumii05.github.io/london-smart-meter-price-response/ |

---

## Résultats en bref

| Prix annoncé la veille | Prix du kWh | Conso. groupe témoin | Conso. tarif dynamique | **Écart à l’attendu** |
|---|---|---|---|---|
| **High** | 67,20 p | 0,275 kWh | 0,223 kWh | **−3,4 %** |
| Normal | 11,76 p | 0,228 kWh | 0,191 kWh | *référence* |
| **Low** | 3,99 p | 0,234 kWh | 0,204 kWh | **+4,1 %** |

*Consommation moyenne par demi-heure en 2013. Groupe témoin : 565 foyers au prix fixe (14,23 p/kWh). Tarif dynamique : 100 foyers.*

**Ce qu’il faut retenir :**

1. **Les foyers réagissent au prix, dans les deux sens** : ils consomment **3,4 % de moins** quand le prix est High, et **4,1 % de plus** quand il est Low.
2. **Mais la réaction reste modeste** : un prix presque cinq fois plus élevé que le prix fixe ne retire qu’environ 3 % de la consommation. Un tarif dynamique seul ne suffit pas à effacer le pic du soir.
3. **Le soir, l’écart se creuse** : les jours où un prix High est annoncé, le rapport entre les deux groupes tombe à 0,84 le soir (17 h – 23 h), contre 0,86 les autres soirs.
4. **Parquet change tout** : la même requête passe de **13,5 s sur le CSV à 0,8 s sur le Parquet**, soit 17 fois plus vite, et les données prennent environ 12 fois moins de place à nombre de lignes égal.

![Écart de consommation par niveau de prix](docs/figures/effet.svg)

---

## Les données

**[SmartMeter Energy Use Data in London Households](https://data.london.gov.uk/dataset/smartmeter-energy-use-data-in-london-households)** : London Datastore, UK Power Networks, projet *Low Carbon London*.

| | |
|---|---|
| **Jeu complet** | 167 millions de relevés (un par demi-heure et par foyer), fin 2011 à début 2014, environ 5 600 foyers. 168 fichiers CSV, ~760 Mo compressés, 8,5 Go décompressés |
| **Partie traitée** | **20 fichiers sur 168**, un sur huit (n° 0, 8, 16 … 152), pour couvrir des foyers différents : **20 000 000 lignes**, 970 Mo de CSV |
| **Après filtrage** | **l’année 2013 seule**, celle de l’expérience tarifaire : **11 062 420 lignes**, **665 foyers** (100 au tarif dynamique, 565 au prix fixe) |
| **Fichier joint** | `Tariffs.xlsx` : le calendrier des prix 2013, **17 520 demi-heures** (15 072 Normal, 1 660 Low, 788 High) |

| Colonne d’origine | Contenu | Renommée en |
|---|---|---|
| `LCLid` | identifiant du foyer | `id_foyer` |
| `stdorToU` | `Std` (prix fixe) ou `ToU` (tarif dynamique) | `type_tarif` → `groupe` |
| `DateTime` | date et heure de la demi-heure | `ts` |
| `KWH/hh (per half hour) ` | kWh consommés pendant la demi-heure | `kwh` |

**Ce qui a posé problème :**

- des en-têtes avec espaces, barre oblique et parenthèses (`KWH/hh (per half hour) `, avec une espace à la fin) ;
- la consommation écrite en texte, avec des valeurs `Null` ;
- des dates à 7 décimales (`2013-01-01 00:30:00.0000000`) ;
- un calendrier des prix au format Excel, que Spark ne sait pas lire ;
- un site qui refuse les téléchargements automatiques (HTTP 403) : les fichiers se récupèrent depuis un navigateur.

---

## La chaîne de traitement

```
London Datastore ──► 01 collecte ──► data/raw/            CSV bruts                  (zone brute)
                                         │
                     02 traitement (Spark) : nettoyage, filtre 2013, colonnes de temps,
                                         │  jointure diffusée avec le calendrier des prix
                                         ▼
                                     data/processed/      Parquet rangé par mois      (zone propre)
                                         │
                     03 stockage (Spark) : tables agrégées + mesure CSV contre Parquet
                                         ▼
                                     data/warehouse/      petites tables Parquet      (zone analytique)
                                         │
                     04 analyse : groupe témoin, calcul de l’effet, graphiques
                                         ▼
                                     resultats/           resultat_final.csv + figures
```

| Étape | Script | Ce qu’il fait |
|---|---|---|
| **1 · Collecter** | `src/01_collecte.py` | Prend 20 fichiers sur 168 dans le ZIP, convertit le calendrier Excel en CSV |
| **2 · Traiter** | `src/02_traitement.py` | Lit les CSV (**10 partitions**), renomme les colonnes, convertit les types, garde 2013, retire les doublons, ajoute heure / mois / saison, **joint** le calendrier des prix (jointure diffusée), écrit en Parquet rangé par mois |
| **3 · Stocker** | `src/03_stockage.py` | Construit les tables analytiques (par prix, par demi-heure, par mois), compare taille et temps de lecture CSV contre Parquet |
| **4 · Analyser** | `src/04_analyse.py` | Calcule l’effet de chaque niveau de prix, écrit `resultat_final.csv` et les graphiques |

`run_pipeline.sh` lance les quatre étapes **dans l’ordre** et s’arrête à la première erreur (`set -e`) : une étape ne tourne jamais sur un résultat incomplet. Toutes les écritures sont en `overwrite`, donc chaque étape peut être relancée sans créer de doublons.

**Pourquoi Parquet et pas MongoDB ?** Une base NoSQL sert une *application* qui doit lire un relevé en quelques millisecondes. Ici, on lit des millions de lignes pour produire quelques moyennes : c’est de l’*analyse en masse*. Le format colonne de Parquet ne lit que les colonnes utiles et compresse chacune ; une base de données n’apporterait rien.

---

## Méthode : un groupe témoin

Comparer simplement les heures High aux heures Normal serait trompeur : les prix High tombent surtout en soirée (17 h – 23 h), quand tout le monde consomme déjà plus.
Les foyers au **prix fixe** vivent les mêmes demi-heures, la même météo, les mêmes soirées, sans aucun signal de prix. Ils servent de **groupe témoin** :

```
pour chaque niveau de prix (High, Normal, Low) :
    rapport = conso moyenne Dynamique ÷ conso moyenne Standard
    effet   = rapport ÷ rapport du prix Normal − 1
```

Les foyers dynamiques consomment déjà moins que les autres en temps normal (rapport de 0,84). C’est pour cela qu’on compare chaque rapport à celui du prix Normal, et pas directement les deux groupes.

---

## Analyse

### 1. Une journée où un prix High est annoncé

![Profil d’une journée High](docs/figures/profil.svg)

Les deux groupes ont la même forme de journée : creux vers 4 h, montée le matin, pic du soir vers 19 h – 20 h. Les foyers dynamiques sont en dessous toute la journée, et l’écart se creuse un peu le soir des jours High.

### 2. Mois par mois

![Consommation par mois](docs/figures/mois.svg)

Les deux groupes suivent les saisons (chauffage, éclairage) : en janvier, ils consomment environ 1,5 fois plus qu’en juillet. L’écart entre les deux groupes est plus grand en hiver qu’en été.

### 3. CSV contre Parquet

| Mesure | CSV | Parquet |
|---|---|---|
| Taille sur le disque | 970,1 Mo (20 M de lignes, toutes années) | **44,5 Mo** (11 M de lignes, 2013, colonnes ajoutées) |
| Même moyenne par groupe sur 2013 | 13,5 s | **0,8 s** |

![Temps de lecture](docs/figures/temps.svg)

---

## Où chaque chapitre du cours se voit

| Chapitre | Dans ce projet |
|---|---|
| **1 · Big Data** | 167 millions de lignes au total : le traitement ligne par ligne devient impraticable (volume) |
| **2 · Systèmes distribués** | les 20 fichiers de ~48 Mo sont découpés en **10 partitions** (deux fichiers par morceau de 128 Mo), traitées en parallèle |
| **4 · Spark Core** | filtrer, joindre, renommer ne font que *décrire* le travail ; le calcul démarre sur une **action** : `count()`, puis `write.parquet()` (lignes marquées `# ACTION` dans le code) |
| **5 · Spark SQL et formats** | jointure **diffusée** (`F.broadcast`) avec la petite table des prix ; 970 Mo de CSV contre 44,5 Mo de Parquet, 13,5 s contre 0,8 s |
| **6 · NoSQL et CAP** | Parquet plutôt qu’une base NoSQL : besoin d’analyse, pas d’application à servir |
| **7 · Pipelines** | `run_pipeline.sh` : les quatre étapes dans l’ordre, arrêt à la première erreur, relance sans doublon |

---

## Conclusion

Le signal de prix fonctionne : les foyers au tarif dynamique consomment moins quand c’est cher et plus quand c’est bon marché. Mais l’effet moyen reste de quelques pour cent. Pour un fournisseur, un tarif dynamique est un levier réel mais limité ; il ne suffira pas, seul, à effacer le pic du soir.

### Limites

- 100 foyers au tarif dynamique dans l’échantillon (sur environ 1 100 dans l’expérience) : traiter plus de fichiers donnerait un chiffre plus précis.
- Les deux groupes ne sont pas tirés au hasard l’un par rapport à l’autre : le groupe témoin corrige l’heure et la météo, pas toutes les différences entre foyers.
- L’effet mesuré est une moyenne : certains foyers réagissent sûrement beaucoup plus que d’autres.

### Pistes

- Calculer l’effet foyer par foyer, pour repérer ceux qui réagissent le plus.
- Croiser avec la catégorie sociale des foyers (classification ACORN), disponible dans le jeu complet.
- Traiter les 168 fichiers sur un vrai cluster.

---

## Structure du projet

```
london-smart-meter-price-response/
├── README.md
├── run_pipeline.sh          # lance les 4 étapes dans l’ordre
├── requirements.txt         # pyspark, pandas, pyarrow, openpyxl, matplotlib
├── make_site.py             # construit le site (docs/) à partir de resultats/
├── src/
│   ├── config.py            # chemins et session Spark communs
│   ├── 01_collecte.py       # récupère les fichiers
│   ├── 02_traitement.py     # nettoyage et transformations Spark
│   ├── 03_stockage.py       # tables analytiques Parquet + CSV contre Parquet
│   └── 04_analyse.py        # la question, et la réponse
├── resultats/               # résultat final, tableaux, graphiques, journal d’exécution
├── docs/                    # le site publié avec GitHub Pages
├── site/template.html       # le gabarit du site
├── presentation/            # diapositives (.pptx, .pdf) et vidéo de démonstration
└── .devcontainer/           # configuration GitHub Codespaces (Python, Java 17)
```

---

## Reproduire

### 1. Récupérer les données

Le site source refuse les téléchargements automatiques : téléchargez ces deux fichiers **depuis un navigateur** :

- [Partitioned LCL Data.zip](https://data.london.gov.uk/download/vqm0d/04feba67-f1a3-4563-98d0-f3071e3d56d1/Partitioned%20LCL%20Data.zip) (168 fichiers, ~760 Mo)
- [Tariffs.xlsx](https://data.london.gov.uk/download/vqm0d/14855047-44c2-4856-8a48-e5649200e6ce/Tariffs.xlsx) (240 ko)

et posez-les ici, **sous ces noms exacts** :

```
data/downloads/Partitioned_LCL_Data.zip
data/downloads/Tariffs.xlsx
```

`01_collecte.py` prend lui-même un fichier sur huit dans le ZIP. Les données ne sont pas dans le dépôt (`data/` est ignoré par git).

### 2. Lancer la chaîne

**Le plus simple : GitHub Codespaces.** Sur la page du dépôt : **Code → Codespaces → Create codespace on main**. Python, Java 17 et PySpark s’installent seuls. Déposez les deux fichiers dans `data/downloads/` (glisser-déposer dans l’explorateur), puis :

```bash
bash run_pipeline.sh
```

**Sur sa propre machine** (Linux ou macOS ; sous Windows, passer par WSL ou Codespaces) : Python 3.10+, Java 11 ou 17, ~4 Go d’espace disque.

```bash
pip install -r requirements.txt
bash run_pipeline.sh
```

Ou étape par étape, **dans cet ordre** (chaque étape lit ce que la précédente a écrit) :

```bash
cd src
python 01_collecte.py      # 20 fichiers extraits dans data/raw/, tarifs convertis en CSV
python 02_traitement.py    # Spark : nettoyage, jointure, data/processed/ en Parquet
python 03_stockage.py      # Spark : tables analytiques dans data/warehouse/ + CSV contre Parquet
python 04_analyse.py       # la réponse, resultats/resultat_final.csv et les graphiques
cd .. && python make_site.py   # (facultatif) reconstruit le site dans docs/
```

Durée sur un Codespace à 4 cœurs : environ 3 minutes en tout.

---

## Publier le site

Sur GitHub : **Settings → Pages → Build and deployment → Source : Deploy from a branch**, branche `main`, dossier **`/docs`**.
Le site est alors en ligne : **https://yuumii05.github.io/london-smart-meter-price-response/**

---

## Références

- UK Power Networks, *SmartMeter Energy Consumption Data in London Households*, London Datastore : https://data.london.gov.uk/dataset/smartmeter-energy-use-data-in-london-households
- Apache Spark, documentation PySpark : https://spark.apache.org/docs/latest/api/python/
- Apache Parquet : https://parquet.apache.org/
