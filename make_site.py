"""Construit le site de présentation (docs/index.html) à partir des fichiers de resultats/.
Les graphiques sont dessinés en SVG directement dans la page : aucune bibliothèque,
le site s'affiche tel quel sur GitHub Pages.

    python make_site.py
"""
import csv
import html
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parent
RES = RACINE / "resultats"
DOCS = RACINE / "docs"

# Palette « Londres la nuit »
NUIT, PIERRE, SODIUM, BUS, TAMISE, BRUME = "#0E1A2B", "#F4F1EA", "#F2B33D", "#C8102E", "#1F5FA8", "#9AA0A6"
COUL_TARIF = {"High": BUS, "Normal": "#6B7280", "Low": "#2A9D8F"}
COUL_GROUPE = {"Dynamique": TAMISE, "Standard": BRUME}


def lire_csv(nom):
    with open(RES / nom, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fr(x, d=1):
    """Nombre au format français : 1 234,5"""
    s = f"{x:,.{d}f}".replace(",", " ").replace(".", ",")
    return s


def chiffres_du_log():
    log = (RES / "log_execution.txt").read_text(encoding="utf-8")
    def trouve(motif, defaut="?"):
        m = re.search(motif, log)
        return m.group(1) if m else defaut
    foyers = dict(re.findall(r"\|\s*(Dynamique|Standard)\|\s*(\d+)\|", log))
    return {
        "fichiers": trouve(r"Fichiers lus : (\d+)"),
        "partitions": trouve(r"Partitions Spark : (\d+)"),
        "lignes_brutes": trouve(r"Lignes brutes : ([\d ]+)").strip(),
        "lignes_2013": trouve(r"Lignes après nettoyage \(année \d+\) : ([\d ]+)").strip(),
        "foyers_dyn": foyers.get("Dynamique", "?"),
        "foyers_std": foyers.get("Standard", "?"),
        "demi_heures": trouve(r"calendrier des tarifs : (\d+) demi-heures"),
        "match": trouve(r"calendrier des prix : ([\d.,]+%)"),
        "duree_02": trouve(r"Durée : (\d+) s"),
    }


# ---------------------------------------------------------------- graphiques SVG

def svg_effet(lignes):
    """Barres : écart à l'attendu par niveau de prix."""
    w, h, g, d, haut, bas = 720, 400, 80, 20, 50, 60
    vals = {r["tarif"]: float(r["effet_pct"]) for r in lignes}
    ordre = [t for t in ["Low", "Normal", "High"] if t in vals]
    m = max(abs(v) for v in vals.values()) * 1.35 or 1
    y0 = haut + (h - haut - bas) / 2
    ech = (h - haut - bas) / 2 / m
    pas = (w - g - d) / len(ordre)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="Écart de consommation des foyers au tarif dynamique par niveau de prix">']
    for t in [-m * 0.75, -m * 0.375, m * 0.375, m * 0.75]:
        y = y0 - t * ech
        out.append(f'<line x1="{g}" x2="{w-d}" y1="{y:.1f}" y2="{y:.1f}" class="grille"/>'
                   f'<text x="{g-12}" y="{y+5:.1f}" class="axe" text-anchor="end">{fr(t,0)} %</text>')
    for i, t in enumerate(ordre):
        v = vals[t]
        x = g + i * pas + pas * 0.22
        bw = pas * 0.56
        y = y0 - max(v, 0) * ech
        hh = max(abs(v) * ech, 2)
        out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{hh:.1f}" rx="6" fill="{COUL_TARIF[t]}"/>')
        ty = y - 16 if v >= 0 else y + hh + 34
        txt = "référence" if abs(v) < 1e-9 else f"{'+' if v > 0 else '−'}{fr(abs(v))} %"
        out.append(f'<text x="{x+bw/2:.1f}" y="{ty:.1f}" class="val" text-anchor="middle">{txt}</text>')
        out.append(f'<text x="{x+bw/2:.1f}" y="{h-18}" class="cat" text-anchor="middle">Prix {t}</text>')
    out.append(f'<line x1="{g}" x2="{w-d}" y1="{y0:.1f}" y2="{y0:.1f}" class="zero"/></svg>')
    return "".join(out)


def svg_lignes(series, xs, etiq_x, unite, aria, w=760, h=400, ymin=None):
    """Courbes simples. series = {nom: [valeurs]}"""
    g, d, haut, bas = 80, 140, 44, 50
    toutes = [v for s in series.values() for v in s]
    lo = ymin if ymin is not None else min(toutes) * 0.9
    hi = max(toutes) * 1.06
    X = lambda i: g + (w - g - d) * i / (len(xs) - 1)
    Y = lambda v: haut + (h - haut - bas) * (1 - (v - lo) / (hi - lo))
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{aria}">']
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        out.append(f'<line x1="{g}" x2="{w-d}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grille"/>'
                   f'<text x="{g-12}" y="{Y(v)+5:.1f}" class="axe" text-anchor="end">{fr(v,2)}</text>')
    for i, lab in etiq_x:
        out.append(f'<text x="{X(i):.1f}" y="{h-18}" class="axe" text-anchor="middle">{lab}</text>')
    fins = {nom: Y(s[-1]) for nom, s in series.items()}
    if len(fins) == 2:
        (a, ya), (b, yb) = sorted(fins.items(), key=lambda kv: kv[1])
        if yb - ya < 26:
            milieu = (ya + yb) / 2
            fins[a], fins[b] = milieu - 13, milieu + 13
    for nom, s in series.items():
        c = COUL_GROUPE[nom]
        pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(s))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>')
        out.append(f'<circle cx="{X(len(s)-1):.1f}" cy="{Y(s[-1]):.1f}" r="6" fill="{c}"/>'
                   f'<text x="{X(len(s)-1)+14:.1f}" y="{fins[nom]+7:.1f}" class="serie" fill="{c}">{nom}</text>')
    out.append(f'<text x="{g}" y="20" class="axe">{unite}</text></svg>')
    return "".join(out)


