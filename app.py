import os

os.environ.setdefault("HOME", "/tmp")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp")

from datetime import datetime
from typing import Optional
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

app = FastAPI(title="Astro Raw Data API")

FULL_POINTS = [
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
    "True_North_Lunar_Node", "True_South_Lunar_Node",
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

ECLIPSE_ASPECT_ANGLES = [
    ("conjunction", 0.0),
    ("sextile", 60.0),
    ("square", 90.0),
    ("trine", 120.0),
    ("opposition", 180.0),
]


def make_subj(
    name: str, y: int, m: int, d: int, h: int, mn: int,
    lat: float, lng: float, tz: str, city: str = "Custom", nation: str = "Custom",
):
    return AstrologicalSubjectFactory.from_birth_data(
        name, y, m, d, h, mn,
        city=city,
        nation=nation,
        lng=lng,
        lat=lat,
        tz_str=tz,
        online=False,
        active_points=FULL_POINTS,
        calculate_dignities=True,
    )


def format_points_and_speeds(subj, label: str = "POINTS, SPEEDS & DECLINATION") -> str:
    lines = [f"=== {label} ==="]
    for pt in FULL_POINTS:
        obj = getattr(subj, pt.lower(), None)
        if obj is None:
            continue
        retro = " R" if getattr(obj, "retrograde", False) else ""
        spd = getattr(obj, "speed", None)
        dec = getattr(obj, "declination", None)
        spd_s = f"{spd:+.4f}°/d" if spd is not None else "-"
        dec_s = f"{dec:+.2f}°" if dec is not None else "-"
        house = getattr(obj, "house", "-")
        lines.append(
            f"{obj.name}: {obj.sign} {obj.position:.2f}° ({house}){retro} | speed={spd_s} | dec={dec_s}"
        )
    return "\n".join(lines)


def format_aspects(aspects, title: str = "ASPECTS") -> str:
    if not aspects:
        return f"=== {title} ===\nNone"
    lines = [f"=== {title} ==="]
    for a in aspects:
        mv = getattr(a, "aspect_movement", "")
        mv_s = f", {mv}" if mv else ""
        lines.append(f"{a.p1_name} {a.aspect} {a.p2_name} (orb {a.orbit:.2f}°{mv_s})")
    return "\n".join(lines)


def house_for_deg(deg: float, house_cusps: list[float]) -> int:
    deg = deg % 360.0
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


def find_deg_aspects(deg: float, subj, orb: float) -> list[tuple[float, str, str]]:
    hits = []
    for pt in FULL_POINTS:
        obj = getattr(subj, pt.lower(), None)
        if obj is None:
            continue
        pdeg = getattr(obj, "abs_pos", None)
        if pdeg is None:
            continue
        diff = abs((deg - pdeg + 180.0) % 360.0 - 180.0)
        for aname, angle in ECLIPSE_ASPECT_ANGLES:
            d_orb = abs(diff - angle)
            if d_orb <= orb:
                hits.append((d_orb, aname, obj.name))
    hits.sort(key=lambda x: x[0])
    return hits


@app.get("/", response_class=PlainTextResponse)
def health():
    return "OK"


@app.get("/natal", response_class=PlainTextResponse)
def natal(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float,
    tz: str = "Europe/Warsaw", city: str = "Custom",
):
    subj = make_subj("Natal", y, m, d, h, mn, lat, lng, tz, city=city)
    chart = ChartDataFactory.create_natal_chart_data(
        subj, active_points=FULL_POINTS, active_aspects=FULL_ASPECTS
    )
    return to_context(chart)


@app.get("/transit", response_class=PlainTextResponse)
def transit(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str = "Europe/Warsaw",
    ty: int = 2026, tm: int = 11, td: int = 26, th: int = 12, tmn: int = 0,
):
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    trans_s = make_subj("Transit", ty, tm, td, th, tmn, lat, lng, tz)
    chart = ChartDataFactory.create_transit_chart_data(
        natal_s, trans_s, active_points=FULL_POINTS, active_aspects=TRANSIT_ASPECTS
    )
    return to_context(chart)


@app.get("/transit-range", response_class=PlainTextResponse)
def transit_range(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str = "Europe/Warsaw",
    sy: int = 2026, sm: int = 11, sd: int = 1, ey: int = 2026, em: int = 12, ed: int = 31,
):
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
        start_datetime=start_dt,
        end_datetime=end_dt,
        step_type=step_type,
        step=step,
        lat=lat,
        lng=lng,
        tz_str=tz,
        active_points=FULL_POINTS,
    )
    pts = ephem.get_ephemeris_data_as_astrological_subjects()
    factory = TransitsTimeRangeFactory(
        natal_s, pts, active_points=FULL_POINTS, active_aspects=TRANSIT_ASPECTS
    )
    res = factory.get_transit_events(refine_exact_moments=True)

    lines = [f"=== EXACT TRANSIT EVENTS ({sy:04d}-{sm:02d}-{sd:02d} .. {ey:04d}-{em:02d}-{ed:02d}) ==="]
    for ev in res.events:
        lines.append(
            f"{ev.p1_name} {ev.aspect} {ev.p2_name} | exact={ev.exact_moment} | "
            f"min_orb={ev.min_orb:.3f}° | window={ev.applying_start}..{ev.separating_end}"
        )
    return "\n".join(lines) if len(lines) > 1 else "No transit events in range."


