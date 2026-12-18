"""SI: Pravno-informacijski sistem (PISRS), geheime open API van de Sloveense overheid.

De openbare lees-API van PISRS (dezelfde die de website gebruikt, zonder
sleutel of login) levert:

* het kaartje van een wet: `GET https://pisrs.si/api/rezultat/zbirka/id/{zunanjiId}`
  met de titel, de afkorting en de lijst `besedilo.npbVerzije` (de onofficiële
  geconsolideerde teksten "NPB 1", "NPB 2", … en "Osnovni");
* de volledige tekst van de nieuwste NPB:
  `GET https://pisrs.si/api/rezultat/neuradno-precisceno-besedilo/{npbId}/details`
  met `besedilo` (lijst items met `struktura` en HTML in `vsebina`) en `kazalo`.

De structuur is een vaste reeks: `clen` is een artikelnummer ("1. člen") of, in
sommige wetten, het opschrift (vóór of na het nummer); `del`, `poglavje`,
`podpoglavje`, `oddelek`, `pododdelek` en `odsek` zijn koppen (pad); `odstavek`,
`alinea`, `stevilcna_tocka`, `crkovna_tocka`, `tabela` en varianten vormen de
tekst. `opozorilo`, `npb`, `naslov` en `napaka` vallen weg. In `vsebina` staan
onder meer `<br>`, `<b>`, `<i>` en links; die worden tekst.

`robots.txt` van pisrs.si staat alles toe behalve `/iskanje` (nagekeken
18-12-2026); de voorwaarden (`https://pisrs.si/api/navigation/gethtml/493`,
"'Pogoji uporabe'", laatste wijziging 18-9-2026) zeggen dat de site en de
databank als zodanig niet mogen worden gekopieerd; de wetteksten zelf zijn
officiële teksten. Voor eigen studie gebruiken we de openbare resultaat-API.
De NPB-tekst is uitdrukkelijk een onofficieel hulpmiddel, geen authentieke tekst.
"""
from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import Ongewijzigd, client

WEB = "https://pisrs.si/api/rezultat"
ZOEK = WEB + "/zbirka/id/{id}"
CARD = ZOEK
TEXT = WEB + "/neuradno-precisceno-besedilo/{id}/details"
BEKIJK = "https://pisrs.si/pregledPredpisa?id={id}"

_KOPPEN = {"del": 0, "poglavje": 1, "podpoglavje": 2, "oddelek": 3, "pododdelek": 4, "odsek": 5}
_TEKST = {"odstavek", "alinea", "stevilcna_tocka", "crkovna_tocka", "tocka",
          "crkovna_tocka_za_odstavkom", "crkovna_tocka_za_stevilcno_tocko",
          "alinea_za_odstavkom", "alinea_za_stevilcno_tocko", "alinea_za_crkovno_tocko",
          "alinea_za_podtocko", "tabela", "napovedni_del", "naslov_clena"}
_ARTIKEL = re.compile(r"^\s*(\d+(?:\s*\.\s*[a-z])?)\.?\s*člen\b", re.I)
_NPB_NR = re.compile(r"(\d+)\s*$")


class _Tekst(HTMLParser):
    def __init__(self, br: str = " ") -> None:
        super().__init__(convert_charrefs=True)
        self.br = br
        self.stukken: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in ("br", "p"):
            self.stukken.append(self.br)
        elif tag in ("td", "th"):
            self.stukken.append(" | ")

    def handle_startendtag(self, tag, attrs):
        if tag == "br":
            self.stukken.append(self.br)

    def handle_data(self, data):
        self.stukken.append(data)


def _schoon(s: str, br: str = " ") -> str:
    p = _Tekst(br)
    p.feed(s or "")
    p.close()
    t = html.unescape("".join(p.stukken)).replace("\xa0", " ")
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\s*\|\s*\|+\s*", " | ", t)
    return t.strip(" |").strip() if br == " " else t.strip()


def _kies_npb(npb_verzies: list[dict]) -> dict | None:
    """Nieuwste NPB (hoogste nummer; "Osnovni" telt als 0)."""
    beste, beste_nr = None, -1
    for v in npb_verzies or []:
        m = _NPB_NR.search(v.get("naziv") or "")
        nr = int(m.group(1)) if m else (0 if (v.get("naziv") or "").lower().startswith("osnovni") else -1)
        if nr > beste_nr or (nr == beste_nr and isinstance(v.get("id"), int) and isinstance((beste or {}).get("id"), int)
                             and v["id"] > beste["id"]):
            beste, beste_nr = v, nr
    return beste


