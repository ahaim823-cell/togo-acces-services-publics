"""Build the challenge PowerPoint report and the portable dashboard ZIP."""

from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "Rapport_Acces_Services_Publics_Togo.pptx"
ARCHIVE = ROOT / "Dashboard_Acces_Services_Publics_Togo.zip"
NAVY = "10243D"
CYAN = "007F9B"
GOLD = "D7A83A"
INK = "23364D"
MUTED = "61758B"
PALE = "EFF4F7"
WHITE = "FFFFFF"
RED = "C9364F"
GREEN = "138A5B"
PURPLE = "6651A8"
REGIONS = {
    "DAGL": "Grand Lomé",
    "MARITIME": "Maritime",
    "PLATEAUX": "Plateaux",
    "CENTRALE": "Centrale",
    "KARA": "Kara",
    "SAVANES": "Savanes",
}


def color(value: str) -> RGBColor:
    return RGBColor.from_string(value)


def add_box(slide, x, y, w, h, fill, rounded=False, line=None):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = color(fill)
    shape.line.fill.background() if line is None else None
    if line:
        shape.line.color.rgb = color(line)
        shape.line.width = Pt(0.7)
    return shape


def add_text(
    slide, text, x, y, w, h, size=14, fill=INK, bold=False,
    align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, font="Aptos",
):
    shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.02)
    frame.margin_right = Inches(0.02)
    frame.margin_top = Inches(0.01)
    frame.margin_bottom = Inches(0.01)
    frame.vertical_anchor = valign
    for index, line in enumerate(str(text).split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = line
        paragraph.alignment = align
        paragraph.space_after = Pt(3)
        for run in paragraph.runs:
            run.font.name = font
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color(fill)
    return shape


def add_footer(slide, number):
    add_box(slide, 0.55, 7.12, 12.2, 0.012, "D7E2EC")
    add_text(slide, "TOGO  |  ACCÈS AUX SERVICES PUBLICS  |  DONNÉES OUVERTES", 0.58, 7.18, 9.8, 0.18, 8, MUTED)
    add_text(slide, f"{number:02d} / 10", 11.7, 7.16, 1.0, 0.2, 9, NAVY, True, PP_ALIGN.RIGHT)


def new_slide(prs, number, section, title, subtitle=""):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color("F8FBFD")
    add_box(slide, 0, 0, 13.333, 0.14, GOLD)
    add_text(slide, section.upper(), 0.62, 0.38, 11.9, 0.25, 9, CYAN, True)
    add_text(slide, title, 0.62, 0.76, 12.0, 0.56, 24, NAVY, True, font="Aptos Display")
    if subtitle:
        add_text(slide, subtitle, 0.64, 1.38, 12.0, 0.42, 11, MUTED)
    add_footer(slide, number)
    return slide


def add_card(slide, x, y, w, value, label, accent=CYAN):
    add_box(slide, x, y, w, 1.08, WHITE, rounded=True, line="D7E2EC")
    add_box(slide, x, y, w, 0.055, accent)
    add_text(slide, value, x + 0.16, y + 0.16, w - 0.3, 0.37, 23, NAVY, True)
    add_text(slide, label, x + 0.16, y + 0.59, w - 0.3, 0.39, 9, MUTED)


def add_bar_chart(slide, labels, values, x, y, w, row_h, maximum=None, suffix="", accents=None):
    maximum = maximum or max(values or [1])
    label_w = min(2.25, w * 0.38)
    value_w = 0.68
    chart_w = w - label_w - value_w - 0.12
    for i, (label, value) in enumerate(zip(labels, values)):
        yy = y + i * row_h
        add_text(slide, label, x, yy, label_w, row_h - 0.01, 9, INK)
        add_box(slide, x + label_w, yy + 0.07, chart_w, 0.15, "E3EBF0", rounded=True)
        bar_w = max(0.025, chart_w * max(0, float(value)) / maximum)
        fill = accents[i] if accents and i < len(accents) else CYAN
        add_box(slide, x + label_w, yy + 0.07, bar_w, 0.15, fill, rounded=True)
        add_text(slide, f"{value:,.1f}{suffix}".replace(",", " ").replace(".", ","), x + label_w + chart_w + 0.05, yy - 0.005, value_w, row_h, 9, NAVY, True, PP_ALIGN.RIGHT)


def add_line_chart(slide, series, labels, x, y, w, h, maximum=None):
    flat = [float(value) for _, values, _ in series for value in values if pd.notna(value)]
    maximum = maximum or max(flat or [1]) * 1.08
    left, right, top, bottom = x + 0.42, x + w - 0.12, y + 0.15, y + h - 0.42
    for fraction in (0, 0.5, 1):
        yy = bottom - (bottom - top) * fraction
        rule = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(left), Inches(yy), Inches(right), Inches(yy))
        rule.line.color.rgb = color("D7E2EC")
        rule.line.width = Pt(0.7)
        add_text(slide, f"{maximum * fraction:,.0f}".replace(",", " "), x, yy - 0.08, 0.36, 0.18, 7, MUTED, align=PP_ALIGN.RIGHT)
    count = max(1, len(labels) - 1)
    for index, label in enumerate(labels):
        xx = left + (right - left) * index / count
        add_text(slide, str(label), xx - 0.3, bottom + 0.08, 0.6, 0.2, 8, MUTED, align=PP_ALIGN.CENTER)
    for name, values, stroke in series:
        points = []
        for index, value in enumerate(values):
            if pd.isna(value):
                points.append(None)
                continue
            xx = left + (right - left) * index / count
            yy = bottom - (bottom - top) * float(value) / maximum
            if points and points[-1] is not None:
                connector = slide.shapes.add_connector(
                    MSO_CONNECTOR.STRAIGHT,
                    Inches(points[-1][0]), Inches(points[-1][1]), Inches(xx), Inches(yy),
                )
                connector.line.color.rgb = color(stroke)
                connector.line.width = Pt(2.1)
            marker = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(xx - 0.045), Inches(yy - 0.045), Inches(0.09), Inches(0.09))
            marker.fill.solid()
            marker.fill.fore_color.rgb = color(stroke)
            marker.line.fill.background()
            points.append((xx, yy))
        add_box(slide, x + 0.15, y + h - 0.11, 0.13, 0.035, stroke)
        add_text(slide, name, x + 0.34, y + h - 0.19, w - 0.45, 0.18, 8, INK)


