import os

os.environ.setdefault("HOME", "/tmp")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp")

from datetime import datetime, timedelta, timezone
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
    EclipseFactory, EphemerisDataFactory, TransitsTimeRangeFactory,
    ReportGenerator, to_context,
)

app = FastAPI(title="Astro Raw Data API (Hellenistic + Arabic + Modern)")

TROPICAL_YEAR_DAYS = 365.2422
FIRDARIA_JULIAN_YEAR_DAYS = 365.25
AVG_MOON_SPEED = 13.176358

BASE_PLANETS = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
MINOR_AND_LOTS = ["Chiron", "Pholus", "Ceres", "Pallas", "Juno", "Vesta", "Pars_Fortunae", "Pars_Spiritus", "Vertex"]
ALL_4_AXES = ["Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli"]
PRIMARY_AXES = ["Ascendant", "Medium_Coeli"]

AXIS_NAMES = {"Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli"}
SECONDARY_AXIS_NAMES = {"Descendant", "Imum_Coeli"}
TRANSIT_DROP_NAMES = {"Vertex", "Anti_Vertex", "Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli", "Pars_Fortunae", "Pars_Spiritus"}
TRUE_NODE_NAMES = {"True_North_Lunar_Node", "True_South_Lunar_Node"}
MEAN_NODE_NAMES = {"Mean_North_Lunar_Node", "Mean_South_Lunar_Node"}
NORTH_NODE_NAMES = {"True_North_Lunar_Node", "Mean_North_Lunar_Node"}
SOUTH_NODE_NAMES = {"True_South_Lunar_Node", "Mean_South_Lunar_Node"}
LILITH_NAMES = {"True_Lilith", "Mean_Lilith"}
CLASSICAL_7 = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
MALEFICS = ("Mars", "Saturn")
BENEFICS = ("Venus", "Jupiter")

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
CARDINAL_START_BY_ELEMENT = {"Fire": 0, "Earth": 9, "Air": 6, "Water": 3}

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
CHALDEAN_DESC = ["Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon"]
PLANET_MOIETIES = {"Sun": 15.0, "Moon": 12.0, "Saturn": 9.0, "Jupiter": 9.0, "Mars": 8.0, "Venus": 7.0, "Mercury": 7.0}

FIRDARIA_DAY = [("Sun", 10), ("Venus", 8), ("Mercury", 13), ("Moon", 9), ("Saturn", 11), ("Jupiter", 12), ("Mars", 7), ("North_Node", 3), ("South_Node", 2)]
FIRDARIA_NIGHT_ABU_MASHAR = [("Moon", 9), ("Saturn", 11), ("Jupiter", 12), ("Mars", 7), ("Sun", 10), ("Venus", 8), ("Mercury", 13), ("North_Node", 3), ("South_Node", 2)]
FIRDARIA_NIGHT_BONATTI = [("Moon", 9), ("Saturn", 11), ("Jupiter", 12), ("Mars", 7), ("North_Node", 3), ("South_Node", 2), ("Sun", 10), ("Venus", 8), ("Mercury", 13)]

ZR_YEARS = {"Ari": 15, "Tau": 8, "Gem": 20, "Can": 25, "Leo": 19, "Vir": 20, "Lib": 8, "Sco": 15, "Sag": 12, "Cap": 27, "Aqu": 30, "Pis": 12}
assert len(ZR_YEARS) == 12
assert sum(ZR_YEARS.values()) == 211, "ZR cycle must sum to 211"
assert ZR_YEARS["Cap"] == 27, "Capricorn must be 27, not 30"

PTOLEMAIC_ANGLES = [("conjunction", 0.0), ("sextile", 60.0), ("square", 90.0), ("trine", 120.0), ("opposition", 180.0)]
ECLIPSE_ASPECT_ANGLES = PTOLEMAIC_ANGLES
STATION_SPEED_THRESHOLDS = {
    "Mercury": 0.15, "Venus": 0.10, "Mars": 0.05,
    "Jupiter": 0.03, "Saturn": 0.02, "Uranus": 0.015,
    "Neptune": 0.012, "Pluto": 0.01, "Chiron": 0.015,
}


# -------------------- VALIDATION & HELPERS -------------------- #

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


def validate_lilith_aspects_mode(lilith_aspects: str) -> str:
    la = (lilith_aspects or "walker").strip().lower()
    if la not in ("walker", "all"):
        raise HTTPException(status_code=400, detail="Parameter 'lilith_aspects' must be 'walker' or 'all'.")
    return la


def validate_axis_mode(axis_aspects: str) -> str:
    a = (axis_aspects or "primary").strip().lower()
    if a not in ("primary", "all"):
        raise HTTPException(status_code=400, detail="Parameter 'axis_aspects' must be 'primary' or 'all'.")
    return a


def validate_firdaria_tradition(tradition: str) -> str:
    t = (tradition or "abu_mashar").strip().lower()
    if t not in ("abu_mashar", "bonatti"):
        raise HTTPException(status_code=400, detail="Parameter 'firdaria_tradition' must be 'abu_mashar' or 'bonatti'.")
    return t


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


def local_to_utc_iso(dt_naive: datetime, tz_info: ZoneInfo) -> str:
    return dt_naive.replace(tzinfo=tz_info).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_local_iso(val, tz_info: ZoneInfo) -> str:
    if val is None:
        return "None"
    if isinstance(val, datetime):
        dt = val if val.tzinfo is not None else val.replace(tzinfo=timezone.utc)
        return dt.astimezone(tz_info).isoformat(timespec="seconds")
    s = str(val).strip()
    if not s or s.lower() == "none":
        return "None"
    s_norm = s[:-1] + "+00:00" if s.endswith("Z") else s
    try:
        dt = datetime.fromisoformat(s_norm)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(tz_info).isoformat(timespec="seconds")
    except ValueError:
        return s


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


# -------------------- ZODIAC, HOUSES & SUBDIVISIONS -------------------- #