def _artikelnummer(tekst: str) -> str | None:
    m = _ARTIKEL.match(tekst)
    if not m:
        return None
    return re.sub(r"\s+", "", m.group(1)).rstrip(".")


def parse(data: bytes | str | dict, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    if isinstance(data, bytes):
        h = data.decode("utf-8", "replace")
        ruw = data
        payload = json.loads(h)
    elif isinstance(data, str):
        h = str(data)
        ruw = h.encode("utf-8")
        payload = json.loads(h) if h.lstrip().startswith("{") else {"data": {"besedilo": []}}
    else:
        payload = data
        h = json.dumps(data, ensure_ascii=False)
        ruw = h.encode("utf-8")
    gegevens = payload.get("data", payload) if isinstance(payload, dict) else {}
    items = gegevens.get("besedilo") or []
    if isinstance(items, dict):
        items = items.get("besedilo") or []
    artikelen: list[Artikel] = []
    stapel: list[tuple[int, str]] = []
    huidig: dict | None = None
    wachtend_opschrift: str | None = None

    def pad() -> str | None:
        return " › ".join(t for _, t in stapel) or None

    def sluit() -> None:
        nonlocal huidig
        if huidig is not None and huidig.get("nummer"):
            tekst = "\n\n".join(p for p in huidig["paragrafen"] if p)
            artikelen.append(Artikel(nummer=huidig["nummer"], tekst=tekst,
                                     opschrift=huidig["opschrift"] or None, pad=huidig["pad"]))
        huidig = None

    for item in items:
        if not isinstance(item, dict):
            continue
        soort = (item.get("struktura") or "").strip().lower()
        vsebina = item.get("vsebina") or ""
        if soort in _KOPPEN:
            sluit()
            tekst = _schoon(vsebina, br=" · ")
            if tekst:
                rang = _KOPPEN[soort]
                while stapel and stapel[-1][0] >= rang:
                    stapel.pop()
                stapel.append((rang, tekst))
            continue
        if soort == "clen":
            tekst = _schoon(vsebina)
            nummer = _artikelnummer(tekst)
            if nummer is not None:
                sluit()
                huidig = {"nummer": nummer, "opschrift": wachtend_opschrift, "paragrafen": [], "pad": pad()}
                wachtend_opschrift = None
            elif huidig is not None and not huidig["paragrafen"] and not huidig["opschrift"]:
                huidig["opschrift"] = tekst or None
            elif tekst:
                wachtend_opschrift = tekst
            continue
        if soort in _TEKST:
            if huidig is None:
                continue
            tekst = _schoon(vsebina)
            if tekst:
                huidig["paragrafen"].append(tekst)
            continue
        # onbekende/leegte/napaka/opozorilo/npb: overslaan
    sluit()
    titel_uit = titel or f"PISRS {wet_id}"
    return Geparseerd(wet_id=wet_id, titel=titel_uit, versie=versie or "",
                      bron_url=bron_url or BEKIJK.format(id=wet_id), artikelen=artikelen,
                      ruw=ruw, ruw_extensie="json")


def _haal(url: str) -> bytes:
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None, *, bestaande_versie: str | None = None) -> Geparseerd:
    kaart = json.loads(_haal(CARD.format(id=wet_id)))
    data = kaart.get("data") or {}
    ev = data.get("evidencniPodatki") or {}
    versies = ((data.get("besedilo") or {}).get("npbVerzije") or [])
    gekozen = _kies_npb(versies)
    if gekozen is None or not gekozen.get("id"):
        raise ValueError(f"PISRS: geen tekstversie voor {wet_id}")
    versie = gekozen.get("naziv") or f"NPB {gekozen['id']}"
    if bestaande_versie and bestaande_versie == versie:
        raise Ongewijzigd(wet_id)
    detail = _haal(TEXT.format(id=gekozen["id"]))
    return parse(detail, wet_id, bron_url=BEKIJK.format(id=wet_id),
                 titel=titel or ev.get("naslov"), versie=versie)