@app.get("/timing", response_class=PlainTextResponse)
def timing(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str = "Europe/Warsaw",
    target_date: str = "2026-11-26",
):
    try:
        target_dt = datetime.strptime(target_date, "%Y-%m-%d")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid target_date (use YYYY-MM-DD): {e}")

    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    iso_utc = f"{target_date}T12:00:00Z"
    approx_age = max(0.0, (target_dt - datetime(y, m, d)).days / 365.2425)

    prof = ProfectionsFactory.from_subject(natal_s, target_date=target_date)
    fird = FirdariaFactory.from_subject(natal_s, target_date=target_date)
    zr_f = ZodiacalReleasingFactory.from_subject(natal_s, lot="fortune", levels=3, target_date=target_date)
    zr_s = ZodiacalReleasingFactory.from_subject(natal_s, lot="spirit", levels=3, target_date=target_date)

    sp = SecondaryProgressionFactory.compute_full(natal_s, target_iso_utc_datetime=iso_utc)
    sa = SolarArcFactory.compute(natal_s, target_iso_utc_datetime=iso_utc)
    pds = PrimaryDirectionsFactory.compute(natal_s, max_years=max(60, int(approx_age) + 10))

    def fmt_zr(lot_name: str, z) -> str:
        path = " -> ".join(
            f"L{idx} {p.sign} ({p.start}..{p.end})"
            + (" [PEAK]" if getattr(p, "is_angular", False) else "")
            + (" [LB]" if getattr(p, "is_loosing_the_bond", False) else "")
            for idx, p in enumerate(z.current_path, 1)
        )
        l1_list = ", ".join(f"{p.sign} ({p.start}..{p.end})" for p in z.periods[:8])
        return f"Lot {lot_name} ({z.lot_sign}, {z.lot_degree:.2f}°)\nCurrent L1-L3: {path}\nL1 overview: {l1_list}"

    pd_window = [
        x for x in pds
        if (approx_age - 3.0) <= x.direction_years <= (approx_age + 5.0)
    ] or pds[:40]
    pd_lines = [
        f"{'Converse' if getattr(x, 'is_converse', False) else 'Direct'} | "
        f"age {x.direction_years:.2f}y | {x.promissor} {x.aspect} {x.significator}"
        for x in pd_window[:60]
    ]

    out = [
        "=== ANNUAL PROFECTIONS ===",
        ReportGenerator(prof).generate_report(),
        "=== FIRDARIA ===",
        ReportGenerator(fird).generate_report(),
        "=== ZODIACAL RELEASING ===",
        fmt_zr("Fortune", zr_f),
        fmt_zr("Spirit", zr_s),
        "=== SECONDARY PROGRESSIONS ===",
        to_context(sp.progressed_subject),
        format_points_and_speeds(sp.progressed_subject, "PROGRESSED POINTS & SPEEDS"),
        format_aspects(sp.progressed_to_natal_aspects, "PROGRESSED-TO-NATAL ASPECTS"),
        f"=== SOLAR ARC (arc={sa.solar_arc:.4f}°) ===",
        sa.model_dump_json(indent=2),
        f"=== PRIMARY DIRECTIONS (PLACIDUS SEMI-ARC, around age {approx_age:.1f}) ===",
        "\n".join(pd_lines) if pd_lines else "None",
    ]
    return "\n\n".join(out)


