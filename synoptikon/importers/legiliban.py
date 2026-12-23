"""LB: Legiliban, de wettenbank van het informaticacentrum van de Libanese Universiteit (#272).

Een tweede bron, geen staatsblad. `LawView.aspx?opt=view&LawID=<id>` geeft de hele wet op één pagina, met de
wijzigingen verwerkt. robots.txt (`Disallow:` leeg) staat alles toe, gecontroleerd op 23-12-2026. Eén verzoek per wet;
de server doet er tot een paar minuten over.

Elke kop is een `<h2>`: een boek of hoofdstuk, of `المادة 3` (gewijzigde artikelen met een link en daarachter de
wijzigende wet; `213 - مكرر1` voor een ingevoegd artikel). De tekst volgt tot de volgende `<h2`. Regels zonder
Arabisch zijn de Franse vertaling en blijven weg. Invoeringsartikelen ("اصدار") tellen niet mee.
Versie: het jongste jaartal van de wet of van een wijziging die in een artikelkop staat.
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd
from .http import client

URL = "https://legiliban.ul.edu.lb/LawView.aspx?opt=view&LawID={}&language=ar"
_ARTIKEL = re.compile(r"^المادة\s*(\d+)(?:\s*-\s*(\*|اصدار|مكرر\s*\d*|\(\d+\)))?\s*(.*)$", re.S)
_SLOT = re.compile(r"^(?:ال[اإ]مضاء|الامضا|صدر (?:في|عن)\s|بعبدا في|بيروت في)")
_ARABISCH = re.compile("[\u0621-\u064a]")
_LATIJN = re.compile("[A-Za-z]")
# Rang van een kop: een nieuw deel wist wat eronder hing.
_KOPPEN = (("القسم", 0), ("الكتاب", 1), ("الباب", 2), ("الفصل", 3), ("النبذة", 4), ("النبدة", 4), ("الفقرة", 5))


def _regels(fragment: str) -> list[str]:
    fragment = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|a)>", "\n", fragment)
    tekst = html.unescape(re.sub(r"<[^>]+>", "", fragment)).replace("\xa0", " ")
    regels = (" ".join(r.split()) for r in tekst.split("\n"))
    return [r for r in regels if r]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = data.decode("utf-8", errors="replace")
    start = pagina.find('id="divTreeDetails"')
    inhoud = pagina[start:] if start >= 0 else ""
    inhoud = inhoud.split("</form>")[0]
    datum = re.search(r"تاريخ\s*:\s*\d{2}/\d{2}/(\d{4})", html.unescape(re.sub(r"<[^>]+>", " ", pagina[:start])))
    jaren = [int(datum[1])] if datum else []

    artikelen: list[Artikel] = []
    gezien: set[str] = set()
    koppen: dict[int, str] = {}
    for stuk in re.split(r"<h2[^>]*>", inhoud)[1:]:
        kop, _, rest = stuk.partition("</h2>")
        kopregels = _regels(kop)
        m = _ARTIKEL.match(" ".join(kopregels))
        if not m:
            for regel in kopregels:
                rang = next((r for woord, r in _KOPPEN if regel.startswith(woord + " ")), None)
                if rang is not None:
                    koppen = {k: v for k, v in koppen.items() if k < rang}
                    koppen[rang] = regel
            continue
        suffix = m[2] or ""
        if suffix == "اصدار":
            continue
        nummer = m[1]
        if suffix.startswith("مكرر"):
            nummer = f"{nummer} مكرر {suffix[4:].strip()}".strip()
        elif suffix.startswith("("):
            nummer = f"{nummer}-{suffix[1:-1]}"  # "586 - (1)": ingevoegd artikel
        jaren += [int(j) for j in re.findall(r"(?:/|\s)((?:19|20)\d{2})\b", m[3])]
        regels = [r for r in _regels(rest) if _ARABISCH.search(r) or not _LATIJN.search(r)]
        # Na het slotartikel staat de ondertekening.
        einde = next((i for i, r in enumerate(regels) if i and _SLOT.match(r)), len(regels))
        tekst = "\n\n".join(regels[:einde])
        if not _ARABISCH.search(tekst) or nummer in gezien:
            continue
        gezien.add(nummer)
        artikelen.append(Artikel(nummer=nummer, tekst=tekst,
                                 pad=" › ".join(koppen[k] for k in sorted(koppen)) or None))
    return Geparseerd(wet_id=wet_id, titel=titel or wet_id, versie=str(max(jaren)) if jaren else "",
                      bron_url=bron_url or URL.format(wet_id), artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=400.0) as c:
        r = c.get(URL.format(wet_id))
        r.raise_for_status()
    return parse(r.content, wet_id, URL.format(wet_id), titel)
