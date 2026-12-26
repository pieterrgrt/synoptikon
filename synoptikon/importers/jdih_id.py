"""ID: oorspronkelijke Undang-Undang als pdf (*salinan*) van JDIH Kemensetneg.

De pdf's zijn geen geconsolideerde teksten. `setneg_register` levert de metadata en
bestandsnaam; dit module bouwt daar de officiële download-URL van en gebruikt
`pdftekst` voor de bestaande tekstlaag. Er wordt geen OCR uitgevoerd: een pdf
zonder herkenbare Pasal-markeringen wordt met een melding overgeslagen.

De tekstlaag is vaak zelf OCR van de bron. `_koppen` herkent een beschadigde kop aan zijn plaats in de reeks; ontbreekt er een
nummer, staan koppen door elkaar of is een artikel leeg, dan wordt de wet overgeslagen. Letters in de wettekst blijven zoals de
bron ze geeft, met leesfouten; alleen artikel- en lidnummers worden hersteld. Bij wetten met meer bestanden (`file_jj`) noemt
`files` vaak de bijlage; `hoofdbestand` kiest dan de wet zelf uit de lijst van de detailpagina (25-12-2026).

De hoofdtekst kent BAB › Bagian › Paragraf als pad en Pasal N als artikel.
Leden `(1)`, `(2)`, … beginnen een eigen alinea. Presidentskoppen,
paginanummers, controlecodes en doorloopregels aan het einde van een pagina
horen niet bij de wettekst. De import stopt bij de slotformule of PENJELASAN.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import product
from urllib.parse import urlencode

from . import Artikel, Geparseerd, ImportOvergeslagen, pdftekst, setneg_register
from .http import client

PDF = "https://jdih.setneg.go.id/api/hukumproduk/pdf"
_BIJLAGE = re.compile(r"lampiran|penjelasan|peta|konvensi|convention|agreement|treaty|protocol|english|inggris|terjemah", re.I)

_PAGINANUMMER = re.compile(r"^(?:-\s*\d+\s*-?|\d+\s*-)$")
_KOPREGEL = re.compile(r"^(?:PRESIDEN|REPUBLIK INDONESIA|PRESIDEN REPUBLIK INDONESIA),?$", re.I)
_CONTROLECODE = re.compile(r"^SK\s+No\s+\S+", re.I)
_KOP = re.compile(r"^(BAB|Bagian|[Pp]ara[gq]\S?a[ft])[\s.]+(\S+|[\dIlO] [\dIlO])$")
_RANG = {"bab": 0, "bagian": 1, "paragraf": 2}
# "Pasal 9", en wat een OCR-laag ervan maakt: "pasal 9", "Pasai 12", "Pasa! 19", "Pasat22", "Pasqal 35", ". Pasal 28"
_PASAL = re.compile(r"^\W{0,3}[PpF]\s?as(?:a|qa)?[.\s]?[lLI1i!t|\]]\s*(.*)$")
_NUMMER = re.compile(r"^(\S(?:\s?\S){0,3}?)\s*[.,;:]?$")  # het hele regeleinde is het nummer, ook "1 1" of "82 ."
_NUMMER_EN_TEKST = re.compile(r"^(\d+[A-Z]?)\s+(\S.*)$")
_DOORLOOP = re.compile(r"(?:\.\s*){2,}$|…$")
_DOORLOOP_STRUCTUUR = re.compile(r"^(?:BAB|Bagian|Paragraf|Pasal)\b.*?(?:(?:\.\s*){2,}|…)$", re.I)
_EINDE = re.compile(r"^A(?i:gar\s+set\w*\s+or)")
_BEKRACHTIGD = re.compile(r"^D(?i:[il1]sa[hln]kan|[il1]tetapkan)\s+(?i:d[il1])\s+(\S+)$")  # "Disahkan di Jakarta", ook "Disalkan dl Jakafia"
_LID = re.compile(r"^\((\w{1,2}?)[)\\1l]\s*(?=\S)")
# Een regel die eindigt op een van deze woorden loopt door: "Pasal 5" eronder is dan een verwijzing, geen kop.
_VERWIJST = re.compile(r"(?:\b(?:dalam|dan|atau|dengan|pada|oleh|dari|serta|sampai|ketentuan|menurut|jo|juncto|maksud|bunyi|ayat|huruf|angka)|\S\s+Pasal)$", re.I)
# Tekens die een OCR-laag voor een cijfer aanziet, met de cijfers die het kunnen zijn.
_OCR_CIJFERS = {"O": "0", "o": "0", "Q": "0", "I": "1", "l": "1", "i": "1", "!": "1", "|": "1", "]": "1", "[": "1",
                "T": "7", "t": "17", "B": "8", "g": "9", "q": "9", "S": "5", "s": "5", "G": "6", "b": "6", "Z": "2", "z": "2"}


def _lijkt_op(regel: str, woord: str, grens: float) -> bool:
    kaal = re.sub(r"\W", "", regel)
    return abs(len(kaal) - len(woord)) <= 4 and SequenceMatcher(None, kaal, woord).ratio() >= grens


def _is_slot(regel: str) -> bool:
    """De slotformule. Met een kleine letter, of met een andere plaats dan Jakarta, is het een zin uit de wet zelf
    ("… yang / ditetapkan di ibu kota."): dan zou de rest van de wet wegvallen."""
    return bool(_EINDE.match(regel) or ((m := _BEKRACHTIGD.match(regel)) and _lijkt_op(m.group(1).lower(), "jakarta", 0.7)))


def _is_penjelasan(regel: str) -> bool:
    return _lijkt_op(regel, "PENJELASAN", 0.8)


def _schone_pagina(pagina: list[str]) -> list[str]:
    """Verwijder paginafurniture en een zichtbaar doorloopstaartje per pagina."""
    regels = [regel.strip() for regel in pagina if regel.strip()]

    # Bij de salinan is de presidentskop soms beschadigd ("FRESIDEN",
    # "PRESlOEN"). Alles t/m het paginanummer bovenaan is dan toch één kop.
    for i, regel in enumerate(regels[:6]):
        if _PAGINANUMMER.fullmatch(regel):
            regels = regels[i + 1:]
            break
    else:
        # Ook het paginanummer kan beschadigd zijn ("-t4-", ",lt"): dan de presidentskop en wat er aan losse tekens onder staat.
        kop = max((i for i, r in enumerate(regels[:4]) if _lijkt_op(r, "PRESIDEN", 0.7) or _lijkt_op(r, "REPUBLIKINDONESIA", 0.7)
                   or _lijkt_op(r, "PRESIDENREPUBLIKINDONESIA", 0.7)), default=None)
        if kop is not None:
            regels = regels[kop + 1:]
            if regels and len(regels[0]) <= 6 and not re.search(r"[A-Za-z]{3}", regels[0]) and not _LID.match(regels[0]):
                regels = regels[1:]

    uit = [regel for regel in regels
           if not _PAGINANUMMER.fullmatch(regel)
           and not _KOPREGEL.fullmatch(regel)
           and not _CONTROLECODE.match(regel)
           and not _DOORLOOP_STRUCTUUR.match(regel)]
    # Andere doorloopwoorden ("5. Prosesor . . .", "b.diluar...", "Agar")
    # staan pas helemaal onderaan en worden op de volgende pagina volledig
    # herhaald. Alleen daar zijn de puntjes geen wettekst.
    if uit and (_DOORLOOP.search(uit[-1]) or uit[-1] in {"Agar", "Dengan"}):
        uit.pop()
    return uit


def _lezingen(token: str) -> set[str]:
    """De nummers die een beschadigd token kan zijn: `1 1` → 11, `2I` → 21, `6g` → 69, `t2` → 12 of 72; leeg als er iets anders staat."""
    token = re.sub(r"\s", "", token)
    if m := re.fullmatch(r"(\d+)([A-Z]|a)", token):
        gewoon = {f"{int(m.group(1))}{m.group(2).upper()}"}  # ingevoegd artikel 12A; "1B" kan ook 18 zijn
    else:
        gewoon = set()
    if not 1 <= len(token) <= 3:
        return gewoon
    opties = [teken if teken.isdecimal() else _OCR_CIJFERS.get(teken, "") for teken in token]
    return gewoon | {str(int("".join(c))) for c in product(*opties) if int("".join(c))}


@dataclass
class _Kandidaat:
    regel: int
    lezingen: set[str]
    rest: str | None  # tekst achter het nummer op dezelfde regel
    zwak: bool  # kan ook een verwijzing zijn: er staat tekst achter, of de regel ervoor eindigt op een komma
    zeker: bool  # hoofdletter en gewone cijfers op een eigen regel
    onleesbaar: bool = False  # geen gewoon nummer (45) en geen ingevoegd artikel (2A), maar ook geen woord ("Pasal ini")
    los: bool = False  # de regel ervoor loopt door ("dalam"), maar erna begint een nieuw lid of een nieuwe zin

    def is_(self, nummer: int) -> bool:
        return str(nummer) in self.lezingen


def _onleesbaar(token: str) -> bool:
    return not re.fullmatch(r"\d+[A-Za-z]?|[A-Za-z]?[a-z]{2,}", re.sub(r"\s", "", token))


def _kandidaten(regels: list[str]) -> list[_Kandidaat]:
    uit = []
    for i, regel in enumerate(regels):
        m = _PASAL.match(regel)
        if not m:
            continue
        if i and _VERWIJST.search(regels[i - 1]):
            # In een beschadigde tekstlaag staat het laatste woord van een alinea soms los boven de kop.
            if (n := _NUMMER.match(m.group(1))) and i + 1 < len(regels) and re.match(r"\(1|[A-Z]", regels[i + 1]):
                uit.append(_Kandidaat(i, _lezingen(n.group(1)), None, True, False, _onleesbaar(n.group(1)), True))
            continue
        komma = i > 0 and regels[i - 1].endswith(",")
        if n := _NUMMER.match(m.group(1)):
            zeker = regel.startswith("Pasal ") and n.group(1).isdecimal() and not komma
            uit.append(_Kandidaat(i, _lezingen(n.group(1)), None, komma, zeker, _onleesbaar(n.group(1))))
        elif (n := _NUMMER_EN_TEKST.match(m.group(1))) and regel.startswith("Pasal "):
            uit.append(_Kandidaat(i, {n.group(1)}, n.group(2), True, False))
    return uit


def _koppen(regels: list[str]) -> tuple[dict[int, tuple[str, str | None]], str | None]:
    """De artikelkoppen als {regelnummer: (nummer, tekst erachter)}, en zo nodig waarom de reeks niet te vertrouwen is.

    Een kop is een kop omdat het nummer in de reeks past: na 11 komt 12 (of 11A). Zo opent een aangehaald `Pasal 45` geen
    artikel, en leest `Pasal 1 1` na 10 als 11. Is het nummer zelf onleesbaar (`Pasal 5t]`) maar staat precies één zo'n kop
    tussen 57 en 59, dan is het 58. Ontbreekt een kop helemaal of staat hij niet op volgorde, dan telt hij als gemist.
    Een gewoon ander nummer (45, 2A) wordt nooit als beschadigde kop gelezen. Staan er twee even sterke koppen met hetzelfde
    nummer vóór het volgende, of staat er na de laatste kop nog een onleesbare, dan is niet te zeggen waar een artikel begint.
    """
    alle = _kandidaten(regels)
    koppen: dict[int, tuple[str, str | None]] = {}

    def zoek(nummer: int, vanaf: int) -> int | None:
        """Eerst een zekere kop, dan een beschadigde, dan een die ook een verwijzing kan zijn."""
        for eis in (lambda k: k.zeker, lambda k: not k.zwak, lambda k: not k.los, lambda k: True):
            if (i := next((i for i in range(vanaf, len(alle)) if alle[i].is_(nummer) and eis(alle[i])), None)) is not None:
                return i
        return None

    hoogste = max((int(n) for k in alle if k.zeker for n in k.lezingen if n.isdecimal()), default=0)
    gemist = vorige = j = 0
    while True:
        nummer = vorige + 1
        k, erna = zoek(nummer, j), zoek(nummer + 1, j)
        if vorige == 0 and k is None:
            return {}, None
        if k is not None and erna is not None and erna < k and not alle[k].zeker:
            k = None  # het volgende nummer staat er al eerder: dit is een verwijzing verderop
        if k is None and erna is not None:
            los = [i for i in range(j, erna) if alle[i].onleesbaar and not alle[i].zwak]
            k = los[0] if len(los) == 1 else None
        if k is None:
            if nummer > hoogste:
                if any(x.onleesbaar and not x.zwak for x in alle[j:]):
                    return koppen, f"na Pasal {vorige} staat nog een onleesbare Pasal-kop"
                return koppen, f"{gemist} Pasal-nummers ontbreken in de tekstlaag" if gemist else None
            gemist += 1
            vorige = nummer
            continue
        for i in range(j, k):  # ingevoegde artikelen (11A, 11B) tussen 11 en 12
            if m := next((n for n in alle[i].lezingen if n[:-1] == str(vorige) and n[-1].isalpha()), None):
                koppen[alle[i].regel] = (m, alle[i].rest)
        while k + 1 < len(alle) and alle[k + 1].regel == alle[k].regel + 1 and alle[k + 1].is_(nummer):
            koppen[alle[k].regel] = ("", None)  # het doorloopwoord onderaan de vorige pagina; de kop zelf volgt
            k += 1
        tot = next((i for i in range(k + 1, len(alle)) if alle[i].is_(nummer + 1) and not alle[i].zwak), k + 1)
        if any(alle[i].is_(nummer) and not alle[i].zwak and alle[i].zeker >= alle[k].zeker for i in range(k + 1, tot)):
            return koppen, f"Pasal {nummer} staat er twee keer als kop"
        koppen[alle[k].regel] = (str(nummer), alle[k].rest)
        vorige, j = nummer, k + 1


def _tekst(regels: list[str]) -> str:
    uit = ""
    lid = 0
    for regel in regels:
        # "(2)", en in een OCR-laag "(21" of "(s)" waar (2) en (5) volgen: het nummer moet het volgende lid zijn
        if (m := _LID.match(regel)) and str(lid + 1) in _lezingen(m.group(1)):
            lid += 1
            regel = f"({lid}) {regel[m.end():]}"
            nieuw_lid = True
        else:
            nieuw_lid = bool(re.match(r"^\(\d+\)", regel))
        if not uit:
            uit = regel
        elif len(uit) > 1 and uit.endswith("-") and uit[-2].isalpha() and regel[0].islower():
            uit = uit[:-1] + regel
        elif nieuw_lid:
            uit += "\n\n" + regel
        else:
            uit += " " + regel
    return uit


def _wetsregels(data: bytes) -> tuple[list[str], bool]:
    """De regels tot aan de slotformule of de toelichting, en of dat einde gevonden is."""
    regels = [regel for pagina in pdftekst.regels(data) for regel in _schone_pagina(pagina)]
    begin = next((i for i, regel in enumerate(regels) if (m := _PASAL.match(regel)) and "1" in _lezingen(m.group(1))), len(regels))
    for i, regel in enumerate(regels):
        if _is_penjelasan(regel) or (i > begin and _is_slot(regel)):
            return regels[:i], True
    return regels, False


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    regels, einde = _wetsregels(data)
    koppen, twijfel = _koppen(regels)
    if not koppen:
        raise ImportOvergeslagen(
            f"{wet_id}: geen bruikbare tekstlaag met Pasal 1; scan overgeslagen (geen OCR)"
        )
    # Een beschadigde tekstlaag verliest Pasal-koppen; de artikelen schuiven dan in elkaar.
    if twijfel:
        raise ImportOvergeslagen(f"{wet_id}: {twijfel}; overgeslagen")
    if not einde:
        raise ImportOvergeslagen(f"{wet_id}: geen slotformule of PENJELASAN gevonden; onvolledige tekst of een bijlage, overgeslagen")

    artikelen: list[Artikel] = []
    stapel: list[tuple[int, str]] = []
    nummer: str | None = None
    tekstregels: list[str] = []
    pad: str | None = None

    def beëindig() -> None:
        nonlocal nummer, tekstregels, pad
        if nummer is not None:
            artikelen.append(Artikel(nummer=nummer, tekst=_tekst(tekstregels), pad=pad))
        nummer, tekstregels, pad = None, [], None

    i = 0
    while i < len(regels):
        regel = regels[i]
        if i in koppen and not koppen[i][0]:
            pass
        elif i in koppen:
            beëindig()
            nummer, rest = koppen[i]
            tekstregels = [rest] if rest else []
            pad = " › ".join(tekst for _, tekst in stapel) or None
        elif kop := _KOP.fullmatch(regel):
            beëindig()
            rang = _RANG.get(kop.group(1).lower(), 2)
            while stapel and stapel[-1][0] >= rang:
                stapel.pop()
            tekst = regel
            if i + 1 < len(regels) and i + 1 not in koppen and not _KOP.fullmatch(regels[i + 1]):
                tekst += " · " + regels[i + 1]
                i += 1
            stapel.append((rang, tekst))
        elif nummer is not None and regel != "Pasal":  # doorloopwoord vóór een kop op de volgende pagina
            tekstregels.append(regel)
        i += 1
    beëindig()
    # Een kop zonder tekst: de regels van die pagina staan in de tekstlaag door elkaar.
    if leeg := [a.nummer for a in artikelen if not a.tekst]:
        raise ImportOvergeslagen(f"{wet_id}: Pasal {', '.join(leeg[:5])} zonder tekst, de tekstlaag staat door elkaar; overgeslagen")

    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=versie or "",
        bron_url=bron_url,
        artikelen=artikelen,
        ruw=data,
        ruw_extensie="pdf",
        stijl="Art",
    )


def _versie(rij: dict) -> str:
    for veld in ("tgl_di", "diundangkan"):
        waarde = rij.get(veld) or ""
        if re.match(r"^\d{4}-\d{2}-\d{2}", waarde):
            return waarde[:10]
    return ""


def hoofdbestand(namen: list[str], rij: dict) -> str | None:
    """De pdf met de wet zelf: niet de bijlage, de kaart, de toelichting of het verdrag dat ernaast staat."""
    over = [n for n in namen if n.lower().endswith(".pdf") and not _BIJLAGE.search(n)]
    nummer = re.compile(rf"(?<!\d)0*{re.escape(str(rij.get('no_peraturan')))}(?!\d).*{re.escape(str(rij.get('tahun')))}")
    return next((n for n in over if nummer.search(n)), over[0] if over else None)


def pdf_url(rij: dict, bestand: str | None = None) -> str:
    """Download-URL zoals de officiële detailpagina die uit de metadata opbouwt."""
    bestand = (bestand or rij.get("files") or "").strip()
    identificatie = (rij.get("idperaturan") or "").strip()
    if not bestand or not identificatie:
        raise ImportOvergeslagen("JDIH Setneg: de wet heeft geen downloadbare pdf in `files`")
    return PDF + "?" + urlencode({"l": "uploads", "f": bestand, "fl": identificatie})


def _haal(url: str) -> bytes:
    """Aparte netwerkgrens, zodat tests de pdf-download kunnen vervangen."""
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    wet_id = wet_id.lower()
    rij = setneg_register.vind_uu(wet_id)
    if rij is None:
        raise ImportOvergeslagen(f"{wet_id}: niet aanwezig in het UU-register van JDIH Setneg")
    return haal_rij(rij, wet_id, titel)


def haal_rij(rij: dict, wet_id: str, titel: str | None = None) -> Geparseerd:
    """Als `haal_op`, met de metadatarij al in de hand: de aanvulronde haalt de lijst zo één keer op in plaats van per wet."""
    bestand = (rij.get("files") or "").strip()
    if (rij.get("file_jj") or 0) > 1 or _BIJLAGE.search(bestand):  # `files` noemt er één, en dat is vaak de bijlage
        bestand = hoofdbestand(setneg_register.bestanden(rij), rij) or ""
        if not bestand:
            raise ImportOvergeslagen(f"{wet_id}: alleen een bijlage of toelichting als pdf, niet de wet zelf")
    url = pdf_url(rij, bestand)
    data = _haal(url)
    standaardtitel = f"UU {rij['no_peraturan']}/{rij['tahun']} — {rij.get('tentang') or wet_id}"
    return parse(data, wet_id, bron_url=url, titel=titel or standaardtitel, versie=_versie(rij))
