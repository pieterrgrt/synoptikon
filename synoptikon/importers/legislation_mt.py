"""MT: geconsolideerde wetgeving van Legislation Malta via ELI.

De ELI-portaalpagina `https://legislation.mt/eli/{id}/eng` bevat RDFa met de
Engelse titel en de datum van de geldende versie. `/eng/pdf` levert dezelfde
versie als pdf met een tekstlaag. Volgens de officiële ELI-FAQ zijn html en xml
nog toekomstige formaten; daarom leest `pdftekst` de pdf en blijft deze module
verantwoordelijk voor de Maltese structuur en opschoning.

In de pdf staat een artikelopschrift vaak in de margekolom vóór het artikel,
met publicatiegegevens ertussen ("Added by:", "Amended by:"). De parser houdt
die staart apart zodat hij niet bij het vorige artikel terechtkomt. `BOOK`,
`PART`, `Title` en `Sub-title` vormen het `pad`. De inhoudsopgave en de apart
genummerde schedules vallen weg.

robots.txt sluit alleen Sogou uit (21-12-2026). De voettekst behoudt auteursrecht
voor het Office of the State Advocate; een open hergebruiklicentie is niet gevonden.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

from . import Artikel, Geparseerd, ImportOvergeslagen, pdftekst
from .http import client

BASIS = "https://legislation.mt/eli"
SITEMAP = BASIS + "/sitemap.xml"

_ART = re.compile(r"^(\d+[A-Z]*)\.\s*(.*)$")
_ART_IN_LINE = re.compile(r"^([A-Z][A-Za-z'’ -]{0,60}?)\.\s*(\d+[A-Z]*)\.\s+(.*)$")
_HOOFDDELING = re.compile(r"^(CHAPTER\s+[IVXLC\d]+[A-Z]?|BOOK\s+\S+|PART\s+\S+|Title\s+\S+|Sub-title\s+\S+|PRELIMINARY|GENERAL PROVISIONS?)$")
_SCHEDULE = re.compile(r"^(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|SIXTH|SEVENTH|EIGHTH|NINTH|TENTH)\s+SCHEDULE\b"
                       r"|^SCHEDULES(?:\s+TO\s+THE\s+CONSTITUTION)?$|^SCHEDULES?(?:\s+(?:\d+|[IVX]+|[A-Z]))?$")
# De kopregel van elke bladzijde: "TITEL [CAP. 188. 7" op oneven en "8 CAP. 188.] TITEL" op even bladzijden.
_KOPREGEL = re.compile(r"\[\s*CAP\.|\bCAP\.\s*\d+[A-Z]?\s*\.?\s*\]|^\d*\s*CONSTITUTION OF MALTA\s*\d*$")
_INHOUD = re.compile(r"^ARRANGEMENT OF (?:ARTICLES|SECTIONS)$")
_KLEINE_L = re.compile(r"^((?:[A-Z][A-Za-z'’ -]{0,60}\.\s*)?)l\.\s")  # "Short title.l. This Act": de pdf heeft een l voor de 1
_REDACTIE = re.compile(r"^(?:Added|Amended|Substituted|Repealed|Re-?numbered|Deleted)(?:\s+by\s*[:.]|\s*:)[\s\uf020]*$", re.I)
_WETVERWIJZING = re.compile(r"^(?:Cap\.\s*[\dA-Z]+|Act\s+(?:No\.\s+)?[A-Z]+\s+of\s+\d{4})\.?$", re.I)
_PUBLICATIE = re.compile(
    r"^(?:(?:[A-Z]{1,9}\s*\.\s*){1,3}\d{4}\.\s*\d+[A-Za-z]?[.,;:]*|L\.N\.\s+\d+\s+of\s+\d{4}[.,;:]*)$"
)
_PUBLICATIE_DEEL = re.compile(r"^(?:Act(?:\s+No\.)?|L\.N\.)\s+.*\bof$", re.I)
_ALINEA = re.compile(r"^(?:\(\d+\)|\([a-z]\)\s)")
_RANG = {"CHAPTER": 0, "BOOK": 0, "PART": 1, "Title": 2, "PRELIMINARY": 2, "Sub-title": 3, "GENERAL": 4}


def _sleutel(nummer: str) -> tuple[int, str]:
    m = re.fullmatch(r"(\d+)([A-Z]*)", nummer)
    return (int(m.group(1)), m.group(2)) if m else (-1, "")


def _artikelnummer(regel: str) -> tuple[str, str | None, str] | None:
    """Nummer, eventueel een opschrift op dezelfde regel en de eerste tekst."""
    if _PUBLICATIE.match(regel):
        return None
    if m := _ART.match(regel):
        return m.group(1), None, m.group(2)
    if (m := _ART_IN_LINE.match(regel)) and m.group(1).strip().lower() not in ("cap", "no", "art", "chapter", "act no"):  # "Cap. 93." is een verwijzing
        return m.group(2), m.group(1).strip(), m.group(3)
    return None


def _is_publicatie(regel: str) -> bool:
    return bool(_REDACTIE.match(regel) or _PUBLICATIE.match(regel) or _WETVERWIJZING.match(regel))


def _schone_regels(paginas: list[list[str]]) -> list[str]:
    uit = []
    for pagina in paginas:
        regels = []
        for regel in pagina:
            regel = regel.strip()
            if regel and not _KOPREGEL.search(regel):
                regels.append(regel)
        i = 0
        while i < len(regels):
            regel = regels[i]
            if i + 1 < len(regels) and _PUBLICATIE_DEEL.match(regel) \
                    and re.fullmatch(r"(?:19|20)\d{2}\.", regels[i + 1]):
                regel += " " + regels[i + 1]
                i += 1
            uit.append(regel)
            i += 1
    return _zonder_inhoud(uit)


def _zonder_inhoud(regels: list[str]) -> list[str]:
    """Laat de inhoudsopgave ("ARRANGEMENT OF ARTICLES", de grondwet) weg: ze telt dezelfde artikelnummers op als
    de wet zelf, zodat de parser na de opgave geen artikel 1 meer vindt. De wet begint bij de eerste kop van
    de opgave die opnieuw verschijnt."""
    for a, regel in enumerate(regels):
        if _INHOUD.match(regel) and a + 1 < len(regels):
            for b in range(a + 2, len(regels)):
                if regels[b] == regels[a + 1]:
                    return regels[:a] + regels[b:]
            break
    return regels


def _opschrift_begin(regels: list[str], vanaf: int = 0) -> int:
    """Begin van het marginale opschrift aan de staart van `regels`.

    Een opschrift eindigt met een punt; eerdere volzinnen en subartikelen zijn
    een grens; `vanaf` is de eerste regel die tot een opschrift kan horen (niet de tekst achter het artikelnummer).
    Publicatiegegevens achter het opschrift horen niet bij de tekst
    van het vorige artikel. Zonder herkenbare staart blijft alles staan.
    """
    einde = len(regels)
    for i, regel in enumerate(regels):
        if _REDACTIE.match(regel):
            einde = i
            break
    # Verwijzingen kunnen tussen opschrift en publicatieblok staan.
    while einde > 0 and _is_publicatie(regels[einde - 1]):
        einde -= 1
    if einde == 0:
        return len(regels)
    begin = einde
    for i in range(einde - 1, max(vanaf - 1, einde - 9), -1):
        regel = regels[i]
        if _is_publicatie(regel):
            break
        if len(regel) > 75 or regel.startswith("("):
            break
        # Alleen de laatste regel van het opschrift mag met een punt eindigen;
        # een eerdere volzin is de aanzet tot dat opschrift niet.
        if i != einde - 1 and regel.endswith((".", ":", ";")):
            break
        if not re.search(r"[A-Za-z]", regel):
            break
        begin = i
    if begin == einde or not regels[begin][:1].isupper():
        return len(regels)
    return begin


def _tekst(regels: list[str]) -> str:
    uit = ""
    for regel in regels:
        if not regel or _is_publicatie(regel):
            continue
        if not uit:
            uit = regel
        elif (len(uit) > 1 and uit.endswith("-") and uit[-2].isalpha()
              and regel[:1].islower() and not regel.startswith(("or ", "and "))):
            uit = uit[:-1] + regel
        elif _ALINEA.match(regel):
            uit += "\n\n" + regel
        else:
            uit += " " + regel
    return re.sub(r"\s+([.,;:!?)\]])", r"\1", uit).strip()


def _hoofdletters(regel: str) -> bool:
    return any(c.isalpha() for c in regel) and regel.upper() == regel


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    regels = _schone_regels(pdftekst.regels(data))
    artikelen: list[Artikel] = []
    stapel: list[tuple[int, str]] = []
    vorige: tuple[int, str] | None = None
    nummer: str | None = None
    opschrift: str | None = None
    pad: str | None = None
    buffer: list[str] = []
    eerste_regel = False  # staat er tekst achter het artikelnummer zelf, dan is buffer[0] geen opschrift

    def sluit(einde: int | None = None) -> None:
        nonlocal nummer, opschrift, pad, buffer, eerste_regel
        if nummer is not None:
            tekst = _tekst(buffer[:einde])
            artikelen.append(Artikel(nummer=nummer, tekst=tekst, opschrift=opschrift, pad=pad))
        nummer, opschrift, pad, buffer, eerste_regel = None, None, None, [], False

    kandidaten = [_sleutel(g[0])[0] if (g := _artikelnummer(regel)) else None for regel in regels]

    def te_vroeg(i: int, nummer: int) -> bool:
        """Slaat deze regel artikelen over die verderop nog komen? Dan is het een verwijzing, geen artikel."""
        return vorige is not None and nummer > vorige[0] + 2 and vorige[0] + 1 in kandidaten[i + 1:i + 400]

    i = 0
    while i < len(regels):
        regel = regels[i]
        if _SCHEDULE.match(regel) and nummer is not None:
            sluit()
            break
        if (kop := _HOOFDDELING.match(regel)) and vorige is not None:
            sluit()
            tekst = regel
            # Publicatiemetadata kan vóór de tekst van een (sub)titel staan.
            j = i + 1
            while j < len(regels) and _is_publicatie(regels[j]):
                j += 1
            # "BOOK FIRST" + "OF PERSONS" is één kop, geen twee niveaus.
            while j < len(regels) and _hoofdletters(regels[j]) \
                    and not _HOOFDDELING.match(regels[j]) and not _SCHEDULE.match(regels[j]):
                tekst += (" · " if tekst == regel else " ") + regels[j]
                j += 1
            soort = kop.group(1).split()[0]
            if soort == "CHAPTER":
                # De titel van een hoofdstuk staat niet in hoofdletters; hij loopt hooguit twee regels.
                while j < len(regels) and _is_publicatie(regels[j]):
                    j += 1
                titel_regels = 0
                while j < len(regels) and titel_regels < 2 and not _artikelnummer(regels[j]) \
                        and not regels[j].endswith("."):
                    tekst += (" · " if titel_regels == 0 else " ") + regels[j]
                    j += 1
                    titel_regels += 1
                    if not regels[j - 1].endswith((" and", " of", " the", ",")):
                        break
            i = j - 1
            rang = _RANG[soort]
            while stapel and stapel[-1][0] >= rang:
                stapel.pop()
            stapel.append((rang, tekst))
            i += 1
            continue

        if vorige is None:
            regel = _KLEINE_L.sub(r"\g<1>1. ", regel)
        gevonden = _artikelnummer(regel)
        nieuw = None
        if gevonden is not None and not (i and _PUBLICATIE_DEEL.match(regels[i - 1])):
            sleutel = _sleutel(gevonden[0])
            # Artikelen lopen door met kleine sprongen; een jaartal of een
            # nummer in een latere inhoudsopgave is geen nieuw artikel.
            kleine_sprong = vorige is None or sleutel[0] <= vorige[0] + 100
            if ((vorige is None and sleutel == (1, "")) or (vorige is not None and sleutel > vorige)) and kleine_sprong \
                    and not te_vroeg(i, sleutel[0]):
                nieuw = gevonden
        if nieuw is not None:
            nieuw_nummer, eigen_opschrift, eerste_tekst = nieuw
            begin = len(buffer) if eigen_opschrift else _opschrift_begin(buffer, 1 if eerste_regel else 0)
            staart = [r for r in buffer[begin:] if not _is_publicatie(r)] if not eigen_opschrift and begin < len(buffer) else []
            sluit(begin)
            nummer = nieuw_nummer
            opschrift = eigen_opschrift or (" ".join(staart).rstrip(".") or None)
            pad = " › ".join(k for _, k in stapel) or None
            buffer = [eerste_tekst] if eerste_tekst else []
            eerste_regel = bool(eerste_tekst)
            vorige = _sleutel(nummer)
        elif vorige is not None:
            # Ook tussen een nieuwe structuurkop en haar eerste artikel staat
            # al een marginaal opschrift dat bij dat artikel hoort.
            buffer.append(regel)
        i += 1
    sluit()

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=versie or "",
        bron_url=bron_url or f"{BASIS}/{wet_id}/eng",
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="pdf",
        stijl="Art",
    )


class _Meta(HTMLParser):
    """De twee relevante RDFa-eigenschappen van de Engelse portaalversie."""

    def __init__(self, wet_id: str) -> None:
        super().__init__(convert_charrefs=True)
        self.wet_id = wet_id
        self.titel: str | None = None
        self.versie: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        a = dict(attrs)
        about = a.get("about") or ""
        prop = a.get("property")
        inhoud = a.get("content") or ""
        if prop == "eli:date_publication" and about == f"mlt:eli/{self.wet_id}":
            self.versie = inhoud
        elif prop == "eli:title" and re.fullmatch(rf"mlt:eli/{re.escape(self.wet_id)}/\d{{8}}/eng", about):
            self.titel = " ".join(html.unescape(inhoud).split())


def metadata(pagina: str, wet_id: str) -> tuple[str | None, str | None]:
    p = _Meta(wet_id)
    p.feed(pagina)
    p.close()
    return p.titel, p.versie


def _haal(url: str) -> bytes:
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{BASIS}/{wet_id}/eng"
    portal = _haal(url).decode("utf-8", "replace")
    gevonden_titel, versie = metadata(portal, wet_id)
    return parse(_haal(url + "/pdf"), wet_id, bron_url=url, titel=titel or gevonden_titel, versie=versie)


_INGETROKKEN = re.compile(r"Repealed\s+by\b", re.I)  # zonder \b: "ActRepealed by" komt voor (cap/397)


def haal_geldend(wet_id: str) -> Geparseerd:
    """Zoals `haal_op`, voor het aanvullen: de sitemap noemt ook ingetrokken wetten, en pas de titel zegt dat
    ("Tourist Guide Service Act  Repealed by Act XII of 1999"). Die slaan we over, met de reden."""
    g = haal_op(wet_id)
    if m := _INGETROKKEN.search(g.titel):
        raise ImportOvergeslagen(f"ingetrokken volgens de titel: {g.titel[m.start():]}")
    return g


def geldende_wetten(data: bytes | None = None) -> set[str]:
    """De geconsolideerde hoofdwetten (`cap/<nr>`) en de grondwet uit de ELI-sitemap."""
    if data is None:
        data = _haal(SITEMAP)
    root = ET.fromstring(data)
    uit = set()
    for element in root.iter():
        if not element.tag.endswith("loc") or not element.text:
            continue
        m = re.fullmatch(r"https://legislation\.mt/eli/(cap/\d+|const)", element.text.strip())
        if m:
            uit.add(m.group(1))
    return uit
