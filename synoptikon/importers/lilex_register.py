"""LI: de lijst van geldende Liechtensteinse wetten uit de Gebietssystematik van Lilex (gesetze.li).

`GET https://www.gesetze.li/konso/gebietssystematik?lrstart=<groep>` toont het geldende, geconsolideerde recht per
tweecijferige groep van de LR-systematiek (bijv. `21` voor 210 t/m 219) als tabel: LR-nummer, link `/konso/<10 cijfers>`
en titel. De groepen staan in de zijbalk van de pagina zelf (zie `geldende_wetten`). Groep `0` zijn de staatsverdragen (ruim tweederde van de
lijst); die horen bij het internationale recht en blijven hier buiten.

De 10 cijfers zijn `jaar` + `LGBl-nummer` (3) + `deelnummer` (3): `1003001000` is `1003.001`, de sleutel die `lilex.py` en
`register_li.py` gebruiken; een deelnummer (`1912009001`) komt erachter (`1912.009.001`).

De lijst bevat ook verordeningen, kundmachungen, finanzbeschlüsse en hofdecreten. Een wetsregister heeft alleen de wetten
nodig; de titel beslist (zie `_GEEN_WET`), dus een verordening met een wetsachtige titel kan meetellen (niet geverifieerd
tegen een officiële lijst, want die is er niet). robots.txt bestaat niet (404, 02-01-2027); `http.py` houdt een seconde tussen verzoeken aan.
"""
from __future__ import annotations

import re

from .http import client

BASIS = "https://www.gesetze.li/konso/gebietssystematik"
_GROEP = re.compile(r"lrstart=(\d{2})\b")
_RIJ = re.compile(r'<td>([\d.]+)</td>\s*<td><a href="/konso/(\d{10})">(.*?)</a>', re.S)
# eerste woord(en) of hoofd van de titel: verordening, bekendmaking, besluit, decreet, reglement en dergelijke
_GEEN_WET = re.compile(
    r"^(?:(?:Fürstliche[sr]?|Höchste[sr]?)\s+)?\S*(?:verordnung|kundmachung|beschluss|dekret|handschreiben|handbillet|vereinbarung|"
    r"geschäftsordnung|gebührenordnung)\b", re.I)
_VERORDNUNG_KOP = re.compile(r"verordnung(?:\s*\([^)]*\))?\s*$", re.I)


def wet_id(lgbl: str) -> str:
    """`1912009001` → `1912.009.001`, `1003001000` → `1003.001`."""
    return f"{lgbl[:4]}.{lgbl[4:7]}" + (f".{lgbl[7:]}" if lgbl[7:] != "000" else "")


def is_wet(titel: str) -> bool:
    kop = re.split(r"\s+vom\s+", titel, maxsplit=1)[0]
    return not (_GEEN_WET.match(titel) or _VERORDNUNG_KOP.search(kop))


def groepen(pagina: str) -> list[str]:
    """De tweecijferige groepen van het Landesrecht (zonder `0`, de staatsverdragen) uit de zijbalk."""
    return sorted({g for g in _GROEP.findall(pagina) if not g.startswith("0")})


def lees_groep(pagina: str) -> dict[str, str]:
    """`wet_id` → titel voor de rijen van één groep, zonder staatsverdragen (LR-nummer `0.…`)."""
    tabel = pagina[pagina.find('<table class="list'):]
    uit: dict[str, str] = {}
    for lr, lgbl, titel in _RIJ.findall(tabel):
        if not lr.startswith("0"):
            uit[wet_id(lgbl)] = " ".join(re.sub(r"<[^>]+>", "", titel).split())
    return uit


def geldende_wetten(haal=None) -> set[str]:
    """De sleutels van alle geldende wetten; `haal(lrstart) -> str` is er voor tests.

    De zijbalk van de pagina voor hoofdgroep `1` t/m `9` noemt de tweecijferige groepen (`10`…`19`, `20`…`29`); de
    pagina van een tweecijferige groep heeft alle wetten eronder (`21` heeft 210 t/m 219)."""
    uit: dict[str, str] = {}
    with client() as c:
        def ophalen(groep: str) -> str:
            if haal is not None:
                return haal(groep)
            r = c.get(BASIS, params={"lrstart": groep})
            r.raise_for_status()
            return r.text

        groep_lijst = sorted({g for hoofd in "123456789" for g in groepen(ophalen(hoofd))})
        for groep in groep_lijst:
            uit.update(lees_groep(ophalen(groep)))
    return {i for i, titel in uit.items() if is_wet(titel)}
