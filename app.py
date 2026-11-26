import os

os.environ.setdefault("HOME", "/tmp")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp")

from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import xml.etree.ElementTree as ET

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from kerykeion import (
    AstrologicalSubjectFactory,
    ChartDataFactory,
    CompositeSubjectFactory,
    PlanetaryReturnFactory,
    SecondaryProgressionFactory,
    SolarArcFactory,
    PrimaryDirectionsFactory,
    ZodiacalReleasingFactory,
    ProfectionsFactory,
    FirdariaFactory,
    EclipseFactory,
    EphemerisDataFactory,
    TransitsTimeRangeFactory,
    ReportGenerator,
    to_context,
)

app = FastAPI(title="Astro Raw Data API (Hellenistic + Modern)")

# 28 active points: 10 planets + Mean & True Nodes + Lilith + Chiron + Pholus + 4 asteroids + Fortune/Spirit + Vertex + 4 angles
FULL_POINTS = [
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
    "True_North_Lunar_Node", "True_South_Lunar_Node",
    "Mean_North_Lunar_Node", "Mean_South_Lunar_Node",
    "Mean_Lilith", "Chiron", "Pholus",
    "Ceres", "Pallas", "Juno", "Vesta",
    "Pars_Fortunae", "Pars_Spiritus", "Vertex",
    "Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli",
]

FULL_ASPECTS = [
    {"name": "conjunction", "orb": 10},
    {"name": "opposition", "orb": 10},
    {"name": "trine", "orb": 9},
    {"name": "square", "orb": 8},
    {"name": "sextile", "orb": 6},
]

REL_ASPECTS = [
    {"name": "conjunction", "orb": 7},
    {"name": "opposition", "orb": 7},
    {"name": "trine", "orb": 6},
    {"name": "square", "orb": 6},
    {"name": "sextile", "orb": 4},
]

TRANSIT_ASPECTS = [
    {"name": "conjunction", "orb": 3},
    {"name": "opposition", "orb": 3},
    {"name": "trine", "orb": 3},
    {"name": "square", "orb": 3},
    {"name": "sextile", "orb": 2},
]

HOUSE_ATTRS = [
    "first_house", "second_house", "third_house", "fourth_house",
    "fifth_house", "sixth_house", "seventh_house", "eighth_house",
    "ninth_house", "tenth_house", "eleventh_house", "twelfth_house",
]

AXIS_NAMES = {"Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli"}
CLASSICAL_7 = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")

SIGNS = ["Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis"]
SIGN_FULL = {
    "Ari": "Aries", "Tau": "Taurus", "Gem": "Gemini", "Can": "Cancer",
    "Leo": "Leo", "Vir": "Virgo", "Lib": "Libra", "Sco": "Scorpio",
    "Sag": "Sagittarius", "Cap": "Capricorn", "Aqu": "Aquarius", "Pis": "Pisces",
}
SIGN_ELEMENTS = {
    "Ari": "Fire", "Leo": "Fire", "Sag": "Fire",
    "Tau": "Earth", "Vir": "Earth", "Cap": "Earth",
    "Gem": "Air", "Lib": "Air", "Aqu": "Air",
    "Can": "Water", "Sco": "Water", "Pis": "Water",
}
DOMICILE = {
    "Ari": "Mars", "Tau": "Venus", "Gem": "Mercury", "Can": "Moon",
    "Leo": "Sun", "Vir": "Mercury", "Lib": "Venus", "Sco": "Mars",
    "Sag": "Jupiter", "Cap": "Saturn", "Aqu": "Saturn", "Pis": "Jupiter",
}
EXALTATION = {
    "Ari": ("Sun", 19), "Tau": ("Moon", 3), "Can": ("Jupiter", 15),
    "Vir": ("Mercury", 15), "Lib": ("Saturn", 21), "Cap": ("Mars", 28),
    "Pis": ("Venus", 27),
}
DETRIMENT = {
    "Ari": "Venus", "Tau": "Mars", "Gem": "Jupiter", "Can": "Saturn",
    "Leo": "Saturn", "Vir": "Jupiter", "Lib": "Mars", "Sco": "Venus",
    "Sag": "Mercury", "Cap": "Moon", "Aqu": "Sun", "Pis": "Mercury",
}
FALL = {
    "Ari": "Saturn", "Can": "Mars", "Vir": "Venus", "Lib": "Sun",
    "Sco": "Moon", "Cap": "Jupiter", "Pis": "Mercury",
}
# Dorothean triplicity: (Day, Night, Participating)
TRIPLICITY = {
    "Fire": ("Sun", "Jupiter", "Saturn"),
    "Earth": ("Venus", "Moon", "Mars"),
    "Air": ("Saturn", "Mercury", "Jupiter"),
    "Water": ("Venus", "Mars", "Moon"),
}
EGYPTIAN_TERMS = {
    "Ari": [("Jupiter", 6), ("Venus", 12), ("Mercury", 20), ("Mars", 25), ("Saturn", 30)],
    "Tau": [("Venus", 8), ("Mercury", 14), ("Jupiter", 22), ("Saturn", 27), ("Mars", 30)],
    "Gem": [("Mercury", 6), ("Jupiter", 12), ("Venus", 17), ("Mars", 24), ("Saturn", 30)],
    "Can": [("Mars", 7), ("Venus", 13), ("Mercury", 19), ("Jupiter", 26), ("Saturn", 30)],
    "Leo": [("Jupiter", 6), ("Venus", 11), ("Saturn", 18), ("Mercury", 24), ("Mars", 30)],
    "Vir": [("Mercury", 7), ("Venus", 17), ("Jupiter", 21), ("Mars", 28), ("Saturn", 30)],
    "Lib": [("Saturn", 6), ("Mercury", 14), ("Jupiter", 21), ("Venus", 28), ("Mars", 30)],
    "Sco": [("Mars", 7), ("Venus", 11), ("Mercury", 19), ("Jupiter", 24), ("Saturn", 30)],
    "Sag": [("Jupiter", 12), ("Venus", 17), ("Mercury", 21), ("Saturn", 26), ("Mars", 30)],
    "Cap": [("Mercury", 7), ("Jupiter", 14), ("Venus", 22), ("Saturn", 26), ("Mars", 30)],
    "Aqu": [("Mercury", 7), ("Venus", 13), ("Jupiter", 20), ("Mars", 25), ("Saturn", 30)],
    "Pis": [("Venus", 12), ("Jupiter", 16), ("Mercury", 19), ("Mars", 28), ("Saturn", 30)],
}
CHALDEAN_ORDER = ["Mars", "Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter"]
ZR_YEARS = {
    "Ari": 15, "Tau": 8, "Gem": 20, "Can": 25,
    "Leo": 19, "Vir": 20, "Lib": 8, "Sco": 15,
    "Sag": 12, "Cap": 27, "Aqu": 30, "Pis": 12,
}
ECLIPSE_ASPECT_ANGLES = [
    ("conjunction", 0.0),
    ("sextile", 60.0),
    ("square", 90.0),
    ("trine", 120.0),
    ("opposition", 180.0),
]