def sign_and_deg(abs_pos: float) -> tuple[int, str, float]:
    abs_pos %= 360.0
    idx = int(abs_pos // 30.0) % 12
    return idx, SIGNS[idx], abs_pos - idx * 30.0


def angular_sep(deg1: float, deg2: float) -> float:
    return abs((deg1 - deg2 + 180.0) % 360.0 - 180.0)


def get_egyptian_term_lord(sign: str, deg_in_sign: float) -> str:
    for lord, end_deg in EGYPTIAN_TERMS[sign]:
        if deg_in_sign < end_deg:
            return lord
    return EGYPTIAN_TERMS[sign][-1][0]


def get_face_lord(sign_idx: int, deg_in_sign: float) -> str:
    return CHALDEAN_ORDER[(sign_idx * 3 + min(2, int(deg_in_sign // 10.0))) % 7]


def get_twelfth_part(abs_pos: float) -> tuple[str, float]:
    idx, _, deg = sign_and_deg(abs_pos)
    step = min(11, int(deg // 2.5))
    return SIGNS[(idx + step) % 12], (deg % 2.5) * 12.0


def get_ninth_part(abs_pos: float) -> tuple[str, float]:
    _, sgn, deg = sign_and_deg(abs_pos)
    span = 30.0 / 9.0
    step = min(8, int(deg // span))
    start_idx = CARDINAL_START_BY_ELEMENT[SIGN_ELEMENTS[sgn]]
    return SIGNS[(start_idx + step) % 12], (deg % span) * 9.0


def eval_via_combusta(abs_pos: float) -> str:
    pos = abs_pos % 360.0
    if 199.0 <= pos <= 213.0:
        return "15Lib-15Sco|19Lib-3Sco"
    if 195.0 <= pos <= 225.0:
        return "15Lib-15Sco"
    return ""


def eval_lunar_phase(subj) -> str:
    sun_pos = getattr(getattr(subj, "sun", None), "abs_pos", None)
    moon_pos = getattr(getattr(subj, "moon", None), "abs_pos", None)
    lp = getattr(subj, "lunar_phase", None)
    raw_name = getattr(lp, "moon_phase_name", None) or getattr(lp, "lunar_phase_name", None) or getattr(lp, "name", None)
    if sun_pos is None or moon_pos is None:
        return str(raw_name or "-")
    elong = (float(moon_pos) - float(sun_pos)) % 360.0
    direction = "waxing" if elong < 180.0 else "waning"
    if not raw_name:
        if elong < 45.0:
            raw_name = "New Moon"
        elif elong < 90.0:
            raw_name = "Waxing Crescent"
        elif elong < 135.0:
            raw_name = "First Quarter"
        elif elong < 180.0:
            raw_name = "Waxing Gibbous"
        elif elong < 225.0:
            raw_name = "Full Moon"
        elif elong < 270.0:
            raw_name = "Waning Gibbous"
        elif elong < 315.0:
            raw_name = "Last Quarter"
        else:
            raw_name = "Balsamic"
    return f"{raw_name} ({elong:.1f}°, {direction})"


def house_for_deg(deg: float, house_cusps: list[float]) -> int:
    deg = (deg + 1e-6) % 360.0
    for i in range(12):
        c1, c2 = house_cusps[i] % 360.0, house_cusps[(i + 1) % 12] % 360.0
        if (c1 < c2 and c1 <= deg < c2) or (c1 > c2 and (deg >= c1 or deg < c2)):
            return i + 1
    return 1


def near_cusp_info(deg: float, house_cusps: list[float]) -> tuple[Optional[int], Optional[float]]:
    h = house_for_deg(deg, house_cusps)
    next_h = (h % 12) + 1
    next_cusp = house_cusps[next_h - 1] % 360.0
    dist = (next_cusp - (deg % 360.0)) % 360.0
    if 0.0 < dist <= 5.0:
        return next_h, dist
    return None, None


def fmt_house_with_cusp(h: int, deg: float, house_cusps: Optional[list[float]], sys_code: str) -> str:
    if not house_cusps:
        return str(h)
    nh, dist = near_cusp_info(deg, house_cusps)
    if nh is not None and dist is not None:
        return f"{h} [NEAR_CUSP_{sys_code}:{nh} ({dist:.2f}°)]"
    return str(h)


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


def get_system_cusps(subj, hsys_target: str, y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str) -> Optional[list[float]]:
    if getattr(subj, "houses_system_identifier", "P") == hsys_target:
        return [getattr(subj, a).abs_pos for a in HOUSE_ATTRS]
    try:
        ref = AstrologicalSubjectFactory.from_birth_data(
            f"Ref_{hsys_target}", y, m, d, h, mn, lng=lng, lat=lat, tz_str=tz, online=False,
            houses_system_identifier=hsys_target, active_points=["Ascendant", "Medium_Coeli"],
        )
        return [getattr(ref, a).abs_pos for a in HOUSE_ATTRS]
    except Exception:
        return None


def get_placidus_cusps(subj, y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str) -> list[float]:
    cusps = get_system_cusps(subj, "P", y, m, d, h, mn, lat, lng, tz)
    return cusps if cusps is not None else [getattr(subj, a).abs_pos for a in HOUSE_ATTRS]


def get_alcabitius_cusps(subj, y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str) -> Optional[list[float]]:
    return get_system_cusps(subj, "B", y, m, d, h, mn, lat, lng, tz)


# -------------------- FILTERING & POINT RULES -------------------- #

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


def should_keep_aspect(
    p1: str, p2: str, node: str = "true", axis_aspects: str = "primary",
    south_nodes: bool = False, lilith: str = "true",
    lilith_aspects: str = "walker", asp_type: Optional[str] = None, orb: Optional[float] = None,
) -> bool:
    c1, c2 = canon_point_name(p1), canon_point_name(p2)
    if c1 in AXIS_NAMES and c2 in AXIS_NAMES:
        return False
    if axis_aspects == "primary" and (c1 in SECONDARY_AXIS_NAMES or c2 in SECONDARY_AXIS_NAMES):
        return False
    if not (should_keep_point_in_tree(c1, node=node, south_nodes=south_nodes, lilith=lilith) and should_keep_point_in_tree(c2, node=node, south_nodes=south_nodes, lilith=lilith)):
        return False
    if lilith_aspects == "walker" and (c1 in LILITH_NAMES or c2 in LILITH_NAMES):
        if asp_type is not None and asp_type.strip().lower() not in ("conjunction", "opposition"):
            return False
        if orb is not None and float(orb) > 3.0:
            return False
    return True


def is_dropped_transit_aspect(c1: str, is_transit: bool = False) -> bool:
    return is_transit and (c1 in TRANSIT_DROP_NAMES)


def aspect_extra_tags(
    c1: str, c2: str, asp: str, orb: float, axis_aspects: str = "primary",
    natal_echo_map: Optional[dict[tuple[str, str], tuple[str, float]]] = None,
    prof_sign: Optional[str] = None, prof_lord: Optional[str] = None,
    p1_sign: Optional[str] = None, p2_sign: Optional[str] = None,
    station_info: Optional[dict[str, list[dict]]] = None,
    exact_moment_iso: Optional[str] = None,
    is_transit: bool = False, is_return: bool = False,
) -> list[str]:
    tags: list[str] = []
    asp_l = (asp or "").strip().lower()
    if axis_aspects == "primary" and asp_l == "opposition":
        if c1 == "Ascendant" or c2 == "Ascendant":
            tags.append("[axis:DSC]")
        if c1 == "Medium_Coeli" or c2 == "Medium_Coeli":
            tags.append("[axis:IC]")
    if (c1 in NORTH_NODE_NAMES or c2 in NORTH_NODE_NAMES) and not (c1 in NORTH_NODE_NAMES and c2 in NORTH_NODE_NAMES):
        if asp_l == "opposition":
            tags.append("[conj South_Node]")
        elif asp_l == "conjunction":
            tags.append("[opp South_Node]")
    if natal_echo_map and (is_transit or is_return):
        hit = natal_echo_map.get((c1, c2)) or natal_echo_map.get((c2, c1))
        if hit:
            tags.append(f"[NATAL_ECHO: {hit[0]} {hit[1]:.2f}°]")
    if is_transit:
        if prof_lord:
            if c2 == prof_lord:
                tags.append("[PROF_LORD_TARGET]")
            if c1 == prof_lord:
                tags.append("[PROF_LORD_TRANSIT]")
        if prof_sign and ((p1_sign and p1_sign == prof_sign) or (p2_sign and p2_sign == prof_sign)):
            tags.append("[PROF_SIGN]")
        if station_info and c1 in station_info:
            for st in station_info[c1]:
                near_time = True
                if exact_moment_iso and st.get("dt"):
                    try:
                        d_ev = datetime.fromisoformat(exact_moment_iso[:19])
                        d_st = st["dt"].replace(tzinfo=None) if st["dt"].tzinfo is not None else st["dt"]
                        near_time = abs((d_ev - d_st).total_seconds()) <= 45 * 86400
                    except Exception:
                        near_time = True
                if near_time and orb <= 1.0:
                    _, st_sgn, st_deg = sign_and_deg(st["deg"])
                    tags.append(f"[STATION:{st['kind']} {st_sgn} {st_deg:.2f}°]")
                    tags.append("[STATION_HIT_12M]" if orb <= 0.20 else "[STATION_MISS_>12M]")
                    break
    return tags


# -------------------- CLASSICAL DIGNITIES & CONDITIONS (R1 / ITA) -------------------- #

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
        solar_dist = angular_sep(abs_pos, sun_pos)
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
        p_sect, p_gender = "diurnal", "masculine"
    elif planet in ("Moon", "Venus"):
        p_sect, p_gender = "nocturnal", "feminine"
    elif planet == "Mars":
        p_sect, p_gender = "nocturnal", "masculine"
    else:
        p_sect = "diurnal" if solar_orientation == "oriental" else "nocturnal"
        p_gender = "masculine" if solar_orientation == "oriental" else "feminine"

    in_sect = (p_sect == ("diurnal" if is_diurnal else "nocturnal"))
    above_hor = 0.0 < ((asc_pos - abs_pos) % 360.0) < 180.0
    own_hemisphere = bool(above_hor == is_diurnal) if p_sect == "diurnal" else bool(above_hor != is_diurnal)
    halb = bool(in_sect and above_hor)
    sign_is_masc = (idx % 2 == 0)
    gender_ok = (sign_is_masc if p_gender == "masculine" else (not sign_is_masc))
    hayz = bool(halb and gender_ok)

    tp_sgn, tp_deg = get_twelfth_part(abs_pos)
    np_sgn, np_deg = get_ninth_part(abs_pos)
    vc = eval_via_combusta(abs_pos)

    return {
        "dignity": dignity_label, "dignity_score": str(score), "avelar_score": str(avelar_score),
        "is_peregrine": str(is_peregrine).lower(), "is_chariot": str(is_chariot).lower(),
        "solar_dist_deg": f"{solar_dist:.2f}", "solar_phase": solar_phase, "solar_orientation": solar_orientation,
        "domicile_lord": dom, "exaltation_lord": ex or "None",
        "triplicity_lords": f"{trip[0]}/{trip[1]}/{trip[2]}", "sect_triplicity_lord": trip[0] if is_diurnal else trip[1],
        "term_lord": term, "face_lord": face, "in_sect": str(in_sect).lower(),
        "own_hemisphere": str(own_hemisphere).lower(), "halb": str(halb).lower(), "hayz": str(hayz).lower(),
        "twelfth_part": f"{tp_sgn} {tp_deg:.1f}°", "ninth_part": f"{np_sgn} {np_deg:.1f}°",
        "via_combusta": vc or "false",
    }


def is_applying(pos1: float, spd1: float, pos2: float, spd2: float, target_angle: float) -> bool:
    sep_now = abs(angular_sep(pos1, pos2) - target_angle)
    dt = 0.01
    sep_next = abs(angular_sep(pos1 + spd1 * dt, pos2 + spd2 * dt) - target_angle)
    return sep_next < sep_now


def eval_r1_conditions_and_relations(subj) -> dict:
    asc = float(subj.ascendant.abs_pos)
    sun_pos = float(subj.sun.abs_pos)
    nn_obj = getattr(subj, "true_north_lunar_node", None)
    nn_pos = float(nn_obj.abs_pos) if nn_obj is not None else None
    sn_pos = (nn_pos + 180.0) % 360.0 if nn_pos is not None else None

    pdata: dict[str, dict] = {}
    for p in CLASSICAL_7:
        obj = getattr(subj, p.lower(), None)
        if obj is None:
            continue
        pos = float(obj.abs_pos)
        spd = float(getattr(obj, "speed", 0.0) or 0.0)
        idx, sgn, deg = sign_and_deg(pos)
        pdata[p] = {
            "pos": pos, "spd": spd, "idx": idx, "sgn": sgn, "deg": deg,
            "ws_h": whole_sign_house(pos, asc),
            "lat": getattr(obj, "ecliptic_latitude", None),
            "tp_sgn": get_twelfth_part(pos)[0],
        }

    def points_between_in_zodiac(start_deg: float, end_deg: float, exclude: set[str]) -> list[str]:
        arc = (end_deg - start_deg) % 360.0
        hits = []
        for other, od in pdata.items():
            if other in exclude:
                continue
            d_o = (od["pos"] - start_deg) % 360.0
            if 0.0 < d_o < arc:
                hits.append(f"{other}(body)")
                continue
            for _, ang in PTOLEMAIC_ANGLES:
                ray = (od["pos"] + ang) % 360.0
                if 0.0 < (ray - start_deg) % 360.0 < arc:
                    hits.append(f"{other}({int(ang)}°)")
                    break
        return hits

    per_planet: dict[str, dict] = {}
    for p, pd in pdata.items():
        mal_list, bon_list, mit_list = [], [], []
        i_p, pos_p, spd_p = pd["idx"], pd["pos"], pd["spd"]
        orb_lim = 13.0 if p == "Moon" else 3.0

        for m in MALEFICS:
            if m == p or m not in pdata:
                continue
            md = pdata[m]
            i_m, pos_m, spd_m = md["idx"], md["pos"], md["spd"]
            sign_diff = (i_m - i_p) % 12
            sep_m = angular_sep(pos_p, pos_m)

            if sign_diff == 3 and abs(sep_m - 90.0) <= 3.0:
                mal_list.append(f"aktinobolia({m} 90° bw {abs(sep_m - 90.0):.2f}°)")
            for ang in (90.0, 180.0):
                d_ang = abs(sep_m - ang)
                if d_ang <= orb_lim and is_applying(pos_p, spd_p, pos_m, spd_m, ang):
                    mal_list.append(f"sunaphe({m} {int(ang)}° {d_ang:.2f}°)")
            if sep_m <= orb_lim and is_applying(pos_p, spd_p, pos_m, spd_m, 0.0):
                mal_list.append(f"kollesis({m} 0° {sep_m:.2f}°)")
            if sign_diff == 6:
                mal_list.append(f"diametros({m} 180°)")
            if (i_p - i_m) % 12 == 3:
                mal_list.append(f"kathuperteresis({m} 10th-sign)")

        host_p = DOMICILE[pd["sgn"]]
        if host_p in MALEFICS and host_p in pdata and pdata[host_p]["ws_h"] in (2, 6, 8, 12):
            mal_list.append(f"antanalusis({host_p} in WS {pdata[host_p]['ws_h']})")

        if p not in MALEFICS and "Mars" in pdata and "Saturn" in pdata:
            pm, ps = pdata["Mars"]["pos"], pdata["Saturn"]["pos"]
            im, isat = pdata["Mars"]["idx"], pdata["Saturn"]["idx"]
            enclosed_deg = ((pos_p - pm) % 360.0 <= 7.0 and (ps - pos_p) % 360.0 <= 7.0 and (ps - pm) % 360.0 <= 14.0)
            rev_deg = ((pos_p - ps) % 360.0 <= 7.0 and (pm - pos_p) % 360.0 <= 7.0 and (pm - ps) % 360.0 <= 14.0)
            same_sign_enc = (im == i_p == isat) and ((pm < pos_p < ps) or (ps < pos_p < pm))
            if enclosed_deg or rev_deg or same_sign_enc:
                st_d, en_d = (pm, ps) if (enclosed_deg or (same_sign_enc and pm < ps)) else (ps, pm)
                interveners = points_between_in_zodiac(st_d, en_d, {p, "Mars", "Saturn"})
                if interveners:
                    mit_list.append(f"mesembolesis({','.join(interveners)})")
                else:
                    mal_list.append("emperischesis(Mars-Saturn)")

        for b in BENEFICS:
            if b == p or b not in pdata:
                continue
            bd = pdata[b]
            i_b, pos_b, spd_b = bd["idx"], bd["pos"], bd["spd"]
            sign_diff = (i_b - i_p) % 12
            sep_b = angular_sep(pos_p, pos_b)

            if sign_diff in (2, 3, 4):
                ang_chk = {2: 60.0, 3: 90.0, 4: 120.0}[sign_diff]
                if abs(sep_b - ang_chk) <= 3.0:
                    bon_list.append(f"aktinobolia({b} {int(ang_chk)}° bw {abs(sep_b - ang_chk):.2f}°)")
            for ang in (60.0, 90.0, 120.0):
                d_ang = abs(sep_b - ang)
                if d_ang <= orb_lim and is_applying(pos_p, spd_p, pos_b, spd_b, ang):
                    bon_list.append(f"sunaphe({b} {int(ang)}° {d_ang:.2f}°)")
            if sep_b <= orb_lim and is_applying(pos_p, spd_p, pos_b, spd_b, 0.0):
                bon_list.append(f"kollesis({b} 0° {sep_b:.2f}°)")
            if sign_diff in (4, 8):
                bon_list.append(f"trigonon({b} 120°)")
            if (i_p - i_b) % 12 in (3, 4):
                bon_list.append(f"kathuperteresis({b} right)")

        if host_p in BENEFICS and host_p in pdata and pdata[host_p]["ws_h"] in (1, 10, 11, 5, 3, 7, 9):
            bon_list.append(f"good_host({host_p} WS {pdata[host_p]['ws_h']})")

        if p not in BENEFICS and "Venus" in pdata and "Jupiter" in pdata:
            pv, pj = pdata["Venus"]["pos"], pdata["Jupiter"]["pos"]
            if ((pos_p - pv) % 360.0 <= 7.0 and (pj - pos_p) % 360.0 <= 7.0) or ((pos_p - pj) % 360.0 <= 7.0 and (pv - pos_p) % 360.0 <= 7.0):
                bon_list.append("emperischesis(Venus-Jupiter)")

        if bon_list and mal_list:
            mit_list.append("parallel_bonification")
        if host_p != p and host_p in pdata:
            if (pdata[host_p]["idx"] - i_p) % 12 in (0, 2, 3, 4, 6, 8, 9, 10):
                mit_list.append(f"reception_dom({host_p})")
            if DOMICILE[pdata[host_p]["sgn"]] == p:
                mit_list.append(f"enallasso({host_p})")
        ex_info = EXALTATION.get(pd["sgn"])
        if ex_info and ex_info[0] != p and ex_info[0] in pdata:
            ex_host = ex_info[0]
            if (pdata[ex_host]["idx"] - i_p) % 12 in (0, 2, 3, 4, 6, 8, 9, 10):
                mit_list.append(f"reception_exalt({ex_host})")

        unmitigated = (len(mal_list) >= 2 and len(bon_list) == 0 and len(mit_list) == 0)
        per_planet[p] = {"maltreatments": mal_list, "bonifications": bon_list, "mitigations": mit_list, "unmitigated": unmitigated}

    moon_mis: list[str] = []
    if "Moon" in pdata:
        md = pdata["Moon"]
        m_pos, m_spd, m_deg, m_ws = md["pos"], md["spd"], md["deg"], md["ws_h"]
        s_elong = angular_sep(m_pos, sun_pos)
        if nn_pos is not None and (angular_sep(m_pos, nn_pos) <= 12.0 or angular_sep(m_pos, sn_pos) <= 12.0) and (s_elong <= 15.0 or abs(s_elong - 180.0) <= 15.0):
            moon_mis.append("1_eclipse_window")
        if s_elong <= 12.0:
            moon_mis.append(f"2_under_beams({s_elong:.1f}°)")
        if abs(s_elong - 180.0) <= 12.0 or abs(s_elong - 90.0) <= 6.0:
            moon_mis.append(f"3_sun_opp_sq({s_elong:.1f}°)")
        for m in MALEFICS:
            if m in pdata:
                sm_d = angular_sep(m_pos, pdata[m]["pos"])
                for ang in (0.0, 90.0, 180.0):
                    if abs(sm_d - ang) <= 8.0:
                        moon_mis.append(f"4_malefic({m} {int(ang)}°)")
                        break
        if md["tp_sgn"] in ("Cap", "Aqu", "Ari", "Sco"):
            moon_mis.append(f"5_twelfth_malefic({md['tp_sgn']})")
        if nn_pos is not None and (angular_sep(m_pos, nn_pos) <= 12.0 or angular_sep(m_pos, sn_pos) <= 12.0):
            moon_mis.append("6_with_nodes")
        if md["lat"] is None:
            moon_mis.append("7_lat_unavailable")
        elif float(md["lat"]) < 0.0:
            moon_mis.append(f"7_south_lat({float(md['lat']):.2f}°)")
        if eval_via_combusta(m_pos):
            moon_mis.append("8_via_combusta")
        t_lord = get_egyptian_term_lord(md["sgn"], m_deg)
        if m_deg >= 24.0 and t_lord in MALEFICS:
            moon_mis.append(f"9_end_of_sign_malefic_term({t_lord})")
        if m_spd < AVG_MOON_SPEED:
            moon_mis.append(f"10_slow_motion({m_spd:.2f}°/d)")
        if m_ws == 9:
            moon_mis.append("11_ninth_place_WS")

    relations: list[str] = []
    for fast_p in ("Moon", "Mercury", "Venus"):
        if fast_p not in pdata or pdata[fast_p]["spd"] <= 0:
            continue
        fd = pdata[fast_p]
        rem_deg = 30.0 - fd["deg"]
        t_exit = rem_deg / fd["spd"]
        hits_before_exit = []
        for other, od in pdata.items():
            if other == fast_p or abs(od["spd"]) >= abs(fd["spd"]):
                continue
            for aname, ang in PTOLEMAIC_ANGLES:
                steps = max(4, min(60, int(t_exit * 4)))
                prev_diff = angular_sep(fd["pos"], od["pos"]) - ang
                for s_i in range(1, steps + 1):
                    t_c = t_exit * (s_i / steps)
                    p1_c = (fd["pos"] + fd["spd"] * t_c) % 360.0
                    p2_c = (od["pos"] + od["spd"] * t_c) % 360.0
                    cur_diff = angular_sep(p1_c, p2_c) - ang
                    if prev_diff == 0.0 or (prev_diff * cur_diff <= 0.0 and abs(cur_diff - prev_diff) < 30.0):
                        hits_before_exit.append(f"{aname} {other}")
                        break
                    prev_diff = cur_diff
        if not hits_before_exit:
            relations.append(f"Void_of_Course_in_sign: {fast_p} (rem {rem_deg:.2f}°)")
        elif fast_p == "Moon":
            relations.append(f"Moon_next_aspects_in_sign: {', '.join(hits_before_exit)}")

    for p, pd in pdata.items():
        if not any(other != p and (pdata[other]["idx"] - pd["idx"]) % 12 in (0, 2, 3, 4, 6, 8, 9, 10) for other in pdata):
            relations.append(f"Feral: {p}")

    for p, pd in pdata.items():
        seps, apps = [], []
        for other, od in pdata.items():
            if other == p or abs(od["spd"]) >= abs(pd["spd"]):
                continue
            orb_max = max(PLANET_MOIETIES.get(p, 7.0), PLANET_MOIETIES.get(other, 7.0))
            sep_v = angular_sep(pd["pos"], od["pos"])
            for aname, ang in PTOLEMAIC_ANGLES:
                d = abs(sep_v - ang)
                if d <= orb_max:
                    if is_applying(pd["pos"], pd["spd"], od["pos"], od["spd"], ang):
                        apps.append((d, other, aname))
                    else:
                        seps.append((d, other, aname))
        if seps and apps:
            seps.sort(); apps.sort()
            if seps[0][1] != apps[0][1]:
                relations.append(f"Translation: {p} separates {seps[0][2]} {seps[0][1]} ({seps[0][0]:.2f}°) -> applies {apps[0][2]} {apps[0][1]} ({apps[0][0]:.2f}°)")

    for slow_p, sd in pdata.items():
        incoming = []
        for fast_p, fd in pdata.items():
            if fast_p == slow_p or abs(fd["spd"]) <= abs(sd["spd"]):
                continue
            orb_max = max(PLANET_MOIETIES.get(slow_p, 7.0), PLANET_MOIETIES.get(fast_p, 7.0))
            sep_v = angular_sep(fd["pos"], sd["pos"])
            for aname, ang in PTOLEMAIC_ANGLES:
                d = abs(sep_v - ang)
                if d <= orb_max and is_applying(fd["pos"], fd["spd"], sd["pos"], sd["spd"], ang):
                    incoming.append(f"{fast_p}({aname} {d:.2f}°)")
        if len(incoming) >= 2:
            relations.append(f"Collection: {slow_p} collects {' & '.join(incoming)}")

    seen_mr = set()
    for p1, d1 in pdata.items():
        for p2, d2 in pdata.items():
            if p1 >= p2 or (p1, p2) in seen_mr:
                continue
            h1, h2 = DOMICILE[d1["sgn"]], DOMICILE[d2["sgn"]]
            ex1 = (EXALTATION.get(d1["sgn"]) or (None,))[0]
            ex2 = (EXALTATION.get(d2["sgn"]) or (None,))[0]
            vis = "configured" if (d2["idx"] - d1["idx"]) % 12 in (0, 2, 3, 4, 6, 8, 9, 10) else "aversion"
            if h1 == p2 and h2 == p1:
                seen_mr.add((p1, p2))
                relations.append(f"Mutual_Reception(domicile, {vis}): {p1}<->{p2}")
            elif ex1 == p2 and ex2 == p1:
                seen_mr.add((p1, p2))
                relations.append(f"Mutual_Reception(exaltation, {vis}): {p1}<->{p2}")

    return {"per_planet": per_planet, "moon_misfortunes": moon_mis, "relations": relations}


def find_prenatal_syzygy(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz_str: str) -> Optional[tuple[str, float]]:
    try:
        tz_info = ZoneInfo(tz_str)
        birth_local = datetime(y, m, d, h, mn, tzinfo=tz_info)
        start_local = (birth_local - timedelta(days=17)).replace(tzinfo=None)
        end_local = birth_local.replace(tzinfo=None)
        ephem = EphemerisDataFactory(
            start_datetime=start_local, end_datetime=end_local, step_type="days", step=1,
            lat=lat, lng=lng, tz_str=tz_str, active_points=["Sun", "Moon"],
        )
        subs = ephem.get_ephemeris_data_as_astrological_subjects()
        if not subs:
            return None
        samples = [(s.sun.abs_pos, s.moon.abs_pos, s.iso_formatted_utc_datetime) for s in subs]
        for idx in range(len(samples) - 1, 0, -1):
            s2, m2, t2 = samples[idx]
            s1, m1, t1 = samples[idx - 1]
            e1, e2 = (m1 - s1) % 360.0, (m2 - s2) % 360.0
            if e1 > 300.0 and e2 < 60.0:
                dt1 = datetime.fromisoformat(str(t1).replace("Z", "+00:00"))
                dt2 = datetime.fromisoformat(str(t2).replace("Z", "+00:00"))
                frac = (360.0 - e1) / ((360.0 - e1) + e2 + 1e-9)
                dt_syz = (dt1 + (dt2 - dt1) * frac).astimezone(tz_info)
                syz_s = make_subj("Syzygy", dt_syz.year, dt_syz.month, dt_syz.day, dt_syz.hour, dt_syz.minute, lat, lng, tz_str, active_points=["Sun", "Moon"])
                return "New_Moon", float(syz_s.moon.abs_pos)
            if e1 < 180.0 <= e2:
                dt1 = datetime.fromisoformat(str(t1).replace("Z", "+00:00"))
                dt2 = datetime.fromisoformat(str(t2).replace("Z", "+00:00"))
                frac = (180.0 - e1) / ((e2 - e1) + 1e-9)
                dt_syz = (dt1 + (dt2 - dt1) * frac).astimezone(tz_info)
                syz_s = make_subj("Syzygy", dt_syz.year, dt_syz.month, dt_syz.day, dt_syz.hour, dt_syz.minute, lat, lng, tz_str, active_points=["Sun", "Moon"])
                return "Full_Moon", float(syz_s.moon.abs_pos)
        return None
    except Exception:
        return None


def score_degree_almuten(abs_pos: float, is_diurnal: bool) -> dict[str, int]:
    idx, sgn, deg = sign_and_deg(abs_pos)
    scores = {p: 0 for p in CLASSICAL_7}
    scores[DOMICILE[sgn]] += 5
    ex_info = EXALTATION.get(sgn)
    if ex_info:
        scores[ex_info[0]] += 4
    trip_lords = TRIPLICITY[SIGN_ELEMENTS[sgn]]
    scores[trip_lords[0] if is_diurnal else trip_lords[1]] += 3
    scores[get_egyptian_term_lord(sgn, deg)] += 2
    scores[get_face_lord(idx, deg)] += 1
    return scores


def eval_al_mubtazz_and_hylaj(subj, plac_cusps: list[float], syzygy_info: Optional[tuple[str, float]] = None) -> dict:
    is_day = bool(getattr(subj, "is_diurnal", True))
    asc = float(subj.ascendant.abs_pos)
    sun_pos = float(subj.sun.abs_pos)
    moon_pos = float(subj.moon.abs_pos)
    fort_pos = (asc + moon_pos - sun_pos) % 360.0 if is_day else (asc + sun_pos - moon_pos) % 360.0

    key_points: list[tuple[str, float]] = [("Sun", sun_pos), ("Moon", moon_pos), ("Ascendant", asc), ("Fortune", fort_pos)]
    if syzygy_info is not None:
        key_points.append((f"Syzygy({syzygy_info[0]})", syzygy_info[1]))

    point_winners: list[dict] = []
    figuris_totals = {p: 0 for p in CLASSICAL_7}
    for pname, ppos in key_points:
        sc = score_degree_almuten(ppos, is_day)
        for k, v in sc.items():
            figuris_totals[k] += v
        top_v = max(sc.values())
        winners = [k for k, v in sc.items() if v == top_v and v > 0]
        _, sgn, deg = sign_and_deg(ppos)
        point_winners.append({
            "point": pname, "pos": f"{sgn} {deg:.2f}°",
            "winner": "/".join(winners) if winners else "-", "score": str(top_v),
            "breakdown": ", ".join(f"{k}:{v}" for k, v in sorted(sc.items(), key=lambda x: -x[1]) if v > 0),
        })

    for p in CLASSICAL_7:
        obj = getattr(subj, p.lower(), None)
        if obj is not None:
            ws_h = whole_sign_house(float(obj.abs_pos), asc)
            figuris_totals[p] += {1: 12, 10: 11, 7: 10, 4: 9, 11: 8, 5: 7, 2: 6, 9: 5, 8: 4, 3: 3, 12: 2, 6: 1}.get(ws_h, 0)

    top_fig = max(figuris_totals.values())
    fig_winners = [k for k, v in figuris_totals.items() if v == top_fig]

    valid_h = {1, 2, 4, 5, 7, 8, 9, 10, 11}
    if is_day and house_for_deg(sun_pos, plac_cusps) in valid_h:
        hylaj_cand, hylaj_pos = f"Sun (P:{house_for_deg(sun_pos, plac_cusps)})", sun_pos
    elif (not is_day) and house_for_deg(moon_pos, plac_cusps) in valid_h:
        hylaj_cand, hylaj_pos = f"Moon (P:{house_for_deg(moon_pos, plac_cusps)})", moon_pos
    elif is_day and house_for_deg(moon_pos, plac_cusps) in valid_h:
        hylaj_cand, hylaj_pos = f"Moon (P:{house_for_deg(moon_pos, plac_cusps)})", moon_pos
    elif (not is_day) and house_for_deg(sun_pos, plac_cusps) in valid_h:
        hylaj_cand, hylaj_pos = f"Sun (P:{house_for_deg(sun_pos, plac_cusps)})", sun_pos
    else:
        hylaj_cand, hylaj_pos = "Ascendant (or Syzygy/Fortune)", asc

    h_idx, _, _ = sign_and_deg(hylaj_pos)
    h_scores = score_degree_almuten(hylaj_pos, is_day)
    kad_list = []
    for p, sc_v in sorted(h_scores.items(), key=lambda x: -x[1]):
        if sc_v <= 0:
            continue
        p_obj = getattr(subj, p.lower(), None)
        if p_obj is None:
            continue
        p_idx, _, _ = sign_and_deg(float(p_obj.abs_pos))
        if (p_idx - h_idx) % 12 in (0, 2, 3, 4, 6, 8, 9, 10):
            kad_list.append(f"{p} (pts:{sc_v}, WS:{whole_sign_house(float(p_obj.abs_pos), asc)})")

    return {
        "point_winners": point_winners,
        "almuten_figuris": f"{'/'.join(fig_winners)} ({top_fig} pts)",
        "figuris_ranking": ", ".join(f"{k}:{v}" for k, v in sorted(figuris_totals.items(), key=lambda x: -x[1])),
        "hylaj_candidate": hylaj_cand,
        "kadkhudah_candidates": ", ".join(kad_list) if kad_list else "None configured",
    }


# -------------------- LOTS (17 + MARRIAGE M/K VARIANTS) -------------------- #

def compute_lots(subj, plac_cusps: list[float], por_cusps: list[float], alc_cusps: Optional[list[float]] = None) -> list[dict]:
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
        ("Marriage", (asc + ven - sat) % 360.0, "ASC + Venus - Saturn (Hermes Men, unreversed)"),
        ("Marriage_Women_Hermes", (asc + sat - ven) % 360.0, "ASC + Saturn - Venus (Hermes Women, unreversed)"),
        ("Marriage_Men_Valens", (asc + ven - sun) % 360.0 if is_day else (asc + sun - ven) % 360.0, "ASC + Venus - Sun (day) / rev (night) [Valens]"),
        ("Marriage_Women_Valens", (asc + mar - moon) % 360.0 if is_day else (asc + moon - mar) % 360.0, "ASC + Mars - Moon (day) / rev (night) [Valens]"),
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
        hb = house_for_deg(val, alc_cusps) if alc_cusps else None
        out.append({
            "name": name, "sign": SIGN_FULL[sgn], "position": f"{deg:.2f}", "abs_pos": f"{val:.2f}",
            "natal_placidus_house": str(hp), "natal_placidus_house_name": HOUSE_NAMES[hp],
            "natal_whole_sign_house": str(hw), "natal_whole_sign_house_name": HOUSE_NAMES[hw],
            "natal_porphyry_house": str(ho), "natal_porphyry_house_name": HOUSE_NAMES[ho],
            "natal_alcabitius_house": str(hb) if hb is not None else "-",
            "ruler": DOMICILE[sgn], "term_lord": get_egyptian_term_lord(sgn, deg), "formula": formula,
        })
    return out


# -------------------- XML ENRICHMENT -------------------- #

def own_house_for_subject(val: float, subj, own_cusps: list[float], hsys_code: str, alc_cusps: Optional[list[float]] = None) -> int:
    if hsys_code == "W":
        return whole_sign_house(val, subj.ascendant.abs_pos)
    if hsys_code == "O":
        return house_for_deg(val, porphyry_cusps(subj.ascendant.abs_pos, subj.medium_coeli.abs_pos))
    if hsys_code == "B" and alc_cusps:
        return house_for_deg(val, alc_cusps)
    return house_for_deg(val, own_cusps)


def enrich_chart_element(
    chart_el: ET.Element, subj, plac_cusps: list[float], include_full_traditional: bool = True,
    hsys_code: Optional[str] = None, force_city: Optional[str] = None, force_nation: Optional[str] = None,
    role: str = "normal", overlay_subj=None, overlay_plac: Optional[list[float]] = None,
    alc_cusps: Optional[list[float]] = None, overlay_alc: Optional[list[float]] = None,
    node: str = "true", south_nodes: bool = False, lilith: str = "true",
    syzygy_info: Optional[tuple[str, float]] = None,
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
    ov_alc = overlay_alc if overlay_alc is not None else alc_cusps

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
            cfg_el.set("natal_house_systems", "placidus,whole_sign,porphyry,alcabitius")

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
                own_h = own_house_for_subject(val, subj, own_cusps, code, alc_cusps)
                prefix = "transit_chart" if role == "transit" else "return_chart"
                pt.set(f"{prefix}_house", str(own_h))
                pt.set(f"{prefix}_house_name", HOUSE_NAMES[own_h])
                pt.set(f"{prefix}_house_system", hsys_slug(code))
                pt.set(f"{prefix}_whole_sign_house", str(whole_sign_house(val, asc)))
                np_h, nws_h, npor_h = house_for_deg(val, ov_plac), whole_sign_house(val, ov_asc), house_for_deg(val, ov_por)
                nb_h = house_for_deg(val, ov_alc) if ov_alc else None
                cusps_ref_p, cusps_ref_o, cusps_ref_b = ov_plac, ov_por, ov_alc
            else:
                np_h, nws_h, npor_h = house_for_deg(val, plac_cusps), whole_sign_house(val, asc), house_for_deg(val, por_cusps)
                nb_h = house_for_deg(val, alc_cusps) if alc_cusps else None
                cusps_ref_p, cusps_ref_o, cusps_ref_b = plac_cusps, por_cusps, alc_cusps

            pt.set("natal_placidus_house", str(np_h))
            pt.set("natal_placidus_house_name", HOUSE_NAMES[np_h])
            pt.set("natal_whole_sign_house", str(nws_h))
            pt.set("natal_whole_sign_house_name", HOUSE_NAMES[nws_h])
            pt.set("natal_porphyry_house", str(npor_h))
            pt.set("natal_porphyry_house_name", HOUSE_NAMES[npor_h])
            if nb_h is not None:
                pt.set("natal_alcabitius_house", str(nb_h))
                pt.set("natal_alcabitius_house_name", HOUSE_NAMES[nb_h])

            nh_p, nd_p = near_cusp_info(val, cusps_ref_p)
            if nh_p is not None and nd_p is not None:
                pt.set("near_cusp_placidus", f"{nh_p} ({nd_p:.2f}°)")
            nh_o, nd_o = near_cusp_info(val, cusps_ref_o)
            if nh_o is not None and nd_o is not None:
                pt.set("near_cusp_porphyry", f"{nh_o} ({nd_o:.2f}°)")
            if cusps_ref_b:
                nh_b, nd_b = near_cusp_info(val, cusps_ref_b)
                if nh_b is not None and nd_b is not None:
                    pt.set("near_cusp_alcabitius", f"{nh_b} ({nd_b:.2f}°)")

            if include_full_traditional:
                idx, sgn, deg = sign_and_deg(val)
                pt.set("term_lord", get_egyptian_term_lord(sgn, deg))
                pt.set("face_lord", get_face_lord(idx, deg))
                tp_s, tp_d = get_twelfth_part(val)
                np_s, np_d = get_ninth_part(val)
                pt.set("twelfth_part", f"{tp_s} {tp_d:.1f}°")
                pt.set("ninth_part", f"{np_s} {np_d:.1f}°")
                vc_s = eval_via_combusta(val)
                if vc_s:
                    pt.set("via_combusta", vc_s)
                if pname in CLASSICAL_7 and is_day_val is not None:
                    for k, v in eval_classical_dignity(pname, val, is_day, sun_pos, asc).items():
                        pt.set(k, v)

    if include_full_traditional:
        hs_el = ET.Element("house_systems")
        sys_list: list[tuple[str, list[float]]] = [("Placidus", plac_cusps), ("WholeSign", ws_cusps), ("Porphyry", por_cusps)]
        if alc_cusps:
            sys_list.append(("Alcabitius", alc_cusps))
        for sys_name, cusps in sys_list:
            sys_node = ET.SubElement(hs_el, "system", name=sys_name)
            for h_idx, c_val in enumerate(cusps, 1):
                _, sgn, deg = sign_and_deg(c_val)
                ET.SubElement(sys_node, "cusp", house=str(h_idx), house_name=HOUSE_NAMES[h_idx], sign=SIGN_FULL[sgn], position=f"{deg:.2f}", abs_pos=f"{c_val:.2f}", ruler=DOMICILE[sgn])
        chart_el.append(hs_el)
        if is_day_val is not None:
            lots_list = compute_lots(subj, plac_cusps, por_cusps, alc_cusps)
            lots_el = ET.Element("lots", count=str(len(lots_list)))
            for item in lots_list:
                ET.SubElement(lots_el, "lot", **item)
            chart_el.append(lots_el)

            if role == "normal":
                r1_cond = eval_r1_conditions_and_relations(subj)
                tc_el = ET.Element("traditional_conditions")
                for p, pinfo in r1_cond["per_planet"].items():
                    ET.SubElement(
                        tc_el, "planet_condition", name=p,
                        maltreatments="; ".join(pinfo["maltreatments"]) or "none",
                        bonifications="; ".join(pinfo["bonifications"]) or "none",
                        mitigations="; ".join(pinfo["mitigations"]) or "none",
                        unmitigated=str(pinfo["unmitigated"]).lower(),
                    )
                ET.SubElement(tc_el, "moon_misfortunes", count=str(len(r1_cond["moon_misfortunes"])), items="; ".join(r1_cond["moon_misfortunes"]) or "none")
                dr_el = ET.SubElement(tc_el, "dynamic_relations")
                for r_txt in r1_cond["relations"]:
                    r_node = ET.SubElement(dr_el, "relation")
                    r_node.text = r_txt
                alm = eval_al_mubtazz_and_hylaj(subj, plac_cusps, syzygy_info)
                alm_el = ET.SubElement(tc_el, "al_mubtazz", almuten_figuris=alm["almuten_figuris"], hylaj=alm["hylaj_candidate"], kadkhudah=alm["kadkhudah_candidates"])
                for pw in alm["point_winners"]:
                    ET.SubElement(alm_el, "point_winner", **pw)
                chart_el.append(tc_el)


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
    south_nodes: bool = False, lilith: str = "true", lilith_aspects: str = "walker",
    is_transit: bool = False, is_return: bool = False,
    natal_echo_map: Optional[dict[tuple[str, str], tuple[str, float]]] = None,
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
            asp_t = a.get("type") or a.get("aspect") or ""
            try:
                orb_v = float(a.get("orb") or a.get("orbit") or 0.0)
            except ValueError:
                orb_v = 0.0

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
            if should_keep_aspect(p1, p2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects, asp_type=asp_t, orb=orb_v):
                a.set("p1", p1); a.set("p2", p2)
                a.set("p1_name", p1); a.set("p2_name", p2)
                if is_transit or is_return:
                    a.set("p1_owner", o1); a.set("p2_owner", o2)
                if p1 in AXIS_NAMES or p2 in AXIS_NAMES:
                    a.set("axis", "true")
                tags = aspect_extra_tags(p1, p2, asp_t, orb_v, axis_aspects=axis_aspects, natal_echo_map=natal_echo_map, is_transit=is_transit, is_return=is_return)
                if tags:
                    a.set("tags", " ".join(tags))
                kept.append(a)
            else:
                asp_el.remove(a)
        asp_el.set("count", str(len(kept)))


def enrich_xml(
    xml_str: str, subjects_with_meta: list[dict], include_full_traditional: bool = True,
    node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true", lilith_aspects: str = "walker",
    effective_aspect_points: Optional[list[str]] = None, syzygy_info: Optional[tuple[str, float]] = None,
    natal_echo_map: Optional[dict[tuple[str, str], tuple[str, float]]] = None,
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
                alc_cusps=m.get("alc"), overlay_alc=m.get("overlay_alc"),
                node=node, south_nodes=south_nodes, lilith=lilith, syzygy_info=syzygy_info,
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
            lilith=lilith, lilith_aspects=lilith_aspects, is_transit=is_transit_dual, is_return=is_return_dual,
            natal_echo_map=natal_echo_map,
        )
        if effective_aspect_points is not None:
            for ap_el in root.iter("active_points"):
                ap_el.text = ", ".join(effective_aspect_points)

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode")


# -------------------- ASPECTS & TIMING ENGINES -------------------- #

def extract_aspect_tuple(a) -> tuple[str, str, str, float, str]:
    p1 = getattr(a, "p1_name", None) or getattr(a, "progressed_point", None) or getattr(a, "directed_point", "?")
    p2 = getattr(a, "p2_name", None) or getattr(a, "natal_point", "?")
    asp = getattr(a, "aspect", "?")
    orb = getattr(a, "orbit", None)
    if orb is None:
        orb = getattr(a, "orb", 0.0)
    return str(p1), str(p2), str(asp), float(orb), str(getattr(a, "aspect_movement", ""))


def build_natal_echo_map(natal_s, asp_pts: list[str], node: str, axis_aspects: str, south_nodes: bool, lilith: str, lilith_aspects: str) -> dict[tuple[str, str], tuple[str, float]]:
    echo: dict[tuple[str, str], tuple[str, float]] = {}
    try:
        ch = ChartDataFactory.create_natal_chart_data(natal_s, active_points=asp_pts, active_aspects=FULL_ASPECTS)
        for a in ch.aspects or []:
            p1, p2, asp, orb, _ = extract_aspect_tuple(a)
            if not should_keep_aspect(p1, p2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects, asp_type=asp, orb=orb):
                continue
            c1, c2 = canon_point_name(p1), canon_point_name(p2)
            key = (c1, c2)
            if key not in echo or orb < echo[key][1]:
                echo[key] = (asp.lower(), orb)
    except Exception:
        pass
    return echo


def format_any_aspects(
    aspects, title: str = "ASPECTS", node: str = "true", axis_aspects: str = "primary",
    south_nodes: bool = False, lilith: str = "true", lilith_aspects: str = "walker",
    overlap_keys: Optional[set[tuple[str, str, str]]] = None,
) -> str:
    lines = [f"=== {title} ==="]
    count = 0
    for a in aspects or []:
        p1, p2, asp, orb, mv = extract_aspect_tuple(a)
        if not should_keep_aspect(p1, p2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects, asp_type=asp, orb=orb):
            continue
        c1, c2 = canon_point_name(p1), canon_point_name(p2)
        mv_s = f", {mv}" if mv else ""
        ax_s = " [axis]" if (c1 in AXIS_NAMES or c2 in AXIS_NAMES) else ""
        ov_s = " [also_in_progression]" if (overlap_keys and (c1, c2, asp.lower()) in overlap_keys) else ""
        extra = " ".join(aspect_extra_tags(c1, c2, asp, orb, axis_aspects=axis_aspects))
        ex_s = f" {extra}" if extra else ""
        lines.append(f"{c1} {asp} {c2} (orb {orb:.2f}°{mv_s}){ax_s}{ov_s}{ex_s}")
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

    a1_idx = next(i for i, x in enumerate(l1s) if x["start_d"] <= target_d < x["end_d"])
    a1 = l1s[a1_idx]
    l2s = build_sub(a1["start_d"], a1["end_d"], a1["sign"], 2, False)
    a2_idx = next(i for i, x in enumerate(l2s) if x["start_d"] <= target_d < x["end_d"])
    a2 = l2s[a2_idx]
    l3s = build_sub(a2["start_d"], a2["end_d"], a2["sign"], 3, False)
    a3 = next(x for x in l3s if x["start_d"] <= target_d < x["end_d"])
    l4s = build_sub(a3["start_d"], a3["end_d"], a3["sign"], 4, True)
    a4 = next(x for x in l4s if x["start_d"] <= target_d < x["end_d"])

    triad_lines: list[str] = []
    if is_peak_sign(a1["sign"], fortune_sign) and 0 < a1_idx < len(l1s) - 1:
        p_prev, p_next = l1s[a1_idx - 1], l1s[a1_idx + 1]
        triad_lines.append(
            f"Peak Triad (L1 active): {p_prev['sign']} ({p_prev['start']}..{p_prev['end']}) -> "
            f"{a1['sign']} ({a1['start']}..{a1['end']}) [PEAK] -> {p_next['sign']} ({p_next['start']}..{p_next['end']})"
        )
    l2_peaks = []
    for idx_2, item_2 in enumerate(l2s):
        if is_peak_sign(item_2["sign"], fortune_sign):
            prev_s = f"{l2s[idx_2 - 1]['sign']} ({l2s[idx_2 - 1]['start']}..{l2s[idx_2 - 1]['end']})" if idx_2 > 0 else "-"
            next_s = f"{l2s[idx_2 + 1]['sign']} ({l2s[idx_2 + 1]['start']}..{l2s[idx_2 + 1]['end']})" if idx_2 + 1 < len(l2s) else "(end L1)"
            mark = " [ACTIVE]" if idx_2 == a2_idx else ""
            l2_peaks.append(f"{prev_s} -> {item_2['sign']} ({item_2['start']}..{item_2['end']}) [PEAK]{mark} -> {next_s}")
    if l2_peaks:
        triad_lines.append("Peak Triads (L2 in active L1): " + " | ".join(l2_peaks))

    l1_out = l1s if l1_limit <= 0 else l1s[:l1_limit]
    lines = [
        f"Start: {SIGN_FULL[start_sign]} {lot_deg % 30.0:.2f}° (abs {lot_deg:.2f}°) | Fortune sign={SIGN_FULL[fortune_sign]} | target={target_dt.strftime('%Y-%m-%d %H:%M')} | convention=360-day year, Cap=27y, LB after 211 units (once per level), calendar offset from 00:00 birth date (not UTC)",
        "Active chain: " + " -> ".join(f"L{p['level']} {fmt_zr_period(p['sign'], p['years'], p['start'], p['end'], fortune_sign, p['is_lb'])}" for p in (a1, a2, a3, a4)),
    ]
    lines.extend(triad_lines)
    lines.extend([
        "L1 periods: " + ", ".join(fmt_zr_period(x["sign"], x["years"], x["start"], x["end"], fortune_sign, x["is_lb"]) for x in l1_out),
        "L2 in active L1: " + ", ".join(fmt_zr_period(x["sign"], None, x["start"], x["end"], fortune_sign, x["is_lb"]) for x in l2s),
        "L3 in active L2: " + ", ".join(fmt_zr_period(x["sign"], None, x["start"], x["end"], fortune_sign, x["is_lb"]) for x in l3s),
        "L4 in active L3: " + ", ".join(fmt_zr_period(x["sign"], None, x["start"], x["end"], fortune_sign, x["is_lb"]) for x in l4s),
    ])
    return "\n".join(lines)


def get_profection_meta(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: str) -> tuple[Optional[str], Optional[str], Optional[int], Optional[int]]:
    try:
        ws_subj = make_subj("NatalProfRef", y, m, d, h, mn, lat, lng, tz, hsys="W", active_points=["Ascendant"])
        prof = ProfectionsFactory.from_subject(ws_subj, target_date=target_date)
        cur = getattr(prof, "current", None)
        if cur is None:
            return None, None, None, None
        raw_s = str(getattr(cur, "sign", "") or "")
        s_short = raw_s[:3] if raw_s[:3] in SIGNS else None
        lord = str(getattr(cur, "lord", "") or "")
        return s_short, lord, getattr(cur, "house", None), getattr(cur, "age", None)
    except Exception:
        return None, None, None, None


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


def compute_firdaria_structured(natal_s, birth_dt: datetime, target_dt: datetime, tradition: str = "abu_mashar") -> dict:
    is_day = bool(getattr(natal_s, "is_diurnal", True))
    sect = "day" if is_day else "night"
    if is_day:
        seq = FIRDARIA_DAY
        trad_note = "day chart (Sun..Mars, North_Node 3y, South_Node 2y)"
    elif tradition == "bonatti":
        seq = FIRDARIA_NIGHT_BONATTI
        trad_note = "node periods 3y/2y after Mars in night chart (Bonatti / Zoller)"
    else:
        seq = FIRDARIA_NIGHT_ABU_MASHAR
        trad_note = "node periods 3y/2y at end after Mercury (Abu Ma'shar / al-Biruni)"

    target_d = max(0.0, (target_dt - birth_dt).total_seconds() / 86400.0)
    majors: list[dict] = []
    cur_days = 0.0
    cycle_num = 0
    while cur_days <= max(target_d + 365.25, 105.0 * FIRDARIA_JULIAN_YEAR_DAYS):
        for lord, yrs in seq:
            dur = yrs * FIRDARIA_JULIAN_YEAR_DAYS
            s_dt = birth_dt + timedelta(days=cur_days)
            e_dt = birth_dt + timedelta(days=cur_days + dur)
            is_node = lord in ("North_Node", "South_Node")
            subs = []
            if not is_node:
                st_idx = CHALDEAN_DESC.index(lord)
                sub_dur = dur / 7.0
                for s_i in range(7):
                    sub_lord = CHALDEAN_DESC[(st_idx + s_i) % 7]
                    sd_s = cur_days + s_i * sub_dur
                    sd_e = sd_s + sub_dur
                    subs.append({
                        "lord": lord, "sub_lord": sub_lord,
                        "start_d": sd_s, "end_d": sd_e,
                        "start": (birth_dt + timedelta(days=sd_s)).strftime("%Y-%m-%d"),
                        "end": (birth_dt + timedelta(days=sd_e)).strftime("%Y-%m-%d"),
                    })
            majors.append({
                "cycle": cycle_num + 1, "lord": lord, "years": yrs,
                "start_d": cur_days, "end_d": cur_days + dur,
                "start": s_dt.strftime("%Y-%m-%d"), "end": e_dt.strftime("%Y-%m-%d"),
                "subs": subs,
            })
            cur_days += dur
        cycle_num += 1
        if cycle_num >= 2 and cur_days > target_d + 365.25:
            break

    active_maj = next((x for x in majors if x["start_d"] <= target_d < x["end_d"]), majors[0])
    active_sub = next((s for s in active_maj["subs"] if s["start_d"] <= target_d < s["end_d"]), None)
    return {
        "sect": sect, "tradition": tradition, "trad_note": trad_note,
        "majors": majors, "active_major": active_maj, "active_sub": active_sub,
    }


def run_firdaria(natal_s, birth_dt: datetime, target_dt: datetime, target_date: str, tradition: str = "abu_mashar") -> str:
    trad_c = validate_firdaria_tradition(tradition)
    fdata = compute_firdaria_structured(natal_s, birth_dt, target_dt, trad_c)
    am = fdata["active_major"]
    asub = fdata["active_sub"]
    active_sub_str = f"{asub['lord']}/{asub['sub_lord']} ({asub['start']}..{asub['end']})" if asub else f"{am['lord']} (undivided)"
    lines = [
        f"Target date: {target_date} | Sect: {fdata['sect']} | tradition={trad_c} | convention=1 year = {FIRDARIA_JULIAN_YEAR_DAYS:.2f} days (Julian year); {fdata['trad_note']}",
        f"Active Major: {am['lord']} ({am['years']}y: {am['start']}..{am['end']}) | Active Sub: {active_sub_str}",
        "Major periods (cycle 1, 75y):",
    ]
    for m_item in [x for x in fdata["majors"] if x["cycle"] == 1]:
        mark = " [ACTIVE]" if m_item is am else ""
        lines.append(f"  - {m_item['lord']} ({m_item['years']}y): {m_item['start']} .. {m_item['end']}{mark}")
    if am["subs"]:
        lines.append(f"Sub-periods in active {am['lord']}:")
        for s_item in am["subs"]:
            s_mark = " [ACTIVE]" if s_item is asub else ""
            lines.append(f"  - {s_item['lord']}/{s_item['sub_lord']}: {s_item['start']} .. {s_item['end']}{s_mark}")
    return "\n".join(lines)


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


def compute_progressions_bundle(natal_s, target_dt_naive: datetime, tz_info: ZoneInfo):
    utc_iso = local_to_utc_iso(target_dt_naive, tz_info)
    return SecondaryProgressionFactory.compute_full(natal_s, target_iso_utc_datetime=utc_iso)


def run_progressions(natal_s, target_dt_naive: datetime, tz_info: ZoneInfo, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true", lilith_aspects: str = "walker", sp=None) -> str:
    sp = sp or compute_progressions_bundle(natal_s, target_dt_naive, tz_info)
    prog_s = sp.progressed_subject
    plac = [getattr(prog_s, a).abs_pos for a in HOUSE_ATTRS]
    xml_out = enrich_xml(to_context(prog_s), [{"subj": prog_s, "plac": plac, "hsys": getattr(prog_s, "houses_system_identifier", "P"), "role": "normal"}], include_full_traditional=False, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects)
    asp_txt = format_any_aspects(sp.progressed_to_natal_aspects, "PROGRESSED-TO-NATAL ASPECTS", node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects)
    ing = [f"{p.name}: {p.natal_sign} -> {p.progressed_sign}" for p in getattr(sp, "progressed_points", []) if getattr(p, "sign_changed", False)]
    return xml_out + "\n\nSign changes: " + (", ".join(ing) if ing else "None") + "\n\n" + asp_txt


def run_solar_arc(natal_s, target_dt_naive: datetime, tz_info: ZoneInfo, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true", lilith_aspects: str = "walker", sp=None) -> str:
    utc_iso = local_to_utc_iso(target_dt_naive, tz_info)
    sa = SolarArcFactory.compute(natal_s, target_iso_utc_datetime=utc_iso)
    sp = sp or compute_progressions_bundle(natal_s, target_dt_naive, tz_info)
    prog_keys = set()
    for a in getattr(sp, "progressed_to_natal_aspects", []) or []:
        p1, p2, asp, orb, _ = extract_aspect_tuple(a)
        if should_keep_aspect(p1, p2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects, asp_type=asp, orb=orb):
            prog_keys.add((canon_point_name(p1), canon_point_name(p2), asp.lower()))

    lines = [f"Target: {target_dt_naive.strftime('%Y-%m-%d %H:%M')} ({tz_info.key}) | Solar Arc: {sa.solar_arc:.4f}° (overlapping aspects tagged [also_in_progression])"]
    for dp in sa.directed_points:
        dname = getattr(dp, "name", None) or getattr(dp, "point", "?")
        if not should_keep_point_in_tree(str(dname), node=node, south_nodes=south_nodes, lilith=lilith):
            continue
        sc = " [SIGN CHANGE]" if getattr(dp, "sign_changed", False) else ""
        lines.append(f"  {dname}: {getattr(dp, 'natal_sign', '-')} -> {getattr(dp, 'directed_sign', '-')} {float(getattr(dp, 'directed_position', 0.0)):.2f}° (abs {float(getattr(dp, 'directed_abs_pos', 0.0)):.2f}°){sc}")
    lines.append("")
    lines.append(format_any_aspects(sa.directed_to_natal_aspects, "DIRECTED-TO-NATAL ASPECTS", node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects, overlap_keys=prog_keys))
    return "\n".join(lines)


def run_directions(natal_s, birth_local: datetime, approx_age: float, rate_key: str = "ptolemy", include_converse: bool = True, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False, lilith: str = "true", lilith_aspects: str = "walker") -> str:
    if rate_key not in ("ptolemy", "naibod"):
        raise HTTPException(status_code=400, detail="rate_key must be 'ptolemy' or 'naibod'.")
    pds = PrimaryDirectionsFactory.compute(natal_s, max_years=max(60.0, approx_age + 10.0), rate_key=rate_key)
    keep_pd = lambda x: should_keep_aspect(str(x.promissor), str(x.significator), node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects, asp_type=str(x.aspect))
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


def detect_stations_in_ephemeris(ephem_subs: list, tz_info: ZoneInfo) -> dict[str, list[dict]]:
    stations: dict[str, list[dict]] = {}
    if len(ephem_subs) < 2:
        return stations
    for pname in ("Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Chiron"):
        attr = pname.lower()
        for i in range(len(ephem_subs) - 1):
            o1 = getattr(ephem_subs[i], attr, None)
            o2 = getattr(ephem_subs[i + 1], attr, None)
            if o1 is None or o2 is None:
                continue
            sp1, sp2 = getattr(o1, "speed", None), getattr(o2, "speed", None)
            if sp1 is None or sp2 is None:
                continue
            sp1_f, sp2_f = float(sp1), float(sp2)
            if (sp1_f > 0 >= sp2_f) or (sp1_f < 0 <= sp2_f):
                kind = "SR" if sp1_f > 0 else "SD"
                frac = abs(sp1_f) / (abs(sp1_f) + abs(sp2_f) + 1e-12)
                p1_a, p2_a = float(o1.abs_pos), float(o2.abs_pos)
                diff = (p2_a - p1_a + 180.0) % 360.0 - 180.0
                st_deg = (p1_a + diff * frac) % 360.0
                dt1_s = to_local_iso(getattr(ephem_subs[i], "iso_formatted_utc_datetime", None), tz_info)
                dt2_s = to_local_iso(getattr(ephem_subs[i + 1], "iso_formatted_utc_datetime", None), tz_info)
                st_dt = None
                try:
                    d1, d2 = datetime.fromisoformat(dt1_s), datetime.fromisoformat(dt2_s)
                    st_dt = d1 + (d2 - d1) * frac
                except Exception:
                    pass
                stations.setdefault(pname, []).append({"kind": kind, "deg": st_deg, "dt": st_dt})
    return stations


# -------------------- MARKDOWN FORMATTERS -------------------- #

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
    include_own_h: bool = True, alc_cusps: Optional[list[float]] = None, overlay_alc: Optional[list[float]] = None,
    prof_sign: Optional[str] = None, prof_lord: Optional[str] = None,
    show_south_node_row: bool = True, is_transit_table: bool = False,
) -> list[list[str]]:
    is_day = bool(getattr(subj, "is_diurnal", True))
    asc, mc, sun_pos = subj.ascendant.abs_pos, subj.medium_coeli.abs_pos, subj.sun.abs_pos
    por_cusps = porphyry_cusps(asc, mc)
    own_cusps = [getattr(subj, a).abs_pos for a in HOUSE_ATTRS]
    ov_asc = overlay_subj.ascendant.abs_pos if overlay_subj is not None else asc
    ov_mc = overlay_subj.medium_coeli.abs_pos if overlay_subj is not None else mc
    ov_plac = overlay_plac if overlay_plac is not None else plac_cusps
    ov_por = porphyry_cusps(ov_asc, ov_mc)
    ov_alc = overlay_alc if overlay_alc is not None else alc_cusps

    ref_p = ov_plac if overlay_subj is not None else plac_cusps
    ref_o = ov_por if overlay_subj is not None else por_cusps
    ref_b = ov_alc if overlay_subj is not None else alc_cusps
    rows: list[list[str]] = []

    def append_row_for_values(pname: str, sgn: str, pos: float, abs_p: float, retro: str, spd: Optional[float], dec: Optional[float]):
        spd_s = (f"{spd:+.2f} (rot)" if canon_point_name(pname) in AXIS_NAMES else f"{spd:+.4f}") if spd is not None else "-"
        dec_s = f"{dec:+.2f}°" if dec is not None else "-"
        np_h, nws_h, npor_h = house_for_deg(abs_p, ref_p), whole_sign_house(abs_p, ov_asc), house_for_deg(abs_p, ref_o)
        nb_h = house_for_deg(abs_p, ref_b) if ref_b else None

        np_str = fmt_house_with_cusp(np_h, abs_p, ref_p, "P")
        nws_str = str(nws_h)
        npor_str = fmt_house_with_cusp(npor_h, abs_p, ref_o, "O")
        nb_str = fmt_house_with_cusp(nb_h, abs_p, ref_b, "B") if nb_h is not None else "-"

        prof_tags: list[str] = []
        if prof_lord and canon_point_name(pname) == prof_lord:
            prof_tags.append("[LORD_OF_YEAR]" if not is_transit_table else "[PROF_LORD_TRANSIT]")
        if prof_sign and sgn == prof_sign and canon_point_name(pname) not in AXIS_NAMES:
            prof_tags.append("[IN_PROF_SIGN]")
        if is_transit_table and spd is not None and canon_point_name(pname) in STATION_SPEED_THRESHOLDS:
            if abs(spd) <= STATION_SPEED_THRESHOLDS[canon_point_name(pname)]:
                prof_tags.append("[STATION]")
        prof_s = " ".join(prof_tags) if prof_tags else "-"

        if overlay_subj is not None:
            base_row = [pname, sgn, f"{pos:.2f}°", f"{abs_p:.2f}°", retro, spd_s, dec_s]
            if include_own_h:
                base_row.append(str(own_house_for_subject(abs_p, subj, own_cusps, own_hsys, alc_cusps)))
            base_row.extend([np_str, nws_str, npor_str, nb_str])
            if is_transit_table:
                base_row.append(prof_s)
            rows.append(base_row)
        elif include_dignities:
            idx, s_short, deg_in = sign_and_deg(abs_p)
            term, face = get_egyptian_term_lord(s_short, deg_in), get_face_lord(idx, deg_in)
            tp_s, tp_d = get_twelfth_part(abs_p)
            np2_s, np2_d = get_ninth_part(abs_p)
            vc_s = eval_via_combusta(abs_p)
            if pname in CLASSICAL_7:
                dig = eval_classical_dignity(pname, abs_p, is_day, sun_pos, asc)
                dig_s = f"{dig['dignity']} ({dig['dignity_score']}/av:{dig['avelar_score']})"
                per_s = "yes" if dig["is_peregrine"] == "true" else ""
                ch_s = "yes" if dig["is_chariot"] == "true" else ""
                sol_s = "self" if pname == "Sun" else f"{dig['solar_phase']} ({dig['solar_dist_deg']}°, {dig['solar_orientation']})"
                sect_s, halb_s, hayz_s = dig["in_sect"], dig["halb"], dig["hayz"]
            else:
                dig_s, per_s, ch_s, sol_s, sect_s, halb_s, hayz_s = "-", "-", "-", "-", "-", "-", "-"
            rows.append([
                pname, sgn, f"{pos:.2f}°", f"{abs_p:.2f}°", retro, spd_s, dec_s,
                np_str, nws_str, npor_str, nb_str,
                dig_s, per_s, ch_s, sol_s, term, face, f"{tp_s} {tp_d:.1f}°", f"{np2_s} {np2_d:.1f}°",
                vc_s or "-", sect_s, halb_s, hayz_s, prof_s,
            ])
        else:
            rows.append([pname, sgn, f"{pos:.2f}°", f"{abs_p:.2f}°", retro, spd_s, dec_s, np_str, nws_str, npor_str, nb_str])

    seen_names: set[str] = set()
    for pt in pts:
        obj = getattr(subj, pt.lower(), None)
        if obj is None:
            continue
        pname = getattr(obj, "name", pt)
        seen_names.add(canon_point_name(pname))
        abs_p, pos, sgn = float(getattr(obj, "abs_pos", 0.0)), float(getattr(obj, "position", 0.0)), str(getattr(obj, "sign", "-"))
        retro = "R" if getattr(obj, "retrograde", False) else "D"
        spd, dec = getattr(obj, "speed", None), getattr(obj, "declination", None)
        append_row_for_values(pname, sgn, pos, abs_p, retro, spd, dec)

        if show_south_node_row and canon_point_name(pname) in NORTH_NODE_NAMES:
            sn_name = "True_South_Lunar_Node" if canon_point_name(pname) == "True_North_Lunar_Node" else "Mean_South_Lunar_Node"
            if sn_name not in seen_names and sn_name not in pts:
                sn_abs = (abs_p + 180.0) % 360.0
                _, sn_sgn, sn_pos = sign_and_deg(sn_abs)
                sn_dec = (-float(dec)) if dec is not None else None
                append_row_for_values(sn_name, sn_sgn, sn_pos, sn_abs, retro, spd, sn_dec)
                seen_names.add(sn_name)
    return rows


def md_aspect_rows(
    aspects, node: str = "true", axis_aspects: str = "primary", south_nodes: bool = False,
    lilith: str = "true", lilith_aspects: str = "walker",
    overlap_keys: Optional[set[tuple[str, str, str]]] = None,
    is_transit: bool = False, second_first: bool = False,
    natal_echo_map: Optional[dict[tuple[str, str], tuple[str, float]]] = None,
    prof_sign: Optional[str] = None, prof_lord: Optional[str] = None,
    p1_sign_map: Optional[dict[str, str]] = None, p2_sign_map: Optional[dict[str, str]] = None,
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
        if not should_keep_aspect(c1, c2, node=node, axis_aspects=axis_aspects, south_nodes=south_nodes, lilith=lilith, lilith_aspects=lilith_aspects, asp_type=asp, orb=orb):
            continue
        ax = "yes" if (c1 in AXIS_NAMES or c2 in AXIS_NAMES) else ""
        ov = "yes" if (overlap_keys and (c1, c2, asp.lower()) in overlap_keys) else ""
        tags = aspect_extra_tags(
            c1, c2, asp, orb, axis_aspects=axis_aspects,
            natal_echo_map=natal_echo_map, prof_sign=prof_sign, prof_lord=prof_lord,
            p1_sign=(p1_sign_map or {}).get(c1), p2_sign=(p2_sign_map or {}).get(c2),
            is_transit=is_transit, is_return=second_first,
        )
        items.append((orb, c1, asp, c2, mv or "-", ax, " ".join(tags) or "-", ov))
    items.sort(key=lambda x: x[0])
    rows = []
    for orb, c1, asp, c2, mv, ax, tag_s, ov in items:
        row = [c1, asp, c2, f"{orb:.2f}°", mv, ax, tag_s]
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
def natal(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    city: str = "Custom", nation: str = "Custom", hsys: str = "P",
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
    city_c, nation_c, hsys_c = (city or "Custom").strip() or "Custom", (nation or "Custom").strip() or "Custom", (hsys or "P").strip().upper()
    subj_pts = get_effective_points(node_c, lilith_c, south_nodes, "all", False)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    subj = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city_c, nation_c, hsys_c, subj_pts)
    plac_cusps = get_placidus_cusps(subj, y, m, d, h, mn, lat, lng, tz)
    alc_cusps = get_alcabitius_cusps(subj, y, m, d, h, mn, lat, lng, tz)
    syz_info = find_prenatal_syzygy(y, m, d, h, mn, lat, lng, tz)
    chart = ChartDataFactory.create_natal_chart_data(subj, active_points=asp_pts, active_aspects=FULL_ASPECTS)
    return enrich_xml(
        to_context(chart), [{"subj": subj, "plac": plac_cusps, "alc": alc_cusps, "hsys": hsys_c, "city": city_c, "nation": nation_c, "role": "normal"}],
        True, node_c, axis_c, south_nodes, lilith_c, la_c, asp_pts, syzygy_info=syz_info,
    )


@app.get("/transit", response_class=PlainTextResponse)
def transit(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    ty: Optional[int] = None, tm: Optional[int] = None, td: Optional[int] = None, th: Optional[int] = None, tmn: Optional[int] = None,
    city: str = "Custom", nation: str = "Custom", hsys: str = "P",
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
    city_c, nation_c, t_hsys = (city or "Custom").strip() or "Custom", (nation or "Custom").strip() or "Custom", (hsys or "P").strip().upper()
    now = datetime.now(validate_tz(tz))
    ty, tm, td, th, tmn = ty or now.year, tm or now.month, td or now.day, (now.hour if th is None else th), (now.minute if tmn is None else tmn)
    subj_pts = get_effective_points(node_c, lilith_c, south_nodes, "all", False)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city_c, nation_c, "P", subj_pts)
    trans_s = make_subj("Transit", ty, tm, td, th, tmn, lat, lng, tz, city_c, nation_c, t_hsys, subj_pts)
    plac_n, cusps_t = [getattr(natal_s, a).abs_pos for a in HOUSE_ATTRS], [getattr(trans_s, a).abs_pos for a in HOUSE_ATTRS]
    alc_n = get_alcabitius_cusps(natal_s, y, m, d, h, mn, lat, lng, tz)
    echo_map = build_natal_echo_map(natal_s, asp_pts, node_c, axis_c, south_nodes, lilith_c, la_c)
    chart = ChartDataFactory.create_transit_chart_data(natal_s, trans_s, active_points=asp_pts, active_aspects=TRANSIT_ASPECTS)
    return enrich_xml(
        to_context(chart),
        [{"subj": natal_s, "plac": plac_n, "alc": alc_n, "hsys": "P", "city": city_c, "nation": nation_c, "role": "normal"}, {"subj": trans_s, "plac": cusps_t, "hsys": t_hsys, "city": city_c, "nation": nation_c, "role": "transit", "overlay_subj": natal_s, "overlay_plac": plac_n, "overlay_alc": alc_n}],
        False, node_c, axis_c, south_nodes, lilith_c, la_c, asp_pts, natal_echo_map=echo_map,
    )


@app.get("/transit-range", response_class=PlainTextResponse)
def transit_range(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    sy: int, sm: int, sd: int, ey: int, em: int, ed: int,
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    tz_info = validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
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
    ephem_subs = ephem.get_ephemeris_data_as_astrological_subjects()
    res = TransitsTimeRangeFactory(natal_s, ephem_subs, active_points=asp_pts, active_aspects=TRANSIT_ASPECTS).get_transit_events(refine_exact_moments=True)

    mid_dt = (start_dt + (end_dt - start_dt) / 2).strftime("%Y-%m-%d")
    prof_sign, prof_lord, _, _ = get_profection_meta(y, m, d, h, mn, lat, lng, tz, mid_dt)
    echo_map = build_natal_echo_map(natal_s, asp_pts, node_c, axis_c, south_nodes, lilith_c, la_c)
    stations = detect_stations_in_ephemeris(ephem_subs, tz_info)
    p2_sign_map = {canon_point_name(getattr(getattr(natal_s, p.lower(), None), "name", p)): str(getattr(getattr(natal_s, p.lower(), None), "sign", "")) for p in subj_pts if getattr(natal_s, p.lower(), None) is not None}

    lines = [f"=== EXACT TRANSIT EVENTS (p1=Transit -> p2=Natal; e.g. 'Moon conjunction Sun' = transiting Moon to natal Sun, NOT New Moon | {sy:04d}-{sm:02d}-{sd:02d} .. {ey:04d}-{em:02d}-{ed:02d}, tz={tz} (local ISO), node={node_c}, axis_aspects={axis_c}, lilith_aspects={la_c}, prof_sign={prof_sign or '-'}, prof_lord={prof_lord or '-'}) ==="]
    for ev in res.events:
        c1, c2 = canon_point_name(ev.p1_name), canon_point_name(ev.p2_name)
        if c1 in TRANSIT_DROP_NAMES:
            continue
        if should_keep_aspect(c1, c2, node_c, axis_c, south_nodes, lilith_c, la_c, ev.aspect, ev.min_orb):
            ex_local = to_local_iso(ev.exact_moment, tz_info)
            ap_local = to_local_iso(ev.applying_start, tz_info)
            sp_local = to_local_iso(ev.separating_end, tz_info)
            p1_sgn = None
            if prof_sign and ephem_subs:
                try:
                    ev_t = datetime.fromisoformat(ex_local[:19]) if ex_local != "None" else start_dt
                    best_sub = min(ephem_subs, key=lambda s: abs((datetime.fromisoformat(to_local_iso(s.iso_formatted_utc_datetime, tz_info)[:19]) - ev_t).total_seconds()))
                    p1_obj = getattr(best_sub, c1.lower(), None)
                    if p1_obj is not None:
                        p1_sgn = str(getattr(p1_obj, "sign", ""))
                except Exception:
                    pass
            tags = aspect_extra_tags(
                c1, c2, ev.aspect, float(ev.min_orb), axis_aspects=axis_c,
                natal_echo_map=echo_map, prof_sign=prof_sign, prof_lord=prof_lord,
                p1_sign=p1_sgn, p2_sign=p2_sign_map.get(c2), station_info=stations,
                exact_moment_iso=ex_local, is_transit=True,
            )
            ax_s = " [axis]" if (c1 in AXIS_NAMES or c2 in AXIS_NAMES) else ""
            tag_s = (" " + " ".join(tags)) if tags else ""
            lines.append(f"{c1} {ev.aspect} {c2} | exact={ex_local} | min_orb={ev.min_orb:.3f}° | window={ap_local}..{sp_local}{ax_s}{tag_s}")
    return "\n".join(lines) if len(lines) > 1 else "No transit events in range."


@app.get("/timing/profections", response_class=PlainTextResponse)
def timing_profections(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None):
    t_str, _ = resolve_target_datetime(target_date, None, validate_tz(tz))
    return run_profections(y, m, d, h, mn, lat, lng, tz, t_str)


@app.get("/timing/firdaria", response_class=PlainTextResponse)
def timing_firdaria(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None, target_time: Optional[str] = None,
    firdaria_tradition: str = "abu_mashar",
):
    trad_c = validate_firdaria_tradition(firdaria_tradition)
    t_str, t_dt = resolve_target_datetime(target_date, target_time, validate_tz(tz))
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    return run_firdaria(natal_s, datetime(y, m, d, h, mn), t_dt, t_str, tradition=trad_c)


@app.get("/timing/zr", response_class=PlainTextResponse)
def timing_zr(y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str, target_date: Optional[str] = None, target_time: Optional[str] = None, lot: str = "both", l1_limit: int = 0):
    t_str, t_dt = resolve_target_datetime(target_date, target_time, validate_tz(tz))
    return run_zr(make_subj("Natal", y, m, d, h, mn, lat, lng, tz), y, m, d, t_dt, t_str, lot=lot, l1_limit=l1_limit)


@app.get("/timing/progressions", response_class=PlainTextResponse)
def timing_progressions(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None, target_time: Optional[str] = None,
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    tz_info = validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
    _, t_dt = resolve_target_datetime(target_date, target_time, tz_info)
    pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, False)
    return run_progressions(make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=pts), t_dt, tz_info, node_c, axis_c, south_nodes, lilith_c, la_c)


@app.get("/timing/solar-arc", response_class=PlainTextResponse)
def timing_solar_arc(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None, target_time: Optional[str] = None,
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    tz_info = validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
    _, t_dt = resolve_target_datetime(target_date, target_time, tz_info)
    pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, False)
    return run_solar_arc(make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=pts), t_dt, tz_info, node_c, axis_c, south_nodes, lilith_c, la_c)


@app.get("/timing/directions", response_class=PlainTextResponse)
def timing_directions(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None, rate_key: str = "ptolemy", include_converse: bool = True,
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
    _, t_dt = resolve_target_datetime(target_date, None, validate_tz(tz))
    approx_age = max(0.0, (t_dt - datetime(y, m, d)).days / TROPICAL_YEAR_DAYS)
    pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, False)
    return run_directions(make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=pts), datetime(y, m, d, h, mn), approx_age, rate_key, include_converse, node_c, axis_c, south_nodes, lilith_c, la_c)


@app.get("/timing", response_class=PlainTextResponse)
def timing(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str,
    target_date: Optional[str] = None, target_time: Optional[str] = None, l1_limit: int = 0,
    firdaria_tradition: str = "abu_mashar",
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    tz_info = validate_tz(tz)
    trad_c = validate_firdaria_tradition(firdaria_tradition)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
    t_str, t_dt = resolve_target_datetime(target_date, target_time, tz_info)
    birth_local, approx_age = datetime(y, m, d, h, mn), max(0.0, (t_dt - datetime(y, m, d)).days / TROPICAL_YEAR_DAYS)
    pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, False)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=pts)
    sp_cached = None
    try:
        sp_cached = compute_progressions_bundle(natal_s, t_dt, tz_info)
    except Exception:
        pass
    blocks = []
    for title, fn in [
        ("ANNUAL PROFECTIONS (WHOLE SIGN)", lambda: run_profections(y, m, d, h, mn, lat, lng, tz, t_str)),
        ("FIRDARIA", lambda: run_firdaria(natal_s, birth_local, t_dt, t_str, tradition=trad_c)),
        ("ZODIACAL RELEASING", lambda: run_zr(natal_s, y, m, d, t_dt, t_str, lot="both", l1_limit=l1_limit)),
        ("SECONDARY PROGRESSIONS", lambda: run_progressions(natal_s, t_dt, tz_info, node_c, axis_c, south_nodes, lilith_c, la_c, sp=sp_cached)),
        ("SOLAR ARC", lambda: run_solar_arc(natal_s, t_dt, tz_info, node_c, axis_c, south_nodes, lilith_c, la_c, sp=sp_cached)),
        ("PRIMARY DIRECTIONS", lambda: run_directions(natal_s, birth_local, approx_age, node=node_c, axis_aspects=axis_c, south_nodes=south_nodes, lilith=lilith_c, lilith_aspects=la_c)),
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
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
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
    alc_n = get_alcabitius_cusps(natal_s, y, m, d, h, mn, lat, lng, tz)
    echo_map = build_natal_echo_map(natal_s, asp_pts, node_c, axis_c, south_nodes, lilith_c, la_c)
    chart = ChartDataFactory.create_return_chart_data(natal_subject=natal_s, return_subject=ret_s, include_house_comparison=True, active_points=asp_pts, active_aspects=REL_ASPECTS)
    return enrich_xml(
        to_context(chart),
        [{"subj": natal_s, "plac": plac_n, "alc": alc_n, "hsys": "P", "city": city_c, "nation": nation_c, "role": "normal"}, {"subj": ret_s, "plac": cusps_r, "hsys": r_hsys, "city": city_c, "nation": nation_c, "role": "return", "overlay_subj": natal_s, "overlay_plac": plac_n, "overlay_alc": alc_n}],
        False, node_c, axis_c, south_nodes, lilith_c, la_c, asp_pts, natal_echo_map=echo_map,
    )


@app.get("/relationship", response_class=PlainTextResponse)
def relationship(
    y1: int, m1: int, d1: int, h1: int, mn1: int, lat1: float, lng1: float, tz1: str,
    y2: int, m2: int, d2: int, h2: int, mn2: int, lat2: float, lng2: float, tz2: str,
    city1: str = "PersonA", city2: str = "PersonB",
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    validate_tz(tz1); validate_tz(tz2)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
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
        "=== SYNASTRY ===\n" + enrich_xml(to_context(syn), [{"subj": a, "plac": plac_a, "hsys": "P", "city": c1, "nation": "Custom", "role": "normal"}, {"subj": b, "plac": plac_b, "hsys": "P", "city": c2, "nation": "Custom", "role": "normal"}], False, node_c, axis_c, south_nodes, lilith_c, la_c, asp_pts)
        + "\n\n=== MIDPOINT COMPOSITE ===\n" + enrich_xml(to_context(mid), [{"subj": mid_s, "plac": plac_m, "hsys": "P", "role": "normal"}], False, node_c, axis_c, south_nodes, lilith_c, la_c, asp_pts)
        + "\n\n=== DAVISON ===\n" + enrich_xml(to_context(dav), [{"subj": dav_s, "plac": plac_d, "hsys": "P", "role": "normal"}], False, node_c, axis_c, south_nodes, lilith_c, la_c, asp_pts)
    )


@app.get("/eclipses", response_class=PlainTextResponse)
def eclipses(
    start_year: int = 2026, count: int = 6, orb: float = 3.0,
    y: Optional[int] = None, m: Optional[int] = None, d: Optional[int] = None, h: Optional[int] = None, mn: Optional[int] = None,
    lat: Optional[float] = None, lng: Optional[float] = None, tz: Optional[str] = None,
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False,
):
    res = EclipseFactory.search_global(start_year=start_year, count=count)
    if all(v is None for v in (y, m, d, h, mn, lat, lng, tz)):
        return res.model_dump_json(indent=2)
    if any(v is None for v in (y, m, d, h, mn, lat, lng, tz)):
        raise HTTPException(status_code=400, detail="When computing natal eclipses, all of y, m, d, h, mn, lat, lng, tz are required (no default tz).")
    tz_info = validate_tz(tz)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
    asp_pts = get_effective_points(node_c, lilith_c, south_nodes, axis_c, True)
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, active_points=asp_pts)
    plac_cusps, asc = [getattr(natal_s, a).abs_pos for a in HOUSE_ATTRS], natal_s.ascendant.abs_pos
    por_cusps = porphyry_cusps(asc, natal_s.medium_coeli.abs_pos)
    alc_cusps = get_alcabitius_cusps(natal_s, y, m, d, h, mn, lat, lng, tz)
    events = [("Solar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros) for e in res.solar_eclipses] + [("Lunar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros) for e in res.lunar_eclipses]
    events.sort(key=lambda x: x[2])
    lines = [
        f"=== ECLIPSES IN NATAL CHART (orb <= {orb:.2f}°, tz={tz} (local ISO), node={node_c}, axis_aspects={axis_c}, lilith_aspects={la_c}) ===",
        "(Note: for Lunar eclipses, listed degree & aspects are from eclipsed Moon; Sun is 180° opposite. Saros_Solar and Saros_Lunar use separate series numbers!)",
    ]
    for kind, etype, dt, sgn, deg, lon, saros in events:
        dt_local = to_local_iso(dt, tz_info)
        hp, hw, ho = house_for_deg(lon, plac_cusps), whole_sign_house(lon, asc), house_for_deg(lon, por_cusps)
        hb = house_for_deg(lon, alc_cusps) if alc_cusps else None
        saros_tag = f"Saros_Solar {saros}" if kind == "Solar" else f"Saros_Lunar {saros}"
        b_str = f"/B:{hb}" if hb is not None else ""
        if kind == "Lunar":
            opp = (lon + 180.0) % 360.0
            opp_b = f"/B:{house_for_deg(opp, alc_cusps)}" if alc_cusps else ""
            h_info = f"Moon[P:{hp}/WS:{hw}/O:{ho}{b_str}] / Sun[P:{house_for_deg(opp, plac_cusps)}/WS:{whole_sign_house(opp, asc)}/O:{house_for_deg(opp, por_cusps)}{opp_b}]"
        else:
            h_info = f"House[P:{hp}/WS:{hw}/O:{ho}{b_str}]"
        lines.append(f"{dt_local} | {kind} ({etype}) | {sgn} {deg:.2f}° (abs {lon:.2f}°) | {saros_tag} | {h_info}")
        hits = []
        for pt in asp_pts:
            obj = getattr(natal_s, pt.lower(), None)
            if obj is None:
                continue
            pdeg = getattr(obj, "abs_pos", None)
            if pdeg is None:
                continue
            diff = angular_sep(lon, pdeg)
            for aname, angle in ECLIPSE_ASPECT_ANGLES:
                d_orb = abs(diff - angle)
                if d_orb <= orb and should_keep_aspect(obj.name, "Eclipse", node_c, axis_c, south_nodes, lilith_c, la_c, aname, d_orb):
                    tags = aspect_extra_tags(obj.name, "Eclipse", aname, d_orb, axis_aspects=axis_c)
                    tag_s = (" " + " ".join(tags)) if tags else ""
                    hits.append((d_orb, f"{aname} {obj.name} (orb {d_orb:.2f}°){tag_s}"))
        hits.sort(key=lambda x: x[0])
        if hits:
            for _, h_txt in hits:
                lines.append(f"  - {h_txt}" + (" [axis]" if any(ax in h_txt for ax in AXIS_NAMES) else ""))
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
    firdaria_tradition: str = "abu_mashar",
    node: str = "true", axis_aspects: str = "primary", lilith: str = "true",
    lilith_aspects: str = "walker", south_nodes: bool = False, l1_limit: int = 0,
    sections: str = "natal,houses,lots,aspects,timing,transit,return,eclipses",
    y2: Optional[int] = None, m2: Optional[int] = None, d2: Optional[int] = None, h2: Optional[int] = None, mn2: Optional[int] = None,
    lat2: Optional[float] = None, lng2: Optional[float] = None, tz2: Optional[str] = None, city2: str = "PersonB",
):
    tz_info = validate_tz(tz)
    trad_c = validate_firdaria_tradition(firdaria_tradition)
    node_c, axis_c, lilith_c = validate_node_mode(node), validate_axis_mode(axis_aspects), validate_lilith_mode(lilith)
    la_c = validate_lilith_aspects_mode(lilith_aspects)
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
    alc_n = get_alcabitius_cusps(natal_s, y, m, d, h, mn, lat, lng, tz)
    sect_str = "Day (diurnal)" if getattr(natal_s, "is_diurnal", True) else "Night (nocturnal)"
    lp_str = eval_lunar_phase(natal_s)

    prof_sign, prof_lord, prof_house, prof_age = get_profection_meta(y, m, d, h, mn, lat, lng, tz, t_str)
    echo_map = build_natal_echo_map(natal_s, asp_pts, node_c, axis_c, south_nodes, lilith_c, la_c) if ({"transit", "transit_range", "return"} & req) else None
    natal_sign_map = {canon_point_name(getattr(getattr(natal_s, p.lower(), None), "name", p)): str(getattr(getattr(natal_s, p.lower(), None), "sign", "")) for p in subj_pts if getattr(natal_s, p.lower(), None) is not None}

    out = [
        f"# Raport Astrologiczny ({city_c}, {y:04d}-{m:02d}-{d:02d} {h:02d}:{mn:02d} {tz})",
        f"- **Współrzędne:** {lat}, {lng} | **Sekta:** {sect_str} | **Faza Księżyca:** {lp_str}",
        f"- **Data analizy:** {t_dt.strftime('%Y-%m-%d %H:%M')} ({tz}) | **Profekcja WS:** Wiek {prof_age if prof_age is not None else '-'}, Dom {prof_house or '-'}, Znak {prof_sign or '-'}, Władca {prof_lord or '-'}",
        f"- **Filtry:** node={node_c}, axis_aspects={axis_c}, lilith={lilith_c}, lilith_aspects={la_c} (0°/180° <= 3°), firdaria_tradition={trad_c}",
    ]

    if "natal" in req:
        try:
            out.append("\n## 1. Wykres Natalny\n")
            out.append(md_table(
                [
                    "Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.",
                    "P", "WS", "O", "B (Alc)",
                    "Godność (6P/Avelar)", "Peregryna", "Rydwan", "Faza Słońca",
                    "Term", "Twarz", "Dwunastnica (2.5°)", "Dziewiątnica (3°20')",
                    "Via Combusta", "Sekta", "Halb", "Hayz", "Profekcja",
                ],
                md_subject_points_rows(natal_s, subj_pts, plac_n, True, alc_cusps=alc_n, prof_sign=prof_sign, prof_lord=prof_lord),
            ))

            r1_cond = eval_r1_conditions_and_relations(natal_s)
            cond_rows = []
            for p_c, pinfo in r1_cond["per_planet"].items():
                status_s = "[MALTREATED_UNMITIGATED]" if pinfo["unmitigated"] else "OK/Mitigated"
                cond_rows.append([
                    p_c,
                    "; ".join(pinfo["maltreatments"]) or "-",
                    "; ".join(pinfo["bonifications"]) or "-",
                    "; ".join(pinfo["mitigations"]) or "-",
                    status_s,
                ])
            out.append("\n### 1b. Warunki R1, Relacje Dynamiczne i Al-Mubtazz\n")
            out.append(md_table(["Planeta", "Maltretacje (7)", "Bonifikacje (7)", "Łagodzenia", "Status"], cond_rows))
            out.append(f"\n- **11 Nieszczęść Księżyca ({len(r1_cond['moon_misfortunes'])}):** " + (", ".join(r1_cond["moon_misfortunes"]) or "Brak"))
            out.append("- **Relacje dynamiczne (ITA Book III):** " + (" | ".join(r1_cond["relations"]) or "Brak"))

            syz_info = find_prenatal_syzygy(y, m, d, h, mn, lat, lng, tz)
            alm = eval_al_mubtazz_and_hylaj(natal_s, plac_n, syz_info)
            out.append("\n**Al-Mubtazz (5/4/3/2/1, al-Qabīsī I.22) & Hīlāj / Kadkhudāh:**")
            out.append(md_table(
                ["Punkt hylegiczny", "Pozycja", "Zwycięzca (Al-Mubtazz)", "Punkty", "Rozkład"],
                [[pw["point"], pw["pos"], pw["winner"], pw["score"], pw["breakdown"]] for pw in alm["point_winners"]],
            ))
            out.append(f"- **Almuten Figuris (5 pkt + pozycja domowa WS):** {alm['almuten_figuris']} (`{alm['figuris_ranking']}`)")
            out.append(f"- **Kandydat Hīlāj:** {alm['hylaj_candidate']} | **Kandydaci Kadkhudāh:** {alm['kadkhudah_candidates']}")
        except Exception as e:
            out.append(f"\n## 1. Wykres Natalny\n[ERROR: {e}]")

    if "houses" in req:
        try:
            h_rows = []
            for idx_h in range(12):
                h_num = idx_h + 1
                _, sp, dp = sign_and_deg(plac_n[idx_h]); _, sw, dw = sign_and_deg(ws_n[idx_h]); _, so, do = sign_and_deg(por_n[idx_h])
                if alc_n:
                    _, sb, db = sign_and_deg(alc_n[idx_h])
                    b_cell, b_rul = f"{sb} {db:.2f}° ({alc_n[idx_h]:.2f}°)", DOMICILE[sb]
                else:
                    b_cell, b_rul = "-", "-"
                h_rows.append([
                    f"{h_num} ({HOUSE_NAMES[h_num]})",
                    f"{sp} {dp:.2f}° ({plac_n[idx_h]:.2f}°)", DOMICILE[sp],
                    f"{sw} {dw:.2f}° ({ws_n[idx_h]:.2f}°)", DOMICILE[sw],
                    f"{so} {do:.2f}° ({por_n[idx_h]:.2f}°)", DOMICILE[so],
                    b_cell, b_rul,
                ])
            out.append("\n## 2. Kuspy Domów (Placidus / Whole Sign / Porphyry / Alcabitius)\n")
            out.append(md_table(["Dom", "Placidus", "Władca P", "Whole Sign", "Władca WS", "Porphyry", "Władca O", "Alcabitius (B)", "Władca B"], h_rows))
        except Exception as e:
            out.append(f"\n## 2. Kuspy Domów\n[ERROR: {e}]")

    if "lots" in req:
        try:
            lots = compute_lots(natal_s, plac_n, por_n, alc_n)
            out.append("\n## 3. Tradycyjne Loty (17 + warianty Małżeństwa)\n")
            out.append(md_table(
                ["Lot", "Znak", "Stopień", "Abs", "P", "WS", "O", "B", "Władca", "Term", "Formuła"],
                [[x["name"], x["sign"], f"{x['position']}°", f"{x['abs_pos']}°", x["natal_placidus_house"], x["natal_whole_sign_house"], x["natal_porphyry_house"], x["natal_alcabitius_house"], x["ruler"], x["term_lord"], x["formula"]] for x in lots],
            ))
        except Exception as e:
            out.append(f"\n## 3. Tradycyjne Loty\n[ERROR: {e}]")

    if "aspects" in req:
        try:
            a_rows = md_aspect_rows(ChartDataFactory.create_natal_chart_data(natal_s, active_points=asp_pts, active_aspects=FULL_ASPECTS).aspects, node_c, axis_c, south_nodes, lilith_c, la_c)
            out.append(f"\n## 4. Aspekty Natalne ({len(a_rows)})\n")
            out.append(md_table(["Punkt 1", "Aspekt", "Punkt 2", "Orb", "Ruch", "Oś", "Tagi"], a_rows))
        except Exception as e:
            out.append(f"\n## 4. Aspekty Natalne\n[ERROR: {e}]")

    if "timing" in req or any(k in req for k in ("profections", "firdaria", "zr", "progressions", "solar_arc", "directions")):
        out.append("\n## 5. Timing & Time Lords\n")
        do_all_t = "timing" in req
        sp_cached = None
        if do_all_t or "progressions" in req or "solar_arc" in req:
            try:
                sp_cached = compute_progressions_bundle(natal_s, t_dt, tz_info)
            except Exception:
                pass
        if do_all_t or "profections" in req:
            try:
                out.append("### Profekcje Roczne (Whole Sign)\n~~~text\n" + run_profections(y, m, d, h, mn, lat, lng, tz, t_str) + "\n~~~")
            except Exception as e:
                out.append(f"### Profekcje Roczne\n[ERROR: {e}]")
        if do_all_t or "firdaria" in req:
            try:
                fdata = compute_firdaria_structured(natal_s, datetime(y, m, d, h, mn), t_dt, trad_c)
                am, asub = fdata["active_major"], fdata["active_sub"]
                sub_txt = f"{asub['lord']}/{asub['sub_lord']} ({asub['start']}..{asub['end']})" if asub else f"{am['lord']} (undivided)"
                out.append(f"### Firdaria ({trad_c})\n- **Konwencja:** 1 rok = {FIRDARIA_JULIAN_YEAR_DAYS:.2f} d | **Sekta:** {fdata['sect']} | {fdata['trad_note']}")
                out.append(f"- **Aktywny okres:** {am['lord']} ({am['years']}y: {am['start']}..{am['end']}) | **Podokres:** {sub_txt}\n")
                out.append(md_table(
                    ["Okres główny", "Lata", "Start", "Koniec", "Status"],
                    [[x["lord"], str(x["years"]), x["start"], x["end"], "ACTIVE" if x is am else "-"] for x in fdata["majors"] if x["cycle"] == 1],
                ))
                if am["subs"]:
                    out.append("\n**Podokresy aktywnego okresu głównego:**\n" + md_table(
                        ["Główny", "Podokres", "Start", "Koniec", "Status"],
                        [[s["lord"], s["sub_lord"], s["start"], s["end"], "ACTIVE" if s is asub else "-"] for s in am["subs"]],
                    ))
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
                out.append("### Progresje Wtórne\n" + md_table(
                    ["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "Prog H", "Nat P", "Nat WS", "Nat O", "Nat B"],
                    md_subject_points_rows(prog_s, subj_pts, plac_p, False, natal_s, plac_n, "P", overlay_alc=alc_n),
                ))
                out.append("\n**Aspekty Progresywno-Natalne:**\n" + md_table(
                    ["Progres", "Aspekt", "Natal", "Orb", "Ruch", "Oś", "Tagi"],
                    md_aspect_rows(sp_cached.progressed_to_natal_aspects, node_c, axis_c, south_nodes, lilith_c, la_c),
                ))
            except Exception as e:
                out.append(f"### Progresje Wtórne\n[ERROR: {e}]")
        if do_all_t or "solar_arc" in req:
            try:
                sa = SolarArcFactory.compute(natal_s, target_iso_utc_datetime=local_to_utc_iso(t_dt, tz_info))
                prog_keys = {(canon_point_name(extract_aspect_tuple(a)[0]), canon_point_name(extract_aspect_tuple(a)[1]), extract_aspect_tuple(a)[2].lower()) for a in (getattr(sp_cached, "progressed_to_natal_aspects", []) or []) if should_keep_aspect(extract_aspect_tuple(a)[0], extract_aspect_tuple(a)[1], node_c, axis_c, south_nodes, lilith_c, la_c, extract_aspect_tuple(a)[2], extract_aspect_tuple(a)[3])}
                sa_rows = []
                for dp in sa.directed_points:
                    dn = canon_point_name(str(getattr(dp, "name", None) or getattr(dp, "point", "?")))
                    if should_keep_point_in_tree(dn, node_c, south_nodes, lilith_c):
                        sa_rows.append([dn, str(getattr(dp, "natal_sign", "-")), f"{getattr(dp, 'directed_sign', '-')} {float(getattr(dp, 'directed_position', 0.0)):.2f}°", f"{float(getattr(dp, 'directed_abs_pos', 0.0)):.2f}°", "yes" if getattr(dp, "sign_changed", False) else ""])
                out.append(f"### Solar Arc ({sa.solar_arc:.4f}°)\n" + md_table(["Punkt", "Natal Znak", "Dyrekcja", "Abs", "Zmiana znaku"], sa_rows))
                out.append("\n**Aspekty Solar Arc -> Natal:**\n" + md_table(
                    ["Dyrekcja", "Aspekt", "Natal", "Orb", "Ruch", "Oś", "Tagi", "W progresjach"],
                    md_aspect_rows(sa.directed_to_natal_aspects, node_c, axis_c, south_nodes, lilith_c, la_c, prog_keys),
                ))
            except Exception as e:
                out.append(f"### Solar Arc\n[ERROR: {e}]")
        if do_all_t or "directions" in req:
            try:
                birth_local, approx_age = datetime(y, m, d, h, mn), max(0.0, (t_dt - datetime(y, m, d)).days / TROPICAL_YEAR_DAYS)
                pds = PrimaryDirectionsFactory.compute(natal_s, max_years=max(60.0, approx_age + 10.0), rate_key="ptolemy")
                pd_rows = [["Converse" if x.is_converse else "Direct", f"{x.direction_years:.2f}y", f"{x.arc:.2f}°", (birth_local + timedelta(days=x.direction_years * TROPICAL_YEAR_DAYS)).strftime("%Y-%m-%d"), str(x.promissor), str(x.aspect), str(x.significator)] for x in pds if (approx_age - 3.0) <= x.direction_years <= (approx_age + 5.0) and should_keep_aspect(str(x.promissor), str(x.significator), node_c, axis_c, south_nodes, lilith_c, la_c, str(x.aspect))]
                out.append(f"### Dyrekcje Prymarne (Placidus Semi-Arc, okno wieku {approx_age:.1f})\n" + md_table(["Kierunek", "Wiek", "Łuk", "Data", "Promisor", "Aspekt", "Sygnifikator"], pd_rows[:60]))
            except Exception as e:
                out.append(f"### Dyrekcje Prymarne\n[ERROR: {e}]")

    if "transit" in req:
        try:
            trans_s = make_subj("Transit", t_dt.year, t_dt.month, t_dt.day, t_dt.hour, t_dt.minute, lat, lng, tz, city_c, nation_c, hsys_c, subj_pts)
            cusps_t = [getattr(trans_s, a).abs_pos for a in HOUSE_ATTRS]
            tr_sign_map = {canon_point_name(getattr(getattr(trans_s, p.lower(), None), "name", p)): str(getattr(getattr(trans_s, p.lower(), None), "sign", "")) for p in transit_pts if getattr(trans_s, p.lower(), None) is not None}
            out.append(f"\n## 6. Tranzyty na {t_dt.strftime('%Y-%m-%d %H:%M')} ({tz})\n")
            out.append(md_table(
                ["Punkt tranzyt.", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "Nat P", "Nat WS", "Nat O", "Nat B", "Tagi"],
                md_subject_points_rows(trans_s, transit_pts, cusps_t, False, natal_s, plac_n, hsys_c, include_own_h=False, overlay_alc=alc_n, prof_sign=prof_sign, prof_lord=prof_lord, is_transit_table=True),
            ))
            out.append("\n**Aspekty Tranzyt -> Natal:**\n" + md_table(
                ["Tranzyt", "Aspekt", "Natal", "Orb", "Ruch", "Oś", "Tagi"],
                md_aspect_rows(
                    ChartDataFactory.create_transit_chart_data(natal_s, trans_s, active_points=asp_pts, active_aspects=TRANSIT_ASPECTS).aspects,
                    node_c, axis_c, south_nodes, lilith_c, la_c, is_transit=True, natal_echo_map=echo_map,
                    prof_sign=prof_sign, prof_lord=prof_lord, p1_sign_map=tr_sign_map, p2_sign_map=natal_sign_map,
                ),
            ))
        except Exception as e:
            out.append(f"\n## 6. Tranzyty\n[ERROR: {e}]")

    if "transit_range" in req:
        try:
            s_dt = datetime(t_dt.year, t_dt.month, t_dt.day) if None in (sy, sm, sd, ey, em, ed) else datetime(sy, sm, sd)
            e_dt = (s_dt + timedelta(days=30)) if None in (sy, sm, sd, ey, em, ed) else datetime(ey, em, ed)
            span = (e_dt - s_dt).days
            if 0 <= span <= 366:
                ephem = EphemerisDataFactory(start_datetime=s_dt, end_datetime=e_dt, step_type=("hours" if span <= 45 else "days"), step=(6 if span <= 45 else 1), lat=lat, lng=lng, tz_str=tz, active_points=asp_pts)
                ephem_subs = ephem.get_ephemeris_data_as_astrological_subjects()
                tr_res = TransitsTimeRangeFactory(natal_s, ephem_subs, active_points=asp_pts, active_aspects=TRANSIT_ASPECTS).get_transit_events(refine_exact_moments=True)
                stations = detect_stations_in_ephemeris(ephem_subs, tz_info)
                tr_rows = []
                for ev in tr_res.events:
                    c1, c2 = canon_point_name(ev.p1_name), canon_point_name(ev.p2_name)
                    if c1 in TRANSIT_DROP_NAMES:
                        continue
                    if should_keep_aspect(c1, c2, node_c, axis_c, south_nodes, lilith_c, la_c, ev.aspect, ev.min_orb):
                        ex_local = to_local_iso(ev.exact_moment, tz_info)
                        ap_local = to_local_iso(ev.applying_start, tz_info)
                        sp_local = to_local_iso(ev.separating_end, tz_info)
                        p1_sgn = None
                        if prof_sign and ephem_subs:
                            try:
                                ev_t = datetime.fromisoformat(ex_local[:19]) if ex_local != "None" else s_dt
                                best_sub = min(ephem_subs, key=lambda s: abs((datetime.fromisoformat(to_local_iso(s.iso_formatted_utc_datetime, tz_info)[:19]) - ev_t).total_seconds()))
                                p1_obj = getattr(best_sub, c1.lower(), None)
                                if p1_obj is not None:
                                    p1_sgn = str(getattr(p1_obj, "sign", ""))
                            except Exception:
                                pass
                        tags = aspect_extra_tags(
                            c1, c2, ev.aspect, float(ev.min_orb), axis_aspects=axis_c,
                            natal_echo_map=echo_map, prof_sign=prof_sign, prof_lord=prof_lord,
                            p1_sign=p1_sgn, p2_sign=natal_sign_map.get(c2), station_info=stations,
                            exact_moment_iso=ex_local, is_transit=True,
                        )
                        tr_rows.append([c1, ev.aspect, c2, ex_local, f"{ev.min_orb:.3f}°", f"{ap_local} .. {sp_local}", "yes" if (c1 in AXIS_NAMES or c2 in AXIS_NAMES) else "", " ".join(tags) or "-"])
                out.append(f"\n## 7. Kulminacje Tranzytów (tz={tz} | p1=Tranzyt -> p2=Natal | {s_dt.strftime('%Y-%m-%d')} .. {e_dt.strftime('%Y-%m-%d')})\n" + md_table(["Tranzyt", "Aspekt", "Natal", f"Ścisły moment ({tz})", "Min orb", f"Okno ({tz})", "Oś", "Tagi"], tr_rows))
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
                out.append(md_table(
                    ["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", f"Ret H ({hsys_c})", "Nat P", "Nat WS", "Nat O", "Nat B"],
                    md_subject_points_rows(ret_s, subj_pts, cusps_r, False, natal_s, plac_n, hsys_c, overlay_alc=alc_n),
                ))
                out.append(f"\n**Aspekty {rt} Return -> Natal:**\n" + md_table(
                    ["Zwrot", "Aspekt", "Natal", "Orb", "Ruch", "Oś", "Tagi"],
                    md_aspect_rows(ChartDataFactory.create_return_chart_data(natal_subject=natal_s, return_subject=ret_s, include_house_comparison=True, active_points=asp_pts, active_aspects=REL_ASPECTS).aspects, node_c, axis_c, south_nodes, lilith_c, la_c, second_first=True, natal_echo_map=echo_map),
                ))
        except Exception as e:
            out.append(f"\n## 8. Zwroty (Return)\n[ERROR: {e}]")

    if "eclipses" in req:
        try:
            ey_use = eclipse_year if eclipse_year is not None else t_dt.year
            e_res = EclipseFactory.search_global(start_year=ey_use, count=eclipse_count)
            evs = sorted([("Solar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros) for e in e_res.solar_eclipses] + [("Lunar", e.type, e.datestamp, e.sign, e.degree, e.ecliptic_longitude, e.saros) for e in e_res.lunar_eclipses], key=lambda x: x[2])
            e_rows = []
            for kind, etype, dt_s, sgn, deg_s, lon, saros in evs:
                dt_local = to_local_iso(dt_s, tz_info)
                hp, hw, ho = house_for_deg(lon, plac_n), whole_sign_house(lon, asc_n), house_for_deg(lon, por_n)
                hb = house_for_deg(lon, alc_n) if alc_n else None
                b_str = f"/B:{hb}" if hb is not None else ""
                saros_tag = f"Saros_Solar {saros}" if kind == "Solar" else f"Saros_Lunar {saros}"
                opp = (lon + 180.0) % 360.0
                opp_b = f"/B:{house_for_deg(opp, alc_n)}" if alc_n else ""
                h_txt = f"Moon P:{hp}/WS:{hw}/O:{ho}{b_str} ; Sun P:{house_for_deg(opp, plac_n)}/WS:{whole_sign_house(opp, asc_n)}/O:{house_for_deg(opp, por_n)}{opp_b}" if kind == "Lunar" else f"P:{hp}/WS:{hw}/O:{ho}{b_str}"
                hits = []
                for pt in asp_pts:
                    obj = getattr(natal_s, pt.lower(), None)
                    if obj is None:
                        continue
                    pdeg = getattr(obj, "abs_pos", None)
                    if pdeg is None:
                        continue
                    diff = angular_sep(lon, pdeg)
                    for aname, angle in ECLIPSE_ASPECT_ANGLES:
                        do = abs(diff - angle)
                        if do <= orb and should_keep_aspect(obj.name, "Eclipse", node_c, axis_c, south_nodes, lilith_c, la_c, aname, do):
                            tags = aspect_extra_tags(obj.name, "Eclipse", aname, do, axis_aspects=axis_c)
                            tag_s = (" " + " ".join(tags)) if tags else ""
                            hits.append((do, f"{aname} {obj.name} ({do:.2f}°){tag_s}"))
                hits.sort(key=lambda x: x[0])
                e_rows.append([dt_local, kind, etype, f"{sgn} {deg_s:.2f}°", saros_tag, h_txt, ", ".join(h[1] for h in hits) or "-"])
            out.append(f"\n## 9. Zaćmienia od {ey_use} (orb <= {orb:.1f}°, tz={tz})\n")
            out.append(md_table([f"Data ({tz})", "Typ", "Rodzaj", "Pozycja", "Saros", "Domy (P/WS/O/B)", "Aspekty natalne"], e_rows))
        except Exception as e:
            out.append(f"\n## 9. Zaćmienia\n[ERROR: {e}]")

    if "relationship" in req:
        if None in (y2, m2, d2, h2, mn2, lat2, lng2, tz2):
            out.append("\n## 10. Relacje\n_Pominięto — podaj pełne dane Osoby B (y2..tz2), aby wyliczyć Synastrię, Kompozyt i Davisona._")
        else:
            try:
                validate_tz(tz2)
                b_subj = make_subj("PersonB", y2, m2, d2, h2, mn2, lat2, lng2, tz2, city2, active_points=subj_pts)
                syn_rows = md_aspect_rows(ChartDataFactory.create_synastry_chart_data(natal_s, b_subj, active_points=asp_pts, active_aspects=REL_ASPECTS).aspects, node_c, axis_c, south_nodes, lilith_c, la_c)
                cf = CompositeSubjectFactory(natal_s, b_subj, house_anchor="auto")
                mid_s, dav_s = cf.get_midpoint_composite_subject_model(), cf.get_davison_composite_subject_model()
                plac_m, plac_d = [getattr(mid_s, a).abs_pos for a in HOUSE_ATTRS], [getattr(dav_s, a).abs_pos for a in HOUSE_ATTRS]
                out.append(f"\n## 10. Relacje ({city_c} + {city2})\n")
                out.append("### Aspekty Synastrii\n" + md_table([city_c, "Aspekt", city2, "Orb", "Ruch", "Oś", "Tagi"], syn_rows))
                out.append("\n### Midpoint Composite\n" + md_table(["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "P", "WS", "O", "B"], md_subject_points_rows(mid_s, subj_pts, plac_m, False)))
                out.append("\n### Wykres Davisona\n" + md_table(["Punkt", "Znak", "Stopień", "Abs", "Ruch", "Prędkość/d", "Dekl.", "P", "WS", "O", "B"], md_subject_points_rows(dav_s, subj_pts, plac_d, False)))
            except Exception as e:
                out.append(f"\n## 10. Relacje\n[ERROR: {e}]")

    return "\n".join(out)


@app.get("/ui", response_class=HTMLResponse)
def web_ui():
    for cand in (Path(__file__).with_name("ui.html"), Path("ui.html"), Path("public/ui.html")):
        if cand.exists():
            return HTMLResponse(content=cand.read_text(encoding="utf-8"))
    raise HTTPException(status_code=404, detail="Brak pliku ui.html w repozytorium.")
