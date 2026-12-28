"""IN: de Grondwet (1950) en de Digital Personal Data Protection Act 2023 uit de officiële pdf's van de Legislative
Department (Ministry of Law and Justice) en van MeitY (#504).

- Grondwet: de zakeditie van 1 mei 2024 (alle wijzigingen tot en met de 106e), `cdnbbsr.s3waas.gov.in` is de bestandsserver
  van legislative.gov.in (robots.txt van legislative.gov.in: `Allow: /`, 28-12-2026). De Schedules, de Appendices en de
  preambule laten we weg; voetnoten (kleiner korps) en kopregels ook. Wijzigingshaken `[…]` verdwijnen uit de tekst; een
  vervallen artikel ("Omitted") krijgt geen rij.
- DPDP Act: de gazette-uitgave van 11-08-2023 op meity.gov.in (robots.txt: `Allow: /`, 28-12-2026). De kantlijnkopjes
  zijn de opschriften.
Geen OCR: beide pdf's hebben een tekstlaag.
"""
from __future__ import annotations

import re

from . import Artikel, Geparseerd, pdftekst
from .http import client

# id → (titel, versie, url, voorbehoud)
BRONNEN: dict[str, tuple[str, str, str, str]] = {
    "in-constitution": (
        "The Constitution of India", "2024-05-01",
        "https://cdnbbsr.s3waas.gov.in/s380537a945c7aaa788ccfcdf1b99b5d8f/uploads/2024/07/20240716890312078.pdf",
        "Zakeditie van het ministerie van Recht en Justitie (Legislative Department), bijgewerkt tot 1 mei 2024 (alle wijzigingen tot "
        "en met de 106e). Wijzigingshaken en voetnoten zijn weggelaten; de Schedules en de Appendices staan niet in Synoptikon."),
    "in-dpdp": (
        "The Digital Personal Data Protection Act, 2023", "2023-08-11",
        "https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf",
        "Tekst zoals afgekondigd in de Gazette of India van 11 augustus 2023 (Act 22 of 2023), zonder de Schedule met de boetebedragen. "
        "Welke bepalingen al in werking zijn getreden, staat er niet bij; latere regels (Rules) zijn niet verwerkt."),
}

_KOP_PAGINA = re.compile(r"^THE CONSTITUTION OF\s+INDIA$")
_ARTIKEL = re.compile(r"^(\d{1,3})([A-Z]{0,3})\.\s+(\S.*)$")
_PART = re.compile(r"^PART ([IVXL]+[A-Z]{0,2})$")
_HOOFDSTUK = re.compile(r"^CHAPTER ([IVXL]+[A-Z]?)\.?\s*(.*)$")
_LID = re.compile(r"^\(\w{1,5}\)\s|^(?:Provided|Explanation|Illustrations?)\b")
_EINDE = re.compile(r"[.;:,—\]]$")
_RUIS = re.compile(r"^(?:[A-Z]{1,4}\.—[A-Z]{1,4}|[A-Z]{1,3})$")  # losse kopletters uit de kantlijn van de pdf
_ALLES_HOOFD = re.compile(r"^[A-Z0-9 ,.&'’()—–-]{3,}$")


def _zonder_kop(pagina: list[str]) -> list[str]:
    """Haalt de kopregels ('THE CONSTITUTION OF INDIA', '(Part III.—…)', paginanummer) en de scheidingslijn van een pagina."""
    regels = [" ".join(r.replace("[", " ").replace("]", " ").split()).lstrip("* ") for r in pagina]
    if regels and _KOP_PAGINA.match(regels[0]):
        regels = regels[1:]
        if regels and regels[0].startswith("(Part") or regels and regels[0].startswith("(Appendix"):
            i = 0
            while i < 2 and not regels[i].endswith(")"):  # '(Part XXI.—Temporary, Transitional and Special' loopt door
                i += 1
            regels = regels[i + 1:]
        if regels and regels[0].isdigit():
            regels = regels[1:]
    return [r for r in regels if r and not r.startswith("_____") and not r.isdigit() and not _RUIS.match(r)]


def _sleutel(nummer: str, letters: str) -> tuple[int, str]:
    return int(nummer), letters


