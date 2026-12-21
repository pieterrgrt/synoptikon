"""HR: wetgeving van Narodne novine via ELI en HTML.

`https://narodne-novine.nn.hr/eli/sluzbeni/<jaar>/<nummer>/<act>` verwijst naar de
officiële publicatie. Dat is niet voor elke wet een actuele consolidatie: het
versielabel is daarom het NN-nummer, en de inventaris vermeldt de latere
wijzigingen die niet zijn verwerkt. De datatoegang is anoniem en gratis; de bron
vraagt maximaal drie verzoeken per seconde (de gedeelde client is langzamer).
De auteursrechtelijke hergebruiklicentie is niet expliciet (21-12-2026).

De HTML verschilt per document. Daarom herkent de parser artikelen op de tekst
`Članak N.` en de hiërarchie op DIO › GLAVA/POGLAVLJE › ODJELJAK/ODSJEK. Oude
wijzigingswetten die achter een pročišćeni tekst zijn bijgevoegd, beginnen weer
bij Članak 1; bij een teruglopend nummer stopt de hoofdtekst. Historische notities
(`clanak-kurziv`, `t-8-7-sa-uvlakom`) zijn geen wettekst.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

WEB = "https://narodne-novine.nn.hr/eli"
_ART = re.compile(r"^Član(?:ak|ci)\s+(\d+(?:\.[a-zčćžšđ]+)?)(?:\.)?(?:\s+(brisan|presta(?:o|li)\s+(?:su\s+)?važiti.*))?$")
_NOTITIES = {"clanak-kurziv", "t-8-7-sa-uvlakom"}
_BIJLAGE = re.compile(r"^(?:Iz\s+Zakona\s+(?:o\s+preuzimanju|o\s+izmjen)|ZAKON\s+O\s+IZMJENAMA\s+I\s+DOPUNAMA)", re.I)


@dataclass
class _Alinea:
    klassen: set[str]
    tekst: str


class _Lezer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.alineas: list[_Alinea] = []
        self._huidig: tuple[set[str], list[str]] | None = None
        self._skip = 0

    def handle_starttag(self, tag, attrs) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        if tag == "p":
            self._rond_af()
            a = dict(attrs)
            self._huidig = ({k.lower() for k in (a.get("class") or "").split()}, [])
        elif tag == "br" and self._huidig is not None:
            self._huidig[1].append(" ")

    def handle_startendtag(self, tag, attrs) -> None:
        if tag == "br" and self._huidig is not None:
            self._huidig[1].append(" ")

    def handle_endtag(self, tag) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag == "p":
            self._rond_af()

    def handle_data(self, data) -> None:
        if self._huidig is not None and not self._skip:
            self._huidig[1].append(data)

    def _rond_af(self) -> None:
        if self._huidig is None:
            return
        klassen, delen = self._huidig
        tekst = re.sub(r"\s+", " ", "".join(delen).replace("\xa0", " ")).strip()
        if tekst:
            self.alineas.append(_Alinea(klassen, tekst))
        self._huidig = None


def _delen(wet_id: str) -> tuple[str, str, str, str]:
    m = re.fullmatch(r"(?:sluzbeni/)?(\d{4})/(\d+)/(\d+)", wet_id.strip("/"))
    if not m:
        raise ValueError(f"Ongeldig Narodne-novine-id {wet_id!r}; verwacht sluzbeni/<jaar>/<nummer>/<act>")
    jaar, nummer, act = m.groups()
    return jaar, nummer, act, f"sluzbeni/{jaar}/{nummer}/{act}"


def _kop(a: _Alinea) -> tuple[int, str, str] | None:
    """(rang, tekst, familie); familie groepeert gesplitste Word-koppen."""
    t = a.tekst.strip()
    boven = t.upper()
    if re.match(r"^DIO\s+\S", boven):
        return 0, t, "dio"
    if re.match(r"^(?:GLAVA|POGLAVLJE)\s+\S", boven):
        return 1, t, "glava"
    if re.match(r"^(?:ODJELJAK|ODSJEK)\s+\S", boven):
        return 2, t, "odjeljak"
    if re.match(r"^PODODJELJAK\s+\S", boven):
        return 3, t, "pododjeljak"
    for prefix, rang, familie in (("nas-129", 0, "dio"), ("nas-119", 1, "glava"), ("nas-109", 2, "odjeljak")):
        if any(k.startswith(prefix) for k in a.klassen):
            return rang, t, familie
    if any(k in ("t-12-9-sred", "t-12-9-sredina") for k in a.klassen) and re.match(r"^[IVXLCDM]+\.\s+\S", boven):
        return 0, t, "dio"
    return None


def _titel_kandidaat(a: _Alinea, eerste: bool) -> bool:
    if len(a.tekst) > 250 or _ART.match(a.tekst):
        return False
    if any("kurz" in k for k in a.klassen) and not a.klassen & _NOTITIES:
        return True
    if any(k.startswith("nas-98fett") for k in a.klassen):
        return True
    if eerste and "x-1-u-zagradi" in a.klassen:
        return True
    return any(k == "clanak" or k.startswith("clanak--") for k in a.klassen)


def _artikelen(alineas: list[_Alinea]) -> list[Artikel]:
    uit: list[dict] = []
    koppen: dict[int, str] = {}
    vorige: _Alinea | None = None
    vorige_kop: tuple[int, str] | None = None
    vorig_nummer: int | None = None

    for a in alineas:
        if a.klassen & _NOTITIES:
            continue
        if uit and (_BIJLAGE.match(a.tekst) or re.match(r"^(?:Klasa:|Urbroj:)", a.tekst)):
            break  # bijlage, of de handtekening/metadata na de wettekst
        if m := _ART.match(a.tekst):
            nummer = m.group(1)
            basis = int(nummer.split(".", 1)[0])
            if vorig_nummer is not None and basis < vorig_nummer:
                break  # een bijgevoegde oude wijzigingswet begint opnieuw bij Članak 1
            opschrift = None
            if vorige is not None and _titel_kandidaat(vorige, not uit):
                opschrift = vorige.tekst
                if uit and uit[-1]["tekst"] and uit[-1]["tekst"][-1] == vorige.tekst:
                    uit[-1]["tekst"].pop()  # de kop was al tijdelijk bij het vorige artikel terechtgekomen
            uit.append({"nummer": nummer, "opschrift": opschrift, "pad": " › ".join(koppen[n] for n in sorted(koppen)) or None,
                        "tekst": [m.group(2)] if m.group(2) else []})
            vorig_nummer = basis
            vorige, vorige_kop = a, None
            continue
        if kop := _kop(a):
            rang, tekst, familie = kop
            if vorige_kop and vorige_kop == (rang, familie) and rang in koppen:
                koppen[rang] += " · " + tekst  # Word: "Dio prvi" en "OPĆI DIO" in twee alinea's
            else:
                koppen = {n: t for n, t in koppen.items() if n < rang}
                koppen[rang] = tekst
            vorige, vorige_kop = a, (rang, familie)
            continue
        if uit:
            uit[-1]["tekst"].append(a.tekst)
        vorige, vorige_kop = a, None

    return [Artikel(nummer=a["nummer"], opschrift=a["opschrift"], pad=a["pad"], tekst="\n\n".join(a["tekst"])) for a in uit]


def parse(data: bytes | str, wet_id: str, *, titel: str | None = None, bron_url: str | None = None) -> Geparseerd:
    jaar, nummer, _act, norm_id = _delen(wet_id)
    p = _Lezer()
    p.feed(data.decode("utf-8", "replace") if isinstance(data, bytes) else data)
    p.close()
    return Geparseerd(
        wet_id=norm_id,
        titel=titel or norm_id,
        versie=f"NN {nummer}/{jaar}",
        bron_url=bron_url or f"{WEB}/{norm_id}",
        artikelen=_artikelen(p.alineas),
        ruw=data if isinstance(data, bytes) else data.encode("utf-8"),
        ruw_extensie="html",
        stijl="Art",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    _jaar, _nummer, _act, norm_id = _delen(wet_id)
    url = f"{WEB}/{norm_id}"
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, norm_id, titel=titel, bron_url=url)
