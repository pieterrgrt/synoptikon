"""FJ: de lijst van alle geldende Acts van Laws of Fiji (#571), als `wet_id` van `legfiji` (de `ActId`).

`/api/get_all_acts` geeft in één verzoek alle Acts met `ActId`, `ActName`, `IsPrincipal`, `Status` en `LastUpdated` (389 op
02-01-2027, alle principal en Active). Begrotingswetten (Appropriation Acts) gelden één begrotingsjaar en tellen niet mee.
De teksten kosten één verzoek voor de inhoudsopgave en één per sectie, dus veel: de nachtronde doet per nacht wat er past,
nieuwe wetten eerst. `LastUpdated` uit de lijst komt in de opgeslagen versie, zodat `gewijzigd` alleen wetten opnieuw laat
ophalen waarvan de lijst een andere datum noemt.

laws.gov.fj heeft geen robots.txt (404, nagelezen 02-01-2027); verzoeken gaan met de standaardpauze per host. Een onverwacht
korte lijst geeft een fout: dan houdt de dekking haar oude cijfers.
"""
from __future__ import annotations

from collections.abc import Callable

from .http import client

LIJST = "https://laws.gov.fj/api/get_all_acts"
MINSTENS = 300  # stand van 02-01-2027: 389 Acts, waarvan één begrotingswet (#571)
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `wetten`
BIJGEWERKT: dict[str, str] = {}  # wet_id → LastUpdated (jjjj-mm-dd, leeg als de lijst er geen geeft)


def wetten(haal: Callable[[], list[dict]] | None = None) -> dict[str, str]:
    """wet_id → titel van alle geldende Acts; `haal` (geeft de lijst) is er voor tests."""
    if haal is None:
        def haal() -> list[dict]:
            with client(timeout=60.0) as c:
                r = c.get(LIJST)
                r.raise_for_status()
            return r.json()

    titels, bijgewerkt = {}, {}
    for a in haal():
        if a.get("Status") != "Active" or "appropriation" in a["ActName"].lower():
            continue
        titels[str(a["ActId"])] = " ".join(a["ActName"].split())
        bijgewerkt[str(a["ActId"])] = (a.get("LastUpdated") or "")[:10]
    if len(titels) < MINSTENS:
        raise RuntimeError(f"Laws of Fiji: maar {len(titels)} geldende Acts in de lijst (verwacht minstens {MINSTENS})")
    TITELS.update(titels)
    BIJGEWERKT.update(bijgewerkt)
    return titels


def gewijzigd(opgeslagen: dict[str, str]) -> set[str]:
    """Wet_id's waarvan de opgeslagen versie de datum uit de lijst niet noemt (`wetten` moet gelopen hebben)."""
    return {i for i, versie in opgeslagen.items() if BIJGEWERKT.get(i) and BIJGEWERKT[i] not in versie}


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van nummer."""
    return sorted(wetten(), key=int)
