"""RS: Pravno-informacioni sistem (pravno-informacioni-sistem.rs), de officiële databank van Servië.

Een wet heeft een ELI-pad. `slgl…/api/prins<eli>/` geeft de guid, `reg…/api/GetLawActViewByLawAdActGuid` het
document en `reg…/api/viewAct/…` de geconsolideerde tekst ("редакцијски пречишћен текст") als HTML. Een artikel
begint met een alinea "Члан 12." of "Члан 12а". robots.txt van de site staat /eli/rep/ toe en sluit niets uit
(23-12-2026).
"""
from __future__ import annotations

import html
import re
from urllib.parse import urlencode

from . import Artikel, Geparseerd
from .http import client
from ..services.artikelen import CYRILLISCH

BASIS = "https://pravno-informacioni-sistem.rs"
_GUID_API = "https://slgl.pravno-informacioni-sistem.rs/api/prins"
_REG_API = "https://reg.pravno-informacioni-sistem.rs/api"
_ID = re.compile(r"^/eli/rep/[a-z]+/skupstina/(?:zakon|ustav)(?:/\d+){2,3}$")
_GUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_ALINEA = re.compile(r"(?is)<p\b([^>]*)>(.*?)</p>")
# ook ђ, ј, љ, њ, ћ, џ, een spatie voor de letter en een Latijnse letter ("Члан 165a")
_KOP = re.compile(r"^Члан (\d+)\s?([а-шђјљњћџa-z]?)\s*\.?$")


# "Део први", "ДЕО ДРУГИ", "Глава III": de indeling; andere kopjes horen bij het volgende artikel
_NIVEAUS = (re.compile(r"(?i)^(?:ДЕО\b|\w+ ДЕО$)"), re.compile(r"(?i)^(?:ГЛАВА\b|\w+ ГЛАВА$)"))
# achter de wet staan de overgangsbepalingen van latere wijzigingswetten, met hun eigen nummering
_SLOT = re.compile(r"^ОДРЕДБЕ КОЈЕ НИСУ УНЕТЕ")
# "*Службени лист СРЈ, број 31/1993": bronnoot bij een gewijzigd artikel
_NOOT = re.compile(r"^\*+\s*Службени (?:лист|гласник)")


def _schoon(stuk: str) -> str:
    # sterretjes verwijzen naar de bronnoten
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", stuk)).replace("*", "").split())


def artikelen(document: str) -> list[Artikel]:
    """Kopjes boven een artikel zijn alinea's met een eigen opmaakklasse; "hide-change" is een wijzigingsnoot.

    Geschrapte artikelen ("Чл. 3–9.") staan er niet als artikel in. Een lager nummer betekent dat een andere
    wet begint: daar stopt de lijst.
    """
    uit: list[tuple[Artikel, list[str]]] = []
    kopjes: list[str] = []
    hoogste = 0
    pad: dict[int, str] = {}
    for attr, ruw in _ALINEA.findall(document):
        tekst = _schoon(ruw)
        klasse = m[1] if (m := re.search(r'class="?([\w-]+)', attr)) else ""
        if _SLOT.match(tekst):
            break
        if not tekst or klasse == "hide-change" or _NOOT.match(" ".join(html.unescape(re.sub(r"<[^>]+>", "", ruw)).split())):
            continue
        if kop := _KOP.match(tekst):
            nummer = int(kop[1])
            if nummer < hoogste:
                break
            hoogste = nummer
            opschrift = None
            for k in kopjes:
                rang = next((r for r, patroon in enumerate(_NIVEAUS) if patroon.match(k)), None)
                if rang is None:
                    opschrift = k
                else:
                    pad = {r: t for r, t in pad.items() if r < rang} | {rang: k}
                    opschrift = None
            uit.append((Artikel(nummer=kop[1] + kop[2].translate(CYRILLISCH), opschrift=opschrift, tekst="",
                                pad=" › ".join(pad[r] for r in sorted(pad)) or None), []))
            kopjes = []
        elif re.search(r"centar|bold|italik|spacija|naslov", klasse) or "text-align: center" in attr:
            kopjes.append(tekst)
        elif uit:
            uit[-1][1].extend([*kopjes, tekst])
            kopjes = []
    for artikel, regels in uit:
        artikel.tekst = "\n\n".join(regels)
    return [a for a, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    lijst = artikelen(data.decode("utf-8-sig"))
    if not lijst:
        raise RuntimeError(f"PIS {wet_id}: geen artikelen gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie="редакцијски пречишћен текст",
                      bron_url=BASIS + wet_id, artikelen=lijst, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    """`wet_id` is een ELI-pad, of de guid van een wet (`url` uit de registerlijst, #550)."""
    with client(timeout=120.0) as c:
        kaart: dict | None = None
        if _GUID.fullmatch(wet_id):
            r = c.get(f"{_REG_API}/GetEliInfoByGuid", params={"guid": wet_id})
            r.raise_for_status()
            info = r.json()
            if info.get("hasEli"):
                link = (info.get("eliLink") or "").strip("/")
                if link.endswith("/reg"):
                    link = link[:-4]
                wet_id = "/" + link
            else:
                # drie wetten in de boom hebben geen ELI-pad; hun guid leidt rechtstreeks naar het document
                r = c.get(f"{_REG_API}/GetLawActViewByGuid", params={"guid": wet_id})
                r.raise_for_status()
                kaart = r.json()
        if kaart is None:
            if not _ID.fullmatch(wet_id):
                raise ValueError(f"ongeldig ELI-pad {wet_id!r}")
            r = c.get(f"{_GUID_API}{wet_id}/")
            r.raise_for_status()
            guid = r.json().get("lawAdActGuid")
            if not guid:
                raise RuntimeError(f"PIS {wet_id}: geen document op dit pad")
            r = c.get(f"{_REG_API}/GetLawActViewByLawAdActGuid?" + urlencode({"lawAdActGuid": guid, "eliUrl": wet_id}))
            r.raise_for_status()
            kaart = r.json()
        if not re.fullmatch(r"[0-9a-f-]{36}", kaart.get("hm") or "") or not str(kaart.get("id")).isdigit():
            raise RuntimeError(f"PIS {wet_id}: onverwacht antwoord")
        r = c.get(f"{_REG_API}/viewAct/{kaart['hm']}?lawActId={kaart['id']}")
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel or kaart.get("baseTitle"))
