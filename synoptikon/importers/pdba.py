"""Grondwetten uit de Political Database of the Americas (Georgetown University), een tweede bron (#319).

Voor staten waarvan de eigen officiële bron niet te gebruiken is. `https://pdba.georgetown.edu/Constitutions/<id>.html`
is één HTML-pagina per grondwet. Voorwaarden (https://pdba.georgetown.edu/copyright.html, gelezen op 23-12-2026):
"Documents, statistics, data and other official governmental or public materials presented in the Political Database
of the Americas (PDBA) are public domain." Commercieel gebruik van het materiaal van PDBA (opmaak, ordening, analyse)
vraagt toestemming. robots.txt bestaat niet (404). Eén pagina per grondwet.

De tekst is zo oud als de pagina: `GRONDWETTEN` legt per wet vast tot welke herziening hij loopt. Een grondwet die
sindsdien vervangen is (Cuba 2019, Barbados 2021), staat er niet in.

Opbouw: koppen (`TITULO`, `CAPÍTULO`, `HOOFDSTUK`, `CHAPITRE` …) met de ondertitel op de regel erna, daaronder de
artikelen. Een artikel telt alleen als zijn nummer hoger is dan het vorige: overgangsbepalingen die opnieuw bij 1
beginnen, horen niet bij de tekst. Die bepalingen en de ondertekening vallen weg.
"""
from __future__ import annotations

import html
import re

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://pdba.georgetown.edu/Constitutions/"

# id → (titel, versie: datum van de laatste herziening die in de tekst zit)
GRONDWETTEN = {
    "Guate/guate93": ("Constitución Política de la República de Guatemala (1985, reformas de 1993)", "1993-11-17"),
    "Paraguay/para1992": ("Constitución de la República del Paraguay (1992, sin la enmienda de 2011)", "1992-06-20"),
    "Venezuela/vigente": ("Constitución de la República Bolivariana de Venezuela (1999, enmienda de 2009)",
                          "2009-02-15"),
    "Suriname/dutch": ("Grondwet van de Republiek Suriname (1987, herziening van 1992)", "1992-04-08"),
    "Haiti/haiti1987fr": ("Constitution de la République d'Haïti (1987, sans l'amendement de 2011)", "1987-03-29"),
}

# stelselcode, citeerafkorting, id
STATEN = (("GT", "CPRG", "Guate/guate93"), ("PY", "CNPY", "Paraguay/para1992"), ("VE", "CRBV", "Venezuela/vigente"),
          ("SR", "GwSr", "Suriname/dutch"), ("HT", "CHt", "Haiti/haiti1987fr"))

# De Surinaamse pagina heeft tikfouten in enkele kopjes: Atikel, Artkel, Artike, Arrtikel.
_ARTIKEL = re.compile(
    r"^(?:art[íi]culo|ar{0,2}ti?k(?:el|e)|article)\s+(premier|\d{1,3})(?:\s*[.\-]\s*(\d{1,2})(?!\d))?\s*"
    r"(?:[°º]\s*)?(?:[.:\-–]+\s*(.*))?$", re.I)
# Een kop is het woord met een nummer of letter erachter; zo telt een zin die met "Sección" begint niet mee.
_RANGWOORD = (r"(?:[IVXL]+|\d+|[A-Z]|[ÚU]NICO|(?:(?:D[ÉE]CIM[AO]|PRIMER[AO]?|PRIMARI[AO]|SEGUND[AO]|TERCER[AO]?|CUART[AO]|QUINT[AO]|"
              r"SEXT[AO]|S[ÉE]PTIM[AO]|OCTAV[AO]|NOVEN[AO])\s*)+)")
# Met de ondertitel op dezelfde regel ("Sección Segunda: de la Ciudadanía"); Suriname telt tot "DERTIENDE AFDELING"
# en kent een "ZESDE AFDELING A".
_KOP = re.compile(r"^(?:(?:PARTE|T[ÍI]TULO|CAP[ÍI]TULO|SECCI[ÓO]N|HOOFDSTUK|TITRE|CHAPITRE|SECTION)\s+"
                  + _RANGWOORD + r"(?:\s*[.:\-–].*|(?-i:\s+[A-ZÁÉÍÓÚ]).*)?|[A-Z]+(?:DE|STE) AFDELING(?:\s+[A-Z])?\.?)$", re.I)
