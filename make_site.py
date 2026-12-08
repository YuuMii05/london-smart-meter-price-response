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
NUIT, PIERRE, OR, CRAMOISI, NAVY, TAN = "#0E1A2B", "#F4F1EA", "#CC9E4A", "#9E0E18", "#0A1D4B", "#C08D66"
SODIUM, BRUME = OR, "#AFA08E"
COUL_TARIF = {"High": CRAMOISI, "Normal": "#7E7B78", "Low": "#637D93"}
COUL_GROUPE = {"Dynamique": NAVY, "Standard": TAN}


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
    L = lambda v: max(6, (w - 290) * v / m)
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{aria}">'
            f'<text x="0" y="40" class="cat">{titre_a}</text>'
            f'<rect x="110" y="18" width="{L(va):.1f}" height="36" rx="6" fill="{couleur_a}"/>'
            f'<text x="{122+L(va):.1f}" y="44" class="val">{fr(va)} {unite}</text>'
            f'<text x="0" y="130" class="cat">{titre_b}</text>'
            f'<rect x="110" y="108" width="{L(vb):.1f}" height="36" rx="6" fill="{couleur_b}"/>'
            f'<text x="{122+L(vb):.1f}" y="134" class="val">{fr(vb)} {unite}</text></svg>')





LAMPADAIRE = (
    '<svg viewBox="0 0 34 170" width="34" height="170" style="position:absolute;bottom:0;left:0">'
    '<rect x="15" y="48" width="4" height="112" fill="#0B1422"/>'
    '<rect x="9" y="156" width="16" height="14" rx="2" fill="#0B1422"/>'
    '<rect x="11" y="44" width="12" height="6" fill="#0B1422"/>'
    '<polygon points="5,16 29,16 25,44 9,44" fill="#F3D894" stroke="#0B1422" stroke-width="3"/>'
    '<polygon points="3,16 31,16 17,3" fill="#0B1422"/>'
    '<rect x="15" y="0" width="4" height="5" fill="#0B1422"/>'
    '</svg>')

STYLE_SVG = ("<style>.grille{stroke:#E8E0D2;stroke-width:1}.zero{stroke:#14213D;stroke-width:2}"
             ".axe{font:500 18px 'JetBrains Mono',Consolas,monospace;fill:#7E7B78}"
             ".cat{font:600 21px Inter,Arial,sans-serif;fill:#14213D}"
             ".val{font:700 24px 'JetBrains Mono',Consolas,monospace;fill:#14213D}"
             ".serie{font:700 20px Inter,Arial,sans-serif}</style>")


def figure_seule(svg):
    """Le même SVG, autonome (fond ivoire + styles), pour le README."""
    svg = svg.replace('role="img"', 'xmlns="http://www.w3.org/2000/svg" role="img"', 1)
    debut = svg.index(">") + 1
    w, h = re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).groups()
    return svg[:debut] + STYLE_SVG + f'<rect width="{w}" height="{h}" fill="#FFFCF6"/>' + svg[debut:]


def rapports_du_soir(lignes):
    """Rapport Dynamique / Standard le soir (17 h - 23 h), jours High et autres jours."""
    out = {}
    for jh in ["True", "False"]:
        r = []
        for dh in range(34, 46):
            v = {x["groupe"]: float(x["kwh_moyen"]) for x in lignes
                 if x["jour_high"] == jh and int(x["demi_heure"]) == dh}
            r.append(v["Dynamique"] / v["Standard"])
        out[jh] = sum(r) / len(r)
    return out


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

    soir = rapports_du_soir(lire_csv("profil_journalier.csv"))
    gabarit = (RACINE / "site" / "template.html").read_text(encoding="utf-8")
    valeurs = {
        **c,
        "e_high": fr(abs(e_high)), "e_low": fr(abs(e_low)),
        "t_csv": fr(t_csv), "t_pq": fr(t_pq), "s_csv": fr(s_csv), "s_pq": fr(s_pq),
        "facteur_vitesse": fr(s_csv / s_pq, 0),
        "demi_heures_fr": fr(int(c["demi_heures"]), 0) if c["demi_heures"].isdigit() else c["demi_heures"],
        "match_fr": c["match"].replace(".0%", " %").replace(".", ",").replace("%", " %").replace("  ", " "),
        "svg_effet": svg_effet(lire_csv("resultat_final.csv")),
        "svg_profil": svg_profil(lire_csv("profil_journalier.csv")),
        "svg_mois": svg_mois(lire_csv("conso_par_mois.csv")),
        "svg_taille": svg_barres_h("CSV", t_csv, "Parquet", t_pq, "Mo", "Taille sur le disque : CSV contre Parquet"),
        "svg_temps": svg_barres_h("CSV", s_csv, "Parquet", s_pq, "s", "Temps de la même requête : CSV contre Parquet"),
        "lignes_tab": lignes_tab,
        "r_soir_high": fr(soir["True"], 2), "r_soir_autres": fr(soir["False"], 2),
        "lampadaire": LAMPADAIRE,
    }
    for k, v in valeurs.items():
        gabarit = gabarit.replace("{{" + k + "}}", str(v))
    figures = {k: valeurs[k] for k in ["svg_effet", "svg_profil", "svg_mois", "svg_taille", "svg_temps"]}
    return gabarit, figures



if __name__ == "__main__":
    DOCS.mkdir(exist_ok=True)
    (DOCS / ".nojekyll").write_text("")
    html_page, figures = page()
    (DOCS / "index.html").write_text(html_page, encoding="utf-8")
    (DOCS / "figures").mkdir(exist_ok=True)
    for nom, svg in figures.items():
        (DOCS / "figures" / f"{nom.replace('svg_', '')}.svg").write_text(figure_seule(svg), encoding="utf-8")
    print("Site écrit dans", DOCS / "index.html", "+", len(figures), "figures dans docs/figures/")
