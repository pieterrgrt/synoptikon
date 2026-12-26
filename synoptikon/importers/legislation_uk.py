"""EN: legislation.gov.uk, Crown Legislation Markup Language (CLML).

`https://www.legislation.gov.uk/{type}/{jaar}/{nr}/data.xml` geeft de
geconsolideerde ("latest available revised") tekst. Een section is een
<P1> (met <Pnumber>), meestal binnen een <P1group> met het opschrift als
<Title>. Part en Cross-heading (<Pblock>) vormen het pad. Schedules laten we
weg: ze hebben een eigen nummering ("Sch 2 para 1") die niet in de
section-reeks past. Grote wetten (Sentencing Act 2020) zetten hun Parts in een <Group>. <Commentary> (de redactionele voetnoten) en de
verwijzingen ernaar vallen weg; ingevoegde tekst (<Addition>, <Substitution>)
blijft staan, want dat is de geldende tekst.
"""
from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from datetime import date

import httpx

from . import Artikel, Geparseerd
from .http import client

URL = "https://www.legislation.gov.uk/{id}/data.xml"
WEB = "https://www.legislation.gov.uk/{id}"
L = "{http://www.legislation.gov.uk/namespaces/legislation}"
M = "{http://www.legislation.gov.uk/namespaces/metadata}"
DC = "{http://purl.org/dc/elements/1.1/}"
_WEG = {L + "Commentary", L + "CommentaryRef", L + "Commentaries", L + "Footnote", L + "FootnoteRef"}


def _tekst(el: ET.Element) -> str:
    delen: list[str] = []

    def loop(e: ET.Element) -> None:
        if e.tag in _WEG:
            if e.tail:
                delen.append(e.tail)
            return
        if e.text:
            delen.append(e.text)
        for k in e:
            loop(k)
        if e.tail and e is not el:
            delen.append(e.tail)

    loop(el)
    return re.sub(r"\s+", " ", "".join(delen)).strip()