def fr(value, decimals=0):
    if pd.isna(value):
        return "n.d."
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def build_report():
    prefs = pd.read_csv(ROOT / "analysis" / "prefectures_scores.csv")
    regions = pd.read_csv(ROOT / "analysis" / "regions_2022.csv")
    communes = pd.read_csv(ROOT / "analysis" / "communes_2022.csv")
    cantons = pd.read_csv(ROOT / "analysis" / "cantons_2022.csv")
    units = pd.read_csv(ROOT / "analysis" / "unites_comparables_2010_2022.csv")
    agencies = pd.read_csv(ROOT / "analysis" / "agences_clean.csv")
    civil = pd.read_csv(ROOT / "analysis" / "etat_civil_clean.csv")
    identity = pd.read_csv(ROOT / "analysis" / "documents_identite.csv")
    national = pd.read_json(ROOT / "analysis" / "national.json", typ="series")
    population = int(prefs.pop2022.sum())
    national_electricity = float(national["elec"]["2021"])
    large_commune = communes.loc[communes["pop"].idxmax()]
    small_commune = communes.loc[communes["pop"].idxmin()]
    birth = civil[
        civil["indicateur"].str.contains("enfants enregistrés dans les délais de 45 jours", case=False, na=False)
        & civil["sexe"].eq("Total")
    ].set_index("Date")["Value"]
    cni_name = "Cartes Nationales d’identité"
    cni = identity.set_index("Date")[cni_name]
    passport = identity.set_index("Date")["Passeports"]
    lorenz_agencies = pd.read_csv(ROOT / "analysis" / "lorenz_agences.csv")
    lorenz_electricity = pd.read_csv(ROOT / "analysis" / "lorenz_electricite.csv")
    gini_agencies = 1 - 2 * np.trapezoid(lorenz_agencies["part_agences"], lorenz_agencies["part_population"])
    gini_electricity = 1 - 2 * np.trapezoid(
        lorenz_electricity["part_personnes_avec_acces"],
        lorenz_electricity["part_population"],
    )
    no_agency = prefs[prefs.ag_total.eq(0)].copy()
    priorities = prefs.sort_values("besoin", ascending=False).head(4)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color(NAVY)
    add_box(slide, 0, 0, 0.18, 7.5, GOLD)
    add_text(slide, "DÉFI 2 · ADMINISTRATION TERRITORIALE", 0.85, 0.72, 8.0, 0.3, 11, "70D7DE", True)
    add_text(slide, "Accès aux services\npublics au Togo", 0.85, 1.45, 8.7, 1.7, 34, WHITE, True, font="Aptos Display")
    add_text(slide, "Profil des territoires, inégalités d’accès et pistes d’action", 0.89, 3.42, 8.4, 0.52, 17, "D4E0EA")
    add_text(slide, "Éclairage à partir des recensements et des données ouvertes disponibles", 0.89, 4.08, 8.4, 0.4, 11, "B9C8D8")
    for x, value, label in [(0.9, "8,10 M", "habitants · RGPH 2022"), (3.15, "39", "préfectures"), (5.35, "117*", "communes officielles"), (7.7, "57,8 %", "accès électricité · 2021")]:
        add_box(slide, x, 5.25, 1.95, 1.05, "1B3A56", rounded=True)
        add_text(slide, value, x + 0.12, 5.43, 1.72, 0.35, 22, GOLD, True, PP_ALIGN.CENTER)
        add_text(slide, label, x + 0.11, 5.88, 1.73, 0.25, 8, WHITE, align=PP_ALIGN.CENTER)
    add_text(slide, "* 116 unités communales recensées : Danyi 1 et 2 sont agrégées dans la source.", 0.9, 6.55, 10.6, 0.3, 9, "D4E0EA")
    add_text(slide, "TABLEAU DE BORD INTERACTIF · RAPPORT DE SYNTHÈSE", 0.9, 7.12, 8, 0.18, 8, "B9C8D8", True)

    slide = new_slide(prs, 2, "01 · Résultats clés", "Un pays, des réalités territoriales très contrastées", "Les moyennes nationales masquent des écarts marqués de population, d’électricité et de proximité des guichets.")
    for x, value, label, accent in [
        (0.7, "27,0 %", "de la population vit dans le Grand Lomé", RED),
        (3.15, "× 35", "écart de population entre les plus grandes et petites communes recensées", GOLD),
        (5.6, "1,86 %", "taux électrique le plus bas ex æquo (Kpendjal et Kpendjal-Ouest)", RED),
        (8.05, "5", "préfectures sans agence CEET/TdE recensée", PURPLE),
        (10.5, "53 / 116", "unités communales avec au moins une agence", CYAN),
    ]:
        add_card(slide, x, 2.05, 2.15, value, label, accent)
    add_text(slide, "Ce que montrent les données", 0.78, 3.55, 5.4, 0.35, 17, NAVY, True)
    findings = [
        ("01", "Le besoin n’est pas uniforme", "L’électrification est la plus faible dans les Savanes, les Plateaux et la Kara."),
        ("02", "Les réseaux ne se confondent pas", "La présence d’une agence ne garantit ni l’accès à l’électricité ni la proximité d’un service."),
        ("03", "Les séries administratives ont des angles morts", "L’état civil et la production de pièces ne sont pas ventilés par territoire."),
    ]
    for i, (number, title, body) in enumerate(findings):
        yy = 4.03 + i * 0.78
        add_text(slide, number, 0.82, yy, 0.45, 0.28, 12, CYAN, True)
        add_text(slide, title, 1.4, yy, 4.35, 0.26, 12, NAVY, True)
        add_text(slide, body, 1.4, yy + 0.29, 10.7, 0.34, 10, MUTED)

    slide = new_slide(prs, 3, "02 · Profil démographique", "La population et les territoires se concentrent de façon inégale", "Le recensement 2022 permet de comparer les régions, préfectures, communes et cantons, sous réserve de l’agrégation de Danyi.")
    add_text(slide, "POPULATION PAR RÉGION · PART DU TOTAL", 0.78, 1.95, 5.9, 0.25, 10, CYAN, True)
    region_data = regions.assign(label=regions.region.map(REGIONS)).sort_values("pop2022", ascending=False)
    add_bar_chart(slide, region_data.label.tolist(), region_data.part_pop_pct.tolist(), 0.8, 2.32, 5.85, 0.48, 30, "%")
    add_box(slide, 7.1, 1.98, 5.4, 2.1, PALE, rounded=True)
    add_text(slide, "À l’échelle locale", 7.4, 2.2, 4.6, 0.3, 15, NAVY, True)
    add_text(slide, f"{fr(population)} habitants en 2022\n{len(prefs)} préfectures · {len(cantons)} cantons\nMédiane d’un canton : {fr(cantons['pop'].median())} habitants", 7.42, 2.66, 4.5, 1.1, 12, INK)
    add_text(slide, "COMMUNES AUX DEUX EXTRÊMES (UNITÉS SOURCE)", 0.8, 5.2, 5.9, 0.25, 10, CYAN, True)
    add_text(slide, f"Plus peuplée : {large_commune['nom']} · {fr(large_commune['pop'])}\nMoins peuplée : {small_commune['nom']} · {fr(small_commune['pop'])}\nÉcart constaté : {large_commune['pop'] / small_commune['pop']:.1f} fois", 0.82, 5.58, 5.9, 1.0, 12, INK)
    add_text(slide, "À retenir", 7.1, 5.18, 1.4, 0.28, 11, GOLD, True)
    add_text(slide, "Une répartition à égalité par préfecture ne tiendrait pas compte du nombre d’habitants ni de l’étendue des communes. Les 597 populations cantonales se réconcilient avec les totaux communaux.", 7.1, 5.55, 5.3, 1.03, 11, INK)

    slide = new_slide(prs, 4, "03 · Évolution 2010–2022", "La population augmente de 30,8 % en douze ans", "La comparaison s’appuie sur des unités territoriales rendues comparables malgré les créations et changements de limites.")
    national_growth = (units.pop2022.sum() / units.pop2010.sum() - 1) * 100
    annual_growth = ((units.pop2022.sum() / units.pop2010.sum()) ** (1 / 12) - 1) * 100
    add_card(slide, 0.8, 2.0, 2.55, fr(units.pop2010.sum() / 1e6, 2) + " M", "habitants · 2010", CYAN)
    add_card(slide, 3.65, 2.0, 2.55, fr(units.pop2022.sum() / 1e6, 2) + " M", "habitants · 2022", PURPLE)
    add_card(slide, 6.5, 2.0, 2.55, "+" + fr(national_growth, 1) + " %", "croissance totale", GOLD)
    add_card(slide, 9.35, 2.0, 2.55, fr(annual_growth, 2) + " %", "croissance annuelle moyenne", GREEN)
    highest = units.sort_values("croissance_pct", ascending=False).head(5)
    lowest = units.sort_values("croissance_pct").head(5)
    add_text(slide, "CROISSANCES LES PLUS FORTES", 0.85, 3.48, 5.2, 0.26, 10, RED, True)
    add_bar_chart(slide, highest.unite.tolist(), highest.croissance_pct.tolist(), 0.85, 3.84, 5.5, 0.43, max(70, highest.croissance_pct.max()), "%", [RED] * len(highest))
    add_text(slide, "CROISSANCES LES PLUS FAIBLES", 7.0, 3.48, 5.2, 0.26, 10, CYAN, True)
    add_bar_chart(slide, lowest.unite.tolist(), lowest.croissance_pct.tolist(), 7.0, 3.84, 5.45, 0.43, max(70, highest.croissance_pct.max()), "%", [CYAN] * len(lowest))
    add_text(slide, "Grand Lomé regroupe Lomé et Golfe (2010) puis Golfe et Agoé-Nyivé (2022). Kpendjal/Kpendjal-Ouest et Oti/Oti-Sud sont également agrégés. Les évolutions atypiques peuvent signaler un effet de limites ou de collecte : elles ne sont pas interprétées automatiquement comme des migrations.", 0.88, 6.25, 11.5, 0.57, 9, MUTED)

    slide = new_slide(prs, 5, "04 · Électricité", "L’accès progresse, mais le retard reste très concentré", "Taux national en 2021 : " + fr(national_electricity, 1) + " %. Les données préfectorales sont parfois partagées entre territoires voisins.")
    lowest_electricity = prefs.sort_values("elec_2021").head(10)
    add_text(slide, "DIX TAUX PRÉFECTORAUX LES PLUS FAIBLES · 2021", 0.82, 1.98, 7.0, 0.27, 10, RED, True)
    add_bar_chart(slide, lowest_electricity.prefecture.tolist(), lowest_electricity.elec_2021.tolist(), 0.86, 2.35, 6.2, 0.37, 100, "%", [RED] * len(lowest_electricity))
    weighted = prefs[prefs.elec_2021 < 25].pop2022.sum() / population * 100
    add_card(slide, 8.0, 2.12, 3.25, fr(weighted, 1) + " %", "de la population vit dans une préfecture sous 25 % d’accès", RED)
    add_box(slide, 8.0, 3.62, 4.3, 2.2, "FFF8E8", rounded=True)
    add_text(slide, "Précautions de lecture", 8.28, 3.88, 3.7, 0.3, 14, NAVY, True)
    add_text(slide, "• Les taux préfectoraux sont parfois communs à plusieurs préfectures.\n• Les valeurs > 100 % sont plafonnées à 100 % après signalement.\n• Les personnes sans accès sont estimées en appliquant les taux 2021 à la population 2022.", 8.28, 4.3, 3.65, 1.25, 10, INK)
    add_text(slide, "La carte d’action doit distinguer électrification du réseau et présence physique des agences : les deux besoins ne coïncident pas nécessairement.", 0.88, 6.52, 11.6, 0.28, 10, MUTED, True)

    slide = new_slide(prs, 6, "05 · Agences CEET et TdE", "Le maillage physique reste limité hors des centres les mieux desservis", "89 agences sont comptabilisées comme en service ou à statut non renseigné ; les sites en construction ou inachevés sont écartés.")
    live_agencies = agencies[agencies.statut.isin(["En service", "Non renseigné"])]
    valid_pref = prefs.ag_total.sum()
    covered = int(prefs.communes_couvertes.sum())
    all_units = int(prefs.communes.sum())
    two_operators = int(prefs.communes_2op.sum())
    for x, value, label, accent in [
        (0.9, str(int(valid_pref)), "agences recensées", CYAN),
        (3.85, f"{covered} / {all_units}", "unités communales couvertes", GOLD),
        (6.8, str(two_operators), "unités avec les deux opérateurs", GREEN),
        (9.75, str(len(no_agency)), "préfectures sans agence", RED),
    ]:
        add_card(slide, x, 2.0, 2.55, value, label, accent)
    add_text(slide, "PRÉFECTURES SANS AGENCE RECENSÉE", 0.9, 3.55, 5.5, 0.27, 10, RED, True)
    add_text(slide, ", ".join(no_agency.prefecture.map(str).tolist()), 0.92, 3.95, 5.0, 0.72, 13, NAVY, True)
    agency_rates = prefs.sort_values("ag_pour_100k").head(8)
    add_text(slide, "AGENCES POUR 100 000 HABITANTS · 8 PLUS FAIBLES", 6.5, 3.55, 6.0, 0.27, 10, CYAN, True)
    add_bar_chart(slide, agency_rates.prefecture.tolist(), agency_rates.ag_pour_100k.tolist(), 6.52, 3.92, 5.8, 0.34, max(5, agency_rates.ag_pour_100k.max()), "", [PURPLE] * len(agency_rates))
    add_text(
        slide,
        f"Concentration (Gini, 0 = égalité) : agences {fr(gini_agencies, 3)} · accès électrique {fr(gini_electricity, 3)}.",
        0.9, 6.08, 11.6, 0.25, 10, NAVY, True,
    )
    add_text(slide, f"{int(live_agencies.statut.eq('Non renseigné').sum())} agences ont un statut non renseigné : leur inclusion est indiquée et doit être vérifiée. La couverture communale porte sur 116 unités source, dont Danyi 1 et 2 agrégées.", 0.9, 6.48, 11.6, 0.4, 9, MUTED)

    slide = new_slide(prs, 7, "06 · État civil et identité", "Les séries nationales signalent des évolutions, pas des écarts locaux", "Les données ouvertes ne permettent pas de comparer la production ou l’enregistrement entre préfectures.")
    birth_change = (birth.loc[2019] / birth.loc[2015] - 1) * 100
    cni_change = (cni.loc[2022] / cni.loc[2019] - 1) * 100
    passport_change = (passport.loc[2022] / passport.loc[2014] - 1) * 100
    add_text(slide, "ENREGISTREMENTS D’ENFANTS DANS LES 45 JOURS", 0.85, 2.0, 5.5, 0.3, 10, CYAN, True)
    add_line_chart(slide, [("Enfants enregistrés", [birth.loc[y] for y in range(2014, 2020)], CYAN)], list(range(2014, 2020)), 0.82, 2.4, 5.65, 2.8)
    add_text(slide, "PRODUCTION DE DOCUMENTS", 6.9, 2.0, 5.4, 0.3, 10, GOLD, True)
    years = list(range(2014, 2023))
    add_line_chart(slide, [
        ("CNI", [cni.get(y, float("nan")) for y in years], CYAN),
        ("Passeports", [passport.get(y, float("nan")) for y in years], GOLD),
    ], years, 6.82, 2.4, 5.65, 2.8, max(cni.max(), passport.max()) * 1.1)
    add_text(slide, f"Enfants enregistrés dans les 45 jours : {fr(birth.loc[2015])} (2015) → {fr(birth.loc[2019])} (2019), soit {fr(birth_change, 0)} %.\nCNI : {fr(cni.loc[2019])} (2019) → {fr(cni.loc[2022])} (2022), soit {fr(cni_change, 0)} %.\nPasseports : {fr(passport.loc[2014])} (2014) → {fr(passport.loc[2022])} (2022), soit +{fr(passport_change, 0)} %.", 0.9, 5.62, 7.6, 1.0, 10, INK)
    add_box(slide, 9.05, 5.62, 3.25, 0.98, "FFF8E8", rounded=True)
    add_text(slide, "Pas de CNI publiée en 2021 ; anomalies et doublons signalés pour certaines séries d’état civil. L’évolution ne prouve pas une cause.", 9.28, 5.82, 2.8, 0.58, 9, INK)
    add_text(slide, "Le repère préfectoral du tableau de bord est une allocation au prorata de la population, pas une observation locale.", 0.9, 6.68, 11.5, 0.22, 8, MUTED)

    slide = new_slide(prs, 8, "07 · Priorités territoriales", "Cibler les lacunes observées avant de multiplier les guichets", "Le classement de besoin combine électricité, densité d’agences et couverture communale ; ses pondérations sont ajustables dans le tableau de bord.")
    add_text(slide, "PRÉFECTURES LES PLUS PRIORITAIRES SELON L’INDICE", 0.85, 2.0, 7.1, 0.28, 10, CYAN, True)
    add_bar_chart(slide, priorities.prefecture.tolist(), priorities.besoin.tolist(), 0.9, 2.45, 6.6, 0.66, 100, "/100", [RED, RED, GOLD, GOLD])
    recommendations = [
        ("01", "Électricité", "Concentrer l’extension et la maintenance du réseau dans les zones au taux d’accès le plus faible."),
        ("02", "Guichets de proximité", "Tester des agences mobiles ou des points relais dans les communes sans agence recensée."),
        ("03", "État civil", "Organiser des campagnes d’enregistrement et de délivrance de pièces avec les communes et les écoles."),
        ("04", "Redevabilité", "Publier chaque année des indicateurs ventilés par préfecture et suivre les écarts."),
    ]
    for i, (number, title, body) in enumerate(recommendations):
        yy = 2.0 + i * 1.0
        add_box(slide, 8.05, yy, 0.48, 0.48, [CYAN, GOLD, PURPLE, GREEN][i], rounded=True)
        add_text(slide, number, 8.08, yy + 0.12, 0.4, 0.2, 10, WHITE, True, PP_ALIGN.CENTER)
        add_text(slide, title, 8.72, yy - 0.01, 3.45, 0.24, 11, NAVY, True)
        add_text(slide, body, 8.72, yy + 0.27, 3.55, 0.5, 9, MUTED)
    add_text(slide, "Le tableau de bord propose un simulateur d’agences : il donne un ordre de grandeur de maillage et ne modélise ni coûts, ni temps de trajet, ni capacité des sites.", 0.9, 6.5, 11.3, 0.35, 9, MUTED)

    slide = new_slide(prs, 9, "08 · Feuille de route", "Passer du diagnostic à un service public plus proche", "Mettre en place une réponse progressive, mesurable et ajustée aux réalités des communes.")
    phases = [
        ("0–6 MOIS", "FIABILISER", "Vérifier les agences à statut inconnu et les anomalies ; obtenir les données des 117 communes, dont Danyi 1 et 2 séparées.", CYAN),
        ("6–18 MOIS", "EXPÉRIMENTER", "Piloter des permanences mobiles d’état civil et des points relais CEET/TdE dans des territoires sous-desservis.", GOLD),
        ("18–36 MOIS", "ÉTENDRE", "Évaluer les résultats, pérenniser les solutions efficaces et programmer les investissements d’électricité et de guichets.", GREEN),
    ]
    for i, (period, title, body, accent) in enumerate(phases):
        x = 0.85 + i * 4.15
        add_box(slide, x, 2.15, 3.7, 2.35, WHITE, rounded=True, line="D7E2EC")
        add_box(slide, x, 2.15, 3.7, 0.08, accent)
        add_text(slide, period, x + 0.22, 2.5, 3.2, 0.27, 10, accent, True)
        add_text(slide, title, x + 0.22, 2.94, 3.2, 0.36, 18, NAVY, True)
        add_text(slide, body, x + 0.22, 3.5, 3.2, 0.76, 10, INK)
    add_text(slide, "INDICATEURS À PUBLIER CHAQUE ANNÉE", 0.88, 5.05, 5.3, 0.28, 10, CYAN, True)
    add_text(slide, "• Taux d’accès à l’électricité et personnes estimées sans accès\n• Nombre d’agences par opérateur, état de fonctionnement et temps d’accès\n• Communes disposant d’un guichet fixe, mobile ou d’une permanence\n• Naissances enregistrées, délais et pièces d’identité délivrées, par territoire et par sexe", 0.92, 5.45, 11.0, 1.0, 11, INK)

    slide = new_slide(prs, 10, "09 · Méthode et sources", "Des constats utiles, avec des limites rendues visibles", "Les résultats décrivent les données disponibles ; ils ne démontrent pas à eux seuls de liens de causalité entre service, accès et bien-être.")
    add_text(slide, "MÉTHODE", 0.85, 1.98, 2.0, 0.28, 10, CYAN, True)
    add_text(slide, "• Population : RGPH 2010/2022 ; agrégation en unités comparables pour les changements de limites.\n• Électricité : taux 2018–2021 publiés par groupes ; valeurs > 100 % plafonnées après signalement.\n• Agences : 93 sites géolocalisés ; 89 en service ou à statut inconnu, 4 chantiers écartés des indicateurs.\n• Carte : contours OCHA/HDX 2020 harmonisés ; repère civil/identité réparti selon la population, sans donnée locale observée.\n• Besoin : indice composite réglable, complété d’un test de robustesse à 5 000 pondérations.", 0.9, 2.35, 5.75, 2.1, 10, INK)
    add_text(slide, "SOURCES OUVERTES", 7.0, 1.98, 3.0, 0.28, 10, GOLD, True)
    add_text(slide, "• observationdata-kwwolwb__1_.csv · RGPH 2022\n• observationdata-sapxctg.csv · RGPH 2010\n• observationdata-puncgpd.csv · accès à l’électricité\n• fichiers d’agences CEET et TdE · inventaires géolocalisés\n• observationdata-vrsicxf.csv · état civil\n• observationdata-fsemhj.csv · documents d’identité\n• OCHA/HDX Togo COD-AB · contours préfectoraux 2020 · CC BY-IGO", 7.05, 2.35, 5.3, 2.1, 9, INK)
    add_box(slide, 0.9, 4.85, 11.45, 1.32, PALE, rounded=True)
    add_text(slide, "LIMITES À GARDER EN TÊTE", 1.15, 5.05, 3.0, 0.25, 10, RED, True)
    add_text(slide, "Le fichier livre 116 unités communales (Danyi 1+2 agrégées) contre 117 communes officielles ; les taux d’électricité sont parfois partagés ; les données d’état civil et d’identité ne sont pas territorialisées (leur carte est une allocation indicative) ; les contours 2020 ne sont pas certifiés pour 2022.", 1.15, 5.4, 10.7, 0.56, 10, INK)
    add_text(slide, "Les chiffres détaillés, filtres, exports et fiches territoriales sont accessibles dans le tableau de bord interactif.", 0.92, 6.55, 11.3, 0.26, 10, NAVY, True)

    prs.save(REPORT)


def build_archive():
    include = [
        "app.py", "lib.py", "launch_dashboard.py", "lancer_dashboard.bat",
        "lancer_dashboard.sh", "README.md", "requirements.txt", ".streamlit",
        "assets", "analysis", "data", "scripts", "tests",
    ]
    with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
        for entry in include:
            path = ROOT / entry
            if path.is_dir():
                for file in sorted(path.rglob("*")):
                    if file.is_file() and "__pycache__" not in file.parts:
                        bundle.write(file, file.relative_to(ROOT))
            elif path.is_file():
                bundle.write(path, path.relative_to(ROOT))


if __name__ == "__main__":
    build_report()
    build_archive()
    print(f"PowerPoint : {REPORT}")
    print(f"Archive : {ARCHIVE}")
