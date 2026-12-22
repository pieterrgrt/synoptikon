"""AU-SA: South Australian Legislation (legislation.sa.gov.au, Attorney-General's Department), geldende tekst als pdf.

Id = slug van de wet (`sale-of-goods-act-1895`). De wetpagina `/lz?path=/c/a/<naam met spaties>` noemt de huidige
versie als `…/_legislation-documents/lz/c/a/<slug>/current/<jaar>.<nr>.auth.pdf`; die pdf (autoritatieve versie, Legislation
Revision and Publication Act 2002) levert de tekst via `pdftekst`. Per section staat een regel `<nummer>—<kop>`; delen
(`Part 1—…`) en onderdelen (`Division 1—…`) vormen het pad. Lopende kop- en voetregels (`12.12.2008—Sale of Goods Act
1895`, `Published under the Legislation Revision and Publication Act 2002 7`, `… —Part 1`) vallen weg, de inhoudsopgave
(vóór `The Parliament of South Australia enacts as follows:`), de bijlagen en de wetgevingsgeschiedenis ook.
robots.txt van legislation.sa.gov.au vraagt `Crawl-delay: 10` en sluit `/search` uit; de importer wacht tien seconden
tussen de twee verzoeken.
"""
from __future__ import annotations

import re
import time
from datetime import date

from . import Artikel, Geparseerd
from .http import client
from .pdftekst import regels as pdf_regels

PAGINA = "https://legislation.sa.gov.au/lz?path=/c/a/{naam}"
PDF = "https://www.legislation.sa.gov.au/_legislation-documents/lz/c/a/{slug}/current/{bestand}"
_RUIS = re.compile(r"^(?:\d\d\.\d\d\.\d{4}—.*\d{4}|.*\d{4}—\d\d\.\d\d\.\d{4}|(?:\d+ )?Published under the Legislation Revision.*|.+—(?:Part|Division) \S+)$")
_SECTIE = re.compile(r"^([A-Z]?\d+[A-Z]*)—(.+)$")
_DEEL = re.compile(r"^(Part|Division) (\S+)—(.+)$")
_EINDE = re.compile(r"^(?:Schedule(?: \S+)?—.*|Legislative history)$")


def _id(wet_id: str) -> str:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", wet_id):
        raise ValueError(f"ongeldig SA-id {wet_id!r} (verwacht bijv. sale-of-goods-act-1895)")
    return wet_id


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    paginas = pdf_regels(data)
    versie = date.today().isoformat()
    if paginas and (m := re.match(r"Version: (\d\d)\.(\d\d)\.(\d{4})", paginas[0][0] if paginas[0] else "")):
        versie = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    act = next((r.strip() for r in paginas[0][1:8] if re.search(r"\b(?:Act|Rules?|Regulations?)\s+\d{4}$", r.strip())), "") if paginas else ""
    artikelen: list[Artikel] = []
    delen: dict[str, str] = {}
    huidig: dict | None = None
    begonnen = False

    def sluit() -> None:
        nonlocal huidig
        if huidig:
            artikelen.append(Artikel(nummer=huidig["nr"], tekst="\n\n".join(huidig["regels"]) or "(repealed)",
                                     opschrift=huidig["kop"], pad=" › ".join(x for x in (delen.get("Part"), delen.get("Division")) if x) or None))
        huidig = None

    for pagina in paginas:
        for i, regel in enumerate(pagina):
            r = regel.rstrip()
            s = r.strip()
            if not begonnen:
                begonnen = s == "The Parliament of South Australia enacts as follows:"
                continue
            if not s or _RUIS.match(s):
                continue
            if i < 7 and (d := _DEEL.match(s)) and delen.get(d.group(1)) == s:
                continue  # lopende kop met hetzelfde deel
            if _EINDE.match(s) and not r.startswith(" "):
                sluit()
                huidig = None
                begonnen = False
                continue
            if d := _DEEL.match(s):
                sluit()
                delen[d.group(1)] = s
                if d.group(1) == "Part":
                    delen.pop("Division", None)
            elif (n := _SECTIE.match(s)) and not r.startswith(" "):
                sluit()
                huidig = {"nr": n.group(1), "kop": n.group(2).strip(), "regels": []}
            elif huidig:
                if r.startswith(" (") or not huidig["regels"] or huidig["regels"][-1].endswith((".", ";", ":", "—")):
                    huidig["regels"].append(r.rstrip() if r.startswith(" ") else s)
                else:
                    huidig["regels"][-1] += " " + s
    sluit()
    if not artikelen:
        raise RuntimeError(f"Zuid-Australische wet {wet_id}: geen sections gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or act or f"South Australia {wet_id}", versie=versie,
                      bron_url=bron_url or PAGINA.format(naam=wet_id.replace("-", "%20")), artikelen=artikelen,
                      ruw=data, ruw_extensie="pdf")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    wet_id = _id(wet_id)
    pagina = PAGINA.format(naam=wet_id.replace("-", "%20"))
    with client(timeout=180.0) as c:
        r = c.get(pagina, follow_redirects=True)
        r.raise_for_status()
        m = re.search(rf"/lz/c/a/{re.escape(wet_id)}/current/([\d.]+\.auth\.pdf)", r.text)
        if not m:
            raise RuntimeError(f"Zuid-Australische wet {wet_id}: geen huidige pdf gevonden")
        time.sleep(10)
        d = c.get(PDF.format(slug=wet_id, bestand=m.group(1)), follow_redirects=True)
        d.raise_for_status()
    return parse(d.content, wet_id, pagina, titel)