def _nummer(i: int, soort: str) -> str:
    if soort.startswith("alpha"):
        return chr(96 + i) if i <= 26 else chr(96 + (i - 1) // 26) + chr(97 + (i - 1) % 26)
    if soort.startswith("roman"):
        uit = ""
        for waarde, teken in ((50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
            while i >= waarde:
                uit, i = uit + teken, i - waarde
        return uit
    return str(i)


def _alineas(p1: ET.Element) -> list[str]:
    """Eén alinea per subsection, met "(1)" voorop; dieper geneste paragrafen, definities en ingevoegde tekst op eigen regels.

    Alles in de volgorde van de bron: slottekst na (a), (b) blijft erachter staan."""
    uit: list[str] = []
    kop: list[str] = []  # nummers die nog op hun eerste tekst wachten

    def regel(tekst: str, diepte: int) -> None:
        if tekst or kop:
            uit.append("    " * (diepte - 1) + " ".join([*kop, tekst]).strip())
            kop.clear()

    def genummerd(el: ET.Element, nummer: str, diepte: int, onder: int) -> None:
        if kop and kop[-1].startswith("("):  # een lid zonder eigen tekst houdt zijn nummer op een eigen regel
            regel("", max(1, diepte - 1))
        if nummer:
            kop.append(nummer)
        loop(el, onder)
        if kop:
            regel("", max(1, onder - 1))

    def loop(e: ET.Element, diepte: int) -> None:
        for i, k in enumerate(e, 1):
            naam = k.tag.rsplit("}", 1)[-1]
            if k.tag in _WEG or naam == "Pnumber":
                continue
            if re.fullmatch(r"P[1-7]", naam):
                nr = k.find(L + "Pnumber")
                t = _tekst(nr) if nr is not None else ""
                # een P1 staat hier alleen in ingevoegde tekst en heeft daar een section-nummer
                genummerd(k, "" if not t else t if naam == "P1" else f"({t})", diepte + 1, diepte + (naam != "P1"))
            elif naam == "ListItem":
                nummer = k.get("NumberOverride") or (_nummer(i, e.get("Type") or "") if e.tag == L + "OrderedList" else "")
                if nummer.isalnum():
                    nummer = {"parens": f"({nummer})", "period": f"{nummer}."}.get(e.get("Decoration") or "", nummer)
                genummerd(k, nummer, diepte, diepte)
            elif naam in ("OrderedList", "UnorderedList"):
                loop(k, diepte + (e.tag != L + "BlockAmendment"))
            elif naam == "BlockAmendment":
                if kop:  # het lid bestaat alleen uit ingevoegde tekst: zijn nummer hoort vóór het aanhalingsteken
                    regel("", max(1, diepte - 1))
                begin = len(uit)
                loop(k, diepte)
                if k.get("Format") in ("double", "default") and len(uit) > begin:
                    inspring = len(uit[begin]) - len(uit[begin].lstrip())
                    uit[begin] = uit[begin][:inspring] + "“" + uit[begin][inspring:]
                    uit[-1] += "”"
            elif naam == "AppendText":  # de punt of het voegwoord na ingevoegde tekst
                if (t := _tekst(k)) and uit:
                    uit[-1] += t if re.match(r"[.,;:)]", t) else " " + t
            elif naam == "tr":
                regel(" | ".join(t for c in k if (t := _tekst(c))), diepte)
            elif naam in ("Text", "Title", "Number", "Reference", "Formula", "FragmentNumber", "FragmentTitle"):
                if t := _tekst(k):
                    regel(t, max(1, diepte - 1) if diepte > 1 else 1)
            else:
                loop(k, diepte)

    loop(p1, 1)
    return uit


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    root = ET.fromstring(data)
    body = root.find(f".//{L}Body")
    artikelen: list[Artikel] = []

    def loop(el: ET.Element, pad: list[str], opschrift: str | None) -> None:
        for k in el:
            naam = k.tag.removeprefix(L)
            if naam in ("Group", "Part", "Chapter", "Pblock"):
                nr = k.find(L + "Number")
                kop = " ".join(x for x in (_tekst(nr) if nr is not None else "", _tekst(k.find(L + "Title")) if k.find(L + "Title") is not None else "") if x)
                loop(k, [*pad, kop] if kop else pad, None)
            elif naam == "P1group":
                t = k.find(L + "Title")
                loop(k, pad, _tekst(t).rstrip(".") if t is not None else None)
            elif naam == "P1":
                nr = k.find(L + "Pnumber")
                if nr is None:
                    continue
                artikelen.append(Artikel(nummer=_tekst(nr), tekst="\n\n".join(_alineas(k)) or "(repealed)", opschrift=opschrift,
                                         pad=" › ".join(pad) or None))
    if body is not None:
        loop(body, [], None)
    if titel is None:
        t = root.find(f".//{L}PrimaryPrelims/{L}Title")
        if t is None:  # Orders in Council hebben geen PrimaryPrelims
            t = root.find(f".//{L}SecondaryPrelims/{L}Title")
        if t is None:
            t = root.find(f".//{DC}title")
        titel = (_tekst(t) if t is not None else "") or wet_id
    versie = date.today().isoformat()
    m = re.search(rb'RestrictStartDate="(\d{4}-\d\d-\d\d)"', data[:3000])
    if m:
        versie = m.group(1).decode()
    elif (status := root.find(f".//{M}DocumentStatus")) is not None and status.get("Value") == "final":
        # alleen de tekst zoals vastgesteld; de site heeft er geen bijgewerkte versie van
        d = root.find(f".//{M}EnactmentDate")
        d = d if d is not None else root.find(f".//{M}Made")
        versie = f"oorspronkelijke tekst ({d.get('Date')})" if d is not None and d.get("Date") else "oorspronkelijke tekst"
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie, bron_url=bron_url or WEB.format(id=wet_id), artikelen=artikelen, ruw=data, ruw_extensie="xml")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """`wet_id`: bijv. 'ukpga/1979/54' (Sale of Goods Act 1979). Een 202 zonder inhoud betekent dat de site de XML nog maakt."""
    wet_id = wet_id.strip("/")
    with client(timeout=180.0) as c:
        for poging in range(4):
            if poging:
                time.sleep(15)
            r = c.get(URL.format(id=wet_id))
            r.raise_for_status()
            if r.status_code != 202:
                break
        else:  # telt bij `aanvullen` als netwerkfout, niet als mislukte wet
            raise httpx.RemoteProtocolError(f"{wet_id}: de site maakt de tekst nog aan (HTTP 202)")
    return parse(r.content, wet_id, WEB.format(id=wet_id), titel)