def _grondwet(paginas: list[list[str]]) -> list[Artikel]:
    regels: list[str] = []
    for p in paginas:
        regels += _zonder_kop(p)
    # vanaf PART I na de preambule tot de Schedules
    begin = next(i for i, r in enumerate(regels) if r == "PART I" and i and "Name and territory" not in r and "Union" in " ".join(regels[i + 1:i + 3]))
    eind = next((i for i in range(begin, len(regels)) if regels[i] in ("THE SCHEDULES", "THE FIRST SCHEDULE", "FIRST SCHEDULE")), len(regels))
    regels = regels[begin:eind]
    artikelen: list[Artikel] = []
    deel = hoofdstuk = tussenkop = None
    huidig: Artikel | None = None
    tekst: list[str] = []
    laatste = (0, "")

    def sluit() -> None:
        nonlocal huidig, tekst
        if huidig is not None:
            huidig.tekst = "\n\n".join(tekst).strip()
            if huidig.tekst:
                artikelen.append(huidig)
        huidig, tekst = None, []

    i = 0
    while i < len(regels):
        r = regels[i]
        m = _PART.match(r)
        if m:
            sluit()
            titel = []
            j = i + 1
            while j < len(regels) and _ALLES_HOOFD.match(regels[j]) and not _ARTIKEL.match(regels[j]):
                titel.append(regels[j])
                j += 1
            deel, hoofdstuk, tussenkop = f"PART {m.group(1)} {' '.join(titel)}".strip(), None, None
            i = j
            continue
        m = _HOOFDSTUK.match(r)
        if m and (not m.group(2) or m.group(2).isupper()):
            sluit()
            titel = [m.group(2)] if m.group(2) else []
            j = i + 1
            while j < len(regels) and _ALLES_HOOFD.match(regels[j]) and not _ARTIKEL.match(regels[j]) and not _PART.match(regels[j]):
                titel.append(regels[j])
                j += 1
            hoofdstuk, tussenkop = f"CHAPTER {m.group(1)} {' '.join(titel)}".strip(), None
            i = j
            continue
        m = _ARTIKEL.match(r)
        if m:
            # het opschrift loopt soms over twee of drie regels door tot de gedachtestreep
            joined, j = r, i
            while "—" not in joined and j + 1 < len(regels) and j - i < 3:
                j += 1
                joined += " " + regels[j]
            m2 = re.match(r"^(\d{1,3})([A-Z]{0,3})\.\s+(.+?)\.?\s*[—–]\s*(.*)$", joined)
            sl = _sleutel(m.group(1), m.group(2)) if m else None
            if m2 and sl and sl > laatste and sl[0] - laatste[0] <= 15:
                sluit()
                laatste = sl
                kop, rest = m2.group(3).strip(), m2.group(4).strip()
                if rest.startswith("Omitted") or re.match(r"^\[?Omitted", rest):
                    i = j + 1
                    continue
                pad = " › ".join(x for x in (deel, hoofdstuk, tussenkop) if x) or None
                huidig = Artikel(nummer=f"{m2.group(1)}{m2.group(2)}", opschrift=kop or None, tekst="", pad=pad)
                tekst = [rest] if rest else []
                i = j + 1
                continue
        if huidig is None:
            i += 1
            continue
        # tussenkop: korte regel zonder eindleesteken, direct vóór een artikel
        if (i + 1 < len(regels) and _ARTIKEL.match(regels[i + 1]) and not _EINDE.search(r) and len(r) <= 90 and r[0].isupper()
                and not _LID.match(r) and (tekst and _EINDE.search(tekst[-1]) or not tekst)):
            sluit()
            tussenkop = r
            i += 1
            continue
        if not tekst or _LID.match(r):
            tekst.append(r)
        else:
            tekst[-1] += ("" if tekst[-1].endswith("-") else " ") + r
        i += 1
    sluit()
    for a in artikelen:
        a.tekst = re.sub(r"\s+([.,;:)])", r"\1", re.sub(r"\(\s+", "(", re.sub(r"(?:\s*\*\s*){3,}", " ", a.tekst))).strip()
    return [a for a in artikelen if a.tekst]


# ── DPDP Act 2023 ──
_GAZETTE = re.compile(r"THE GAZETTE OF INDIA EXTRAORDINARY")
_VERWIJZING = re.compile(r"^\d{1,3} of \d{4}\.$")
_SECTIE = re.compile(r"^(\d{1,2})\.\s+(\S.*)$")
_DPDP_HOOFDSTUK = re.compile(r"^CHAPTER ([IVX]+)$")


