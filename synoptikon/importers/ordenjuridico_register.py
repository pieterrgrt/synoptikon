"""MX: de lijst van alle federale wetten van Orden Jurídico Nacional (#570), als `wet_id` van `ordenjuridico` (`wo17186`).

`/leyes.php` geeft in de eerste tabel alle federale wetten met datum van publicatie en van de laatste hervorming; de tweede tabel
(reglamentos) telt niet mee. De lijst verwijst naar `/Documentos/Federal/wo<nr>.doc`, de lezer gebruikt `/Documentos/Federal/html/wo<nr>.html`.
Eén verzoek voor de lijst; de teksten (één verzoek per wet) komen in de nachtronde.

Geen robots.txt (404, nagelezen 02-01-2027); verzoeken gaan met de standaardpauze per host. Een onverwacht korte lijst geeft een fout:
dan houdt de dekking haar oude cijfers. De hervormingsdatum uit de lijst komt in de opgeslagen versie, zodat `hervormd` een wet
opnieuw laat ophalen zodra de lijst een nieuwere datum noemt.
"""
from __future__ import annotations

import html
import re
from collections.abc import Callable

from .http import client

LIJST = "http://www.ordenjuridico.gob.mx/leyes.php"
MINSTENS = 250  # stand van 02-01-2027: 302 federale wetten (#570)
_RIJ = re.compile(r"(?is)<tr><td[^>]*>\d+</td><td[^>]*><a[^>]*id='[^']*?/(wo\d+)\.doc'>(.*?)</a></td>"
                  r"<td[^>]*>([^<]*)</td><td[^>]*>([^<]*)</td></tr>")
TITELS: dict[str, str] = {}  # wet_id → titel, gevuld door `wetten`
HERVORMING: dict[str, str] = {}  # wet_id → datum van de laatste hervorming (dd-mm-jjjj), gevuld door `wetten`


def wetten(haal: Callable[[], str] | None = None) -> dict[str, str]:
    """wet_id → titel van alle federale wetten; `haal` (geeft de html) is er voor tests."""
    if haal is None:
        def haal() -> str:
            with client(timeout=60.0) as c:
                r = c.get(LIJST, follow_redirects=True)
                r.raise_for_status()
            return r.content.decode("cp1252", errors="replace")

    tekst = haal().split("id='myTabla'")[0]  # de tweede tabel zijn de reglamentos
    titels, hervorming = {}, {}
    for wet_id, naam, _, reform in _RIJ.findall(tekst):
        titels[wet_id] = " ".join(html.unescape(re.sub(r"<[^>]+>", "", naam)).split())
        hervorming[wet_id] = reform.strip()
    if len(titels) < MINSTENS:
        raise RuntimeError(f"Orden Jurídico Nacional: maar {len(titels)} federale wetten in de lijst (verwacht minstens {MINSTENS})")
    TITELS.update(titels)
    HERVORMING.update(hervorming)
    return titels


def hervormd(opgeslagen: dict[str, str]) -> set[str]:
    """Wet_id's waarvan de opgeslagen versie de hervormingsdatum uit de lijst niet noemt (`wetten` moet gelopen hebben)."""
    return {i for i, versie in opgeslagen.items() if i in HERVORMING and HERVORMING[i] not in versie}


def aan_te_vullen() -> list[str]:
    """De wet_id's voor de nachtronde, op volgorde van nummer."""
    return sorted(wetten(), key=lambda i: int(i[2:]))
