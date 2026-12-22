"""US: United States Code (Office of the Law Revision Counsel, uscode.house.gov), USLM-XML.

De downloadpagina (`download.html`) noemt per release point de zip-bestanden per titel, bijv.
`releasepoints/us/pl/119/154/xml_usc15@119-154.zip`. We zoeken het pad voor de gevraagde titel met een regex,
halen de zip op en pakken hem in het geheugen uit. In de zip staat één bestand `uscNN.xml` met de USLM-XML van de
hele titel (titel 15 is ±30 MB); die parsen we met `iterparse` en wissen elke sectie na verwerking, zodat het
geheugen laag blijft.

Elke `<section>` met identifier `/us/usc/t15/s1681a` wordt een artikel: nummer uit `<num value="…">`, opschrift
uit `<heading>`, tekst uit de blokken onder `<section>` (zonder `<sourceCredit>`, `<notes>` en `<toc>`), en pad uit
de omliggende chapter/subchapter/part. Intrekkingen en overplaatsingen (`status="repealed"`/`"transferred"`) en
secties zonder tekst slaan we over. De versie is de `docPublicationName` zonder `Online@` ("Public Law 119-154").
"""
from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile

from . import Artikel, Geparseerd
from .http import client

NS = "{http://xml.house.gov/schemas/uslm/1.0}"
DC = "{http://purl.org/dc/elements/1.1/}"
PAGINA = "https://uscode.house.gov/download.html"
DOWNLOAD = "https://uscode.house.gov/download/"
WEB = "https://uscode.house.gov/browse/prelim@title{n}"

# Blokelementen die elk een eigen regel krijgen; de rest is inline (content, chapeau, heading, ref, …).
_BLOK = {"p", "subsection", "paragraph", "subparagraph", "clause", "continuation", "item"}
_SKIP = {"sourceCredit", "notes", "note", "toc"}

_KLEINE_WOORDEN = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into", "nor", "of", "on", "or",
                   "per", "the", "to", "versus", "via", "with"}


