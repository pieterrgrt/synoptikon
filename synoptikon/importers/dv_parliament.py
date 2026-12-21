"""BG: officiële publicaties van Държавен вестник (dv.parliament.bg).

Alleen de oorspronkelijke КМЧП (DV 42/2005, idMat 292) is als volledige,
bruikbare HTML-kernwet aangetroffen. De overige kernwetten ontbreken, zijn
alleen scans of hebben latere wijzigingen zonder consolidatie. Er is geen
machineleesbare lijst van geldende wetten en geen expliciete hergebruiklicentie;
de site biedt gratis toegang en heeft geen robots.txt (21-12-2026).

De Word-HTML heeft geen betrouwbare semantische klassen. Artikelen beginnen met
`Чл. N.`, hun kop staat in een voorafgaande cursieve alinea. CHAST › Glava ›
Razdel vormt het pad. De slotbepalingen (§ 1–7) horen niet bij de artikelen.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

WEB = "https://dv.parliament.bg/DVWeb/showMaterialDV.jsp?idMat={id}"
PUBLICATIES = {"292": "DV 42/2005"}
_ART = re.compile(r"^Чл\.\s*(\d+[a-zа-я]?)\.\s*(.*)$", re.I)
_SLOT = re.compile(r"^(?:ПРЕХОДНИ\s+И\s+)?ЗАКЛЮЧИТЕЛНИ\s+РАЗПОРЕДБИ\b", re.I)


@dataclass
class _Alinea:
    tekst: str
    cursief: bool = False


class _Lezer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.alineas: list[_Alinea] = []
        self._delen: list[str] | None = None
        self._cursief = False
        self._skip = 0

    def handle_starttag(self, tag, attrs) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        if tag == "p":
            self._rond_af()
            self._delen = []
            self._cursief = False
        elif tag in ("em", "i") and self._delen is not None:
            self._cursief = True
        elif tag == "br" and self._delen is not None:
            self._delen.append(" ")

    def handle_startendtag(self, tag, attrs) -> None:
        if tag == "br" and self._delen is not None:
            self._delen.append(" ")

    def handle_endtag(self, tag) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag == "p":
            self._rond_af()

    def handle_data(self, data) -> None:
        if self._delen is not None and not self._skip:
            self._delen.append(data)

    def _rond_af(self) -> None:
        if self._delen is None:
            return
        tekst = re.sub(r"\s+", " ", "".join(self._delen).replace("\xa0", " ")).strip()
        if tekst:
            self.alineas.append(_Alinea(tekst, self._cursief))
        self._delen = None


def _koptekst(tekst: str) -> str:
    delen = tekst.split()
    if len(delen) > 2 and all(len(d) == 1 for d in delen):
        compact = "".join(delen)
        return re.sub(r"^ЧАСТ", "ЧАСТ ", compact)
    return tekst


def _kop(a: _Alinea) -> tuple[int, str, str] | None:
    tekst = _koptekst(a.tekst)
    boven = tekst.upper()
    if re.match(r"^ЧАСТ\s+\S", boven):
        return 0, tekst, "chast"
    if re.match(r"^ГЛАВА\s+\S", boven):
        return 1, tekst, "glava"
    if re.match(r"^РАЗДЕЛ\s+\S", boven):
        return 2, tekst, "razdel"
    return None


def _artikelen(alineas: list[_Alinea]) -> list[Artikel]:
    uit: list[dict] = []
    koppen: dict[int, str] = {}
    vorige: _Alinea | None = None
    vorige_kop: tuple[int, str] | None = None

    for a in alineas:
        if uit and _SLOT.match(a.tekst):
            break
        if m := _ART.match(a.tekst):
            opschrift = None
            if vorige is not None and vorige.cursief and len(vorige.tekst) <= 250:
                opschrift = vorige.tekst
                if uit and uit[-1]["tekst"] and uit[-1]["tekst"][-1] == vorige.tekst:
                    uit[-1]["tekst"].pop()
            uit.append({"nummer": m.group(1), "opschrift": opschrift,
                        "pad": " › ".join(koppen[n] for n in sorted(koppen)) or None,
                        "tekst": [m.group(2).strip()] if m.group(2).strip() else []})
            vorige, vorige_kop = a, None
            continue
        if kop := _kop(a):
            rang, tekst, familie = kop
            koppen = {n: t for n, t in koppen.items() if n < rang}
            koppen[rang] = tekst
            vorige, vorige_kop = a, (rang, familie)
            continue
        if vorige_kop and not a.cursief:
            rang, _familie = vorige_kop
            koppen[rang] += " · " + a.tekst  # de naam van een deel/hoofdstuk/sectie staat in de volgende alinea
            vorige = a
            continue
        if uit:
            uit[-1]["tekst"].append(a.tekst)
        vorige, vorige_kop = a, None

    return [Artikel(nummer=a["nummer"], opschrift=a["opschrift"], pad=a["pad"], tekst="\n\n".join(a["tekst"])) for a in uit]


def parse(data: bytes | str, wet_id: str, *, titel: str | None = None, bron_url: str | None = None) -> Geparseerd:
    wet_id = str(wet_id)
    if not wet_id.isdigit():
        raise ValueError(f"Ongeldig DV-id {wet_id!r}; verwacht het numerieke idMat")
    p = _Lezer()
    p.feed(data.decode("utf-8", "replace") if isinstance(data, bytes) else data)
    p.close()
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=PUBLICATIES.get(wet_id, f"idMat {wet_id}"),
        bron_url=bron_url or WEB.format(id=wet_id),
        artikelen=_artikelen(p.alineas),
        ruw=data if isinstance(data, bytes) else data.encode("utf-8"),
        ruw_extensie="html",
        stijl="Art",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = WEB.format(id=wet_id)
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel, bron_url=url)