def svg_profil(lignes):
    series = {}
    for nom in ["Standard", "Dynamique"]:
        s = sorted((int(r["demi_heure"]), float(r["kwh_moyen"])) for r in lignes
                   if r["groupe"] == nom and r["jour_high"] == "True")
        series[nom] = [v for _, v in s]
    etiq = [(i * 2, f"{i} h") for i in range(0, 24, 3)]
    return svg_lignes(series, list(range(48)), etiq, "kWh par demi-heure",
                      "Consommation moyenne par demi-heure les jours où un prix High a été annoncé", ymin=0.08)


def svg_mois(lignes):
    noms = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]
    series = {}
    for nom in ["Standard", "Dynamique"]:
        s = sorted((int(r["mois"]), float(r["kwh_moyen"])) for r in lignes if r["groupe"] == nom)
        series[nom] = [v for _, v in s]
    return svg_lignes(series, list(range(12)), list(enumerate(noms)), "kWh par demi-heure",
                      "Consommation moyenne par mois en 2013, par groupe", ymin=0.12)


def svg_barres_h(titre_a, va, titre_b, vb, unite, aria, couleur_a=BRUME, couleur_b=SODIUM):
    w, h = 640, 190
    m = max(va, vb)
    L = lambda v: max(6, (w - 220) * v / m)
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{aria}">'
            f'<text x="0" y="40" class="cat">{titre_a}</text>'
            f'<rect x="110" y="18" width="{L(va):.1f}" height="36" rx="6" fill="{couleur_a}"/>'
            f'<text x="{122+L(va):.1f}" y="44" class="val">{fr(va)} {unite}</text>'
            f'<text x="0" y="130" class="cat">{titre_b}</text>'
            f'<rect x="110" y="108" width="{L(vb):.1f}" height="36" rx="6" fill="{couleur_b}"/>'
            f'<text x="{122+L(vb):.1f}" y="134" class="val">{fr(vb)} {unite}</text></svg>')