def _lokaal(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _norm(tekst: str) -> str:
    return re.sub(r"\s+", " ", tekst).strip()


def _titelnummer(id: str) -> int:
    m = re.fullmatch(r"(?:usc)?(\d+)", id.strip(), re.I)
    if not m:
        raise ValueError(f"Onbekende US Code-id {id!r}; verwacht 'usc15'")
    return int(m.group(1))


def _titelkas(tekst: str) -> str:
    """'MONOPOLIES AND COMBINATIONS IN RESTRAINT OF TRADE' → 'Monopolies and Combinations in Restraint of Trade'."""
    if not tekst.isupper():
        return tekst
    woorden = tekst.split(" ")
    uit = []
    for i, w in enumerate(woorden):
        laag = w.lower()
        if i and laag in _KLEINE_WOORDEN:
            uit.append(laag)
        else:
            # "TRADE-MARKS" → "Trade-Marks"
            uit.append("-".join(deel[:1].upper() + deel[1:].lower() for deel in laag.split("-")))
    return " ".join(uit)


def _kop(el: ET.Element) -> str | None:
    """Eén niveau van het pad: 'Chapter 1 — Monopolies and Combinations in Restraint of Trade'."""
    num = el.find(NS + "num")
    kop = el.find(NS + "heading")
    nummer = _norm("".join(num.itertext())).rstrip("—- ").strip() if num is not None else ""
    opschrift = _norm("".join(kop.itertext())) if kop is not None else ""
    if nummer:
        delen = nummer.split(" ", 1)
        nummer = delen[0].capitalize() + (" " + delen[1] if len(delen) > 1 else "")
    if opschrift:
        opschrift = _titelkas(opschrift)
    if nummer and opschrift:
        return f"{nummer} — {opschrift}"
    return nummer or opschrift or None


def _tekst(section: ET.Element) -> str:
    """Tekst van een sectie: elk blokelement op een eigen regel, met het nummer voorop."""
    regels: list[str] = []
    huidig: list[str] = []

    def flush() -> None:
        s = _norm("".join(huidig))
        huidig.clear()
        if s:
            regels.append(s)

    def loop(el: ET.Element) -> None:
        tag = _lokaal(el.tag)
        if tag in _SKIP:
            return
        if tag == "num":
            if el.text:
                huidig.append(el.text)
            huidig.append(" ")
            return
        if tag in _BLOK:
            flush()
            if el.text:
                huidig.append(el.text)
            for kind in el:
                if _lokaal(kind.tag) not in _SKIP:
                    loop(kind)
                if kind.tail:
                    huidig.append(kind.tail)
            flush()
        else:
            if el.text:
                huidig.append(el.text)
            for kind in el:
                if _lokaal(kind.tag) not in _SKIP:
                    loop(kind)
                if kind.tail:
                    huidig.append(kind.tail)

    for kind in section:
        tag = _lokaal(kind.tag)
        if tag in _SKIP or tag in ("num", "heading"):
            continue
        loop(kind)
    flush()
    return "\n".join(regels)


def _uscode(pad: str) -> re.Pattern:
    return re.compile(rf"{pad}/s[^/]+$")


def _parse_xml(stream, n: int) -> tuple[dict[str, str], list[Artikel]]:
    patroon = _uscode(f"/us/usc/t{n}")
    stack: list[ET.Element] = []
    meta: dict[str, str] = {}
    artikelen: list[Artikel] = []
    gezien: set[str] = set()
    for event, elem in ET.iterparse(stream, events=("start", "end")):
        tag = _lokaal(elem.tag)
        if event == "start":
            stack.append(elem)
            continue
        if elem.tag == DC + "title" and elem.text and "titel" not in meta:
            meta["titel"] = _norm(elem.text)
        elif tag == "docPublicationName" and elem.text and "publicatie" not in meta:
            meta["publicatie"] = _norm(elem.text)
        if tag == "section":
            ident = elem.get("identifier") or ""
            if (patroon.fullmatch(ident)
                    and (elem.get("status") or "").lower() not in ("repealed", "transferred")):
                pad_koppen: list[str] = []
                for ouder in stack[:-1]:
                    otag = _lokaal(ouder.tag)
                    if otag == "chapter":
                        k = _kop(ouder)
                        pad_koppen = [k] if k else []
                    elif otag in ("subchapter", "part"):
                        k = _kop(ouder)
                        if k:
                            pad_koppen = [*pad_koppen, k]
                num = elem.find(NS + "num")
                nummer = (num.get("value") if num is not None else None) or ""
                if nummer and nummer not in gezien:
                    tekst = _tekst(elem)
                    if tekst:
                        gezien.add(nummer)
                        kop = elem.find(NS + "heading")
                        opschrift = _norm("".join(kop.itertext())) if kop is not None else None
                        artikelen.append(Artikel(nummer=nummer, tekst=tekst, opschrift=opschrift or None,
                                                 pad=" › ".join(pad_koppen) or None))
            # clear() alleen laat het lege element aan de ouder hangen. Verwijder de sectie ook uit die ouder,
            # zodat de XML-boom niet met duizenden lege secties groeit terwijl de artikelen al zijn omgezet.
            ouder = stack[-2] if len(stack) > 1 else None
            elem.clear()
            if ouder is not None:
                ouder.remove(elem)
        elif tag in ("toc", "notes", "note", "sourceCredit"):
            staart = elem.tail  # clear() wist ook de tekst na een noot midden in een zin
            elem.clear()
            elem.tail = staart
        if stack and stack[-1] is elem:
            stack.pop()
    return meta, artikelen


def parse(data: bytes | str, id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    n = _titelnummer(id)
    raw = data.encode() if isinstance(data, str) else data
    if raw[:4] == b"PK\x03\x04":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            naam = next((k for k in z.namelist() if k.lower().endswith(".xml")), None)
            if naam is None:
                raise ValueError(f"Geen XML-bestand in de zip voor {id}")
            with z.open(naam) as stream:
                meta, artikelen = _parse_xml(stream, n)
    else:
        meta, artikelen = _parse_xml(io.BytesIO(raw), n)

    publicatie = meta.get("publicatie") or ""
    versie = "Public Law " + publicatie.removeprefix("Online@").strip() if publicatie else ""
    if titel is None:
        titel = meta.get("titel") or f"Title {n}"
    return Geparseerd(
        wet_id=f"usc{n}",
        titel=titel,
        versie=versie,
        bron_url=bron_url or WEB.format(n=n),
        artikelen=artikelen,
        ruw=raw,
        ruw_extensie="zip",
    )


def _releasepad(pagina: str, n: int) -> str:
    nn = f"{n:02d}"
    m = re.search(rf"releasepoints/us/pl/(\d+)/([\w-]+)/xml_usc{nn}@[\w-]+\.zip", pagina)
    if not m:
        raise ValueError(f"Geen release point voor titel {n} op {PAGINA}")
    return m.group(0)


def release_versie(pad: str) -> str:
    """Het versielabel dat `parse` ook uit de XML haalt, bijvoorbeeld 'Public Law 119-154'."""
    m = re.search(r"@(\d+)-(\d+(?:not[\w-]+)?)\.zip$", pad)  # '119-162not155': tot en met 162, zonder 155
    if not m:
        raise ValueError(f"Geen Public Law-release in {pad!r}")
    return f"Public Law {m.group(1)}-{m.group(2)}"


def release_nieuwer(pad: str, opgeslagen: str) -> bool:
    """Alleen een latere Public Law-release is nieuw; een gelijke of oudere bronrelease niet opnieuw downloaden."""
    def nummer(versie: str) -> tuple[int, int, bool] | None:
        m = re.fullmatch(r"(?:Public Law\s+)?(\d+)-(\d+)(not[\w-]+)?", versie.strip())
        # Een volledige release is nieuwer dan dezelfde release met een uitgezonderde wet.
        return (int(m.group(1)), int(m.group(2)), not m.group(3)) if m else None

    huidig = nummer(release_versie(pad))
    bestaand = nummer(opgeslagen)
    return bestaand is None or (huidig is not None and huidig > bestaand)


def haal_op(id: str, titel: str | None = None, releasepad: str | None = None) -> Geparseerd:
    """`id` als 'usc15' (titelnummer zonder voorloopnul). Een bekend releasepad voorkomt een extra paginaverzoek."""
    n = _titelnummer(id)
    with client(timeout=300.0) as c:
        pad = releasepad
        if pad is None:
            r = c.get(PAGINA)
            r.raise_for_status()
            pad = _releasepad(r.text, n)
        z = c.get(DOWNLOAD + pad)
        z.raise_for_status()
    return parse(z.content, id, None, titel)