def _kantlijn(pagina: list[str]) -> tuple[list[str], list[str]]:
    """Splitst een pagina in lopende tekst en de kantlijnkopjes. De pdf zet de kopjes als korte regels (hooguit 18 tekens) achter
    de tekst van de pagina, in de volgorde van de secties die op die pagina beginnen; verwijzingen als '24 of 1997.' staan er
    tussen en horen bij de tekst."""
    i = len(pagina)
    while i and (len(pagina[i - 1]) <= 18 or _VERWIJZING.match(pagina[i - 1]) or re.search(r"\.\d{1,3} of \d{4}\.$", pagina[i - 1])
                 and len(pagina[i - 1]) <= 40) and not pagina[i - 1].startswith("("):
        i -= 1
    blok = pagina[i:]
    # een kort slot van de lopende tekst ("Board,") hoort er niet bij: een kopje begint na een regel die op een punt eindigt
    while blok and (blok[0].endswith((",", ";", ":", "—", "-")) or blok[0][0].islower() or _VERWIJZING.match(blok[0])):
        i += 1
        blok = blok[1:]
    return pagina[:i], [b for b in blok if not _VERWIJZING.match(b)]


def _dpdp(paginas: list[list[str]]) -> list[Artikel]:
    regels: list[str] = []
    kopjes: list[str] = []
    for n, p in enumerate(paginas):
        p = [" ".join(r.split()) for r in p if r.strip()]
        if n == 0:
            p = p[:next((k for k, r in enumerate(p) if r.startswith("vlk/kkj")), len(p))]
        else:
            p = [r for r in p if not _GAZETTE.search(r)]
        if any(r.startswith("THE SCHEDULE") for r in p):  # de tabel met boetes laten we weg (de pdf zet hem vóór de kop)
            break
        tekst, blok = _kantlijn(p)
        tekst = [r for r in tekst if not _VERWIJZING.match(r)]
        regels += tekst
        kopje: list[str] = []
        for b in blok:
            b = re.sub(r"(?<=\.)\d{1,3} of \d{4}\.$", "", b)
            kopje.append(b)
            if b.endswith("."):
                kopjes.append(" ".join(kopje))
                kopje = []
    artikelen: list[Artikel] = []
    hoofdstuk: str | None = None
    huidig: Artikel | None = None
    tekst: list[str] = []
    volgende = 1

    def sluit() -> None:
        if huidig is not None:
            huidig.tekst = "\n\n".join(tekst).strip()
            artikelen.append(huidig)

    i = 0
    while i < len(regels):
        r = regels[i]
        m = _DPDP_HOOFDSTUK.match(r)
        if m and i + 1 < len(regels) and regels[i + 1].isupper():
            hoofdstuk = f"CHAPTER {m.group(1)} {regels[i + 1]}"
            i += 2
            continue
        m = _SECTIE.match(r)
        if m and int(m.group(1)) == volgende:
            sluit()
            huidig, tekst = Artikel(nummer=m.group(1), opschrift=None, tekst="", pad=hoofdstuk), [m.group(2)]
            volgende += 1
        elif huidig is not None:
            if re.match(r"^\(\w{1,5}\)\s|^(?:Illustrations?|Explanation)\b|^(?:Provided)\b", r) or not tekst:
                tekst.append(r)
            else:
                tekst[-1] += ("" if tekst[-1].endswith("-") else " ") + r
        i += 1
    sluit()
    if len(kopjes) == len(artikelen):
        for a, k in zip(artikelen, kopjes):
            a.opschrift = k
    return artikelen


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    t, versie, url, voorbehoud = BRONNEN[wet_id]
    if wet_id == "in-constitution":
        paginas = pdftekst.regels(data, min_corps=8.4)
        begin = next(i for i, p in enumerate(paginas) if any(r.startswith("WE, THE PEOPLE OF INDIA") for r in p))
        artikelen = _grondwet(paginas[begin:])
    else:
        artikelen = _dpdp(pdftekst.regels(data))
    if not artikelen:
        raise ValueError(f"{wet_id}: geen artikelen gevonden")
    return Geparseerd(wet_id=wet_id, titel=titel or t, versie=versie, bron_url=url, artikelen=artikelen, ruw=data,
                      ruw_extensie="pdf", stijl=None, voorbehoud=voorbehoud)


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        r = c.get(BRONNEN[wet_id][2])
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
