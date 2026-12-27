"""IT: Normattiva, Akoma Ntoso-export van een geconsolideerde akte.

De export (`/do/atto/caricaAKN`) vraagt de publicatiedatum in de Gazzetta
Ufficiale en de codice redazionale; die staan op de aktepagina, die we via de
URN openen (`/uri-res/N2Ls?urn:nir:…`). Normattiva zet een sessiecookie bij
die pagina; zonder cookie komt er een lege export terug.

Twee vormen. Bij de Codice civile is elk artikel een eigen <attachment><doc name="CODICE
CIVILE-art. 1337">. Er is geen boek- of titelstructuur: de plaats in de
systematiek volgt uit het nummer en de seed-boom (bereiken per titel). Het
eerste <p> begint met "Art. 1337." en, als het artikel een opschrift heeft,
"(Trattative e responsabilità precontrattuale)."; de rest zijn de leden.
Normattiva schrijft accenten als apostrof ("e'", "puo'"); dat laten we staan,
het is de officiële weergave.

Bij jongere akten (Codice del consumo) staan de artikelen gewoon in de
<body>, als <article> met <num>, <heading> en leden; het pad volgt dan uit
de omringende <chapter>/<section>-koppen.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import date, datetime

from ..services.artikelen import _LAT
from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.normattiva.it"
NS = {"a": "http://docs.oasis-open.org/legaldocml/ns/akn/3.0"}
# Ophogen (UTC) als deze lezer een andere tekst geeft: elke Italiaanse wet wordt dan één keer opnieuw gelezen (`bijwerken._it_verouderd`).
LEZER_SINDS = datetime(2026, 12, 27, 12, 0)  # letters van onderdelen, noten, opschrift in <heading>, gradenteken

# Rangtelwoorden: "1469 bis", "135-sex-decies", "135-vicies-ter" (eerste deel desnoods met een streepje gesplitst).
_SUFFIX = rf"(?:[\s-]*(?:sex-decies|septies-decies|{_LAT})(?:-(?:{_LAT}))?)?"
_NAAM = re.compile(rf"^(?P<deel>.*?)-art\.\s*(?P<nr>\d+{_SUFFIX})\s*$", re.I)
_KOP = re.compile(rf"^\s*Art\.\s*\d+{_SUFFIX}\s*\.?\s*", re.I)
# "(Trattative e responsabilita' precontrattuale)." vooraan; binnen het opschrift kunnen haakjes voorkomen.
_OPSCHRIFT = re.compile(r"^\(((?:[^()]|\([^()]*\)){2,300}?)\)\.?(?:\s+|$)")
_KOPREGEL = re.compile(r"^(CODICE CIVILE|DISPOSIZIONI\b.*|LIBRO\b.*|TITOLO\b.*|CAPO\b.*|SEZIONE\b.*|PARAGRAFO\b.*)$")
_NOOT = re.compile(r"(?:\s*\(\d+[a-z]?\))+")
# Redactionele aantekeningen in hoofdletters tussen dubbele haken ("((IL D.LGS. … HA CONFERMATO …))").
_AANTEKENING = re.compile(r"\(\((?=[^()]*[A-Z]{4})[^a-z()]*\)\)")
# Het blok met wijzigingsnoten achter een artikel: "-----" en dan "AGGIORNAMENTO (94)"; soms midden in de <p> van het laatste lid.
_NOTENBLOK = re.compile(r"(?:-{3,}\s*)?\bAGGIORNAMENTO\b")
_OMHAAKT = re.compile(r"\(((?:[^()]|\([^()]*\))*)\)")
_NOOTNR = re.compile(r"\s*\(\(\s*\d+[a-z]*\s*\)\)")
# "(L) Permesso di costruire": een letter tussen haakjes na de haken is een onderdeel, geen markering.
_HAAK_OPEN = re.compile(r"\(\((?=\s*\w{1,2}\))")
# Opschrift en eerste lid in één <heading>: "(Esclusione dell'obbligo di denuncia) 1. Il difensore …"
_KOP_MET_TEKST = re.compile(r"^\(\s*((?:[^()]|\([^()]*\)){2,300}?)\s*\)\s*(\d+(?:-[a-z]+)*\.\s.*)$", re.S)


def _nummer(nr: str) -> str:
    """'1469 bis' → '1469-bis', '135-sex-decies' → '135-sexdecies', '135-vicies-ter' → '135-vicies-ter'."""
    nr = re.sub(r"\s+", " ", nr.strip().lower()).replace("sex-decies", "sexdecies").replace("septies-decies", "septiesdecies")
    m = re.fullmatch(r"(\d+)[\s-]*(.*)", nr)
    if not m or not m.group(2):
        return nr
    return f"{m.group(1)}-{re.sub(r'[\s-]+', '-', m.group(2))}"


def _graden(t: str) -> str:
    """`&#140;` (C1-besturingsteken) is in de bron een gradenteken: "60&#140;"."""
    return t.replace("\x8c", "°")


def _alineas(doc: ET.Element) -> list[str]:
    uit = []
    for p in doc.iterfind(".//a:mainBody//a:p", NS):
        tekst = _graden("".join(p.itertext()))
        for blok in re.split(r"\n\s*\n", tekst):
            blok = re.sub(r"\s+", " ", blok).strip()
            if blok:
                uit.append(blok)
    return uit


def _titel(root: ET.Element) -> str | None:
    """"Legge 30 luglio 1959, n. 606. Scambi … di energia elettrica" uit de <preface>."""
    pre = root.find(".//a:act/a:preface", NS)
    if pre is None:
        return None
    soort, datum, nummer, naam = (_platte(pre.find(f".//a:{t}", NS)) for t in ("docType", "docDate", "docNumber", "docTitle"))
    if not naam:
        return None
    kop = f"{soort.capitalize()} {datum}, n. {nummer}. " if soort and datum and nummer else ""
    return kop + naam.rstrip(".")


def parse(data: bytes, wet_id: str, bron_url: str | None = None, deel: str | None = "CODICE CIVILE") -> Geparseerd:
    """`deel`: alleen documenten waarvan de naam zo begint (de preleggi staan in dezelfde export)."""
    root = ET.fromstring(data)
    titel = wet_id
    versie = date.today().isoformat()
    alias = root.find(".//a:act/a:meta//a:FRBRWork/a:FRBRalias[@name='eli']", NS)
    if alias is not None:
        m = re.search(r"CONSOLIDATED/(\d{8})", alias.get("value", ""))
        if m:
            versie = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}"
    artikelen: list[Artikel] = []
    for doc in root.iterfind(".//a:attachment/a:doc", NS):
        m = _NAAM.match(doc.get("name", ""))
        if not m:
            continue
        if deel and m.group("deel").strip().upper() != deel.upper():
            continue
        alineas = _alineas(doc)
        if not alineas:
            continue
        # Alles na de streep is het blok "AGGIORNAMENTO" met wijzigingsnoten.
        for i, a in enumerate(alineas):
            if re.fullmatch(r"-{5,}", a):
                alineas = alineas[:i]
                break
        alineas = [_NOOT.sub("", _AANTEKENING.sub("", a)) for a in alineas]
        # Gewijzigde tekst staat tussen (( … )); de haken zijn markering, geen inhoud.
        alineas = [re.sub(r"\s*\(\s*\)", "", re.sub(r"\(\(\s*|\s*\)\)", "", a)).strip() for a in alineas]
        alineas = [a for a in alineas if re.search(r"\w", a)]
        # Koppen vooraan: "CODICE CIVILE", "LIBRO PRIMO …", "Art. 1337.", dan het opschrift.
        while alineas and (_KOPREGEL.match(alineas[0]) or _KOP.fullmatch(alineas[0])):
            alineas.pop(0)
        if alineas and _KOP.match(alineas[0]):
            alineas[0] = _KOP.sub("", alineas[0])
        opschrift = None
        o = _OPSCHRIFT.match(alineas[0]) if alineas else None
        if o:
            opschrift = o.group(1).strip().rstrip(".")
            alineas[0] = alineas[0][o.end():].strip()
        elif len(alineas) > 1 and len(alineas[0].split()) <= 12 and alineas[0].endswith(".") and alineas[0][:1].isupper():
            # Een gewijzigd opschrift verliest zijn haakjes: "Domicilio dei coniugi …."
            opschrift = alineas.pop(0).rstrip(".")
        alineas = [a for a in alineas if a]
        tekst = "\n\n".join(alineas)
        if re.fullmatch(r"\(?\s*(abrogato|soppresso)\.?\s*\)?\.?", tekst, re.I) or not tekst:
            tekst = tekst or "(abrogato)"
        artikelen.append(Artikel(nummer=_nummer(m.group("nr")), tekst=tekst, opschrift=opschrift))
    if not artikelen:
        artikelen = _body_artikelen(root)
    if deel and deel.upper() == "CODICE CIVILE":
        titel = "Codice civile"
    else:
        titel = _titel(root) or titel
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie, bron_url=bron_url, artikelen=artikelen, ruw=data, ruw_extensie="xml")


_STRUCTUUR = {"book", "part", "title", "chapter", "section", "subsection"}


def _platte(el: ET.Element | None) -> str:
    """Tekst zonder de wijzigingshaken (( … )) en zonder losse streepjes ("- - Titolo I")."""
    if el is None:
        return ""
    t = _NOOT.sub("", _NOOTNR.sub("", _graden("".join(el.itertext()))))
    t = _HAAK_OPEN.sub("(", re.sub(r"\(\(\s*(?=\()", " ", t))
    t = re.sub(r"\s*\)\)|\(\(\s*", " ", t)
    t = re.sub(r"(?:^|\s)-(?:\s+-)*(?=\s|$)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


_ONDERDEEL = {"point", "indent", "item", "alinea"}


def _regels(el: ET.Element, a: str) -> list[str]:
    """De regels van een lid: elke <p> één regel, elk onderdeel (`<point>`) op een eigen regel met zijn letter ("a) …")."""
    uit: list[str] = []
    for k in el:
        naam = k.tag.removeprefix(a)
        if naam == "num":
            continue
        if naam == "p":
            if t := _platte(k):
                uit.append(t)
        elif naam in _ONDERDEEL:
            sub = _regels(k, a)
            if sub:
                sub[0] = f"{_platte(k.find(a + 'num'))} {sub[0]}".strip()
                uit += sub
        else:  # content, intro, list, wrapUp
            uit += _regels(k, a)
    return uit


def _zonder_noten(leden: list[str]) -> str:
    """Leden samengevoegd, zonder het blok `AGGIORNAMENTO` dat Normattiva achter het artikel zet (ook als het midden in een <p> begint)."""
    uit = []
    for lid in leden:
        m = _NOTENBLOK.search(lid)
        lid = lid[:m.start()].rstrip() if m else lid
        if lid := "\n".join(r for r in lid.split("\n") if re.search(r"\w", r)):
            uit.append(lid)
        if m:
            break
    return "\n\n".join(uit)


def _body_artikelen(root: ET.Element) -> list[Artikel]:
    uit: list[Artikel] = []
    a = "{%s}" % NS["a"]

    def loop(el: ET.Element, pad: list[str]) -> None:
        for k in el:
            naam = k.tag.removeprefix(a)
            if naam in _STRUCTUUR:
                kop = " ".join(x for x in (_platte(k.find(a + "num")), _platte(k.find(a + "heading"))) if x)
                loop(k, [*pad, kop] if kop else pad)
            elif naam == "article":
                num = _platte(k.find(a + "num"))
                m = re.match(rf"Art\.\s*(\d+{_SUFFIX})", num, re.I)
                # "Articolo unico." (veel oudere wetten) telt als artikel 1.
                if not m and not re.match(r"(?:Art\.|Articolo)\s*unico\b", num, re.I):
                    continue
                regels: list[str] = []
                for para in k.iter(a + "paragraph"):
                    lid = _regels(para, a)
                    if lid:
                        lid[0] = f"{_platte(para.find(a + 'num'))} {lid[0]}".strip()
                        regels.append("\n".join(lid))
                kop = _platte(k.find(a + "heading"))
                # Soms staat het hele artikel in <heading>: "(Opschrift) 1. Eerste lid …"
                if (kt := _KOP_MET_TEKST.match(kop)):
                    kop, regels = kt.group(1), [kt.group(2), *regels]
                kop = kop.strip(" .")
                kop = (w.group(1).strip() if (w := _OMHAAKT.fullmatch(kop)) else kop) or None  # "(Tutela …)." wel, "(L) Permesso …" niet
                # Geen <heading>, maar een eerste regel "(Opschrift)." (c.p.p. art. 285-bis)
                if not kop and len(regels) > 1 and (o := _OPSCHRIFT.fullmatch(regels[0])):
                    kop, regels = o.group(1).strip(), regels[1:]
                tekst = _zonder_noten(regels)
                uit.append(Artikel(nummer=_nummer(m.group(1)) if m else "1", tekst=tekst or "(abrogato)", opschrift=kop, pad=" › ".join(pad) or None))
            elif naam in ("body", "mainBody"):
                loop(k, pad)

    body = root.find(f".//{a}body")
    if body is not None:
        loop(body, [])
    return uit


def haal_op(urn: str, titel: str | None = None, deel: str | None = None) -> Geparseerd:
    """`urn`: bijv. 'urn:nir:stato:regio.decreto:1942-03-16;262' (Codice civile)."""
    pagina_url = f"{BASIS}/uri-res/N2Ls?{urn}"
    with client(timeout=300.0) as c:
        pagina = c.get(pagina_url)
        pagina.raise_for_status()
        m = re.search(r"caricaAKN\?dataGU=(\d{8})&(?:amp;)?codiceRedaz=([0-9A-Z]+)", pagina.text)
        if not m:
            raise ValueError(f"Geen Akoma Ntoso-export gevonden op {pagina_url}")
        vandaag = date.today().strftime("%Y%m%d")
        r = c.get(f"{BASIS}/do/atto/caricaAKN", params={"dataGU": m.group(1), "codiceRedaz": m.group(2), "dataVigenza": vandaag})
        r.raise_for_status()
    g = parse(r.content, urn, pagina_url, deel=deel)
    if titel:
        g.titel = titel
    return g