# Rang van een kop: een nieuwe titel wist het hoofdstuk en de afdeling eronder.
_RANG = {"PARTE": 0, "TITULO": 1, "TÍTULO": 1, "TITRE": 1, "HOOFDSTUK": 1, "CAPITULO": 2, "CAPÍTULO": 2,
         "CHAPITRE": 2}
_EINDE = re.compile(r"^(?:DISPOSICI[ÓO]N(?:ES)? (?:TRANSITORIA|DEROGATORIA|FINAL)|"
                    r"Donné au Palais|Source / Fuente|Fuente / Source|Return |Regresar a|Retourner )", re.I)


def _regels(data: bytes) -> list[str]:
    tekst = data.decode("cp1252", errors="replace")
    tekst = re.sub(r"(?is)<(script|style|head)\b.*?</\1>|<!--.*?-->", "", tekst)
    # Regeleinden in de bron zijn opmaak; alleen blokelementen scheiden alinea's.
    blokken = re.split(r"(?i)</?(?:p|h\d|div|br|tr|li|blockquote|hr|table|td|center|ul|ol)\b[^>]*>", tekst)
    regels = (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", b)).replace("\xa0", " ")).strip()
              for b in blokken)
    return [r for r in regels if r]


def _sleutel(nummer: str) -> tuple[int, ...]:
    return tuple(int(d) for d in nummer.split("-"))


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    naam, versie = GRONDWETTEN[wet_id]
    artikelen: list[Artikel] = []
    koppen: dict[int, str] = {}
    nummer: str | None = None
    opschrift: str | None = None
    alineas: list[str] = []
    pad: str | None = None
    vorige: tuple[int, ...] = (0,)
    open_kop: int | None = None
    scheiding = " · "

    def sluit() -> None:
        nonlocal nummer, opschrift, alineas
        if nummer is not None and alineas:
            artikelen.append(Artikel(nummer=nummer, opschrift=opschrift, tekst="\n\n".join(alineas), pad=pad))
        nummer, opschrift, alineas = None, None, []

    for regel in _regels(data):
        if vorige > (1,) and _EINDE.match(regel):
            break
        if (m := _ARTIKEL.match(regel)) and (n := "1" if m[1].lower() == "premier" else m[1]):
            n = f"{n}-{m[2]}" if m[2] else n
            if _sleutel(n) == vorige and not m[3]:
                continue  # Haïti heeft twee kopjes "ARTICLE 54"; de tekst eronder hoort bij art. 54.
            if _sleutel(n) > vorige:
                sluit()
                nummer, vorige, open_kop = n, _sleutel(n), None
                pad = " › ".join(koppen[r] for r in sorted(koppen)) or None
                rest = (m[3] or "").strip()
                # "ARTICULO 1.- Protección a la Persona. El Estado …" of "Artículo 1 - DE LA FORMA DEL ESTADO".
                if rest.isupper():
                    opschrift = rest
                elif rest:
                    alineas.append(rest)
                continue
        if _KOP.match(regel) and len(regel) <= 160:
            sluit()
            rang = _RANG.get(regel.split()[0].rstrip(".:").upper(), 3)
            if open_kop == 3 and nummer is None and regel.upper().startswith("EERSTE AFDELING"):
                # Suriname mist de regel "HOOFDSTUK VI": een tussenkop met afdelingen eronder is een hoofdstuk.
                koppen = {r: k for r, k in koppen.items() if r < 1} | {1: koppen[3]}
            koppen = {r: k for r, k in koppen.items() if r < rang}
            koppen[rang] = regel.rstrip(".")
            open_kop, scheiding = rang, " · "
        elif open_kop is not None and nummer is None:
            # De ondertitel op de regels tussen de kop en het eerste artikel.
            koppen[open_kop] += f"{scheiding}{regel.rstrip('.')}"
            scheiding = " "
        elif nummer is not None and regel.isupper() and 3 < len(regel) <= 160:
            # Suriname heeft tussenkopjes in kapitalen zonder "AFDELING" ("DISTRICTRADEN").
            sluit()
            koppen = {r: k for r, k in koppen.items() if r < 3}
            koppen[3] = regel
            open_kop, scheiding = 3, " "
        elif nummer is not None:
            alineas.append(regel)
    sluit()
    return Geparseerd(wet_id=wet_id, titel=titel or naam, versie=versie, bron_url=bron_url or f"{BASIS}{wet_id}.html",
                      artikelen=artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = f"{BASIS}{wet_id}.html"
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
