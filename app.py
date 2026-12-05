import os

os.environ.setdefault("HOME", "/tmp")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp")

from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import xml.etree.ElementTree as ET

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from kerykeion import (
    AstrologicalSubjectFactory, ChartDataFactory, CompositeSubjectFactory,
    PlanetaryReturnFactory, SecondaryProgressionFactory, SolarArcFactory,
    PrimaryDirectionsFactory, ZodiacalReleasingFactory, ProfectionsFactory,
    FirdariaFactory, EclipseFactory, EphemerisDataFactory,
    TransitsTimeRangeFactory, ReportGenerator, to_context,
)

app = FastAPI(title="Astro Raw Data API (Hellenistic + Modern)")

TROPICAL_YEAR_DAYS = 365.2422
FIRDARIA_JULIAN_YEAR_DAYS = 365.25

BASE_PLANETS = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
MINOR_AND_LOTS = ["Chiron", "Pholus", "Ceres", "Pallas", "Juno", "Vesta", "Pars_Fortunae", "Pars_Spiritus", "Vertex"]
ALL_4_AXES = ["Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli"]
PRIMARY_AXES = ["Ascendant", "Medium_Coeli"]

AXIS_NAMES = {"Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli"}
SECONDARY_AXIS_NAMES = {"Descendant", "Imum_Coeli"}
TRANSIT_DROP_NAMES = {"Vertex", "Anti_Vertex", "Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli", "Pars_Fortunae", "Pars_Spiritus"}
TRUE_NODE_NAMES = {"True_North_Lunar_Node", "True_South_Lunar_Node"}
MEAN_NODE_NAMES = {"Mean_North_Lunar_Node", "Mean_South_Lunar_Node"}
SOUTH_NODE_NAMES = {"True_South_Lunar_Node", "Mean_South_Lunar_Node"}
CLASSICAL_7 = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")

FULL_ASPECTS = [
    {"name": "conjunction", "orb": 10}, {"name": "opposition", "orb": 10},
    {"name": "trine", "orb": 9}, {"name": "square", "orb": 8}, {"name": "sextile", "orb": 6},
]
REL_ASPECTS = [
    {"name": "conjunction", "orb": 7}, {"name": "opposition", "orb": 7},
    {"name": "trine", "orb": 6}, {"name": "square", "orb": 6}, {"name": "sextile", "orb": 4},
]
TRANSIT_ASPECTS = [
    {"name": "conjunction", "orb": 3}, {"name": "opposition", "orb": 3},
    {"name": "trine", "orb": 3}, {"name": "square", "orb": 3}, {"name": "sextile", "orb": 2},
]

HOUSE_ATTRS = [
    "first_house", "second_house", "third_house", "fourth_house",
    "fifth_house", "sixth_house", "seventh_house", "eighth_house",
    "ninth_house", "tenth_house", "eleventh_house", "twelfth_house",
]
HOUSE_NAMES = {
    1: "First_House", 2: "Second_House", 3: "Third_House", 4: "Fourth_House",
    5: "Fifth_House", 6: "Sixth_House", 7: "Seventh_House", 8: "Eighth_House",
    9: "Ninth_House", 10: "Tenth_House", 11: "Eleventh_House", 12: "Twelfth_House",
}
HOUSE_NAME_TO_NUM = {v.lower(): k for k, v in HOUSE_NAMES.items()}
HOUSE_NAME_TO_NUM.update({v.replace("_", " ").lower(): k for k, v in HOUSE_NAMES.items()})

HSYS_LABEL = {
    "P": "Placidus", "W": "Whole Sign", "O": "Porphyry", "R": "Regiomontanus",
    "C": "Campanus", "E": "Equal", "A": "Equal (Asc)", "V": "Vehlow", "B": "Alcabitius", "M": "Morinus",
}

SIGNS = ["Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis"]
SIGN_PREFIX_TO_IDX = {s.lower(): i for i, s in enumerate(SIGNS)}
ANGULAR_OFFSETS = (0, 3, 6, 9)

SIGN_FULL = {
    "Ari": "Aries", "Tau": "Taurus", "Gem": "Gemini", "Can": "Cancer",
    "Leo": "Leo", "Vir": "Virgo", "Lib": "Libra", "Sco": "Scorpio",
    "Sag": "Sagittarius", "Cap": "Capricorn", "Aqu": "Aquarius", "Pis": "Pisces",
}
SIGN_ELEMENTS = {
    "Ari": "Fire", "Leo": "Fire", "Sag": "Fire", "Tau": "Earth", "Vir": "Earth", "Cap": "Earth",
    "Gem": "Air", "Lib": "Air", "Aqu": "Air", "Can": "Water", "Sco": "Water", "Pis": "Water",
}
DOMICILE = {
    "Ari": "Mars", "Tau": "Venus", "Gem": "Mercury", "Can": "Moon",
    "Leo": "Sun", "Vir": "Mercury", "Lib": "Venus", "Sco": "Mars",
    "Sag": "Jupiter", "Cap": "Saturn", "Aqu": "Saturn", "Pis": "Jupiter",
}
EXALTATION = {
    "Ari": ("Sun", 19), "Tau": ("Moon", 3), "Can": ("Jupiter", 15),
    "Vir": ("Mercury", 15), "Lib": ("Saturn", 21), "Cap": ("Mars", 28), "Pis": ("Venus", 27),
}
DETRIMENT = {
    "Ari": "Venus", "Tau": "Mars", "Gem": "Jupiter", "Can": "Saturn",
    "Leo": "Saturn", "Vir": "Jupiter", "Lib": "Mars", "Sco": "Venus",
    "Sag": "Mercury", "Cap": "Moon", "Aqu": "Sun", "Pis": "Mercury",
}
FALL = {"Ari": "Saturn", "Can": "Mars", "Vir": "Venus", "Lib": "Sun", "Sco": "Moon", "Cap": "Jupiter", "Pis": "Mercury"}
TRIPLICITY = {
    "Fire": ("Sun", "Jupiter", "Saturn"), "Earth": ("Venus", "Moon", "Mars"),
    "Air": ("Saturn", "Mercury", "Jupiter"), "Water": ("Venus", "Mars", "Moon"),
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
    "Ari": 15, "Tau": 8, "Gem": 20, "Can": 25, "Leo": 19, "Vir": 20,
    "Lib": 8, "Sco": 15, "Sag": 12, "Cap": 27, "Aqu": 30, "Pis": 12,
}
assert len(ZR_YEARS) == 12
assert sum(ZR_YEARS.values()) == 211, "ZR cycle must sum to 211"
assert ZR_YEARS["Cap"] == 27, "Capricorn must be 27, not 30"

ECLIPSE_ASPECT_ANGLES = [("conjunction", 0.0), ("sextile", 60.0), ("square", 90.0), ("trine", 120.0), ("opposition", 180.0)]


def canon_point_name(raw: str) -> str:
    s = (raw or "").strip()
    for prefix in ("Natal_", "Transit_", "Return_", "PersonA_", "PersonB_", "First_", "Second_", "Natal ", "Transit ", "Return ", "First ", "Second "):
        if s.startswith(prefix):
            s = s[len(prefix):].strip()
    s_norm = s.replace(" ", "_")
    alias = {
        "Asc": "Ascendant", "ASC": "Ascendant", "Ascendant": "Ascendant",
        "Desc": "Descendant", "DSC": "Descendant", "Dsc": "Descendant", "Descendant": "Descendant",
        "MC": "Medium_Coeli", "Mc": "Medium_Coeli", "Medium_Coeli": "Medium_Coeli",
        "IC": "Imum_Coeli", "Ic": "Imum_Coeli", "Imum_Coeli": "Imum_Coeli",
    }
    return alias.get(s_norm, s_norm)


def hsys_label(code: Optional[str]) -> str:
    c = (code or "P").strip().upper()
    return HSYS_LABEL.get(c, c)


def hsys_slug(code: Optional[str]) -> str:
    return hsys_label(code).lower().replace(" ", "_")


def validate_node_mode(node: str) -> str:
    n = (node or "true").strip().lower()
    if n not in ("true", "mean", "both"):
        raise HTTPException(status_code=400, detail="Parameter 'node' must be 'true', 'mean', or 'both'.")
    return n


def validate_lilith_mode(lilith: str) -> str:
    l = (lilith or "true").strip().lower()
    if l not in ("true", "mean", "both"):
        raise HTTPException(status_code=400, detail="Parameter 'lilith' must be 'true', 'mean', or 'both'.")
    return l


def validate_axis_mode(axis_aspects: str) -> str:
    a = (axis_aspects or "primary").strip().lower()
    if a not in ("primary", "all"):
        raise HTTPException(status_code=400, detail="Parameter 'axis_aspects' must be 'primary' or 'all'.")
    return a


def validate_tz(tz: str) -> ZoneInfo:
    if not tz or not tz.strip():
        raise HTTPException(status_code=400, detail="Parameter 'tz' is required (e.g. 'Europe/Warsaw').")
    try:
        return ZoneInfo(tz.strip())
    except ZoneInfoNotFoundError:
        raise HTTPException(status_code=400, detail=f"Invalid IANA timezone '{tz}'. Use e.g. 'Europe/Warsaw'.")


def resolve_target_datetime(target_date: Optional[str], target_time: Optional[str], tz_info: ZoneInfo) -> tuple[str, datetime]:
    if target_date is None:
        now = datetime.now(tz_info)
        d_str = now.strftime("%Y-%m-%d")
        base_dt = datetime(now.year, now.month, now.day, now.hour, now.minute)
    else:
        try:
            d_parsed = datetime.strptime(target_date, "%Y-%m-%d")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid target_date '{target_date}' (use YYYY-MM-DD): {e}")
        d_str = target_date
        base_dt = datetime(d_parsed.year, d_parsed.month, d_parsed.day, 12, 0)

    if target_time is not None:
        try:
            t_parsed = datetime.strptime(target_time.strip(), "%H:%M")
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid target_time '{target_time}' (use HH:MM): {e}")
        base_dt = base_dt.replace(hour=t_parsed.hour, minute=t_parsed.minute)
    return d_str, base_dt


def get_effective_points(node: str = "true", lilith: str = "true", south_nodes: bool = False, axis_aspects: str = "primary", for_aspects: bool = False) -> list[str]:
    pts = list(BASE_PLANETS)
    if lilith in ("true", "both"):
        pts.append("True_Lilith")
    if lilith in ("mean", "both"):
        pts.append("Mean_Lilith")
    pts.extend(MINOR_AND_LOTS)
    if node in ("true", "both"):
        pts.append("True_North_Lunar_Node")
        if south_nodes:
            pts.append("True_South_Lunar_Node")
    if node in ("mean", "both"):
        pts.append("Mean_North_Lunar_Node")
        if south_nodes:
            pts.append("Mean_South_Lunar_Node")
    pts.extend(PRIMARY_AXES if (for_aspects and axis_aspects == "primary") else ALL_4_AXES)
    return pts


