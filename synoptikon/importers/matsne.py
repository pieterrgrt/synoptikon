"""GE: Matsne (matsne.gov.ge, Wetgevingsblad van Georgië), geconsolideerde wetten als HTML.

`https://matsne.gov.ge/ka/document/view/{id}` geeft de geconsolideerde tekst van een document in één pagina
(Georgisch). Alles staat in `<p class="KLASSE">`: `sataurixml` (titel), `cignixml` (boek) met `cignisataurixml`
(titel van het boek), `nawilixml`/`zogadinacilixml` (deel), `karixml` met `karisataurixml` (kari = afdeling),
`tavixml` met `tavisataurixml` (hoofdstuk), `gansakutrebulinacilixml` (bijzondere afdeling), `muxlixml`
(`მუხლი 18. Opschrift`; een nummer met index staat als `18<sup>1</sup>` en wordt `18^1`, zoals in RO) en
`abzacixml` (alinea). `MyPetit` en de `<div><i>`-regels zijn wijzigingsnoten en vallen weg; de preambule vóór het
eerste artikel ook, evenals artikelen met een toekomstige datum van inwerkingtreding (`[მუხლი 657. (ამოღებულია) (ამოქმედდეს 2027 …)]`, tussen blokhaken). Een artikel dat alleen `(ამოღებულია)` ("opgeheven") bevat, blijft staan met die tekst.

Wetten van de autonome republieken en andere wetten zonder die klassen hebben twee andere opmaken (gewone `<p>`'s met een
vette kop, of een anker `ARTICLE:N` met tabellen); daarvoor zijn `_plat` en `_ankers` (#529).

robots.txt (22-12-2026): `Crawl-delay: 10`; alleen /includes/, /misc/, /modules/, /profiles/, /scripts/ en
/themes/ zijn uitgesloten, `/ka/document/view/<id>` dus toegestaan (zie `HOST_TUSSENTIJD` in `http.py`). De versiedatum
is die van de nieuwste wijzigingsnoot (`dd.mm.yyyy`), anders de datum van vandaag.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://matsne.gov.ge/ka/document/view/"
_P = re.compile(r'<p class="(\w+)"[^>]*>(.*?)</p>', re.S)
_MUXLI = re.compile(r"^მუხლი\s+(\d+(?:\s*\^\s*\d+|\s+\d+)?)\s*\.\s*(.*)$", re.S)
_PLAT_P = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S)
_PLAT_MUXLI = re.compile(r"^მუხლი\s+(\d+(?:\s*\^\s*\d+)?)\s*\.?\s*(.*)$", re.S)
_ANKER = re.compile(r"(?=<a name='DOCUMENT:)")
_ANKER_ARTIKEL = re.compile(r"^<a name='DOCUMENT:[^']*?ARTICLE:([^;']+);'")
_DATUM = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})\s*წ")
# kopklasse -> niveau (hoger getal = dieper); `…sataurixml` is de titel bij de kop van hetzelfde niveau.
_KOP = {"cignixml": 1, "nawilixml": 1, "zogadinacilixml": 1, "karixml": 2, "tavixml": 3, "taviixml": 3,
        "gansakutrebulinacilixml": 4}
_KOPTITEL = {"cignisataurixml": 1, "nawilisataurixml": 1, "karisataurixml": 2, "tavisataurixml": 3,
             "taviisataurixml": 3}


def _schoon(inner: str) -> str:
    inner = re.sub(r"<sup>\s*(\d+)\s*</sup>", r"^\1", inner, flags=re.I)
    inner = re.sub(r"<br\s*/?>", " ", inner, flags=re.I)
    tekst = html.unescape(re.sub(r"<[^>]+>", " ", inner)).replace("\xa0", " ").replace("\u200b", "").replace("\u00ad", "")
    return re.sub(r"\s+", " ", tekst).strip()


def _nummer(ruw: str) -> str:
    return re.sub(r"\s*\^\s*", "^", re.sub(r"^(\d+)\s+(\d+)$", r"\1^\2", ruw.strip()))


def _datums(tekst: str, uit: list[str]) -> None:
    for d in _DATUM.finditer(tekst):
        uit.append(f"{d.group(3)}-{d.group(2)}-{d.group(1)}")


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    artikelen: list[Artikel] = []
    koppen: dict[int, str] = {}
    wacht: set[int] = set()  # koppen die hun `…sataurixml`-titel nog krijgen
    nummer = opschrift = pad = None
    alineas: list[str] = []
    gevonden_titel = None
    datums: list[str] = []

    def sluit() -> None:
        nonlocal nummer, opschrift, pad, alineas
        if nummer is not None:
            artikelen.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas) or "(ამოღებულია)",
                                     opschrift=opschrift or None, pad=pad))
        nummer = opschrift = pad = None
        alineas = []

    for m in _P.finditer(pagina):
        klasse, tekst = m.group(1), _schoon(m.group(2))
        if not tekst:
            continue
        if klasse == "sataurixml":
            gevonden_titel = gevonden_titel or tekst
        elif klasse in _KOP:
            sluit()
            n = _KOP[klasse]
            koppen = {k: v for k, v in koppen.items() if k < n}
            koppen[n] = tekst
            wacht = {w for w in wacht if w < n} | {n}
        elif klasse in _KOPTITEL:
            n = _KOPTITEL[klasse]
            sluit()
            if n in wacht:
                koppen[n] = f"{koppen[n]}. {tekst}"
                wacht.discard(n)
            else:  # titel zonder eigen kop (bijv. in het Algemeen Administratief Wetboek): de titel is de kop
                koppen = {k: v for k, v in koppen.items() if k < n}
                koppen[n] = tekst
        elif klasse == "muxlixml":
            sluit()
            a = _MUXLI.match(tekst)
            if a:
                nummer, opschrift = _nummer(a.group(1)), a.group(2).strip()
                pad = " › ".join(koppen[k] for k in sorted(koppen)) or None
        elif klasse == "abzacixml" and nummer is not None:
            alineas.append(tekst)
        elif klasse == "MyPetit":
            _datums(tekst, datums)
    sluit()
    if not artikelen:
        artikelen = (_ankers(pagina) if "ARTICLE:" in pagina else []) or _plat(pagina)
    for i in re.findall(r"<i>(.*?)</i>", pagina, re.S):  # noten onder de artikelen van de Constitutie en het AAC
        _datums(_schoon(i), datums)
    versie = max(datums) if datums else date.today().isoformat()
    return Geparseerd(wet_id=wet_id, titel=titel or gevonden_titel or wet_id, versie=versie,
                      bron_url=bron_url or BASIS + wet_id, artikelen=artikelen, ruw=data, ruw_extensie="html")


def _plat(pagina: str) -> list[Artikel]:
    """Wetten zonder de opmaakklassen van de kerncodes (bijv. van de autonome republieken): gewone `<p>`'s waarin een artikel
    begint met een alinea "მუხლი 12" (vet, zonder klasse) en de alinea's erna de tekst zijn, tot het volgende artikel of
    de bijlage ("დანართი"). Zonder kopniveaus, dus zonder pad (#529)."""
    uit: list[Artikel] = []
    nummer = opschrift = None
    alineas: list[str] = []

    def sluit() -> None:
        if nummer is not None:
            uit.append(Artikel(nummer=nummer, tekst="\n\n".join(alineas) or "(ამოღებულია)", opschrift=opschrift or None))

    for m in _PLAT_P.finditer(pagina):
        tekst = _schoon(m.group(1))
        if not tekst:
            continue
        if a := _PLAT_MUXLI.match(tekst):
            sluit()
            nummer, opschrift, alineas = _nummer(a.group(1)), a.group(2).strip(), []
        elif tekst.startswith("დანართი"):
            break
        elif nummer is not None:
            alineas.append(tekst)
    sluit()
    return uit


def _ankers(pagina: str) -> list[Artikel]:
    """Wetten van de autonome republieken en gemeenten: per artikel een anker `DOCUMENT:…;ARTICLE:N;`, een tabel `…_Title`
    met de vette kop "მუხლი N. Opschrift" en daarna de tabel `…_Content` met de tekst. Een volgend anker (ook van een
    hoofdstuk) sluit het artikel; de bijlage ("დანართი") is een eigen anker zonder artikel en valt dus weg (#529)."""
    uit: list[Artikel] = []
    for deel in _ANKER.split(pagina):
        anker = _ANKER_ARTIKEL.match(deel)
        kop = anker and re.search(r"<b>(.*?)</b>", deel, re.S)
        if not kop:
            continue
        a = _PLAT_MUXLI.match(_schoon(kop.group(1)))
        nummer, opschrift = (_nummer(a.group(1)), a.group(2).strip()) if a else (_nummer(anker.group(1).replace("_", "^")), "")
        tekst = _schoon(deel[deel.find("</table>", kop.end()) + len("</table>"):])
        uit.append(Artikel(nummer=nummer, tekst=tekst or "(ამოღებულია)", opschrift=opschrift or None))
    return uit


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BASIS + wet_id
    with client(timeout=300.0) as c:
        r = c.get(url, follow_redirects=True)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
