"""SI: Pravno-informacijski sistem (pisrs.si), de officiële databank van de Sloveense overheid.

Per wet geeft `/api/rezultat/zbirka/id/<ZAKO…>` de lijst van geconsolideerde versies (NPB, "neuradno prečiščeno
besedilo"); `/api/rezultat/neuradno-precisceno-besedilo/<id>/details` geeft de tekst als lijst van blokken met een
soort (`del`, `poglavje`, `clen`, `odstavek`, …). Een artikel is een `clen`-blok "12. člen", met het opschrift als
`clen`-blok ervoor. robots.txt sluit alleen /iskanje uit (23-12-2026).
"""
from __future__ import annotations

import html
import json
import re

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://pisrs.si"
_ID = re.compile(r"^(?:ZAKO\d+|USTA\d+)$")
# soms staat het opschrift in hetzelfde blok: "14. člen (označevanje cen)"
_NUMMER = re.compile(r"^(\d+)\.\s?([a-zčšž]{0,2})\s*člen(?:\s*(\(.*\)))?$")
# van hoog naar laag
_NIVEAUS = ("del", "poglavje", "oddelek", "pododdelek", "odsek", "pododsek")
# "napaka" is wat PISRS zelf niet kon indelen: gewone tekst, soms "(črtan)"
_TEKST = ("odstavek", "alinea", "alinea_za_odstavkom", "stevilcna_tocka", "crkovna_tocka", "tocka", "tabela", "napaka")


def _schoon(tekst: str) -> str:
    tekst = re.sub(r"</?(?:td|tr|p|div|br|li)\b[^>]*>", " ", tekst or "")  # cellen en alinea's niet aaneen plakken
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", tekst)).split())


def laatste_versie(kaart: dict) -> tuple[int, str]:
    """(id, naam) van de hoogste NPB; "Osnovni" (de oorspronkelijke tekst) telt als 0."""
    versies = [d["npbVerzija"] for d in kaart["data"].get("datoteke") or [] if d.get("npbVerzija")]
    if not versies:
        raise RuntimeError("PISRS: geen versies bij deze wet")
    beste = max(versies, key=lambda v: int(re.sub(r"\D", "", v["naziv"]) or 0))
    return beste["id"], beste["naziv"]


def artikelen(blokken: list[dict]) -> list[Artikel]:
    uit: list[tuple[Artikel, list[str]]] = []
    pad: dict[int, str] = {}
    opschrift: list[str] = []
    open_artikel = False
    for blok in blokken:
        soort, tekst = blok.get("struktura"), _schoon(blok.get("vsebina"))
        if not tekst:
            continue
        if soort in _NIVEAUS:
            rang = _NIVEAUS.index(soort)
            pad = {r: t for r, t in pad.items() if r < rang}
            pad[rang] = tekst
            open_artikel, opschrift = False, []
        elif soort == "clen":
            m = _NUMMER.match(tekst)
            if m and m[3] and "prenehal" in m[3]:
                open_artikel, opschrift = False, []
            elif m:
                kop = m[3] or " ".join(opschrift)
                uit.append((Artikel(nummer=m[1] + m[2], opschrift=kop.strip("()") or None, tekst="",
                                    pad=" › ".join(pad[r] for r in sorted(pad)) or None), []))
                open_artikel, opschrift = True, []
            elif tekst.startswith("(") and open_artikel and not uit[-1][1]:
                # grondwet en latere wetten: het opschrift staat tussen haakjes ná het nummer
                uit[-1][0].opschrift = tekst.strip("()")
            else:
                opschrift.append(tekst)
                open_artikel = False
        elif soort in _TEKST and open_artikel:
            uit[-1][1].append(tekst)
        else:
            open_artikel = False
    for artikel, regels in uit:
        artikel.tekst = "\n\n".join(regels) or ("(črtan)" if artikel.opschrift == "črtan" else "")
        if artikel.tekst == "(črtan)":
            artikel.opschrift = None
    return [a for a, _ in uit if a.tekst]


def parse(data: bytes, wet_id: str, titel: str | None = None, versie: str = "") -> Geparseerd:
    lijst = artikelen(json.loads(data)["data"]["besedilo"])
    if not lijst:
        raise RuntimeError(f"PISRS {wet_id}: geen artikelen gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id,
                      versie=f"neuradno prečiščeno besedilo ({versie})" if versie else "neuradno prečiščeno besedilo",
                      bron_url=f"{BASIS}/pregledPredpisa?id={wet_id}", artikelen=lijst, ruw=data, ruw_extensie="json")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    if not _ID.fullmatch(wet_id):
        raise ValueError(f"ongeldig PISRS-id {wet_id!r}")
    with client(timeout=120.0) as c:
        kaart = c.get(f"{BASIS}/api/rezultat/zbirka/id/{wet_id}")
        kaart.raise_for_status()
        versie_id, naam = laatste_versie(kaart.json())
        r = c.get(f"{BASIS}/api/rezultat/neuradno-precisceno-besedilo/{int(versie_id)}/details")
        r.raise_for_status()
    return parse(r.content, wet_id, titel=titel, versie=naam)
