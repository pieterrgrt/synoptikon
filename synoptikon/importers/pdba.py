"""Grondwetten uit de Political Database of the Americas (Georgetown University), een tweede bron (#319).

Voor staten waarvan de eigen officiële bron niet te gebruiken is. `https://pdba.georgetown.edu/Constitutions/<id>.html`
is één HTML-pagina per grondwet. Voorwaarden (https://pdba.georgetown.edu/copyright.html, gelezen op 23-12-2026):
"Documents, statistics, data and other official governmental or public materials presented in the Political Database
of the Americas (PDBA) are public domain." Commercieel gebruik van het materiaal van PDBA (opmaak, ordening, analyse)
vraagt toestemming. robots.txt bestaat niet (404). Eén pagina per grondwet.

De tekst is zo oud als de pagina: `GRONDWETTEN` legt per wet vast tot welke herziening hij loopt. Een grondwet die
sindsdien vervangen is (Cuba 2019, Barbados 2021), staat er niet in.

De grondwetten van Belize en Dominica (#318) zijn Engelstalig en anders opgebouwd (secties "13.-(1)", onderdelen als
HTML-lijst); zie `_engels`.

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
    "Belize/belize81": ("Belize Constitution (1981, as amended up to 1988)", "1988-12-31"),
    "Dominica/dominica78": ("Constitution of the Commonwealth of Dominica (1978)", "1984-12-31"),
    "Antigua/antigua-barbuda": ("Constitution of Antigua and Barbuda (1981)", "2011-07-15"),
    "Kitts/kitts83": ("Constitution of Saint Christopher and Nevis (1983)", "1983-06-22"),
    "Guyana/guyana96": ("Constitution of the Co-operative Republic of Guyana (1980, with the reforms of 1996)",
                        "1996-12-31"),
    "Colombia/vigente": ("Constitución Política de la República de Colombia (1991, reformas hasta 2009)",
                         "2009-07-14"),
    "Grenada/gren73eng": ("Grenada Constitution (1973)", "1974-02-07"),
}

# id → (regel waarna de grondwet begint, of None; regel waarmee de bijlagen beginnen)
_ENGELS = {
    "Belize/belize81": (None, "SCHEDULE 1 TO THE CONSTITUTION"),
    "Dominica/dominica78": ("SCHEDULE 1 TO THE ORDER", "SCHEDULE 1 TO THE CONSTITUTION"),
    # De eerste "SCHEDULE 2 TO THE ORDER" sluit de inhoudsopgave; de grondwet zelf komt daarna.
    "Grenada/gren73eng": ("SCHEDULE 2 TO THE ORDER", "SCHEDULE 1 TO THE CONSTITUTION"),
    "Antigua/antigua-barbuda": ("SCHEDULE 2 TO THE ORDER", "SCHEDULE 1 TO THE CONSTITUTION"),
    "Guyana/guyana96": ("CONSTITUTION OF THE CO-OPERATIVE REPUBLIC OF GUYANA", "SCHEDULE"),
    "Kitts/kitts83": ("NOW THEREFORE, the following provisions shall have effect as the Constitution of Saint Christopher and Nevis:-", "SCHEDULE 1"),
}

# stelselcode, citeerafkorting, id
STATEN = (("GT", "CPRG", "Guate/guate93"), ("PY", "CNPY", "Paraguay/para1992"), ("VE", "CRBV", "Venezuela/vigente"),
          ("SR", "GwSr", "Suriname/dutch"), ("HT", "CHt", "Haiti/haiti1987fr"),
          ("BZ", "CoBZ", "Belize/belize81"), ("DM", "CoDM", "Dominica/dominica78"),
          ("CO", "CPCo", "Colombia/vigente"), ("GD", "CoGD", "Grenada/gren73eng"),
          ("AG", "CoAG", "Antigua/antigua-barbuda"), ("KN", "CoKN", "Kitts/kitts83"),
          ("GY", "CoGY", "Guyana/guyana96"))

# De Surinaamse pagina heeft tikfouten in enkele kopjes: Atikel, Artkel, Artike, Arrtikel.
_ARTIKEL = re.compile(
    r"^(?:art[íi]culo|ar{0,2}ti?k(?:el|e)|article)\s+(premier|\d{1,3})(?:\s*[.\-]\s*(\d{1,2})(?!\d))?\s*"
    r"(?:(?:[°º]|o(?=\.))\s*)?(?:[.:\-–]+\s*(.*))?$", re.I)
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


_SECTIE = re.compile(r"^(\d{1,3}[A-Z]?)(?:\.\s*(?:-+\s*)?|\s*-+\s*(?=\())(\(?\s*[A-Za-z0-9\"“].*)$")
# Antigua en Barbuda zet het nummer alleen op de regel ("1.-"); de tekst staat in de lijst eronder.
_SECTIE_LEEG = re.compile(r"^(\d{1,3}[A-Z]?)\.\s*-+\s*$")
# Guyana zet het artikelnummer alleen op de regel ("8."), een sterretje als de bepaling later is ingevoegd ("*11.").
_ARTIKEL_LEEG = re.compile(r"^\*?(\d{1,3}[A-Z]?)\.\s*$")
_DEEL = re.compile(r"^(?:CHAPTER|PART|Part|TITLE)\s+[IVXL0-9]+(?:\s[^.;:]{0,100})?$")


def _nummer_lijsten(tekst: str) -> str:
    """Zet de nummering van `<ol>`-lijsten als tekst in elk item; anders verwijst "subsection (2)" nergens naar."""
    stapel: list[list] = []
    def vervang(m: re.Match) -> str:
        tag = m[0]
        if tag.lower().startswith("</"):
            if stapel:
                stapel.pop()
            return tag
        if tag.lower().startswith("<ol"):
            soort = re.search(r"type\s*=\s*[\"']?([1aAiI])", tag)
            stapel.append([soort[1] if soort else "1", 0])
            return tag
        if tag.lower().startswith("<ul"):
            stapel.append(["", 0])
            return tag
        if not stapel or not stapel[-1][0]:
            return tag
        stapel[-1][1] += 1
        soort, n = stapel[-1]
        if soort in "aA":
            teken = chr(ord(soort) + (n - 1) % 26)
        elif soort in "iI":
            teken = ("i ii iii iv v vi vii viii ix x xi xii xiii xiv xv".split() + [str(n)] * n)[n - 1]
        else:
            teken = str(n)
        return f"{tag}\x01({teken}) "
    return re.sub(r"(?i)</?(?:ol|ul)\b[^>]*>|<li\b[^>]*>", vervang, tekst)


def _merk_vet(tekst: str) -> str:
    """Kopjes staan in de bron vet (`<strong>`, `<b>`): elke regel daarbinnen krijgt een merkteken."""
    return re.sub(r"(?is)(<(strong|b|h[1-3])\b[^>]*>)(.*?)(</\2>)",
                  lambda m: m[1] + "\x02" + re.sub(r"(<[^>]+>)", "\\1\x02", m[3]) + m[4], tekst)


def _engels(data: bytes, wet_id: str) -> list[Artikel]:
    """Secties met de kantlijnkop op de regel ervoor (Dominica) en delen als `PART`/`CHAPTER`."""
    start, einde = _ENGELS[wet_id]
    vet_kopjes = wet_id.startswith(("Dominica", "Antigua", "Kitts"))
    leeg_getal = wet_id.startswith("Guyana")
    punt = wet_id.startswith("Kitts")  # geen vet: de kantlijnkop is een korte zin met hoofdletter en punt
    regels: list[str] = []
    merk = ""
    for regel in _regels(_nummer_lijsten(_merk_vet(data.decode("cp1252", errors="replace"))).encode("cp1252", errors="replace")):
        vet = "\x02" if "\x02" in regel[:12] else ""
        regel = regel.replace("\x02", "").strip()
        if not regel:
            continue
        if re.fullmatch(r"\x01\(\w+\)", regel):
            merk = regel[1:] + " "
            continue
        if leeg_getal and re.fullmatch(r"\(\w{1,4}\)", regel):  # Guyana: het lidnummer staat op een eigen regel
            merk = regel + " "
            continue
        # Belize: "66. -( I )" is sectie 66, lid 1.
        regels.append(vet + merk + re.sub(r"\(\s*[Il]\s*\)(?=[ A-Z])", "(1)", regel.replace("\x01", ""), count=1))
        merk = ""
    if start:
        kaal = [r.lstrip("\x02") for r in regels]
        regels = regels[kaal.index(start) + 1:] if start in kaal else []
    artikelen: list[Artikel] = []
    alineas: list[str] = []  # de regels van de lopende sectie, of die vóór de eerste
    delen: dict[str, str] = {}  # "chapter"/"part" → kop met titel
    vorige = 0
    huidige: Artikel | None = None

    def kopblok() -> list[str]:
        """De kopjes onderaan de verzamelde regels: die horen bij wat volgt, niet bij de vorige sectie."""
        blok: list[str] = []
        while len(alineas) > (huidige is not None) and _is_kop(alineas[-1], vet_vereist=vet_kopjes, punt=punt):  # de eerste regel van een sectie blijft
            blok.insert(0, alineas.pop().lstrip("\x02"))
        return blok

    def sluit() -> None:
        if huidige is not None:
            huidige.tekst = "\n\n".join(alineas).replace("\x02", "")
            artikelen.append(huidige)

    for ruw in regels:
        regel = ruw.lstrip("\x02")
        if regel == einde or regel == "Section I" or regel.startswith("Sponsor the Database"):
            break
        if (m := _SECTIE.match(regel) or _SECTIE_LEEG.match(regel) or (leeg_getal and _ARTIKEL_LEEG.match(regel))) and vorige < int(re.match(r"\d+", m[1])[0]) <= vorige + 3:
            blok = kopblok()
            # Dominica zet boven elke sectie een kantlijnkop; Belize heeft alleen koppen van delen.
            opschrift = blok.pop().rstrip(".") if vet_kopjes and blok and not _DEEL.match(blok[-1]) else None
            soort = None
            for kop in blok:
                if _DEEL.match(kop):
                    soort = kop.split()[0].lower()
                    if soort == "chapter" or (soort == "part" and wet_id.startswith("Belize")):
                        delen.clear()
                    delen[soort] = kop.rstrip(".")
                elif soort:
                    delen[soort] += f" {kop.rstrip('.')}"
            sluit()
            vorige = int(re.match(r"\d+", m[1])[0])
            huidige = Artikel(nummer=m[1], opschrift=opschrift, tekst="", pad=" › ".join(delen.values()) or None)
            alineas = [m[2]] if m.lastindex == 2 else []
        else:
            alineas.append(ruw)
    kopblok()
    sluit()
    return artikelen


def _is_kop(regel: str, vet_vereist: bool, punt: bool = False) -> bool:
    """Een deelkop, of een kort kopje. In Dominica is een kopje vet (zo valt een korte regel wettekst zonder punt niet
    weg); Belize maakt niet alle kopjes vet, daar telt een korte regel met hoofdletter zonder zinseinde."""
    kaal = regel.lstrip("\x02")
    if _DEEL.match(kaal):
        return True
    if len(kaal) >= 110 or _SECTIE.match(kaal):
        return False
    if punt:
        return len(kaal) <= 90 and kaal[:1].isupper() and kaal[-1] not in ";:,-"
    if vet_vereist:
        return regel.startswith("\x02")
    return kaal[:1].isupper() and kaal[-1] not in ".;:,-"


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    naam, versie = GRONDWETTEN[wet_id]
    if wet_id in _ENGELS:
        return Geparseerd(wet_id=wet_id, titel=titel or naam, versie=versie, bron_url=bron_url or f"{BASIS}{wet_id}.html",
                          artikelen=_engels(data, wet_id), ruw=data, ruw_extensie="html")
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
