#!/usr/bin/env python3
"""Bouwt de wereldbol voor de hoofdpagina: landvormen in graden (lengte, breedte), één keer, offline.

De platte atlas (`bouw_wereldkaart.py`) projecteert al op de server; de bol draait, dus de projectie (orthografisch)
gebeurt in de browser (`static/js/bol.js`). Dit bestand levert alleen de ruwe vormen, vereenvoudigd en afgerond op
0,1° (ca. 11 km: op een bol van een schermbreedte minder dan een pixel).

Dezelfde bronnen en dezelfde uitzonderingen als de kaart: QC, CA-NL, CA-ON, AU-QLD, AU-SA, AU-WA, AU-TAS, AU-NT, US-DE, US-FL, US-PA, US-TX, US-SC, US-IN, US-CT, US-CO, US-MN, US-SD, US-VT, US-UT, US-ND, US-IA, US-WY, US-MO, US-DC, US-VA, US-WV, US-MD, US-WA, US-HI, US-KS, US-KY, US-ME, US-MT, US-LA en US-CA uit de admin-1-laag (de Spaanse autonome gemeenschappen uit de fijne), EN, SC, GB-NIR, HK, MT en JE uit de subunits, EU als
de lidstaten samen. Per vorm ook een anker (zwaartepunt van het grootste deel) om de bol naartoe te draaien.

Gebruik:  python3 -I scripts/bouw_wereldbol.py [--data /tmp/natural-earth] [--uit synoptikon/static/kaart/bol.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bouw_wereldkaart import (EU_LIDSTATEN, LANDEN, PROVINCIES, PROVINCIES_FIJN,  # noqa: E402
                              SPAANSE_GEMEENSCHAPPEN, SUBUNITS, _code, haal, ringen_van, vereenvoudig)


# Deelstaten met een eigen stelsel: iso_3166_2 in de admin-1-laag → code in Synoptikon.
DEELSTATEN = {"CA-QC": "QC", "CA-NL": "CA-NL", "CA-ON": "CA-ON", "AU-QLD": "AU-QLD", "AU-SA": "AU-SA", "AU-WA": "AU-WA", "AU-TAS": "AU-TAS", "AU-NT": "AU-NT", "US-DE": "US-DE", "US-FL": "US-FL", "US-PA": "US-PA",
              "US-TX": "US-TX", "US-SC": "US-SC", "US-IN": "US-IN", "US-CT": "US-CT", "US-CO": "US-CO", "US-MN": "US-MN", "US-SD": "US-SD", "US-VT": "US-VT", "US-UT": "US-UT", "US-ND": "US-ND", "US-IA": "US-IA", "US-WY": "US-WY", "US-MO": "US-MO", "US-DC": "US-DC", "US-VA": "US-VA", "US-WV": "US-WV", "US-MD": "US-MD", "US-WA": "US-WA", "US-HI": "US-HI", "US-KS": "US-KS", "US-KY": "US-KY", "US-ME": "US-ME", "US-MT": "US-MT",
              "US-LA": "US-LA", "US-CA": "US-CA"}


def _opp(ring: list[tuple[float, float]]) -> float:
    return sum(ring[i][0] * ring[i - 1][1] - ring[i - 1][0] * ring[i][1] for i in range(len(ring))) / 2


def ringen(geometrie: dict, tol: float, min_opp: float) -> list[list[float]]:
    """De buitenringen van een vorm als platte lijsten [lon, lat, lon, lat, …], vereenvoudigd en afgerond."""
    uit = []
    for ring in ringen_van(geometrie):
        punten = vereenvoudig(ring, tol)
        if len(punten) < 4 or abs(_opp(punten)) < min_opp:
            continue
        plat: list[float] = []
        vorige = None
        for lon, lat in punten:
            p = (round(lon, 1), round(lat, 1))
            if p != vorige:
                plat += p
                vorige = p
        if len(plat) >= 6:
            uit.append(plat)
    return uit


def anker(delen: list[list[float]]) -> list[float] | None:
    """Zwaartepunt van het grootste deel, in graden (op deze schaal is vlak rekenen goed genoeg)."""
    beste, beste_opp = None, 0.0
    for plat in delen:
        ring = list(zip(plat[0::2], plat[1::2]))
        a = cx = cy = 0.0
        for i in range(len(ring)):
            (x0, y0), (x1, y1) = ring[i - 1], ring[i]
            k = x0 * y1 - x1 * y0
            a += k
            cx += (x0 + x1) * k
            cy += (y0 + y1) * k
        if a and abs(a) > beste_opp:
            beste_opp, beste = abs(a), [round(cx / (3 * a), 1), round(cy / (3 * a), 1)]
    return beste


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", default="/tmp/natural-earth")
    p.add_argument("--uit", default="synoptikon/static/kaart/bol.json")
    p.add_argument("--tol", type=float, default=0.12, help="vereenvoudiging in graden")
    p.add_argument("--min-opp", type=float, default=0.25, help="kleinste eiland in vierkante graden")
    a = p.parse_args(argv)
    data = Path(a.data)

    landen: dict[str, list[list[float]]] = {}
    for f in haal(LANDEN, data)["features"]:
        code = _code(f.get("properties") or {})
        if code and (r := ringen(f.get("geometry") or {}, a.tol, a.min_opp)):
            landen.setdefault(code, []).extend(r)
    for f in haal(PROVINCIES, data)["features"]:
        code = DEELSTATEN.get((f.get("properties") or {}).get("iso_3166_2") or "")
        klein = code is not None and code != "QC"  # Delaware is kleiner dan het eilandminimum
        if code and (r := ringen(f.get("geometry") or {}, a.tol / 4 if klein else a.tol, 0.0 if klein else a.min_opp)):
            landen[code] = r
    # Spaanse autonome gemeenschappen uit 10m admin-1, per region_cod (provincies samen).
    for f in haal(PROVINCIES_FIJN, data)["features"]:
        e = f.get("properties") or {}
        code = next((c for c, regio in SPAANSE_GEMEENSCHAPPEN.items() if e.get("region_cod") == regio), None)
        if code and (r := ringen(f.get("geometry") or {}, a.tol / 2, 0.05)):
            landen.setdefault(code, []).extend(r)
    wil = {"EN": ("ENG", "WLS"), "SC": ("SCT",), "GB-NIR": ("NIR",), "HK": ("HKG",), "MT": ("MLT",), "JE": ("JEY",), "LI": ("LIE",), "MH": ("MHL",), "TO": ("TON",), "NR": ("NRU",), "VA": ("VAT",), "MC": ("MCO",), "MO": ("MAC",), "KM": ("COM",), "MV": ("MDV",), "MU": ("MUS",), "SYC": ("SYC",), "FM": ("FSM",), "LC": ("LCA",), "CV": ("CPV",), "DM": ("DMA",), "GD": ("GRD",), "AG": ("ACA", "ACB"), "KN": ("KNA",)}   # LI, MH, TO, NR, VA, KM, MV, MU, SYC, FM, LC, CV, DM, GD, AG, KN vallen op 110m weg of hebben een eigen code
    for f in haal(SUBUNITS, data)["features"]:
        su = (f.get("properties") or {}).get("SU_A3") or ""
        for code, units in wil.items():
            if su in units and (r := ringen(f.get("geometry") or {}, a.tol / 4, 0.0)):
                landen.setdefault(code + "_", []).extend(r)
    for code in wil:
        if code + "_" in landen:
            landen[code] = landen.pop(code + "_")
    # Vaticaanstad, Monaco en Macau zijn kleiner dan de afronding op 0,1°: een klein vierkant (0,3°) om het midden, zodat het stelsel zichtbaar blijft.
    for code, unit in (("VA", "VAT"), ("MC", "MCO"), ("MO", "MAC")):
        if code in landen:
            continue
        for f in haal(SUBUNITS, data)["features"]:
            if (f.get("properties") or {}).get("SU_A3") == unit:
                pts = [pt for ring in ringen_van(f.get("geometry") or {}) for pt in ring]
                if pts:
                    x, y = round(sum(p[0] for p in pts) / len(pts), 1), round(sum(p[1] for p in pts) / len(pts), 1)
                    landen[code] = [[x - 0.15, y - 0.15, x + 0.15, y - 0.15, x + 0.15, y + 0.15, x - 0.15, y + 0.15]]

    ankers = {c: x for c, d in landen.items() if (x := anker(d))}
    uit = dict(bron="Natural Earth (publiek domein)", eu=[c for c in EU_LIDSTATEN if c in landen],
               landen=landen, ankers=ankers)
    doel = Path(a.uit)
    if doel.exists() and (weg := set(json.loads(doel.read_text())["landen"]) - set(landen)):  # bij een merge raakt zo'n regel snel zoek
        print(f"let op, vervallen vormen: {', '.join(sorted(weg))}", file=sys.stderr)
    doel.parent.mkdir(parents=True, exist_ok=True)
    doel.write_text(json.dumps(uit, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    print(f"{doel}: {len(landen)} vormen, {doel.stat().st_size // 1024} kB", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