SKYLINE = """<svg class="skyline" viewBox="0 0 1440 260" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
<g fill="#16263D">
<rect x="0" y="190" width="1440" height="70"/>
<rect x="40" y="150" width="70" height="110"/><rect x="120" y="170" width="50" height="90"/>
<rect x="210" y="70" width="44" height="190"/><polygon points="210,70 232,22 254,70"/><rect x="226" y="6" width="12" height="20"/>
<rect x="268" y="160" width="140" height="100"/><polygon points="268,160 338,128 408,160"/>
<rect x="430" y="176" width="60" height="84"/>
<rect x="520" y="96" width="26" height="164"/><rect x="644" y="96" width="26" height="164"/>
<polygon points="514,96 533,62 552,96"/><polygon points="638,96 657,62 676,96"/>
<rect x="546" y="118" width="98" height="10"/><path d="M546 190 Q595 150 644 190 Z"/>
<rect x="700" y="168" width="80" height="92"/>
<polygon points="830,260 880,20 930,260"/>
<ellipse cx="1000" cy="150" rx="34" ry="78"/><rect x="966" y="150" width="68" height="110"/>
<rect x="1060" y="140" width="56" height="120"/><rect x="1124" y="180" width="70" height="80"/>
<rect x="1360" y="160" width="80" height="100"/>
</g>
<g fill="none" stroke="#1D3150" stroke-width="3">
<circle cx="1270" cy="140" r="92"/>
<path d="M1270 48 L1270 232 M1178 140 L1362 140 M1205 75 L1335 205 M1335 75 L1205 205"/>
</g>
<path d="M1230 260 L1270 140 L1310 260" fill="none" stroke="#1D3150" stroke-width="5"/>
<g fill="#F2B33D">
<circle cx="232" cy="88" r="9" fill="#F7E3B0"/>
<rect x="56" y="170" width="6" height="8"/><rect x="80" y="196" width="6" height="8"/><rect x="138" y="190" width="6" height="8"/>
<rect x="296" y="186" width="6" height="8"/><rect x="350" y="206" width="6" height="8"/><rect x="452" y="200" width="6" height="8"/>
<rect x="720" y="190" width="6" height="8"/><rect x="752" y="214" width="6" height="8"/><rect x="876" y="120" width="5" height="7"/>
<rect x="870" y="190" width="5" height="7"/><rect x="990" y="200" width="6" height="8"/><rect x="1080" y="166" width="6" height="8"/>
<rect x="1150" y="200" width="6" height="8"/><rect x="1384" y="186" width="6" height="8"/>
</g>
<line x1="232" y1="88" x2="232" y2="81" stroke="#0E1A2B" stroke-width="2"/><line x1="232" y1="88" x2="232" y2="95" stroke="#0E1A2B" stroke-width="2"/>
</svg>"""


def page():
    c = chiffres_du_log()
    res = {r["tarif"]: r for r in lire_csv("resultat_final.csv")}
    tailles = {r["mesure"]: r["valeur"] for r in lire_csv("csv_vs_parquet.csv")}
    num = lambda s: float(re.sub(r"[^\d.]", "", s.replace(",", ".")))
    t_csv = num(next(v for k, v in tailles.items() if k.startswith("Zone brute")))
    t_pq = num(next(v for k, v in tailles.items() if k.startswith("Zone propre")))
    s_csv = num(next(v for k, v in tailles.items() if "CSV" in k and "Même" in k))
    s_pq = num(next(v for k, v in tailles.items() if "Parquet" in k and "Même" in k))
    e_high = float(res["High"]["effet_pct"])
    e_low = float(res["Low"]["effet_pct"])

    lignes_tab = "".join(
        f'<tr><td><span class="pastille" style="background:{COUL_TARIF[t]}"></span>{t}</td>'
        f'<td>{fr(float(res[t]["kwh_moyen_standard"]),3)}</td>'
        f'<td>{fr(float(res[t]["kwh_moyen_dynamique"]),3)}</td>'
        f'<td>{fr(float(res[t]["ratio_dyn_std"]),3)}</td>'
        f'<td><b>{"référence" if t == "Normal" else ("+" if float(res[t]["effet_pct"]) > 0 else "−") + fr(abs(float(res[t]["effet_pct"]))) + " %"}</b></td></tr>'
        for t in ["Low", "Normal", "High"])

    gabarit = (RACINE / "site" / "template.html").read_text(encoding="utf-8")
    valeurs = {
        **c,
        "e_high": fr(abs(e_high)), "e_low": fr(abs(e_low)),
        "t_csv": fr(t_csv), "t_pq": fr(t_pq), "s_csv": fr(s_csv), "s_pq": fr(s_pq),
        "facteur_vitesse": fr(s_csv / s_pq, 0),
        "skyline": SKYLINE,
        "demi_heures_fr": fr(int(c["demi_heures"]), 0) if c["demi_heures"].isdigit() else c["demi_heures"],
        "match_fr": c["match"].replace(".0%", " %").replace(".", ",").replace("%", " %").replace("  ", " "),
        "svg_effet": svg_effet(lire_csv("resultat_final.csv")),
        "svg_profil": svg_profil(lire_csv("profil_journalier.csv")),
        "svg_mois": svg_mois(lire_csv("conso_par_mois.csv")),
        "svg_taille": svg_barres_h("CSV", t_csv, "Parquet", t_pq, "Mo", "Taille sur le disque : CSV contre Parquet"),
        "svg_temps": svg_barres_h("CSV", s_csv, "Parquet", s_pq, "s", "Temps de la même requête : CSV contre Parquet"),
        "lignes_tab": lignes_tab,
    }
    for k, v in valeurs.items():
        gabarit = gabarit.replace("{{" + k + "}}", str(v))
    return gabarit



if __name__ == "__main__":
    DOCS.mkdir(exist_ok=True)
    (DOCS / ".nojekyll").write_text("")
    (DOCS / "index.html").write_text(page(), encoding="utf-8")
    print("Site écrit dans", DOCS / "index.html")