def validate_tz(tz: str) -> ZoneInfo:
    if not tz or not tz.strip():
        raise HTTPException(status_code=400, detail="Parameter 'tz' is required (e.g. 'Europe/Warsaw').")
    try:
        return ZoneInfo(tz.strip())
    except ZoneInfoNotFoundError:
        raise HTTPException(status_code=400, detail=f"Invalid IANA timezone '{tz}'. Use e.g. 'Europe/Warsaw'.")


def resolve_target_date(target_date: Optional[str], tz_info: ZoneInfo) -> tuple[str, datetime]:
    if target_date is None:
        now = datetime.now(tz_info)
        return now.strftime("%Y-%m-%d"), datetime(now.year, now.month, now.day)
    try:
        dt = datetime.strptime(target_date, "%Y-%m-%d")
        return target_date, dt
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid target_date '{target_date}' (use YYYY-MM-DD): {e}")


def make_subj(
    name: str, y: int, m: int, d: int, h: int, mn: int,
    lat: float, lng: float, tz: str,
    city: str = "Custom", nation: str = "Custom",
    hsys: str = "P",
):
    validate_tz(tz)
    try:
        return AstrologicalSubjectFactory.from_birth_data(
            name, y, m, d, h, mn,
            city=city,
            nation=nation,
            lng=lng,
            lat=lat,
            tz_str=tz,
            online=False,
            houses_system_identifier=hsys,
            active_points=FULL_POINTS,
            calculate_dignities=True,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to cast chart: {e}")


def sign_and_deg(abs_pos: float) -> tuple[int, str, float]:
    abs_pos %= 360.0
    idx = int(abs_pos // 30.0)
    return idx, SIGNS[idx], abs_pos - idx * 30.0


def get_egyptian_term_lord(sign: str, deg_in_sign: float) -> str:
    for lord, end_deg in EGYPTIAN_TERMS[sign]:
        if deg_in_sign < end_deg:
            return lord
    return EGYPTIAN_TERMS[sign][-1][0]


def get_face_lord(sign_idx: int, deg_in_sign: float) -> str:
    dec = min(2, int(deg_in_sign // 10.0))
    return CHALDEAN_ORDER[(sign_idx * 3 + dec) % 7]


def house_for_deg(deg: float, house_cusps: list[float]) -> int:
    deg = (deg + 1e-6) % 360.0
    for i in range(12):
        c1 = house_cusps[i] % 360.0
        c2 = house_cusps[(i + 1) % 12] % 360.0
        if c1 < c2:
            if c1 <= deg < c2:
                return i + 1
        else:
            if deg >= c1 or deg < c2:
                return i + 1
    return 1


def whole_sign_house(deg: float, asc_deg: float) -> int:
    return ((int((deg % 360.0) // 30.0) - int((asc_deg % 360.0) // 30.0)) % 12) + 1


def whole_sign_cusps(asc_deg: float) -> list[float]:
    asc_sign = int((asc_deg % 360.0) // 30.0)
    return [float(((asc_sign + i) % 12) * 30) for i in range(12)]


def porphyry_cusps(asc_deg: float, mc_deg: float) -> list[float]:
    ic = (mc_deg + 180.0) % 360.0
    dsc = (asc_deg + 180.0) % 360.0
    q1 = (ic - asc_deg) % 360.0
    q2 = (dsc - ic) % 360.0
    c1 = asc_deg % 360.0
    c2 = (asc_deg + q1 / 3.0) % 360.0
    c3 = (asc_deg + 2.0 * q1 / 3.0) % 360.0
    c4 = ic
    c5 = (ic + q2 / 3.0) % 360.0
    c6 = (ic + 2.0 * q2 / 3.0) % 360.0
    return [c1, c2, c3, c4, c5, c6, (c1 + 180) % 360, (c2 + 180) % 360, (c3 + 180) % 360, (c4 + 180) % 360, (c5 + 180) % 360, (c6 + 180) % 360]


def get_placidus_cusps(subj, y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str) -> list[float]:
    if getattr(subj, "houses_system_identifier", "P") == "P":
        return [getattr(subj, a).abs_pos for a in HOUSE_ATTRS]
    p_subj = AstrologicalSubjectFactory.from_birth_data(
        "PlacidusRef", y, m, d, h, mn,
        lng=lng, lat=lat, tz_str=tz, online=False,
        houses_system_identifier="P", active_points=["Ascendant", "Medium_Coeli"],
    )
    return [getattr(p_subj, a).abs_pos for a in HOUSE_ATTRS]


def eval_classical_dignity(planet: str, abs_pos: float, is_diurnal: bool, sun_pos: float, asc_pos: float) -> dict:
    idx, sgn, deg = sign_and_deg(abs_pos)
    elem = SIGN_ELEMENTS[sgn]
    dom = DOMICILE[sgn]
    ex_info = EXALTATION.get(sgn)
    ex = ex_info[0] if ex_info else None
    det = DETRIMENT.get(sgn)
    fl = FALL.get(sgn)
    trip = TRIPLICITY[elem]
    term = get_egyptian_term_lord(sgn, deg)
    face = get_face_lord(idx, deg)

    flags = []
    score = 0
    if planet == dom:
        flags.append("domicile")
        score += 5
    if planet == ex:
        flags.append("exaltation")
        score += 4
    if planet in trip:
        flags.append("triplicity")
        score += 3
    if planet == term:
        flags.append("term")
        score += 2
    if planet == face:
        flags.append("face")
        score += 1
    if planet == det:
        flags.append("detriment")
        score -= 5
    if planet == fl:
        flags.append("fall")
        score -= 4
    if not any(f in flags for f in ("domicile", "exaltation", "triplicity", "term", "face")):
        flags.append("peregrine")

    if planet in ("Sun", "Jupiter", "Saturn"):
        planet_sect = "diurnal"
    elif planet in ("Moon", "Venus", "Mars"):
        planet_sect = "nocturnal"
    else:
        diff_from_sun = (sun_pos - abs_pos) % 360.0
        planet_sect = "diurnal" if (0.0 < diff_from_sun < 180.0) else "nocturnal"

    chart_sect = "diurnal" if is_diurnal else "nocturnal"
    in_sect = (planet_sect == chart_sect)
    above_horizon = 0.0 < ((asc_pos - abs_pos) % 360.0) < 180.0
    in_sect_hemisphere = (above_horizon == is_diurnal)
    masculine_sign = (idx % 2 == 0)
    gender_match = (masculine_sign if planet_sect == "diurnal" else not masculine_sign)
    hayz = bool(in_sect and in_sect_hemisphere and gender_match)

    sect_trip_lord = trip[0] if is_diurnal else trip[1]

    return {
        "dignity": "|".join(flags),
        "dignity_score": str(score),
        "domicile_lord": dom,
        "exaltation_lord": ex or "None",
        "triplicity_lords": f"{trip[0]}/{trip[1]}/{trip[2]}",
        "sect_triplicity_lord": sect_trip_lord,
        "term_lord": term,
        "face_lord": face,
        "in_sect": str(in_sect).lower(),
        "hayz": str(hayz).lower(),
    }


def compute_17_lots(subj, plac_cusps: list[float], por_cusps: list[float]) -> list[dict]:
    is_day = bool(subj.is_diurnal)
    asc = subj.ascendant.abs_pos
    sun = subj.sun.abs_pos
    moon = subj.moon.abs_pos
    mer = subj.mercury.abs_pos
    ven = subj.venus.abs_pos
    mar = subj.mars.abs_pos
    jup = subj.jupiter.abs_pos
    sat = subj.saturn.abs_pos

    fort = (asc + moon - sun) % 360.0 if is_day else (asc + sun - moon) % 360.0
    spir = (asc + sun - moon) % 360.0 if is_day else (asc + moon - sun) % 360.0
    shorter_fs = (spir - fort) % 360.0 if (spir - fort) % 360.0 <= 180.0 else (fort - spir) % 360.0

    raw_lots = [
        ("Fortune", fort, "ASC + Moon - Sun (day) / rev (night)"),
        ("Spirit", spir, "ASC + Sun - Moon (day) / rev (night)"),
        ("Eros", (asc + ven - spir) % 360.0 if is_day else (asc + spir - ven) % 360.0, "ASC + Venus - Spirit (day) / rev (night)"),
        ("Necessity", (asc + fort - mer) % 360.0 if is_day else (asc + mer - fort) % 360.0, "ASC + Fortune - Mercury (day) / rev (night)"),
        ("Courage", (asc + fort - mar) % 360.0 if is_day else (asc + mar - fort) % 360.0, "ASC + Fortune - Mars (day) / rev (night)"),
        ("Victory", (asc + jup - spir) % 360.0 if is_day else (asc + spir - jup) % 360.0, "ASC + Jupiter - Spirit (day) / rev (night)"),
        ("Nemesis", (asc + fort - sat) % 360.0 if is_day else (asc + sat - fort) % 360.0, "ASC + Fortune - Saturn (day) / rev (night)"),
        ("Exaltation", (asc + 19.0 - sun) % 360.0 if is_day else (asc + 33.0 - moon) % 360.0, "ASC + 19°Ari - Sun (day) / ASC + 3°Tau - Moon (night)"),
        ("Basis", (asc + shorter_fs) % 360.0, "ASC + shorter_arc(Fortune, Spirit) (unreversed)"),
        ("Love", (asc + spir - fort) % 360.0 if is_day else (asc + fort - spir) % 360.0, "ASC + Spirit - Fortune (day) / rev (night)"),
        ("Life", (asc + sat - jup) % 360.0, "ASC + Saturn - Jupiter (unreversed)"),
        ("Marriage", (asc + ven - sat) % 360.0, "ASC + Venus - Saturn (unreversed)"),
        ("Mother", (asc + moon - ven) % 360.0 if is_day else (asc + ven - moon) % 360.0, "ASC + Moon - Venus (day) / rev (night)"),
        ("Father", (asc + sat - sun) % 360.0 if is_day else (asc + sun - sat) % 360.0, "ASC + Saturn - Sun (day) / rev (night)"),
        ("Siblings", (asc + jup - sat) % 360.0, "ASC + Jupiter - Saturn (unreversed)"),
        ("Faith", (asc + mer - moon) % 360.0 if is_day else (asc + moon - mer) % 360.0, "ASC + Mercury - Moon (day) / rev (night)"),
        ("Substance", (asc + mer - jup) % 360.0, "ASC + Mercury - Jupiter (Firmicus, unreversed)"),
    ]

    out = []
    for name, val, formula in raw_lots:
        _, sgn, deg = sign_and_deg(val)
        out.append({
            "name": name,
            "sign": SIGN_FULL[sgn],
            "position": f"{deg:.2f}",
            "abs_pos": f"{val:.2f}",
            "placidus_house": str(house_for_deg(val, plac_cusps)),
            "whole_sign_house": str(whole_sign_house(val, asc)),
            "porphyry_house": str(house_for_deg(val, por_cusps)),
            "ruler": DOMICILE[sgn],
            "term_lord": get_egyptian_term_lord(sgn, deg),
            "formula": formula,
        })
    return out


def enrich_chart_element(
    chart_el: ET.Element,
    subj,
    plac_cusps: list[float],
    include_full_traditional: bool = True,
):
    is_day_val = getattr(subj, "is_diurnal", None)
    asc = subj.ascendant.abs_pos
    mc = subj.medium_coeli.abs_pos
    sun_pos = subj.sun.abs_pos
    por_cusps = porphyry_cusps(asc, mc)
    ws_cusps = whole_sign_cusps(asc)

    if is_day_val is not None:
        is_day = bool(is_day_val)
        insert_idx = 0
        for i, child in enumerate(list(chart_el)):
            if child.tag in ("birth_data", "config"):
                insert_idx = i + 1
        sect_el = ET.Element("sect")
        sect_el.text = "day" if is_day else "night"
        diurnal_el = ET.Element("is_diurnal")
        diurnal_el.text = "true" if is_day else "false"
        slight_el = ET.Element("sect_light")
        slight_el.text = "Sun" if is_day else "Moon"
        chart_el.insert(insert_idx, slight_el)
        chart_el.insert(insert_idx, diurnal_el)
        chart_el.insert(insert_idx, sect_el)
    else:
        is_day = True

    for container_name in ("planets", "axes"):
        cont = chart_el.find(container_name)
        if cont is None:
            continue
        for pt in cont.findall("point"):
            pname = pt.get("name", "")
            if "speed" in pt.attrib:
                pt.set("speed_type", "rotation" if pname in AXIS_NAMES else "orbital")
            abs_str = pt.get("abs_pos")
            if abs_str is not None:
                val = float(abs_str)
                pt.set("placidus_house", str(house_for_deg(val, plac_cusps)))
                pt.set("whole_sign_house", str(whole_sign_house(val, asc)))
                pt.set("porphyry_house", str(house_for_deg(val, por_cusps)))
                if include_full_traditional:
                    idx, sgn, deg = sign_and_deg(val)
                    pt.set("term_lord", get_egyptian_term_lord(sgn, deg))
                    pt.set("face_lord", get_face_lord(idx, deg))
                    if pname in CLASSICAL_7 and is_day_val is not None:
                        dig = eval_classical_dignity(pname, val, is_day, sun_pos, asc)
                        for k, v in dig.items():
                            pt.set(k, v)

    if include_full_traditional:
        hs_el = ET.Element("house_systems")
        for sys_name, cusps in (("Placidus", plac_cusps), ("WholeSign", ws_cusps), ("Porphyry", por_cusps)):
            sys_node = ET.SubElement(hs_el, "system", name=sys_name)
            for h_idx, c_val in enumerate(cusps, 1):
                _, sgn, deg = sign_and_deg(c_val)
                ET.SubElement(
                    sys_node, "cusp",
                    house=str(h_idx), sign=SIGN_FULL[sgn],
                    position=f"{deg:.2f}", abs_pos=f"{c_val:.2f}",
                    ruler=DOMICILE[sgn],
                )
        chart_el.append(hs_el)

        if is_day_val is not None:
            lots_list = compute_17_lots(subj, plac_cusps, por_cusps)
            lots_el = ET.Element("lots", count=str(len(lots_list)))
            for item in lots_list:
                ET.SubElement(lots_el, "lot", **item)
            chart_el.append(lots_el)


def enrich_xml(
    xml_str: str,
    subjects_with_cusps: list[tuple],
    include_full_traditional: bool = True,
) -> str:
    root = ET.fromstring(xml_str)
    if root.tag == "chart":
        subj, plac = subjects_with_cusps[0]
        enrich_chart_element(root, subj, plac, include_full_traditional=include_full_traditional)
    else:
        charts = root.findall("chart")
        for idx, chart_el in enumerate(charts):
            if idx < len(subjects_with_cusps):
                subj, plac = subjects_with_cusps[idx]
                enrich_chart_element(chart_el, subj, plac, include_full_traditional=include_full_traditional)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode")


def format_any_aspects(aspects, title: str = "ASPECTS") -> str:
    if not aspects:
        return f"=== {title} ===\nNone"
    lines = [f"=== {title} ==="]
    for a in aspects:
        p1 = getattr(a, "p1_name", None) or getattr(a, "progressed_point", None) or getattr(a, "directed_point", "?")
        p2 = getattr(a, "p2_name", None) or getattr(a, "natal_point", "?")
        asp = getattr(a, "aspect", "?")
        orb = getattr(a, "orbit", None)
        if orb is None:
            orb = getattr(a, "orb", 0.0)
        mv = getattr(a, "aspect_movement", "")
        mv_s = f", {mv}" if mv else ""
        lines.append(f"{p1} {asp} {p2} (orb {float(orb):.2f}°{mv_s})")
    return "\n".join(lines)


def zr_valens_360(start_sign: str, lot_deg: float, birth_dt: datetime, target_dt: datetime, fortune_sign: str) -> str:
    start_idx = SIGNS.index(start_sign)
    fort_idx = SIGNS.index(fortune_sign)
    target_d = max(0.0, (target_dt - birth_dt).total_seconds() / 86400.0)
    limit_d = max(110.0 * 360.0, target_d + 3600.0)

    l1s = []
    cur_days = 0.0
    idx = start_idx
    while cur_days < limit_d:
        sgn = SIGNS[idx % 12]
        yrs = ZR_YEARS[sgn]
        dur_days = yrs * 360.0
        s_dt = birth_dt + timedelta(days=cur_days)
        e_dt = birth_dt + timedelta(days=cur_days + dur_days)
        ang = ((idx % 12) - fort_idx) % 12 + 1
        l1s.append({
            "level": 1, "sign": sgn, "years": yrs,
            "start": s_dt.strftime("%Y-%m-%d"), "end": e_dt.strftime("%Y-%m-%d"),
            "start_d": cur_days, "end_d": cur_days + dur_days,
            "is_peak": ang in (1, 4, 7, 10), "is_lb": False,
        })
        cur_days += dur_days
        idx += 1

    def build_sub(p_start_d: float, p_end_d: float, p_sign: str, level: int):
        unit_days = 360.0 / (12 ** (level - 1))
        p_idx = SIGNS.index(p_sign)
        subs = []
        d = p_start_d
        cur_i = p_idx
        lb_used = False
        steps = 0
        while d < p_end_d - 1e-9:
            if steps == 12 and not lb_used:
                cur_i = (p_idx + 6) % 12
                lb_used = True
                is_lb = True
            else:
                is_lb = False
            sgn = SIGNS[cur_i % 12]
            dur = min(ZR_YEARS[sgn] * unit_days, p_end_d - d)
            s_dt = birth_dt + timedelta(days=d)
            e_dt = birth_dt + timedelta(days=d + dur)
            ang = ((cur_i % 12) - fort_idx) % 12 + 1
            subs.append({
                "level": level, "sign": sgn,
                "start": s_dt.strftime("%Y-%m-%d"), "end": e_dt.strftime("%Y-%m-%d"),
                "start_d": d, "end_d": d + dur,
                "is_peak": ang in (1, 4, 7, 10), "is_lb": is_lb,
            })
            d += dur
            cur_i += 1
            steps += 1
        return subs

    a1 = next(x for x in l1s if x["start_d"] <= target_d < x["end_d"])
    l2s = build_sub(a1["start_d"], a1["end_d"], a1["sign"], 2)
    a2 = next(x for x in l2s if x["start_d"] <= target_d < x["end_d"])
    l3s = build_sub(a2["start_d"], a2["end_d"], a2["sign"], 3)
    a3 = next(x for x in l3s if x["start_d"] <= target_d < x["end_d"])
    l4s = build_sub(a3["start_d"], a3["end_d"], a3["sign"], 4)
    a4 = next(x for x in l4s if x["start_d"] <= target_d < x["end_d"])

    def tag(p):
        t = f"{p['sign']} ({p['start']}..{p['end']})"
        if p["is_peak"]:
            t += " [PEAK]"
        if p["is_lb"]:
            t += " [LB]"
        return t

    lines = [
        f"Start: {SIGN_FULL[start_sign]} {lot_deg % 30.0:.2f}° (abs {lot_deg:.2f}°) | convention=360-day year, Cap=27y, LB after 211 units (once per level)",
        "Active chain: " + " -> ".join(f"L{p['level']} {tag(p)}" for p in (a1, a2, a3, a4)),
        "L1 periods: " + ", ".join(f"{x['sign']}({x['years']}y:{x['start']}..{x['end']})" for x in l1s[:7]),
        "L2 in active L1: " + ", ".join(tag(x) for x in l2s),
        "L3 in active L2: " + ", ".join(tag(x) for x in l3s),
    ]
    return "\n".join(lines)


def run_profections(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: str) -> str:
    ws_subj = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, hsys="W")
    prof = ProfectionsFactory.from_subject(ws_subj, target_date=target_date)
    try:
        rep = ReportGenerator(prof).generate_report()
    except Exception:
        rep = prof.model_dump_json(indent=2)
    cur = getattr(prof, "current", None)
    hdr = f"Target date: {target_date} | House system: Whole Sign (W)"
    if cur is not None:
        hdr += f" | Age={cur.age}, House={cur.house}, Sign={getattr(cur, 'sign', '-')}, Lord={cur.lord}"
    return hdr + "\n" + rep


def run_firdaria(natal_s, target_date: str) -> str:
    fird = FirdariaFactory.from_subject(natal_s, target_date=target_date)
    try:
        rep = ReportGenerator(fird).generate_report()
    except Exception:
        rep = fird.model_dump_json(indent=2)
    return f"Target date: {target_date} | Sect: {'day' if natal_s.is_diurnal else 'night'}\n" + rep


def run_zr(natal_s, y: int, m: int, d: int, target_dt: datetime, target_date: str, lot: str = "both") -> str:
    birth_dt = datetime(y, m, d)
    fort_pos = natal_s.pars_fortunae.abs_pos
    spir_pos = natal_s.pars_spiritus.abs_pos
    _, fort_sgn, _ = sign_and_deg(fort_pos)
    _, spir_sgn, _ = sign_and_deg(spir_pos)

    sections = []
    lots_to_run = ("fortune", "spirit") if lot == "both" else (lot.lower(),)
    for l_name in lots_to_run:
        if l_name not in ("fortune", "spirit"):
            raise HTTPException(status_code=400, detail="Parameter 'lot' must be 'fortune', 'spirit', or 'both'.")
        s_sgn = fort_sgn if l_name == "fortune" else spir_sgn
        s_deg = fort_pos if l_name == "fortune" else spir_pos
        sections.append(f"--- VALENS 360-DAY ZR ({l_name.upper()}) ---")
        sections.append(zr_valens_360(s_sgn, s_deg, birth_dt, target_dt, fort_sgn))
        try:
            kzr = ZodiacalReleasingFactory.from_subject(natal_s, lot=l_name, levels=3, target_date=target_date)
            path = " -> ".join(
                f"L{p.level} {p.sign} ({p.start}..{p.end})"
                + (" [PEAK]" if p.is_angular else "")
                + (" [LB]" if p.is_loosing_the_bond else "")
                for p in kzr.current_path
            )
            sections.append(f"--- KERYKEION NATIVE ZR ({l_name.upper()}) ---\nCurrent L1-L3: {path}")
        except Exception as e:
            sections.append(f"--- KERYKEION NATIVE ZR ({l_name.upper()}) ERROR: {e} ---")
    return "\n\n".join(sections)


def run_progressions(natal_s, target_date: str) -> str:
    iso_utc = f"{target_date}T12:00:00Z"
    sp = SecondaryProgressionFactory.compute_full(natal_s, target_iso_utc_datetime=iso_utc)
    prog_s = sp.progressed_subject
    plac = [getattr(prog_s, a).abs_pos for a in HOUSE_ATTRS]
    xml_out = enrich_xml(to_context(prog_s), [(prog_s, plac)], include_full_traditional=False)
    asp_txt = format_any_aspects(sp.progressed_to_natal_aspects, "PROGRESSED-TO-NATAL ASPECTS")
    ing = [f"{p.name}: {p.natal_sign} -> {p.progressed_sign}" for p in getattr(sp, "progressed_points", []) if getattr(p, "sign_changed", False)]
    ing_txt = "Sign changes: " + (", ".join(ing) if ing else "None")
    return xml_out + "\n\n" + ing_txt + "\n\n" + asp_txt


def run_solar_arc(natal_s, target_date: str) -> str:
    iso_utc = f"{target_date}T12:00:00Z"
    sa = SolarArcFactory.compute(natal_s, target_iso_utc_datetime=iso_utc)
    lines = [f"Target date: {target_date} | Solar Arc: {sa.solar_arc:.4f}°"]
    for dp in sa.directed_points:
        sc = " [SIGN CHANGE]" if dp.sign_changed else ""
        lines.append(f"  {dp.name}: {dp.natal_sign} -> {dp.directed_sign} {dp.directed_position:.2f}° (abs {dp.directed_abs_pos:.2f}°){sc}")
    lines.append("")
    lines.append(format_any_aspects(sa.directed_to_natal_aspects, "DIRECTED-TO-NATAL ASPECTS"))
    return "\n".join(lines)


def run_directions(natal_s, approx_age: float, rate_key: str = "ptolemy", include_converse: bool = True) -> str:
    if rate_key not in ("ptolemy", "naibod"):
        raise HTTPException(status_code=400, detail="rate_key must be 'ptolemy' or 'naibod'.")
    pds = PrimaryDirectionsFactory.compute(
        natal_s, max_years=max(60.0, approx_age + 10.0), rate_key=rate_key
    )
    direct = [x for x in pds if not x.is_converse and (approx_age - 3.0) <= x.direction_years <= (approx_age + 5.0)]
    converse = [x for x in pds if x.is_converse and (approx_age - 3.0) <= x.direction_years <= (approx_age + 5.0)]
    lines = [f"Method: Placidus Semi-Arc | rate_key={rate_key} | window around age {approx_age:.1f} (-3y..+5y)"]
    lines.append("-- DIRECT --")
    lines.extend(f"  age {x.direction_years:.2f}y (arc {x.arc:.2f}°): {x.promissor} {x.aspect} {x.significator}" for x in direct[:40])
    if len(direct) == 0:
        lines.append("  None in window")
    if include_converse:
        lines.append("-- CONVERSE (complement arc approximation) --")
        lines.extend(f"  age {x.direction_years:.2f}y (arc {x.arc:.2f}°): {x.promissor} {x.aspect} {x.significator}" for x in converse[:40])
        if len(converse) == 0:
            lines.append("  None in window")
    return "\n".join(lines)


@app.get("/", response_class=PlainTextResponse)
def health():
    return "OK"


@app.get("/natal", response_class=PlainTextResponse)
def natal(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    city: str = "Custom", nation: str = "Custom", hsys: str = "P",
):
    subj = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city=city, nation=nation, hsys=hsys)
    plac_cusps = get_placidus_cusps(subj, y, m, d, h, mn, lat, lng, tz)
    chart = ChartDataFactory.create_natal_chart_data(
        subj, active_points=FULL_POINTS, active_aspects=FULL_ASPECTS
    )
    return enrich_xml(to_context(chart), [(subj, plac_cusps)], include_full_traditional=True)


@app.get("/transit", response_class=PlainTextResponse)
def transit(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    ty: Optional[int] = None, tm: Optional[int] = None, td: Optional[int] = None,
    th: Optional[int] = None, tmn: Optional[int] = None,
    city: str = "Custom", nation: str = "Custom",
):
    tz_info = validate_tz(tz)
    now = datetime.now(tz_info)
    ty = ty if ty is not None else now.year
    tm = tm if tm is not None else now.month
    td = td if td is not None else now.day
    th = th if th is not None else now.hour
    tmn = tmn if tmn is not None else now.minute

    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city=city, nation=nation)
    trans_s = make_subj("Transit", ty, tm, td, th, tmn, lat, lng, tz, city=city, nation=nation)
    plac_n = [getattr(natal_s, a).abs_pos for a in HOUSE_ATTRS]
    plac_t = [getattr(trans_s, a).abs_pos for a in HOUSE_ATTRS]

    chart = ChartDataFactory.create_transit_chart_data(
        natal_s, trans_s, active_points=FULL_POINTS, active_aspects=TRANSIT_ASPECTS
    )
    return enrich_xml(to_context(chart), [(natal_s, plac_n), (trans_s, plac_t)], include_full_traditional=False)


@app.get("/transit-range", response_class=PlainTextResponse)
def transit_range(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    sy: int, sm: int, sd: int, ey: int, em: int, ed: int,
):
    validate_tz(tz)
    try:
        start_dt = datetime(sy, sm, sd)
        end_dt = datetime(ey, em, ed)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    span_days = (end_dt - start_dt).days
    if span_days < 0 or span_days > 366:
        raise HTTPException(status_code=400, detail="Range must be between 0 and 366 days.")

    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    step_type = "hours" if span_days <= 45 else "days"
    step = 6 if span_days <= 45 else 1

    ephem = EphemerisDataFactory(
        start_datetime=start_dt, end_datetime=end_dt,
        step_type=step_type, step=step,
        lat=lat, lng=lng, tz_str=tz, active_points=FULL_POINTS,
    )
    pts = ephem.get_ephemeris_data_as_astrological_subjects()
    factory = TransitsTimeRangeFactory(
        natal_s, pts, active_points=FULL_POINTS, active_aspects=TRANSIT_ASPECTS
    )
    res = factory.get_transit_events(refine_exact_moments=True)

    lines = [f"=== EXACT TRANSIT EVENTS ({sy:04d}-{sm:02d}-{sd:02d} .. {ey:04d}-{em:02d}-{ed:02d}, tz={tz}) ==="]
    for ev in res.events:
        lines.append(
            f"{ev.p1_name} {ev.aspect} {ev.p2_name} | exact={ev.exact_moment} | "
            f"min_orb={ev.min_orb:.3f}° | window={ev.applying_start}..{ev.separating_end}"
        )
    return "\n".join(lines) if len(lines) > 1 else "No transit events in range."


@app.get("/timing/profections", response_class=PlainTextResponse)
def timing_profections(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None,
):
    tz_info = validate_tz(tz)
    t_str, _ = resolve_target_date(target_date, tz_info)
    return run_profections(y, m, d, h, mn, lat, lng, tz, t_str)


@app.get("/timing/firdaria", response_class=PlainTextResponse)
def timing_firdaria(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None,
):
    tz_info = validate_tz(tz)
    t_str, _ = resolve_target_date(target_date, tz_info)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    return run_firdaria(natal_s, t_str)


@app.get("/timing/zr", response_class=PlainTextResponse)
def timing_zr(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None, lot: str = "both",
):
    tz_info = validate_tz(tz)
    t_str, t_dt = resolve_target_date(target_date, tz_info)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    return run_zr(natal_s, y, m, d, t_dt, t_str, lot=lot)


@app.get("/timing/progressions", response_class=PlainTextResponse)
def timing_progressions(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None,
):
    tz_info = validate_tz(tz)
    t_str, _ = resolve_target_date(target_date, tz_info)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    return run_progressions(natal_s, t_str)


@app.get("/timing/solar-arc", response_class=PlainTextResponse)
def timing_solar_arc(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None,
):
    tz_info = validate_tz(tz)
    t_str, _ = resolve_target_date(target_date, tz_info)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    return run_solar_arc(natal_s, t_str)


@app.get("/timing/directions", response_class=PlainTextResponse)
def timing_directions(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None, rate_key: str = "ptolemy", include_converse: bool = True,
):
    tz_info = validate_tz(tz)
    _, t_dt = resolve_target_date(target_date, tz_info)
    approx_age = max(0.0, (t_dt - datetime(y, m, d)).days / 365.2425)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    return run_directions(natal_s, approx_age, rate_key=rate_key, include_converse=include_converse)


@app.get("/timing", response_class=PlainTextResponse)
def timing(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None,
):
    tz_info = validate_tz(tz)
    t_str, t_dt = resolve_target_date(target_date, tz_info)
    approx_age = max(0.0, (t_dt - datetime(y, m, d)).days / 365.2425)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)

    blocks = []
    for title, fn in [
        ("ANNUAL PROFECTIONS (WHOLE SIGN)", lambda: run_profections(y, m, d, h, mn, lat, lng, tz, t_str)),
        ("FIRDARIA", lambda: run_firdaria(natal_s, t_str)),
        ("ZODIACAL RELEASING", lambda: run_zr(natal_s, y, m, d, t_dt, t_str, lot="both")),
        ("SECONDARY PROGRESSIONS", lambda: run_progressions(natal_s, t_str)),
        ("SOLAR ARC", lambda: run_solar_arc(natal_s, t_str)),
        ("PRIMARY DIRECTIONS", lambda: run_directions(natal_s, approx_age)),
    ]:
        try:
            blocks.append(f"=== {title} ===\n" + fn())
        except Exception as e:
            blocks.append(f"=== {title} ===\n[ERROR: {type(e).__name__}: {e}]")
    return "\n\n".join(blocks)


@app.get("/return", response_class=PlainTextResponse)
def planetary_return(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    ry: int, rm: int, rd: int, rtype: str = "Solar",
    city: str = "Custom", nation: str = "Custom", hsys: str = "P",
):
    validate_tz(tz)
    rtype_clean = rtype.strip().capitalize()
    if rtype_clean not in ("Solar", "Lunar"):
        raise HTTPException(status_code=400, detail="rtype must be 'Solar' or 'Lunar'.")

    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city=city, nation=nation, hsys=hsys)
    rf = PlanetaryReturnFactory(
        natal_s, city=city, nation=nation, lng=lng, lat=lat, tz_str=tz,
        online=False, calculate_dignities=True,
    )
    ret_s = rf.next_return_from_date(ry, rm, rd, return_type=rtype_clean)
    ret_s.city = city
    ret_s.nation = nation

    plac_n = get_placidus_cusps(natal_s, y, m, d, h, mn, lat, lng, tz)
    plac_r = [getattr(ret_s, a).abs_pos for a in HOUSE_ATTRS]
    chart = ChartDataFactory.create_return_chart_data(
        natal_subject=natal_s,
        return_subject=ret_s,
        include_house_comparison=True,
        active_points=FULL_POINTS,
        active_aspects=REL_ASPECTS,
    )
    return enrich_xml(to_context(chart), [(natal_s, plac_n), (ret_s, plac_r)], include_full_traditional=False)


@app.get("/relationship", response_class=PlainTextResponse)
def relationship(
    y1: int, m1: int, d1: int, h1: int, mn1: int, lat1: float, lng1: float, tz1: str,
    y2: int, m2: int, d2: int, h2: int, mn2: int, lat2: float, lng2: float, tz2: str,
    city1: str = "PersonA", city2: str = "PersonB",
):
    validate_tz(tz1)
    validate_tz(tz2)
    a = make_subj("PersonA", y1, m1, d1, h1, mn1, lat1, lng1, tz1, city=city1)
    b = make_subj("PersonB", y2, m2, d2, h2, mn2, lat2, lng2, tz2, city=city2)
    plac_a = [getattr(a, attr).abs_pos for attr in HOUSE_ATTRS]
    plac_b = [getattr(b, attr).abs_pos for attr in HOUSE_ATTRS]

    syn = ChartDataFactory.create_synastry_chart_data(
        a, b, active_points=FULL_POINTS, active_aspects=REL_ASPECTS
    )
    comp_f = CompositeSubjectFactory(a, b, house_anchor="auto")
    mid_s = comp_f.get_midpoint_composite_subject_model()
    dav_s = comp_f.get_davison_composite_subject_model()
    plac_m = [getattr(mid_s, attr).abs_pos for attr in HOUSE_ATTRS]
    plac_d = [getattr(dav_s, attr).abs_pos for attr in HOUSE_ATTRS]

    mid = ChartDataFactory.create_composite_chart_data(
        mid_s, active_points=FULL_POINTS, active_aspects=REL_ASPECTS
    )
    dav = ChartDataFactory.create_composite_chart_data(
        dav_s, active_points=FULL_POINTS, active_aspects=REL_ASPECTS
    )

    return (
        "=== SYNASTRY ===\n"
        + enrich_xml(to_context(syn), [(a, plac_a), (b, plac_b)], include_full_traditional=False)
        + "\n\n=== MIDPOINT COMPOSITE ===\n"
        + enrich_xml(to_context(mid), [(mid_s, plac_m)], include_full_traditional=False)
        + "\n\n=== DAVISON ===\n"
        + enrich_xml(to_context(dav), [(dav_s, plac_d)], include_full_traditional=False)
    )


@app.get("/eclipses", response_class=PlainTextResponse)
def eclipses(
    start_year: int = 2026,
    count: int = 6,
    orb: float = 3.0,
    y: Optional[int] = None,
    m: Optional[int] = None,
    d: Optional[int] = None,
    h: Optional[int] = None,
    mn: Optional[int] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    tz: Optional[str] = None,
):
    res = EclipseFactory.search_global(start_year=start_year, count=count)
    if all(v is None for v in (y, m, d, h, mn, lat, lng, tz)):
        return res.model_dump_json(indent=2)
    if any(v is None for v in (y, m, d, h, mn, lat, lng, tz)):
        raise HTTPException(
            status_code=400,
            detail="When computing natal eclipses, all of y, m, d, h, mn, lat, lng, tz are required (no default tz).",
        )

    validate_tz(tz)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    plac_cusps = [getattr(natal_s, attr).abs_pos for attr in HOUSE_ATTRS]
    asc = natal_s.ascendant.abs_pos
    por_cusps = porphyry_cusps(asc, natal_s.medium_coeli.abs_pos)

    events = []
    for e in res.solar_eclipses:
        events.append(("Solar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros))
    for e in res.lunar_eclipses:
        events.append(("Lunar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros))
    events.sort(key=lambda x: x[2])

    lines = [
        f"=== ECLIPSES IN NATAL CHART (orb <= {orb:.2f}°) ===",
        "(Note: for Lunar eclipses, listed degree & aspects are from eclipsed Moon; Sun is 180° opposite)",
    ]
    for kind, etype, dt, sgn, deg, lon, saros in events:
        hp = house_for_deg(lon, plac_cusps)
        hw = whole_sign_house(lon, asc)
        ho = house_for_deg(lon, por_cusps)
        if kind == "Lunar":
            opp = (lon + 180.0) % 360.0
            h_info = (
                f"Moon[P:{hp}/WS:{hw}/O:{ho}] / "
                f"Sun[P:{house_for_deg(opp, plac_cusps)}/WS:{whole_sign_house(opp, asc)}/O:{house_for_deg(opp, por_cusps)}]"
            )
        else:
            h_info = f"House[P:{hp}/WS:{hw}/O:{ho}]"
        lines.append(f"{dt} | {kind} ({etype}) | {sgn} {deg:.2f}° (abs {lon:.2f}°) | Saros {saros} | {h_info}")
        hits = []
        for pt in FULL_POINTS:
            obj = getattr(natal_s, pt.lower(), None)
            if obj is None:
                continue
            pdeg = getattr(obj, "abs_pos", None)
            if pdeg is None:
                continue
            diff = abs((lon - pdeg + 180.0) % 360.0 - 180.0)
            for aname, angle in ECLIPSE_ASPECT_ANGLES:
                d_orb = abs(diff - angle)
                if d_orb <= orb:
                    hits.append((d_orb, aname, obj.name))
        hits.sort(key=lambda x: x[0])
        if hits:
            for d_orb, aname, pname in hits:
                lines.append(f"  - {aname} {pname} (orb {d_orb:.2f}°)")
        else:
            lines.append("  - No natal aspects within orb")
    return "\n".join(lines)