@app.get("/return", response_class=PlainTextResponse)
def planetary_return(
    y: int, m: int, d: int, h: int, mn: int, lat: float, lng: float, tz: str = "Europe/Warsaw",
    ry: int = 2026, rm: int = 1, rd: int = 1, rtype: str = "Solar",
):
    rtype_clean = rtype.strip().capitalize()
    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    rf = PlanetaryReturnFactory(natal_s, lng=lng, lat=lat, tz_str=tz, online=False)
    ret_s = rf.next_return_from_date(ry, rm, rd, return_type=rtype_clean)
    chart = ChartDataFactory.create_return_chart_data(
        natal_subject=natal_s,
        return_subject=ret_s,
        include_house_comparison=True,
        active_points=FULL_POINTS,
        active_aspects=REL_ASPECTS,
    )
    return to_context(chart)


@app.get("/relationship", response_class=PlainTextResponse)
def relationship(
    y1: int, m1: int, d1: int, h1: int, mn1: int, lat1: float, lng1: float,
    y2: int, m2: int, d2: int, h2: int, mn2: int, lat2: float, lng2: float,
    tz1: str = "Europe/Warsaw", tz2: str = "Europe/Warsaw",
):
    a = make_subj("PersonA", y1, m1, d1, h1, mn1, lat1, lng1, tz1)
    b = make_subj("PersonB", y2, m2, d2, h2, mn2, lat2, lng2, tz2)

    syn = ChartDataFactory.create_synastry_chart_data(
        a, b, active_points=FULL_POINTS, active_aspects=REL_ASPECTS
    )
    comp_f = CompositeSubjectFactory(a, b, house_anchor="auto")
    mid = ChartDataFactory.create_composite_chart_data(
        comp_f.get_midpoint_composite_subject_model(),
        active_points=FULL_POINTS,
        active_aspects=REL_ASPECTS,
    )
    dav = ChartDataFactory.create_composite_chart_data(
        comp_f.get_davison_composite_subject_model(),
        active_points=FULL_POINTS,
        active_aspects=REL_ASPECTS,
    )

    return (
        "=== SYNASTRY ===\n"
        + to_context(syn)
        + "\n\n=== MIDPOINT COMPOSITE ===\n"
        + to_context(mid)
        + "\n\n=== DAVISON ===\n"
        + to_context(dav)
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
    tz: str = "Europe/Warsaw",
):
    res = EclipseFactory.search_global(start_year=start_year, count=count)
    if None in (y, m, d, h, mn, lat, lng):
        return res.model_dump_json(indent=2)

    natal_s = make_subj("Natal", y, m, d, h, mn, lat, lng, tz)
    cusps = [getattr(natal_s, attr).abs_pos for attr in HOUSE_ATTRS]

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
        h_num = house_for_deg(lon, cusps)
        if kind == "Lunar":
            sun_h = house_for_deg((lon + 180.0) % 360.0, cusps)
            h_info = f"Moon House {h_num} / Sun House {sun_h}"
        else:
            h_info = f"House {h_num}"
        lines.append(f"{dt} | {kind} ({etype}) | {sgn} {deg:.2f}° (abs {lon:.2f}°) | Saros {saros} | {h_info}")
        hits = find_deg_aspects(lon, natal_s, orb=orb)
        if hits:
            for d_orb, aname, pname in hits:
                lines.append(f"  - {aname} {pname} (orb {d_orb:.2f}°)")
        else:
            lines.append("  - No natal aspects within orb")
    return "\n".join(lines)