def make_subj(
    name: str, y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    city: str = "Custom", nation: str = "Custom", hsys: str = "P", active_points: Optional[list[str]] = None,
):
    validate_tz(tz)
    city_c, nation_c, hsys_c = (city or "Custom").strip() or "Custom", (nation or "Custom").strip() or "Custom", (hsys or "P").strip().upper()
    pts = active_points or get_effective_points("true", "true", False, "all")
    try:
        return AstrologicalSubjectFactory.from_birth_data(
            name, y, m, d, h, mn, city=city_c, nation=nation_c, lng=lng, lat=lat, tz_str=tz,
            online=False, houses_system_identifier=hsys_c, active_points=pts, calculate_dignities=True,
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
    return CHALDEAN_ORDER[(sign_idx * 3 + min(2, int(deg_in_sign // 10.0))) % 7]


def house_for_deg(deg: float, house_cusps: list[float]) -> int:
    deg = (deg + 1e-6) % 360.0
    for i in range(12):
        c1, c2 = house_cusps[i] % 360.0, house_cusps[(i + 1) % 12] % 360.0
        if (c1 < c2 and c1 <= deg < c2) or (c1 > c2 and (deg >= c1 or deg < c2)):
            return i + 1
    return 1


def whole_sign_house(deg: float, asc_deg: float) -> int:
    return ((int((deg % 360.0) // 30.0) - int((asc_deg % 360.0) // 30.0)) % 12) + 1


def whole_sign_cusps(asc_deg: float) -> list[float]:
    asc_sign = int((asc_deg % 360.0) // 30.0)
    return [float(((asc_sign + i) % 12) * 30) for i in range(12)]


def porphyry_cusps(asc_deg: float, mc_deg: float) -> list[float]:
    ic, dsc = (mc_deg + 180.0) % 360.0, (asc_deg + 180.0) % 360.0
    q1, q2 = (ic - asc_deg) % 360.0, (dsc - ic) % 360.0
    c = [asc_deg % 360.0, (asc_deg + q1 / 3.0) % 360.0, (asc_deg + 2.0 * q1 / 3.0) % 360.0, ic, (ic + q2 / 3.0) % 360.0, (ic + 2.0 * q2 / 3.0) % 360.0]
    return c + [(x + 180.0) % 360.0 for x in c]


def get_placidus_cusps(subj, y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str) -> list[float]:
    if getattr(subj, "houses_system_identifier", "P") == "P":
        return [getattr(subj, a).abs_pos for a in HOUSE_ATTRS]
    p_subj = AstrologicalSubjectFactory.from_birth_data(
        "PlacidusRef", y, m, d, h, mn, lng=lng, lat=lat, tz_str=tz, online=False,
        houses_system_identifier="P", active_points=["Ascendant", "Medium_Coeli"],
    )
    return [getattr(p_subj, a).abs_pos for a in HOUSE_ATTRS]


def should_keep_point_in_tree(pname: str, node: str = "true", south_nodes: bool = False, lilith: str = "true") -> bool:
    p = canon_point_name(pname)
    if not south_nodes and p in SOUTH_NODE_NAMES:
        return False
    if node == "true" and p in MEAN_NODE_NAMES:
        return False
    if node == "mean" and p in TRUE_NODE_NAMES:
        return False
    if lilith == "true" and p == "Mean_Lilith":
        return False
    if lilith == "mean" and p == "True_Lilith":
        return False
    return True


def should_keep_aspect(p1: str, p2: str, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true") -> bool:
    c1, c2 = canon_point_name(p1), canon_point_name(p2)
    if c1 in AXIS_NAMES and c2 in AXIS_NAMES:
        return False
    if axis_aspects == "primary" and (c1 in SECONDARY_AXIS_NAMES or c2 in SECONDARY_AXIS_NAMES):
        return False
    return should_keep_point_in_tree(c1, node=node, south_nodes=south_nodes, lilith=lilith) and should_keep_point_in_tree(c2, node=node, south_nodes=south_nodes, lilith=lilith)


def is_dropped_transit_aspect(c1: str, is_transit: bool = False) -> bool:
    # After normalization c1 is ALWAYS the transiting point and c2 is ALWAYS the natal target
    return is_transit and (c1 in TRANSIT_DROP_NAMES)


def eval_classical_dignity(planet: str, abs_pos: float, is_diurnal: bool, sun_pos: float, asc_pos: float) -> dict:
    idx, sgn, deg = sign_and_deg(abs_pos)
    dom, ex_info, det, fl = DOMICILE[sgn], EXALTATION.get(sgn), DETRIMENT.get(sgn), FALL.get(sgn)
    ex = ex_info[0] if ex_info else None
    trip = TRIPLICITY[SIGN_ELEMENTS[sgn]]
    term, face = get_egyptian_term_lord(sgn, deg), get_face_lord(idx, deg)
    flags, score = [], 0
    if planet == dom:
        flags.append("domicile"); score += 5
    if planet == ex:
        flags.append("exaltation"); score += 4
    if planet in trip:
        flags.append("triplicity"); score += 3
    if planet == term:
        flags.append("term"); score += 2
    if planet == face:
        flags.append("face"); score += 1
    if planet == det:
        flags.append("detriment"); score -= 5
    if planet == fl:
        flags.append("fall"); score -= 4

    has_essential = any(f in flags for f in ("domicile", "exaltation", "triplicity", "term", "face"))
    is_peregrine = not has_essential
    avelar_score = score - 5 if is_peregrine else score
    is_chariot = (planet == dom or planet == ex) and (planet in trip or planet == term or planet == face)
    dignity_label = "|".join(flags) if flags else "peregrine"

    if planet == "Sun":
        solar_dist, solar_phase, solar_orientation = 0.0, "self", "self"
    else:
        solar_dist = abs((abs_pos - sun_pos + 180.0) % 360.0 - 180.0)
        if solar_dist <= (17.0 / 60.0):
            solar_phase = "cazimi_17m"
        elif solar_dist <= 8.0:
            solar_phase = "combust"
        elif solar_dist <= 15.0:
            solar_phase = "under_beams_15"
        elif solar_dist <= 17.0:
            solar_phase = "under_beams_17"
        else:
            solar_phase = "free"
        diff_from_sun = (sun_pos - abs_pos) % 360.0
        solar_orientation = "oriental" if (0.0 < diff_from_sun < 180.0) else "occidental"

    if planet in ("Sun", "Jupiter", "Saturn"):
        p_sect = "diurnal"
    elif planet in ("Moon", "Venus", "Mars"):
        p_sect = "nocturnal"
    else:
        p_sect = "diurnal" if solar_orientation == "oriental" else "nocturnal"

    in_sect = (p_sect == ("diurnal" if is_diurnal else "nocturnal"))
    above_hor = 0.0 < ((asc_pos - abs_pos) % 360.0) < 180.0
    gender_ok = ((idx % 2 == 0) if p_sect == "diurnal" else (idx % 2 == 1))
    hayz = bool(in_sect and (above_hor == is_diurnal) and gender_ok)

    return {
        "dignity": dignity_label, "dignity_score": str(score), "avelar_score": str(avelar_score),
        "is_peregrine": str(is_peregrine).lower(), "is_chariot": str(is_chariot).lower(),
        "solar_dist_deg": f"{solar_dist:.2f}", "solar_phase": solar_phase, "solar_orientation": solar_orientation,
        "domicile_lord": dom, "exaltation_lord": ex or "None",
        "triplicity_lords": f"{trip[0]}/{trip[1]}/{trip[2]}", "sect_triplicity_lord": trip[0] if is_diurnal else trip[1],
        "term_lord": term, "face_lord": face, "in_sect": str(in_sect).lower(), "hayz": str(hayz).lower(),
    }


def compute_17_lots(subj, plac_cusps: list[float], por_cusps: list[float]) -> list[dict]:
    is_day = bool(subj.is_diurnal)
    asc, sun, moon, mer, ven, mar, jup, sat = (
        subj.ascendant.abs_pos, subj.sun.abs_pos, subj.moon.abs_pos, subj.mercury.abs_pos,
        subj.venus.abs_pos, subj.mars.abs_pos, subj.jupiter.abs_pos, subj.saturn.abs_pos,
    )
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
        hp, hw, ho = house_for_deg(val, plac_cusps), whole_sign_house(val, asc), house_for_deg(val, por_cusps)
        out.append({
            "name": name, "sign": SIGN_FULL[sgn], "position": f"{deg:.2f}", "abs_pos": f"{val:.2f}",
            "natal_placidus_house": str(hp), "natal_placidus_house_name": HOUSE_NAMES[hp],
            "natal_whole_sign_house": str(hw), "natal_whole_sign_house_name": HOUSE_NAMES[hw],
            "natal_porphyry_house": str(ho), "natal_porphyry_house_name": HOUSE_NAMES[ho],
            "ruler": DOMICILE[sgn], "term_lord": get_egyptian_term_lord(sgn, deg), "formula": formula,
        })
    return out


def own_house_for_subject(val: float, subj, own_cusps: list[float], hsys_code: str) -> int:
    if hsys_code == "W":
        return whole_sign_house(val, subj.ascendant.abs_pos)
    if hsys_code == "O":
        return house_for_deg(val, porphyry_cusps(subj.ascendant.abs_pos, subj.medium_coeli.abs_pos))
    return house_for_deg(val, own_cusps)


def enrich_chart_element(
    chart_el: ET.Element, subj, plac_cusps: list[float], include_full_traditional: bool = True,
    hsys_code: Optional[str] = None, force_city: Optional[str] = None, force_nation: Optional[str] = None,
    role: str = "normal", overlay_subj=None, overlay_plac: Optional[list[float]] = None,
    node: str = "true", south_nodes: bool = False, lilith: str = "true",
):
    is_day_val = getattr(subj, "is_diurnal", None)
    asc, mc, sun_pos = subj.ascendant.abs_pos, subj.medium_coeli.abs_pos, subj.sun.abs_pos
    por_cusps, ws_cusps = porphyry_cusps(asc, mc), whole_sign_cusps(asc)
    code = (hsys_code or getattr(subj, "houses_system_identifier", None) or "P").strip().upper()
    own_cusps = [getattr(subj, a).abs_pos for a in HOUSE_ATTRS]

    ov_asc = overlay_subj.ascendant.abs_pos if overlay_subj is not None else asc
    ov_mc = overlay_subj.medium_coeli.abs_pos if overlay_subj is not None else mc
    ov_plac = overlay_plac if overlay_plac is not None else plac_cusps
    ov_por = porphyry_cusps(ov_asc, ov_mc)

    bd_el = chart_el.find("birth_data")
    if bd_el is not None:
        if force_city:
            bd_el.set("city", force_city)
        if force_nation:
            bd_el.set("nation", force_nation)

    cfg_el = chart_el.find("config")
    if cfg_el is not None:
        cfg_el.set("house_system", hsys_label(code))
        if role in ("normal", "transit", "return"):
            cfg_el.set("natal_house_systems", "placidus,whole_sign")

    if is_day_val is not None:
        is_day = bool(is_day_val)
        insert_idx = 0
        for i, child in enumerate(list(chart_el)):
            if child.tag in ("birth_data", "config"):
                insert_idx = i + 1
        if chart_el.find("sect") is None:
            sect_el, diurnal_el, slight_el = ET.Element("sect"), ET.Element("is_diurnal"), ET.Element("sect_light")
            sect_el.text = "day" if is_day else "night"
            diurnal_el.text = "true" if is_day else "false"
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
        for pt in list(cont.findall("point")):
            pname = pt.get("name", "")
            cpname = canon_point_name(pname)
            if not should_keep_point_in_tree(pname, node=node, south_nodes=south_nodes, lilith=lilith):
                cont.remove(pt)
                continue
            if role == "transit" and cpname in TRANSIT_DROP_NAMES:
                cont.remove(pt)
                continue
            if "speed" in pt.attrib:
                pt.set("speed_type", "rotation" if cpname in AXIS_NAMES else "orbital")
            abs_str = pt.get("abs_pos")
            if abs_str is None:
                continue
            val = float(abs_str)
            pt.attrib.pop("house", None)

            if role in ("transit", "return") and overlay_subj is not None:
                own_h = own_house_for_subject(val, subj, own_cusps, code)
                prefix = "transit_chart" if role == "transit" else "return_chart"
                pt.set(f"{prefix}_house", str(own_h))
                pt.set(f"{prefix}_house_name", HOUSE_NAMES[own_h])
                pt.set(f"{prefix}_house_system", hsys_slug(code))
                pt.set(f"{prefix}_whole_sign_house", str(whole_sign_house(val, asc)))
                np_h, nws_h, npor_h = house_for_deg(val, ov_plac), whole_sign_house(val, ov_asc), house_for_deg(val, ov_por)
            else:
                np_h, nws_h, npor_h = house_for_deg(val, plac_cusps), whole_sign_house(val, asc), house_for_deg(val, por_cusps)

            pt.set("natal_placidus_house", str(np_h))
            pt.set("natal_placidus_house_name", HOUSE_NAMES[np_h])
            pt.set("natal_whole_sign_house", str(nws_h))
            pt.set("natal_whole_sign_house_name", HOUSE_NAMES[nws_h])
            pt.set("natal_porphyry_house", str(npor_h))
            pt.set("natal_porphyry_house_name", HOUSE_NAMES[npor_h])

            if include_full_traditional:
                idx, sgn, deg = sign_and_deg(val)
                pt.set("term_lord", get_egyptian_term_lord(sgn, deg))
                pt.set("face_lord", get_face_lord(idx, deg))
                if pname in CLASSICAL_7 and is_day_val is not None:
                    for k, v in eval_classical_dignity(pname, val, is_day, sun_pos, asc).items():
                        pt.set(k, v)

    if include_full_traditional:
        hs_el = ET.Element("house_systems")
        for sys_name, cusps in (("Placidus", plac_cusps), ("WholeSign", ws_cusps), ("Porphyry", por_cusps)):
            sys_node = ET.SubElement(hs_el, "system", name=sys_name)
            for h_idx, c_val in enumerate(cusps, 1):
                _, sgn, deg = sign_and_deg(c_val)
                ET.SubElement(sys_node, "cusp", house=str(h_idx), house_name=HOUSE_NAMES[h_idx], sign=SIGN_FULL[sgn], position=f"{deg:.2f}", abs_pos=f"{c_val:.2f}", ruler=DOMICILE[sgn])
        chart_el.append(hs_el)
        if is_day_val is not None:
            lots_list = compute_17_lots(subj, plac_cusps, por_cusps)
            lots_el = ET.Element("lots", count=str(len(lots_list)))
            for item in lots_list:
                ET.SubElement(lots_el, "lot", **item)
            chart_el.append(lots_el)


def lookup_point_abs_pos(subj, pname: str) -> Optional[float]:
    if not pname:
        return None
    obj = getattr(subj, pname.strip().lower().replace(" ", "_"), None)
    return getattr(obj, "abs_pos", None) if obj is not None else None


def lookup_overlay_abs_pos(el: ET.Element, owner_subj, owner_cusps: list[float], is_cusp: bool = False) -> Optional[float]:
    pname = el.get("point_name") or el.get("name") or el.get("point") or el.get("cusp_name") or ""
    val = lookup_point_abs_pos(owner_subj, pname)
    if val is not None:
        return val
    if is_cusp:
        oh = (el.get("owner_house_number") or el.get("owner_house") or el.get("house") or pname or "").strip()
        if oh.isdigit() and 1 <= int(oh) <= 12:
            return owner_cusps[int(oh) - 1]
        num = HOUSE_NAME_TO_NUM.get(oh.lower())
        if num is not None:
            return owner_cusps[num - 1]
    abs_s = el.get("abs_pos")
    if abs_s is not None:
        try:
            return float(abs_s)
        except ValueError:
            pass
    sgn = (el.get("sign") or "").strip()[:3].lower()
    deg_s = el.get("degree") or el.get("position")
    if sgn in SIGN_PREFIX_TO_IDX and deg_s is not None:
        try:
            return (SIGN_PREFIX_TO_IDX[sgn] * 30.0 + float(deg_s)) % 360.0
        except ValueError:
            pass
    return None


def enrich_house_overlay(
    root: ET.Element, subj1, plac1: list[float], hsys1: str, subj2, plac2: list[float], hsys2: str,
    node: str = "true", south_nodes: bool = False, lilith: str = "true", is_transit: bool = False,
):
    ov_el = root.find("house_overlay")
    if ov_el is None:
        ov_el = root.find("house_comparison")
    if ov_el is None:
        return

    asc1, mc1 = subj1.ascendant.abs_pos, subj1.medium_coeli.abs_pos
    por1 = porphyry_cusps(asc1, mc1)
    asc2, mc2 = subj2.ascendant.abs_pos, subj2.medium_coeli.abs_pos
    por2 = porphyry_cusps(asc2, mc2)

    sections = (
        ("first_points_in_second", subj1, plac1, asc1, por1, hsys1, subj2, plac2, asc2, por2, hsys2, False, False),
        ("second_points_in_first", subj2, plac2, asc2, por2, hsys2, subj1, plac1, asc1, por1, hsys1, True, False),
        ("first_cusps_in_second", subj1, plac1, asc1, por1, hsys1, subj2, plac2, asc2, por2, hsys2, False, True),
        ("second_cusps_in_first", subj2, plac2, asc2, por2, hsys2, subj1, plac1, asc1, por1, hsys1, True, True),
    )

    for section_name, owner_subj, owner_plac, owner_asc, owner_por, owner_hsys, target_subj, target_plac, target_asc, target_por, target_hsys, is_sec_in_first, is_cusp in sections:
        sec_el = ov_el.find(section_name)
        if sec_el is None:
            continue
        for item in list(sec_el):
            pname = item.get("point_name") or item.get("name") or item.get("point") or ""
            if not is_cusp and not should_keep_point_in_tree(pname, node=node, south_nodes=south_nodes, lilith=lilith):
                sec_el.remove(item)
                continue
            if is_transit and is_sec_in_first and not is_cusp and canon_point_name(pname) in TRANSIT_DROP_NAMES:
                sec_el.remove(item)
                continue
            val = lookup_overlay_abs_pos(item, owner_subj, owner_plac, is_cusp=is_cusp)
            if val is None:
                continue

            item.attrib.pop("owner_house", None)
            item.attrib.pop("owner_house_number", None)
            item.set("abs_pos", f"{val:.2f}")

            if is_sec_in_first:
                ow_h = own_house_for_subject(val, owner_subj, owner_plac, owner_hsys)
                proj_p, proj_ws, proj_por = house_for_deg(val, target_plac), whole_sign_house(val, target_asc), house_for_deg(val, target_por)
                item.set("owner_transit_house" if is_transit else "owner_return_house", str(ow_h))
                item.set("owner_house_name", HOUSE_NAMES[ow_h])
                item.set("owner_house_system", hsys_slug(owner_hsys))
                item.set("owner_natal_placidus_house", str(proj_p))
                item.set("owner_natal_whole_sign_house", str(proj_ws))
                item.set("owner_natal_porphyry_house", str(proj_por))
                item.set("projected_house", str(proj_p))
                item.set("projected_house_number", str(proj_p))
                item.set("projected_house_name", HOUSE_NAMES[proj_p])
                item.set("projected_house_system", hsys_slug(target_hsys))
                item.set("projected_whole_sign_house", str(proj_ws))
                item.set("projected_whole_sign_house_name", HOUSE_NAMES[proj_ws])
                item.set("projected_porphyry_house", str(proj_por))
                item.set("projected_porphyry_house_name", HOUSE_NAMES[proj_por])
            else:
                ow_p, ow_ws, ow_por = house_for_deg(val, owner_plac), whole_sign_house(val, owner_asc), house_for_deg(val, owner_por)
                proj_h = own_house_for_subject(val, target_subj, target_plac, target_hsys)
                proj_ws, proj_por = whole_sign_house(val, target_asc), house_for_deg(val, target_por)
                item.set("owner_natal_placidus_house", str(ow_p))
                item.set("owner_natal_whole_sign_house", str(ow_ws))
                item.set("owner_natal_porphyry_house", str(ow_por))
                item.set("owner_house_name", HOUSE_NAMES[ow_p])
                item.set("projected_house", str(proj_h))
                item.set("projected_house_number", str(proj_h))
                item.set("projected_house_name", HOUSE_NAMES[proj_h])
                item.set("projected_house_system", hsys_slug(target_hsys))
                item.set("projected_whole_sign_house", str(proj_ws))
                item.set("projected_whole_sign_house_name", HOUSE_NAMES[proj_ws])
                item.set("projected_porphyry_house", str(proj_por))
                item.set("projected_porphyry_house_name", HOUSE_NAMES[proj_por])


def filter_xml_aspects(
    root: ET.Element, node: str = "true", axis_aspects: str = "primary",
    south_nodes: bool = False, lilith: str = "true",
    is_transit: bool = False, is_return: bool = False,
):
    containers, seen_ids = [], set()
    for el in root.iter():
        if el.tag in ("aspects", "inter_aspects", "inter_chart_aspects") or el.find("aspect") is not None:
            if id(el) not in seen_ids:
                seen_ids.add(id(el))
                containers.append(el)

    for asp_el in containers:
        kept = []
        for a in list(asp_el.findall("aspect")):
            raw_p1 = a.get("p1") or a.get("p1_name") or a.get("point_a") or a.get("first_point") or a.get("point1") or ""
            raw_p2 = a.get("p2") or a.get("p2_name") or a.get("point_b") or a.get("second_point") or a.get("point2") or ""
            o1, o2 = (a.get("p1_owner") or "").strip(), (a.get("p2_owner") or "").strip()
            p1, p2 = canon_point_name(raw_p1), canon_point_name(raw_p2)

            if is_transit:
                if o1 == "Natal" or o2 == "Transit" or (not o1 and not o2):
                    p1, p2 = p2, p1
                o1, o2 = "Transit", "Natal"
            elif is_return:
                if o1 == "Natal" or o2 == "Return" or (not o1 and not o2):
                    p1, p2 = p2, p1
                o1, o2 = "Return", "Natal"

            if is_dropped_transit_aspect(p1, is_transit=is_transit):
                asp_el.remove(a)
                continue
            if should_keep_aspect(p1, p2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith):
                a.set("p1", p1); a.set("p2", p2)
                a.set("p1_name", p1); a.set("p2_name", p2)
                if is_transit or is_return:
                    a.set("p1_owner", o1); a.set("p2_owner", o2)
                if p1 in AXIS_NAMES or p2 in AXIS_NAMES:
                    a.set("axis", "true")
                kept.append(a)
            else:
                asp_el.remove(a)
        asp_el.set("count", str(len(kept)))


def enrich_xml(
    xml_str: str, subjects_with_meta: list[dict], include_full_traditional: bool = True,
    node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true",
    effective_aspect_points: Optional[list[str]] = None,
) -> str:
    root = ET.fromstring(xml_str)
    subject_els = [el for el in root.iter() if el.find("planets") is not None]
    for idx, chart_el in enumerate(subject_els):
        if idx < len(subjects_with_meta):
            m = subjects_with_meta[idx]
            enrich_chart_element(
                chart_el, m["subj"], m["plac"], include_full_traditional=include_full_traditional,
                hsys_code=m.get("hsys"), force_city=m.get("city"), force_nation=m.get("nation"),
                role=m.get("role", "normal"), overlay_subj=m.get("overlay_subj"), overlay_plac=m.get("overlay_plac"),
                node=node, south_nodes=south_nodes, lilith=lilith,
            )

    is_transit_dual = len(subjects_with_meta) == 2 and subjects_with_meta[1].get("role") == "transit"
    is_return_dual = len(subjects_with_meta) == 2 and subjects_with_meta[1].get("role") == "return"
    if len(subjects_with_meta) == 2:
        m1, m2 = subjects_with_meta[0], subjects_with_meta[1]
        enrich_house_overlay(
            root, m1["subj"], m1["plac"], m1.get("hsys", "P"), m2["subj"], m2["plac"], m2.get("hsys", "P"),
            node=node, south_nodes=south_nodes, lilith=lilith, is_transit=is_transit_dual,
        )

    if root.tag != "chart":
        filter_xml_aspects(
            root, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes,
            lilith=lilith, is_transit=is_transit_dual, is_return=is_return_dual,
        )
        if effective_aspect_points is not None:
            for ap_el in root.iter("active_points"):
                ap_el.text = ", ".join(effective_aspect_points)

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode")


def extract_aspect_tuple(a) -> tuple[str, str, str, float, str]:
    p1 = getattr(a, "p1_name", None) or getattr(a, "progressed_point", None) or getattr(a, "directed_point", "?")
    p2 = getattr(a, "p2_name", None) or getattr(a, "natal_point", "?")
    asp = getattr(a, "aspect", "?")
    orb = getattr(a, "orbit", None)
    if orb is None:
        orb = getattr(a, "orb", 0.0)
    return str(p1), str(p2), str(asp), float(orb), str(getattr(a, "aspect_movement", ""))


def format_any_aspects(
    aspects, title: str = "ASPECTS", node: str = "true", axis_aspects: str = "primary",
    south_nodes: bool = False, lilith: str = "true", overlap_keys: Optional[set[tuple[str, str, str]]] = None,
) -> str:
    lines = [f"=== {title} ==="]
    count = 0
    for a in aspects or []:
        p1, p2, asp, orb, mv = extract_aspect_tuple(a)
        if not should_keep_aspect(p1, p2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith):
            continue
        c1, c2 = canon_point_name(p1), canon_point_name(p2)
        mv_s = f", {mv}" if mv else ""
        ax_s = " [axis]" if (c1 in AXIS_NAMES or c2 in AXIS_NAMES) else ""
        ov_s = " [also_in_progression]" if (overlap_keys and (p1, p2, asp.lower()) in overlap_keys) else ""
        lines.append(f"{c1} {asp} {c2} (orb {orb:.2f}°{mv_s}){ax_s}{ov_s}")
        count += 1
    if count == 0:
        lines.append("None")
    return "\n".join(lines)


def is_peak_sign(sign: str, fortune_sign: str) -> bool:
    return (SIGNS.index(sign) - SIGNS.index(fortune_sign)) % 12 in ANGULAR_OFFSETS


def fmt_zr_period(sign: str, years: Optional[int], start: str, end: str, fortune_sign: str, lb: bool = False) -> str:
    tags = []
    if is_peak_sign(sign, fortune_sign):
        tags.append("[PEAK]")
    if lb:
        tags.append("[LB]")
    tail = (" " + " ".join(tags)) if tags else ""
    dur_part = f"{years}y:" if years is not None else ""
    return f"{sign}({dur_part}{start}..{end}){tail}"


def zr_valens_360(start_sign: str, lot_deg: float, birth_dt: datetime, target_dt: datetime, fortune_sign: str, l1_limit: int = 0) -> str:
    start_idx = SIGNS.index(start_sign)
    target_d = max(0.0, (target_dt - birth_dt).total_seconds() / 86400.0)
    limit_d = max(212.0 * 360.0, target_d + 3600.0)

    l1s, cur_days, cur_i, lb_l1_used, steps_l1 = [], 0.0, start_idx, False, 0
    while len(l1s) < 13 or cur_days < limit_d:
        if steps_l1 == 12 and not lb_l1_used:
            cur_i, lb_l1_used, is_lb = (start_idx + 6) % 12, True, True
        else:
            is_lb = False
        sgn = SIGNS[cur_i % 12]
        yrs = ZR_YEARS[sgn]
        dur_days = yrs * 360.0
        l1s.append({
            "level": 1, "sign": sgn, "years": yrs,
            "start": (birth_dt + timedelta(days=cur_days)).strftime("%Y-%m-%d"),
            "end": (birth_dt + timedelta(days=cur_days + dur_days)).strftime("%Y-%m-%d"),
            "start_d": cur_days, "end_d": cur_days + dur_days, "is_lb": is_lb,
        })
        cur_days += dur_days; cur_i += 1; steps_l1 += 1

    def build_sub(p_start_d: float, p_end_d: float, p_sign: str, level: int, with_time: bool = False):
        unit_days, p_idx = 360.0 / (12 ** (level - 1)), SIGNS.index(p_sign)
        subs, d, cur_sub_i, lb_used, steps = [], p_start_d, p_idx, False, 0
        fmt_str = "%Y-%m-%d %H:%M" if with_time else "%Y-%m-%d"
        while d < p_end_d - 1e-9:
            if steps == 12 and not lb_used:
                cur_sub_i, lb_used, is_lb = (p_idx + 6) % 12, True, True
            else:
                is_lb = False
            sgn = SIGNS[cur_sub_i % 12]
            dur = min(ZR_YEARS[sgn] * unit_days, p_end_d - d)
            subs.append({
                "level": level, "sign": sgn, "years": None,
                "start": (birth_dt + timedelta(days=d)).strftime(fmt_str),
                "end": (birth_dt + timedelta(days=d + dur)).strftime(fmt_str),
                "start_d": d, "end_d": d + dur, "is_lb": is_lb,
            })
            d += dur; cur_sub_i += 1; steps += 1
        return subs

    a1 = next(x for x in l1s if x["start_d"] <= target_d < x["end_d"])
    l2s = build_sub(a1["start_d"], a1["end_d"], a1["sign"], 2, False)
    a2 = next(x for x in l2s if x["start_d"] <= target_d < x["end_d"])
    l3s = build_sub(a2["start_d"], a2["end_d"], a2["sign"], 3, False)
    a3 = next(x for x in l3s if x["start_d"] <= target_d < x["end_d"])
    l4s = build_sub(a3["start_d"], a3["end_d"], a3["sign"], 4, True)
    a4 = next(x for x in l4s if x["start_d"] <= target_d < x["end_d"])

    l1_out = l1s if l1_limit <= 0 else l1s[:l1_limit]
    return "\n".join([
        f"Start: {SIGN_FULL[start_sign]} {lot_deg % 30.0:.2f}° (abs {lot_deg:.2f}°) | Fortune sign={SIGN_FULL[fortune_sign]} | target={target_dt.strftime('%Y-%m-%d %H:%M')} | convention=360-day year, Cap=27y, LB after 211 units (once per level), calendar offset from 00:00 birth date (not UTC)",
        "Active chain: " + " -> ".join(f"L{p['level']} {fmt_zr_period(p['sign'], p['years'], p['start'], p['end'], fortune_sign, p['is_lb'])}" for p in (a1, a2, a3, a4)),
        "L1 periods: " + ", ".join(fmt_zr_period(x["sign"], x["years"], x["start"], x["end"], fortune_sign, x["is_lb"]) for x in l1_out),
        "L2 in active L1: " + ", ".join(fmt_zr_period(x["sign"], None, x["start"], x["end"], fortune_sign, x["is_lb"]) for x in l2s),
        "L3 in active L2: " + ", ".join(fmt_zr_period(x["sign"], None, x["start"], x["end"], fortune_sign, x["is_lb"]) for x in l3s),
        "L4 in active L3: " + ", ".join(fmt_zr_period(x["sign"], None, x["start"], x["end"], fortune_sign, x["is_lb"]) for x in l4s),
    ])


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
    sect = "day" if natal_s.is_diurnal else "night"
    return f"Target date: {target_date} | Sect: {sect} | convention=1 year = {FIRDARIA_JULIAN_YEAR_DAYS:.2f} days (Julian year); node periods 3y/2y after Mars (undivided)\n" + rep


def run_zr(natal_s, y: int, m: int, d: int, target_dt: datetime, target_date: str, lot: str = "both", l1_limit: int = 0) -> str:
    birth_dt = datetime(y, m, d)
    fort_pos, spir_pos = natal_s.pars_fortunae.abs_pos, natal_s.pars_spiritus.abs_pos
    _, fort_sgn, _ = sign_and_deg(fort_pos)
    _, spir_sgn, _ = sign_and_deg(spir_pos)
    sections = []
    for l_name in (("fortune", "spirit") if lot == "both" else (lot.lower(),)):
        if l_name not in ("fortune", "spirit"):
            raise HTTPException(status_code=400, detail="Parameter 'lot' must be 'fortune', 'spirit', or 'both'.")
        s_sgn, s_deg = (fort_sgn, fort_pos) if l_name == "fortune" else (spir_sgn, spir_pos)
        sections.append(f"--- VALENS 360-DAY ZR ({l_name.upper()}) ---")
        sections.append(zr_valens_360(s_sgn, s_deg, birth_dt, target_dt, fort_sgn, l1_limit=l1_limit))
        try:
            kzr = ZodiacalReleasingFactory.from_subject(natal_s, lot=l_name, levels=3, target_date=target_date)
            path = " -> ".join(f"L{p.level} {fmt_zr_period(p.sign, None, p.start, p.end, fort_sgn, p.is_loosing_the_bond)}" for p in kzr.current_path)
            sections.append(f"--- KERYKEION NATIVE ZR ({l_name.upper()}) ---\nCurrent L1-L3: {path}")
        except Exception as e:
            sections.append(f"--- KERYKEION NATIVE ZR ({l_name.upper()}) ERROR: {e} ---")
    return "\n\n".join(sections)


def compute_progressions_bundle(natal_s, target_date: str):
    return SecondaryProgressionFactory.compute_full(natal_s, target_iso_utc_datetime=f"{target_date}T12:00:00Z")


def run_progressions(natal_s, target_date: str, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true", sp=None) -> str:
    sp = sp or compute_progressions_bundle(natal_s, target_date)
    prog_s = sp.progressed_subject
    plac = [getattr(prog_s, a).abs_pos for a in HOUSE_ATTRS]
    xml_out = enrich_xml(to_context(prog_s), [{"subj": prog_s, "plac": plac, "hsys": getattr(prog_s, "houses_system_identifier", "P"), "role": "normal"}], include_full_traditional=False, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith)
    asp_txt = format_any_aspects(sp.progressed_to_natal_aspects, "PROGRESSED-TO-NATAL ASPECTS", node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith)
    ing = [f"{p.name}: {p.natal_sign} -> {p.progressed_sign}" for p in getattr(sp, "progressed_points", []) if getattr(p, "sign_changed", False)]
    return xml_out + "\n\nSign changes: " + (", ".join(ing) if ing else "None") + "\n\n" + asp_txt


def run_solar_arc(natal_s, target_date: str, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true", sp=None) -> str:
    sa = SolarArcFactory.compute(natal_s, target_iso_utc_datetime=f"{target_date}T12:00:00Z")
    sp = sp or compute_progressions_bundle(natal_s, target_date)
    prog_keys = set()
    for a in getattr(sp, "progressed_to_natal_aspects", []) or []:
        p1, p2, asp, _, _ = extract_aspect_tuple(a)
        if should_keep_aspect(p1, p2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith):
            prog_keys.add((p1, p2, asp.lower()))

    lines = [f"Target date: {target_date} | Solar Arc: {sa.solar_arc:.4f}° (overlapping aspects tagged [also_in_progression])"]
    for dp in sa.directed_points:
        dname = getattr(dp, "name", None) or getattr(dp, "point", "?")
        if not should_keep_point_in_tree(str(dname), node=node, south_nodes=south_nodes, lilith=lilith):
            continue
        sc = " [SIGN CHANGE]" if getattr(dp, "sign_changed", False) else ""
        lines.append(f"  {dname}: {getattr(dp, 'natal_sign', '-')} -> {getattr(dp, 'directed_sign', '-')} {float(getattr(dp, 'directed_position', 0.0)):.2f}° (abs {float(getattr(dp, 'directed_abs_pos', 0.0)):.2f}°){sc}")
    lines.append("")
    lines.append(format_any_aspects(sa.directed_to_natal_aspects, "DIRECTED-TO-NATAL ASPECTS", node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, overlap_keys=prog_keys))
    return "\n".join(lines)


def run_directions(natal_s, birth_local: datetime, approx_age: float, rate_key: str = "ptolemy", include_converse: bool = True, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true") -> str:
    if rate_key not in ("ptolemy", "naibod"):
        raise HTTPException(status_code=400, detail="rate_key must be 'ptolemy' or 'naibod'.")
    pds = PrimaryDirectionsFactory.compute(natal_s, max_years=max(60.0, approx_age + 10.0), rate_key=rate_key)
    keep_pd = lambda x: should_keep_aspect(str(x.promissor), str(x.significator), node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith)
    direct = [x for x in pds if not x.is_converse and (approx_age - 3.0) <= x.direction_years <= (approx_age + 5.0) and keep_pd(x)]
    converse = [x for x in pds if x.is_converse and (approx_age - 3.0) <= x.direction_years <= (approx_age + 5.0) and keep_pd(x)]

    def fmt_pd(x):
        dt_iso = (birth_local + timedelta(days=x.direction_years * TROPICAL_YEAR_DAYS)).strftime("%Y-%m-%d")
        c1, c2 = canon_point_name(str(x.promissor)), canon_point_name(str(x.significator))
        ax_s = " [axis]" if (c1 in AXIS_NAMES or c2 in AXIS_NAMES) else ""
        return f"  age {x.direction_years:.2f}y (arc {x.arc:.2f}°) -> {dt_iso}: {x.promissor} {x.aspect} {x.significator}{ax_s}"

    lines = [f"Method: Placidus Semi-Arc | rate_key={rate_key} (1y={TROPICAL_YEAR_DAYS}d) | window around age {approx_age:.1f} (-3y..+5y)", "-- DIRECT --"]
    lines.extend([fmt_pd(x) for x in direct[:40]] or ["  None in window"])
    if include_converse:
        lines.append("-- CONVERSE (complement arc approximation) --")
        lines.extend([fmt_pd(x) for x in converse[:40]] or ["  None in window"])
    return "\n".join(lines)


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    if not rows:
        return "_Brak danych._"
    out = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |")
    return "\n".join(out)


def md_subject_points_rows(
    subj, pts: list[str], plac_cusps: list[float], include_dignities: bool = True,
    overlay_subj=None, overlay_plac: Optional[list[float]] = None, own_hsys: str = "P",
    include_own_h: bool = True,
) -> list[list[str]]:
    is_day = bool(getattr(subj, "is_diurnal", True))
    asc, mc, sun_pos = subj.ascendant.abs_pos, subj.medium_coeli.abs_pos, subj.sun.abs_pos
    por_cusps = porphyry_cusps(asc, mc)
    own_cusps = [getattr(subj, a).abs_pos for a in HOUSE_ATTRS]
    ov_asc = overlay_subj.ascendant.abs_pos if overlay_subj is not None else asc
    ov_mc = overlay_subj.medium_coeli.abs_pos if overlay_subj is not None else mc
    ov_plac = overlay_plac if overlay_plac is not None else plac_cusps
    ov_por = porphyry_cusps(ov_asc, ov_mc)

    rows = []
    for pt in pts:
        obj = getattr(subj, pt.lower(), None)
        if obj is None:
            continue
        pname = getattr(obj, "name", pt)
        abs_p, pos, sgn = float(getattr(obj, "abs_pos", 0.0)), float(getattr(obj, "position", 0.0)), str(getattr(obj, "sign", "-"))
        retro = "R" if getattr(obj, "retrograde", False) else "D"
        spd, dec = getattr(obj, "speed", None), getattr(obj, "declination", None)
        spd_s = (f"{spd:+.2f} (rot)" if canon_point_name(pname) in AXIS_NAMES else f"{spd:+.4f}") if spd is not None else "-"
        dec_s = f"{dec:+.2f}°" if dec is not None else "-"
        np_h, nws_h, npor_h = house_for_deg(abs_p, ov_plac), whole_sign_house(abs_p, ov_asc), house_for_deg(abs_p, ov_por)

        if overlay_subj is not None:
            base_row = [pname, sgn, f"{pos:.2f}°", f"{abs_p:.2f}°", retro, spd_s, dec_s]
            if include_own_h:
                base_row.append(str(own_house_for_subject(abs_p, subj, own_cusps, own_hsys)))
            base_row.extend([str(np_h), str(nws_h), str(npor_h)])
            rows.append(base_row)
        elif include_dignities:
            idx, s_short, deg_in = sign_and_deg(abs_p)
            term, face = get_egyptian_term_lord(s_short, deg_in), get_face_lord(idx, deg_in)
            if pname in CLASSICAL_7:
                dig = eval_classical_dignity(pname, abs_p, is_day, sun_pos, asc)
                dig_s = f"{dig['dignity']} ({dig['dignity_score']}/av:{dig['avelar_score']})"
                per_s = "yes" if dig["is_peregrine"] == "true" else ""
                ch_s = "yes" if dig["is_chariot"] == "true" else ""
                sol_s = "self" if pname == "Sun" else f"{dig['solar_phase']} ({dig['solar_dist_deg']}°, {dig['solar_orientation']})"
                sect_s, hayz_s = dig["in_sect"], dig["hayz"]
            else:
                dig_s, per_s, ch_s, sol_s, sect_s, hayz_s = "-", "-", "-", "-", "-", "-"
            rows.append([pname, sgn, f"{pos:.2f}°", f"{abs_p:.2f}°", retro, spd_s, dec_s, str(np_h), str(nws_h), str(npor_h), dig_s, per_s, ch_s, sol_s, term, face, sect_s, hayz_s])
        else:
            rows.append([pname, sgn, f"{pos:.2f}°", f"{abs_p:.2f}°", retro, spd_s, dec_s, str(np_h), str(nws_h), str(npor_h)])
    return rows


def md_aspect_rows(
    aspects, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False,
    lilith: str = "true", overlap_keys: Optional[set[tuple[str, str, str]]] = None,
    is_transit: bool = False, second_first: bool = False,
) -> list[list[str]]:
    items = []
    for a in aspects or []:
        p1, p2, asp, orb, mv = extract_aspect_tuple(a)
        o1 = str(getattr(a, "p1_owner", "") or "").strip()
        o2 = str(getattr(a, "p2_owner", "") or "").strip()
        c1, c2 = canon_point_name(p1), canon_point_name(p2)

        if (is_transit or second_first) and (o1 == "Natal" or o2 in ("Transit", "Return") or (not o1 and not o2)):
            c1, c2 = c2, c1

        if is_dropped_transit_aspect(c1, is_transit=is_transit):
            continue
        if not should_keep_aspect(c1, c2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith):
            continue
        ax = "yes" if (c1 in AXIS_NAMES or c2 in AXIS_NAMES) else ""
        ov = "yes" if (overlap_keys and (c1, c2, asp.lower()) in overlap_keys) else ""
        items.append((orb, c1, asp, c2, mv or "-", ax, ov))
    items.sort(key=lambda x: x[0])
    rows = []
    for orb, c1, asp, c2, mv, ax, ov in items:
        row = [c1, asp, c2, f"{orb:.2f}°", mv, ax]
        if overlap_keys is not None:
            row.append(ov)
        rows.append(row)
    return rows


def safe_bday_minus_one(year: int, month: int, day: int) -> datetime:
    try:
        return datetime(year, month, day) - timedelta(days=1)
    except ValueError:
        return datetime(year, month, 28) - timedelta(days=1)


# -------------------- ENDPOINTS -------------------- #

@app.get("/", response_class=PlainTextResponse)
def health():
    return "OK"


@app.get("/natal", response_class=PlainTextResponse)
def natal(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, city: str = "Custom", nation: str = "Custom", hsys: str = "P", node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    city_c, nation_c, hsys_c = (city or "Custom").strip() or "Custom", (nation or "Custom").strip() or "Custom", (hsys or "P").strip().upper()
    subj_pts = get_effective_points(node_c, lilith_c, south_nodes, "all", False)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    subj = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city_c, nation_c, hsys_c, subj_pts)
    plac_cusps = get_placidus_cusps(subj, y, m, d, h, mn, lat, lng, tz)
    chart = ChartDataFactory.create_natal_chart_data(subj, active_points=asp_pts, active_aspects=FULL_ASPECTS)
    return enrich_xml(to_context(chart), [{"subj": subj, "plac": plac_cusps, "hsys": hsys_c, "city": city_c, "nation": nation_c, "role": "normal"}], True, node_c, axis_c, south_nodes, lilith_c, asp_pts)


@app.get("/transit", response_class=PlainTextResponse)
def transit(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, ty: Optional[int] = None, tm: Optional[int] = None, td: Optional[int] = None, th: Optional[int] = None, tmn: Optional[int] = None, city: str = "Custom", nation: str = "Custom", hsys: str = "P", node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    city_c, nation_c, t_hsys = (city or "Custom").strip() or "Custom", (nation or "Custom").strip() or "Custom", (hsys or "P").strip().upper()
    now = datetime.now(validate_tz(tz))
    ty, tm, td, th, tmn = ty or now.year, tm or now.month, td or now.day, (now.hour if th is None else th), (now.minute if tmn is None else tmn)
    subj_pts = get_effective_points(node_c, lilith_c, south_nodes, "all", False)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city_c, nation_c, "P", subj_pts)
    trans_s = make_subj("Transit", ty, tm, td, th, tmn, lat, lng, tz, city_c, nation_c, t_hsys, subj_pts)
    plac_n, cusps_t = [getattr(natal_s, a).abs_pos for a in HOUSE_ATTRS], [getattr(trans_s, a).abs_pos for a in HOUSE_ATTRS]
    chart = ChartDataFactory.create_transit_chart_data(natal_s, trans_s, active_points=asp_pts, active_aspects=TRANSIT_ASPECTS)
    return enrich_xml(to_context(chart), [{"subj": natal_s, "plac": plac_n, "hsys": "P", "city": city_c, "nation": nation_c, "role": "normal"}, {"subj": trans_s, "plac": cusps_t, "hsys": t_hsys, "city": city_c, "nation": nation_c, "role": "transit", "overlay_subj": natal_s, "overlay_plac": plac_n}], False, node_c, axis_c, south_nodes, lilith_c, asp_pts)


@app.get("/transit-range", response_class=PlainTextResponse)
def transit_range(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, sy: int, sm: int, sd: int, ey: int, em: int, ed: int, node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    try:
        start_dt, end_dt = datetime(sy, sm, sd), datetime(ey, em, ed)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    span_days = (end_dt - start_dt).days
    if span_days < 0 or span_days > 366:
        raise HTTPException(status_code=400, detail="Range must be between 0 and 366 days.")
    subj_pts = get_effective_points(node_c, lilith_c, south_nodes, "all", False)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=subj_pts)
    ephem = EphemerisDataFactory(start_datetime=start_dt, end_datetime=end_dt, step_type=("hours" if span_days <= 45 else "days"), step=(6 if span_days <= 45 else 1), lat=lat, lng=lng, tz_str=tz, active_points=asp_pts)
    res = TransitsTimeRangeFactory(natal_s, ephem.get_ephemeris_data_as_astrological_subjects(), active_points=asp_pts, active_aspects=TRANSIT_ASPECTS).get_transit_events(refine_exact_moments=True)
    lines = [f"=== EXACT TRANSIT EVENTS (p1=Transit -> p2=Natal; e.g. 'Moon conjunction Sun' = transiting Moon to natal Sun, NOT New Moon | {sy:04d}-{sm:02d}-{sd:02d} .. {ey:04d}-{em:02d}-{ed:02d}, tz={tz}, node={node_c}, axis_aspects={axis_c}) ==="]
    for ev in res.events:
        c1, c2 = canon_point_name(ev.p1_name), canon_point_name(ev.p2_name)
        if c1 in TRANSIT_DROP_NAMES:
            continue
        if should_keep_aspect(c1, c2, node_c, axis_c, south_nodes, lilith_c):
            ax_s = " [axis]" if (c1 in AXIS_NAMES or c2 in AXIS_NAMES) else ""
            lines.append(f"{ev.p1_name} {ev.aspect} {ev.p2_name} | exact={ev.exact_moment} | min_orb={ev.min_orb:.3f}° | window={ev.applying_start}..{ev.separating_end}{ax_s}")
    return "\n".join(lines) if len(lines) > 1 else "No transit events in range."


@app.get("/timing/profections", response_class=PlainTextResponse)
def timing_profections(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None):
    t_str, _ = resolve_target_datetime(target_date, None, validate_tz(tz))
    return run_profections(y, m, d, h, mn, lat, lng, tz, t_str)


@app.get("/timing/firdaria", response_class=PlainTextResponse)
def timing_firdaria(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None):
    t_str, _ = resolve_target_datetime(target_date, None, validate_tz(tz))
    return run_firdaria(make_subj("Natal", y, m, d, h, mn, lat, lng, tz), t_str)


@app.get("/timing/zr", response_class=PlainTextResponse)
def timing_zr(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None, target_time: Optional[str] = None, lot: str = "both", l1_limit: int = 0):
    t_str, t_dt = resolve_target_datetime(target_date, target_time, validate_tz(tz))
    return run_zr(make_subj("Natal", y, m, d, h, mn, lat, lng, tz), y, m, d, t_dt, t_str, lot=lot, l1_limit=l1_limit)


@app.get("/timing/progressions", response_class=PlainTextResponse)
def timing_progressions(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None, node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    t_str, _ = resolve_target_datetime(target_date, None, validate_tz(tz))
    pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, False)
    return run_progressions(make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=pts), t_str, node_c, axis_c, south_nodes, lilith_c)


@app.get("/timing/solar-arc", response_class=PlainTextResponse)
def timing_solar_arc(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None, node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    t_str, _ = resolve_target_datetime(target_date, None, validate_tz(tz))
    pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, False)
    return run_solar_arc(make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=pts), t_str, node_c, axis_c, south_nodes, lilith_c)


@app.get("/timing/directions", response_class=PlainTextResponse)
def timing_directions(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None, rate_key: str = "ptolemy", include_converse: bool = True, node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    _, t_dt = resolve_target_datetime(target_date, None, validate_tz(tz))
    approx_age = max(0.0, (t_dt - datetime(y, m, d)).days / TROPICAL_YEAR_DAYS)
    pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, False)
    return run_directions(make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=pts), datetime(y, m, d, h, mn), approx_age, rate_key, include_converse, node_c, axis_c, south_nodes, lilith_c)


@app.get("/timing", response_class=PlainTextResponse)
def timing(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None, target_time: Optional[str] = None, l1_limit: int = 0, node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    t_str, t_dt = resolve_target_datetime(target_date, target_time, validate_tz(tz))
    birth_local, approx_age = datetime(y, m, d, h, mn), max(0.0, (t_dt - datetime(y, m, d)).days / TROPICAL_YEAR_DAYS)
    pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, False)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=pts)
    sp_cached = None
    try:
        sp_cached = compute_progressions_bundle(natal_s, t_str)
    except Exception:
        pass
    blocks = []
    for title, fn in [
        ("ANNUAL PROFECTIONS (WHOLE SIGN)", lambda: run_profections(y, m, d, h, mn, lat, lng, tz, t_str)),
        ("FIRDARIA", lambda: run_firdaria(natal_s, t_str)),
        ("ZODIACAL RELEASING", lambda: run_zr(natal_s, y, m, d, t_dt, t_str, lot="both", l1_limit=l1_limit)),
        ("SECONDARY PROGRESSIONS", lambda: run_progressions(natal_s, t_str, node_c, axis_c, south_nodes, lilith_c, sp=sp_cached)),
        ("SOLAR ARC", lambda: run_solar_arc(natal_s, t_str, node_c, axis_c, south_nodes, lilith_c, sp=sp_cached)),
        ("PRIMARY DIRECTIONS", lambda: run_directions(natal_s, birth_local, approx_age, node=node_c, axis_aspects=axis_c, south_nodes=south_nodes, lilith=lilith_c)),
    ]:
        try:
            blocks.append(f"=== {title} ===\n" + fn())
        except Exception as e:
            blocks.append(f"=== {title} ===\n[ERROR: {type(e).__name__}: {e}]")
    return "\n\n".join(blocks)


@app.get("/return", response_class=PlainTextResponse)
def planetary_return(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, ry: int, rm: int, rd: int, rtype: str = "Solar", city: str = "Custom", nation: str = "Custom", hsys: str = "P", node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    city_c, nation_c, r_hsys, rtype_clean = (city or "Custom").strip() or "Custom", (nation or "Custom").strip() or "Custom", (hsys or "P").strip().upper(), rtype.strip().capitalize()
    if rtype_clean not in ("Solar", "Lunar"):
        raise HTTPException(status_code=400, detail="rtype must be 'Solar' or 'Lunar'.")
    subj_pts = get_effective_points(node_c, lilith_c, south_nodes, "all", False)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city_c, nation_c, "P", subj_pts)
    ret_seed = natal_s if r_hsys == "P" else make_subj("NatalReturnSeed", y, m, d, h, mn, lat, lng, tz, city_c, nation_c, r_hsys, subj_pts)
    ret_s = PlanetaryReturnFactory(ret_seed, city=city_c, nation=nation_c, lng=lng, lat=lat, tz_str=tz, online=False, calculate_dignities=True).next_return_from_date(ry, rm, rd, return_type=rtype_clean)
    ret_s.city, ret_s.nation = city_c, nation_c
    plac_n, cusps_r = [getattr(natal_s, a).abs_pos for a in HOUSE_ATTRS], [getattr(ret_s, a).abs_pos for a in HOUSE_ATTRS]
    chart = ChartDataFactory.create_return_chart_data(natal_subject=natal_s, return_subject=ret_s, include_house_comparison=True, active_points=asp_pts, active_aspects=REL_ASPECTS)
    return enrich_xml(to_context(chart), [{"subj": natal_s, "plac": plac_n, "hsys": "P", "city": city_c, "nation": nation_c, "role": "normal"}, {"subj": ret_s, "plac": cusps_r, "hsys": r_hsys, "city": city_c, "nation": nation_c, "role": "return", "overlay_subj": natal_s, "overlay_plac": plac_n}], False, node_c, axis_c, south_nodes, lilith_c, asp_pts)


@app.get("/relationship", response_class=PlainTextResponse)
def relationship(y1: int, m1: int, d1: int, h1: int, mn1: int, lat1: float, lng1: float, tz1: str, y2: int, m2: int, d2: int, h2: int, mn2: int, lat2: float, lng2: float, tz2: str, city1: str = "PersonA", city2: str = "PersonB", node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    validate_tz(tz1); validate_tz(tz2)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    c1, c2 = (city1 or "PersonA").strip() or "PersonA", (city2 or "PersonB").strip() or "PersonB"
    subj_pts = get_effective_points(node_c, lilith_c, south_nodes, "all", False)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    a, b = make_subj("PersonA", y1, m1, d1, h1, mn1, lat1, lng1, tz1, c1, active_points=subj_pts), make_subj("PersonB", y2, m2, d2, h2, mn2, lat2, lng2, tz2, c2, active_points=subj_pts)
    plac_a, plac_b = [getattr(a, x).abs_pos for x in HOUSE_ATTRS], [getattr(b, x).abs_pos for x in HOUSE_ATTRS]
    syn = ChartDataFactory.create_synastry_chart_data(a, b, active_points=asp_pts, active_aspects=REL_ASPECTS)
    cf = CompositeSubjectFactory(a, b, house_anchor="auto")
    mid_s, dav_s = cf.get_midpoint_composite_subject_model(), cf.get_davison_composite_subject_model()
    plac_m, plac_d = [getattr(mid_s, x).abs_pos for x in HOUSE_ATTRS], [getattr(dav_s, x).abs_pos for x in HOUSE_ATTRS]
    mid, dav = ChartDataFactory.create_composite_chart_data(mid_s, active_points=asp_pts, active_aspects=REL_ASPECTS), ChartDataFactory.create_composite_chart_data(dav_s, active_points=asp_pts, active_aspects=REL_ASPECTS)
    return (
        "=== SYNASTRY ===\n" + enrich_xml(to_context(syn), [{"subj": a, "plac": plac_a, "hsys": "P", "city": c1, "nation": "Custom", "role": "normal"}, {"subj": b, "plac": plac_b, "hsys": "P", "city": c2, "nation": "Custom", "role": "normal"}], False, node_c, axis_c, south_nodes, lilith_c, asp_pts)
        + "\n\n=== MIDPOINT COMPOSITE ===\n" + enrich_xml(to_context(mid), [{"subj": mid_s, "plac": plac_m, "hsys": "P", "role": "normal"}], False, node_c, axis_c, south_nodes, lilith_c, asp_pts)
        + "\n\n=== DAVISON ===\n" + enrich_xml(to_context(dav), [{"subj": dav_s, "plac": plac_d, "hsys": "P", "role": "normal"}], False, node_c, axis_c, south_nodes, lilith_c, asp_pts)
    )


@app.get("/eclipses", response_class=PlainTextResponse)
def eclipses(start_year: int = 2026, count: int = 6, orb: float = 3.0, y: Optional[int] = None, m: Optional[int] = None, d: Optional[int] = None, h: Optional[int] = None, mn: Optional[int] = None, lat: Optional[float] = None, lng: Optional[float] = None, tz: Optional[str] = None, node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False):
    res = EclipseFactory.search_global(start_year=start_year, count=count)
    if all(v is None for v in (y, m, d, h, mn, lat, lng, tz)):
        return res.model_dump_json(indent=2)
    if any(v is None for v in (y, m, d, h, mn, lat, lng, tz)):
        raise HTTPException(status_code=400, detail="When computing natal eclipses, all of y, m, d, h, mn, lat, lng, tz are required (no default tz).")
    validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=asp_pts)
    plac_cusps, asc = [getattr(natal_s, a).abs_pos for a in HOUSE_ATTRS], natal_s.ascendant.abs_pos
    por_cusps = porphyry_cusps(asc, natal_s.medium_coeli.abs_pos)
    events = [("Solar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros) for e in res.solar_eclipses] + [("Lunar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros) for e in res.lunar_eclipses]
    events.sort(key=lambda x: x[2])
    lines = [f"=== ECLIPSES IN NATAL CHART (orb <= {orb:.2f}°, node={node_c}, axis_aspects={axis_c}) ===", "(Note: for Lunar eclipses, listed degree & aspects are from eclipsed Moon; Sun is 180° opposite)"]
    for kind, etype, dt, sgn, deg, lon, saros in events:
        hp, hw, ho = house_for_deg(lon, plac_cusps), whole_sign_house(lon, asc), house_for_deg(lon, por_cusps)
        if kind == "Lunar":
            opp = (lon + 180.0) % 360.0
            h_info = f"Moon[P:{hp}/WS:{hw}/O:{ho}] / Sun[P:{house_for_deg(opp, plac_cusps)}/WS:{whole_sign_house(opp, asc)}/O:{house_for_deg(opp, por_cusps)}]"
        else:
            h_info = f"House[P:{hp}/WS:{hw}/O:{ho}]"
        lines.append(f"{dt} | {kind} ({etype}) | {sgn} {deg:.2f}° (abs {lon:.2f}°) | Saros {saros} | {h_info}")
        hits = []
        for pt in asp_pts:
            obj = getattr(natal_s, pt.lower(), None)
            if obj is None or not should_keep_aspect(obj.name, "Eclipse", node_c, axis_c, south_nodes, lilith_c):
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
                lines.append(f"  - {aname} {pname} (orb {d_orb:.2f}°)" + (" [axis]" if canon_point_name(pname) in AXIS_NAMES else ""))
        else:
            lines.append("  - No natal aspects within orb")
    return "\n".join(lines)


@app.get("/report", response_class=PlainTextResponse)
def markdown_report(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    city: str = "Custom", nation: str = "Custom", target_date: Optional[str] = None, target_time: Optional[str] = None,
    sy: Optional[int] = None, sm: Optional[int] = None, sd: Optional[int] = None,
    ey: Optional[int] = None, em: Optional[int] = None, ed: Optional[int] = None,
    ry: Optional[int] = None, rm: Optional[int] = None, rd: Optional[int] = None,
    lry: Optional[int] = None, lrm: Optional[int] = None, lrd: Optional[int] = None,
    rtype: str = "Solar", hsys: str = "P", eclipse_year: Optional[int] = None, eclipse_count: int = 4, orb: float = 3.0,
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true", south_nodes: bool = False, l1_limit: int = 0,
    sections: str = "natal,houses,lots,aspects,timing,transit,return,eclipses",
    y2: Optional[int] = None, m2: Optional[int] = None, d2: Optional[int] = None, h2: Optional[int] = None, mn2: Optional[int] = None,
    lat2: Optional[float] = None, lng2: Optional[float] = None, tz2: Optional[str] = None, city2: str = "PersonB",
):
    tz_info = validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    city_c, nation_c, hsys_c = (city or "Custom").strip() or "Custom", (nation or "Custom").strip() or "Custom", (hsys or "P").strip().upper()
    t_str, t_dt = resolve_target_datetime(target_date, target_time, tz_info)
    req = {s.strip().lower() for s in sections.split(",") if s.strip()}
    if "all" in req:
        req.update({"natal", "houses", "lots", "aspects", "timing", "transit", "transit_range", "return", "eclipses", "relationship"})

    subj_pts = get_effective_points(node_c, lilith_c, south_nodes, "all", False)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    transit_pts = [p for p in subj_pts if canon_point_name(p) not in TRANSIT_DROP_NAMES]

    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city_c, nation_c, "P", subj_pts)
    plac_n = [getattr(natal_s, a).abs_pos for a in HOUSE_ATTRS]
    asc_n, mc_n = natal_s.ascendant.abs_pos, natal_s.medium_coeli.abs_pos
    ws_n, por_n = whole_sign_cusps(asc_n), porphyry_cusps(asc_n, mc_n)
    sect_str = "Day (diurnal)" if getattr(natal_s, "is_diurnal", True) else "Night (nocturnal)"
    lp = getattr(natal_s, "lunar_phase", None)
    lp_name = getattr(lp, "lunar_phase_name", None) or getattr(lp, "name", None) or "-"

    out = [
        f"# Raport Astrologiczny ({city_c}, {y:04d}-{m:02d}-{d:02d} {h:02d}:{mn:02d} {tz})",
        f"- **Współrzędne:** {lat}, {lng} | **Sekta:** {sect_str} | **Faza Księżyca:** {lp_name}",
        f"- **Data analizy:** {t_dt.strftime('%Y-%m-%d %H:%M')} | **Filtry:** node={node_c}, axis_aspects={axis_c}, lilith={lilith_c}",
    ]

    if "natal" in req:
        try:
            out.append("\n## 1. Wykres Natalny\n")
            out.append(md_table(["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "P", "WS", "O", "Godność (6P/Avelar)", "Peregryna", "Rydwan", "Faza Słońca", "Term", "Twarz", "Sekta", "Hayz"], md_subject_points_rows(natal_s, subj_pts, plac_n, True)))
        except Exception as e:
            out.append(f"\n## 1. Wykres Natalny\n[ERROR: {e}]")

    if "houses" in req:
        try:
            h_rows = []
            for idx_h in range(12):
                h_num = idx_h + 1
                _, sp, dp = sign_and_deg(plac_n[idx_h]); _, sw, dw = sign_and_deg(ws_n[idx_h]); _, so, do = sign_and_deg(por_n[idx_h])
                h_rows.append([f"{h_num} ({HOUSE_NAMES[h_num]})", f"{sp} {dp:.2f}° ({plac_n[idx_h]:.2f}°)", DOMICILE[sp], f"{sw} {dw:.2f}° ({ws_n[idx_h]:.2f}°)", DOMICILE[sw], f"{so} {do:.2f}° ({por_n[idx_h]:.2f}°)", DOMICILE[so]])
            out.append("\n## 2. Kuspy Domów (Placidus / Whole Sign / Porphyry)\n")
            out.append(md_table(["Dom", "Placidus", "Władca P", "Whole Sign", "Władca WS", "Porphyry", "Władca O"], h_rows))
        except Exception as e:
            out.append(f"\n## 2. Kuspy Domów\n[ERROR: {e}]")

    if "lots" in req:
        try:
            lots = compute_17_lots(natal_s, plac_n, por_n)
            out.append("\n## 3. 17 Tradycyjnych Lotów\n")
            out.append(md_table(["Lot", "Znak", "Stopień", "Abs", "P", "WS", "O", "Władca", "Term", "Formuła"], [[x["name"], x["sign"], f"{x['position']}°", f"{x['abs_pos']}°", x["natal_placidus_house"], x["natal_whole_sign_house"], x["natal_porphyry_house"], x["ruler"], x["term_lord"], x["formula"]] for x in lots]))
        except Exception as e:
            out.append(f"\n## 3. 17 Tradycyjnych Lotów\n[ERROR: {e}]")

    if "aspects" in req:
        try:
            a_rows = md_aspect_rows(ChartDataFactory.create_natal_chart_data(natal_s, active_points=asp_pts, active_aspects=FULL_ASPECTS).aspects, node_c, axis_c, south_nodes, lilith_c)
            out.append(f"\n## 4. Aspekty Natalne ({len(a_rows)})\n")
            out.append(md_table(["Punkt 1", "Aspekt", "Punkt 2", "Orb", "Ruch", "Oś"], a_rows))
        except Exception as e:
            out.append(f"\n## 4. Aspekty Natalne\n[ERROR: {e}]")

    if "timing" in req or any(k in req for k in ("profections", "firdaria", "zr", "progressions", "solar_arc", "directions")):
        out.append("\n## 5. Timing & Time Lords\n")
        do_all_t = "timing" in req
        sp_cached = None
        if do_all_t or "progressions" in req or "solar_arc" in req:
            try:
                sp_cached = compute_progressions_bundle(natal_s, t_str)
            except Exception:
                pass
        if do_all_t or "profections" in req:
            try:
                out.append("### Profekcje Roczne (Whole Sign)\n~~~text\n" + run_profections(y, m, d, h, mn, lat, lng, tz, t_str) + "\n~~~")
            except Exception as e:
                out.append(f"### Profekcje Roczne\n[ERROR: {e}]")
        if do_all_t or "firdaria" in req:
            try:
                out.append("### Firdaria\n~~~text\n" + run_firdaria(natal_s, t_str) + "\n~~~")
            except Exception as e:
                out.append(f"### Firdaria\n[ERROR: {e}]")
        if do_all_t or "zr" in req:
            try:
                out.append("### Zodiacal Releasing (Valens 360d + Native)\n~~~text\n" + run_zr(natal_s, y, m, d, t_dt, t_str, "both", l1_limit) + "\n~~~")
            except Exception as e:
                out.append(f"### Zodiacal Releasing\n[ERROR: {e}]")
        if do_all_t or "progressions" in req:
            try:
                prog_s = sp_cached.progressed_subject
                plac_p = [getattr(prog_s, a).abs_pos for a in HOUSE_ATTRS]
                out.append("### Progresje Wtórne\n" + md_table(["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "Prog H", "Nat P", "Nat WS", "Nat O"], md_subject_points_rows(prog_s, subj_pts, plac_p, False, natal_s, plac_n, "P")))
                out.append("\n**Aspekty Progresywno-Natalne:**\n" + md_table(["Progres", "Aspekt", "Natal", "Orb", "Ruch", "Oś"], md_aspect_rows(sp_cached.progressed_to_natal_aspects, node_c, axis_c, south_nodes, lilith_c)))
            except Exception as e:
                out.append(f"### Progresje Wtórne\n[ERROR: {e}]")
        if do_all_t or "solar_arc" in req:
            try:
                sa = SolarArcFactory.compute(natal_s, target_iso_utc_datetime=f"{t_str}T12:00:00Z")
                prog_keys = {(canon_point_name(extract_aspect_tuple(a)[0]), canon_point_name(extract_aspect_tuple(a)[1]), extract_aspect_tuple(a)[2].lower()) for a in (getattr(sp_cached, "progressed_to_natal_aspects", []) or []) if should_keep_aspect(extract_aspect_tuple(a)[0], extract_aspect_tuple(a)[1], node_c, axis_c, south_nodes, lilith_c)}
                sa_rows = []
                for dp in sa.directed_points:
                    dn = canon_point_name(str(getattr(dp, "name", None) or getattr(dp, "point", "?")))
                    if should_keep_point_in_tree(dn, node_c, south_nodes, lilith_c):
                        sa_rows.append([dn, str(getattr(dp, "natal_sign", "-")), f"{getattr(dp, 'directed_sign', '-')} {float(getattr(dp, 'directed_position', 0.0)):.2f}°", f"{float(getattr(dp, 'directed_abs_pos', 0.0)):.2f}°", "yes" if getattr(dp, "sign_changed", False) else ""])
                out.append(f"### Solar Arc ({sa.solar_arc:.4f}°)\n" + md_table(["Punkt", "Natal Znak", "Dyrekcja", "Abs", "Zmiana znaku"], sa_rows))
                out.append("\n**Aspekty Solar Arc -> Natal:**\n" + md_table(["Dyrekcja", "Aspekt", "Natal", "Orb", "Ruch", "Oś", "W progresjach"], md_aspect_rows(sa.directed_to_natal_aspects, node_c, axis_c, south_nodes, lilith_c, prog_keys)))
            except Exception as e:
                out.append(f"### Solar Arc\n[ERROR: {e}]")
        if do_all_t or "directions" in req:
            try:
                birth_local, approx_age = datetime(y, m, d, h, mn), max(0.0, (t_dt - datetime(y, m, d)).days / TROPICAL_YEAR_DAYS)
                pds = PrimaryDirectionsFactory.compute(natal_s, max_years=max(60.0, approx_age + 10.0), rate_key="ptolemy")
                pd_rows = [["Converse" if x.is_converse else "Direct", f"{x.direction_years:.2f}y", f"{x.arc:.2f}°", (birth_local + timedelta(days=x.direction_years * TROPICAL_YEAR_DAYS)).strftime("%Y-%m-%d"), str(x.promissor), str(x.aspect), str(x.significator)] for x in pds if (approx_age - 3.0) <= x.direction_years <= (approx_age + 5.0) and should_keep_aspect(str(x.promissor), str(x.significator), node_c, axis_c, south_nodes, lilith_c)]
                out.append(f"### Dyrekcje Prymarne (Placidus Semi-Arc, okno wieku {approx_age:.1f})\n" + md_table(["Kierunek", "Wiek", "Łuk", "Data", "Promisor", "Aspekt", "Sygnifikator"], pd_rows[:60]))
            except Exception as e:
                out.append(f"### Dyrekcje Prymarne\n[ERROR: {e}]")

    if "transit" in req:
        try:
            trans_s = make_subj("Transit", t_dt.year, t_dt.month, t_dt.day, t_dt.hour, t_dt.minute, lat, lng, tz, city_c, nation_c, hsys_c, subj_pts)
            cusps_t = [getattr(trans_s, a).abs_pos for a in HOUSE_ATTRS]
            out.append(f"\n## 6. Tranzyty na {t_dt.strftime('%Y-%m-%d %H:%M')}\n")
            out.append(md_table(
                ["Punkt tranzyt.", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "Nat P", "Nat WS", "Nat O"],
                md_subject_points_rows(trans_s, transit_pts, cusps_t, False, natal_s, plac_n, hsys_c, include_own_h=False),
            ))
            out.append("\n**Aspekty Tranzyt -> Natal:**\n" + md_table(["Tranzyt", "Aspekt", "Natal", "Orb", "Ruch", "Oś"], md_aspect_rows(ChartDataFactory.create_transit_chart_data(natal_s, trans_s, active_points=asp_pts, active_aspects=TRANSIT_ASPECTS).aspects, node_c, axis_c, south_nodes, lilith_c, is_transit=True)))
        except Exception as e:
            out.append(f"\n## 6. Tranzyty\n[ERROR: {e}]")

    if "transit_range" in req:
        try:
            s_dt = datetime(t_dt.year, t_dt.month, t_dt.day) if None in (sy, sm, sd, ey, em, ed) else datetime(sy, sm, sd)
            e_dt = (s_dt + timedelta(days=30)) if None in (sy, sm, sd, ey, em, ed) else datetime(ey, em, ed)
            span = (e_dt - s_dt).days
            if 0 <= span <= 366:
                ephem = EphemerisDataFactory(start_datetime=s_dt, end_datetime=e_dt, step_type=("hours" if span <= 45 else "days"), step=(6 if span <= 45 else 1), lat=lat, lng=lng, tz_str=tz, active_points=asp_pts)
                tr_res = TransitsTimeRangeFactory(natal_s, ephem.get_ephemeris_data_as_astrological_subjects(), active_points=asp_pts, active_aspects=TRANSIT_ASPECTS).get_transit_events(refine_exact_moments=True)
                tr_rows = [[canon_point_name(ev.p1_name), ev.aspect, canon_point_name(ev.p2_name), str(ev.exact_moment), f"{ev.min_orb:.3f}°", f"{ev.applying_start} .. {ev.separating_end}", "yes" if (canon_point_name(ev.p1_name) in AXIS_NAMES or canon_point_name(ev.p2_name) in AXIS_NAMES) else ""] for ev in tr_res.events if canon_point_name(ev.p1_name) not in TRANSIT_DROP_NAMES and should_keep_aspect(ev.p1_name, ev.p2_name, node_c, axis_c, south_nodes, lilith_c)]
                out.append(f"\n## 7. Kulminacje Tranzytów (p1=Tranzyt -> p2=Natal; np. 'Moon conjunction Sun' = tranzyt Księżyca do natalnego Słońca | {s_dt.strftime('%Y-%m-%d')} .. {e_dt.strftime('%Y-%m-%d')})\n" + md_table(["Tranzyt", "Aspekt", "Natal", "Ścisły moment", "Min orb", "Okno", "Oś"], tr_rows))
        except Exception as e:
            out.append(f"\n## 7. Kulminacje Tranzytów\n[ERROR: {e}]")

    if "return" in req:
        try:
            rtype_l = rtype.strip().lower()
            ret_types = ("Solar", "Lunar") if rtype_l == "both" else (rtype.strip().capitalize(),)
            ret_seed = natal_s if hsys_c == "P" else make_subj("NatalSeed", y, m, d, h, mn, lat, lng, tz, city_c, nation_c, hsys_c, subj_pts)
            rf = PlanetaryReturnFactory(ret_seed, city=city_c, nation=nation_c, lng=lng, lat=lat, tz_str=tz, online=False, calculate_dignities=True)
            out.append("\n## 8. Zwroty (Return)\n")
            for rt in ret_types:
                if rt not in ("Solar", "Lunar"):
                    continue
                if rt == "Lunar":
                    if None not in (lry, lrm, lrd):
                        ry_u, rm_u, rd_u = lry, lrm, lrd
                    elif rtype_l != "both" and None not in (ry, rm, rd):
                        ry_u, rm_u, rd_u = ry, rm, rd
                    else:
                        ry_u, rm_u, rd_u = t_dt.year, t_dt.month, 1
                else:
                    if None not in (ry, rm, rd):
                        ry_u, rm_u, rd_u = ry, rm, rd
                    else:
                        b_ref = safe_bday_minus_one(t_dt.year, m, d)
                        if b_ref > datetime(t_dt.year, t_dt.month, t_dt.day):
                            b_ref = safe_bday_minus_one(t_dt.year - 1, m, d)
                        ry_u, rm_u, rd_u = b_ref.year, b_ref.month, b_ref.day
                ret_s = rf.next_return_from_date(ry_u, rm_u, rd_u, return_type=rt)
                cusps_r = [getattr(ret_s, a).abs_pos for a in HOUSE_ATTRS]
                ret_dt_str = getattr(ret_s, "iso_formatted_local_datetime", None) or f"{ry_u:04d}-{rm_u:02d}-{rd_u:02d}+"
                out.append(f"### {rt} Return ({ret_dt_str}, hsys={hsys_c})\n")
                out.append(md_table(["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", f"Ret H ({hsys_c})", "Nat P", "Nat WS", "Nat O"], md_subject_points_rows(ret_s, subj_pts, cusps_r, False, natal_s, plac_n, hsys_c)))
                out.append(f"\n**Aspekty {rt} Return -> Natal:**\n" + md_table(["Zwrot", "Aspekt", "Natal", "Orb", "Ruch", "Oś"], md_aspect_rows(ChartDataFactory.create_return_chart_data(natal_subject=natal_s, return_subject=ret_s, include_house_comparison=True, active_points=asp_pts, active_aspects=REL_ASPECTS).aspects, node_c, axis_c, south_nodes, lilith_c, second_first=True)))
        except Exception as e:
            out.append(f"\n## 8. Zwroty (Return)\n[ERROR: {e}]")

    if "eclipses" in req:
        try:
            ey_use = eclipse_year if eclipse_year is not None else t_dt.year
            e_res = EclipseFactory.search_global(start_year=ey_use, count=eclipse_count)
            evs = sorted([("Solar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros) for e in e_res.solar_eclipses] + [("Lunar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros) for e in e_res.lunar_eclipses], key=lambda x: x[2])
            e_rows = []
            for kind, etype, dt_s, sgn, deg_s, lon, saros in evs:
                hp, hw, ho = house_for_deg(lon, plac_n), whole_sign_house(lon, asc_n), house_for_deg(lon, por_n)
                opp = (lon + 180.0) % 360.0
                h_txt = f"Moon P:{hp}/WS:{hw}/O:{ho} ; Sun P:{house_for_deg(opp, plac_n)}/WS:{whole_sign_house(opp, asc_n)}/O:{house_for_deg(opp, por_n)}" if kind == "Lunar" else f"P:{hp}/WS:{hw}/O:{ho}"
                hits = []
                for pt in asp_pts:
                    obj = getattr(natal_s, pt.lower(), None)
                    if obj is None or not should_keep_aspect(obj.name, "Eclipse", node_c, axis_c, south_nodes, lilith_c):
                        continue
                    pdeg = getattr(obj, "abs_pos", None)
                    if pdeg is None:
                        continue
                    diff = abs((lon - pdeg + 180.0) % 360.0 - 180.0)
                    for aname, angle in ECLIPSE_ASPECT_ANGLES:
                        do = abs(diff - angle)
                        if do <= orb:
                            hits.append((do, f"{aname} {obj.name} ({do:.2f}°)"))
                hits.sort(key=lambda x: x[0])
                e_rows.append([dt_s, kind, etype, f"{sgn} {deg_s:.2f}°", str(saros), h_txt, ", ".join(h[1] for h in hits) or "-"])
            out.append(f"\n## 9. Zaćmienia od {ey_use} (orb <= {orb:.1f}°)\n")
            out.append(md_table(["Data UTC", "Typ", "Rodzaj", "Pozycja", "Saros", "Domy (P/WS/O)", "Aspekty natalne"], e_rows))
        except Exception as e:
            out.append(f"\n## 9. Zaćmienia\n[ERROR: {e}]")

    if "relationship" in req:
        if None in (y2, m2, d2, h2, mn2, lat2, lng2, tz2):
            out.append("\n## 10. Relacje\n_Pominięto — podaj pełne dane Osoby B (y2..tz2), aby wyliczyć Synastrię, Kompozyt i Davisona._")
        else:
            try:
                validate_tz(tz2)
                b_subj = make_subj("PersonB", y2, m2, d2, h2, mn2, lat2, lng2, tz2, city2, active_points=subj_pts)
                syn_rows = md_aspect_rows(ChartDataFactory.create_synastry_chart_data(natal_s, b_subj, active_points=asp_pts, active_aspects=REL_ASPECTS).aspects, node_c, axis_c, south_nodes, lilith_c)
                cf = CompositeSubjectFactory(natal_s, b_subj, house_anchor="auto")
                mid_s, dav_s = cf.get_midpoint_composite_subject_model(), cf.get_davison_composite_subject_model()
                plac_m, plac_d = [getattr(mid_s, a).abs_pos for a in HOUSE_ATTRS], [getattr(dav_s, a).abs_pos for a in HOUSE_ATTRS]
                out.append(f"\n## 10. Relacje ({city_c} + {city2})\n")
                out.append("### Aspekty Synastrii\n" + md_table([city_c, "Aspekt", city2, "Orb", "Ruch", "Oś"], syn_rows))
                out.append("\n### Midpoint Composite\n" + md_table(["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "P", "WS", "O"], md_subject_points_rows(mid_s, subj_pts, plac_m, False)))
                out.append("\n### Wykres Davisona\n" + md_table(["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "P", "WS", "O"], md_subject_points_rows(dav_s, subj_pts, plac_d, False)))
            except Exception as e:
                out.append(f"\n## 10. Relacje\n[ERROR: {e}]")

    return "\n".join(out)


@app.get("/ui", response_class=HTMLResponse)
def web_ui():
    for cand in (Path(__file__).with_name("ui.html"), Path("ui.html"), Path("public/ui.html")):
        if cand.exists():
            return HTMLResponse(content=cand.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="Brak pliku ui.html w repozytorium.")
