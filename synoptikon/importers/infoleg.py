"""AR: Información Legislativa (InfoLEG) van het Ministerio de Justicia.

De teksten staan op servicios.infoleg.gob.ar/infolegInternet: per norm eerst een
metadata-pagina `verNorma.do?id=<id>` met de links naar de tekst, en daarvan
`texact.htm` (tekst geactualiseerd) of `norma.htm` (oorspronkelijke tekst). De
site heeft geen robots.txt (404 op 21-12-2026). Het juridisch bericht van
InfoLEG (`?page_id=762`) zegt dat de inhoud onder de Ley 11.723 auteursrecht
valt en dat verdergaande reproductie dan strikt persoonlijk gebruik aansprakelijk
kan zijn: geen open licentie, alleen voor eigen studie binnen Synoptikon.

De HTML is in UTF-8, sommige oudere pagina's in cp1252. De teksten staan in
`<p>`-blokken (Código Penal, Código Procesal Civil y Comercial, Constitución),
of als lopende tekst met `<br><br>` tussen de alinea's en gecentreerde `<div>`'s
voor de koppen (Código Civil y Comercial, Código Procesal Penal Federal).

Koppen zijn `PARTE`, `LIBRO`, `TITULO`/`TÍTULO`, `CAPITULO`/`CAPÍTULO`,
`SECCION`/`SECCIÓN` en `PARAGRAFO`/`PARÁGRAFO`; een korte gecentreerde regel
eronder wordt als ondertitel aan de kop gehangen (`CAPITULO 1 · Derecho`).
Artikelen beginnen met `ARTICULO 1°.-`, `ARTÍCULO 1°.-`, `Art. 1° -` of
`Artículo 1º.-`. Bij de Código Civil y Comercial en het Código Procesal Penal
Federal staat het opschrift achter het nummer (`ARTICULO 1°.- Fuentes y
aplicación. Los casos ...`); bij het Código Procesal Civil y Comercial staat
een korte regel in kapitalen vlak vóór het artikel als opschrift (`CARACTER`,
`PRORROGA EXPRESA O TACITA`). Bij de Código Civil y Comercial (Ley 26.994), het
Código Procesal Penal Federal (Ley 27.063) en de Grondwet (Ley 24.430) staat
vóór de eigenlijke tekst een goedkeuringswet; daar begint het parsen pas bij
`ANEXO I` of `PREÁMBULO`, en stopt het bij `ANEXO II` of `Antecedentes
Normativos`.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urljoin

from . import Artikel, Geparseerd
from .http import client

WEB = "https://servicios.infoleg.gob.ar/infolegInternet/verNorma.do?id={id}"
BASE = "https://servicios.infoleg.gob.ar/infolegInternet/"
_URLS = {"804", "235975", "16546", "16547", "239340", "383"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
         "source", "track", "wbr"}
_BLOK = {"p", "div", "td", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "table", "center"}
_MND = {"enero": 1, "feb": 2, "febrero": 2, "mar": 3, "marzo": 3, "abr": 4, "abril": 4, "may": 5, "mayo": 5,
        "jun": 6, "junio": 6, "jul": 7, "julio": 7, "ago": 8, "agosto": 8, "sep": 9, "sept": 9,
        "septiembre": 9, "oct": 10, "octubre": 10, "nov": 11, "noviembre": 11, "dic": 12, "diciembre": 12}


def _norm(t: str) -> str:
    t = t.replace("\xa0", " ").replace("\xad", "")
    t = t.replace("\x96", "–").replace("\x97", "—").replace("\x93", "“").replace("\x94", "”")
    return re.sub(r"\s+", " ", t).strip()


def _decode(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _datum(tekst: str) -> str | None:
    m = re.search(r"(\d{1,2})-([a-z]{3,10})-(\d{4})", tekst, re.I)
    if m and m.group(2).lower()[:3] in _MND:
        dag, maand, jaar = m.groups()
        return f"{jaar}-{_MND[maand.lower()[:3]]:02d}-{int(dag):02d}"
    m = re.search(r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4})", tekst, re.I)
    if m and m.group(2).lower() in _MND:
        dag, maand, jaar = m.groups()
        return f"{jaar}-{_MND[maand.lower()]:02d}-{int(dag):02d}"
    m = re.search(r"([a-záéíóú]+)\s+(\d{1,2})\s+de\s+(\d{4})", tekst, re.I)
    if m and m.group(1).lower() in _MND:
        maand, dag, jaar = m.groups()
        return f"{jaar}-{_MND[maand.lower()]:02d}-{int(dag):02d}"
    return None


def _versie(html: str) -> str:
    tekst = _norm(re.sub(r"<[^>]+>", " ", html))
    for pat in (r"Publicada en el Bolet[ií]n Oficial del\s+([^.;]+)",
                r"Sancionada:\s*([^.;]+)",
                r"Promulgada:\s*([^.;]+)"):
        m = re.search(pat, tekst, re.I)
        if m:
            d = _datum(m.group(1))
            if d:
                return d
    return "actualizado"


class _Lezer(HTMLParser):
    """Leest blokken (p, div, li, ...) met de vlag of ze gecentreerd zijn.

    `<br>` wordt een newline binnen het blok; bronregelafbrekingen worden spaties. Een
    gecentreerd blok levert per regel een aparte kop; een gewoon blok wordt op lege regels
    (twee `<br>`s) in alinea's gesplitst. Zo blijven de lopende teksten van InfoLEG heel.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.raw: list[tuple[str, bool]] = []
        self._buf: list[str] = []
        self._stack: list[tuple[str, bool, bool]] = []
        self._skip = 0
        self._skip_tag = ""

    def _centered(self) -> bool:
        return any(c for _, c, _ in self._stack)

    def _flush(self) -> None:
        if self._buf:
            t = "".join(self._buf)
            self._buf = []
            if t.strip():
                self.raw.append((t, self._centered()))

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): v or "" for k, v in attrs}
        if tag in ("script", "style", "head"):
            if not self._skip:
                self._skip = 1
                self._skip_tag = tag
            else:
                self._skip += 1
            return
        if self._skip:
            if tag not in _VOID:
                self._skip += 1
            return
        if tag == "br":
            self._buf.append("\x00")
            return
        center = ("center" in (a.get("align") or "").lower()
                  or "text-align:center" in (a.get("style") or "").replace(" ", "").lower()
                  or tag == "center")
        if tag in _BLOK:
            self._flush()
            self._stack.append((tag, center, True))
        elif tag not in _VOID:
            self._stack.append((tag, center, False))

    def handle_startendtag(self, tag, attrs):
        if not self._skip and tag == "br":
            self._buf.append("\x00")

    def handle_endtag(self, tag):
        if self._skip:
            if tag == self._skip_tag or tag not in _VOID:
                self._skip = max(0, self._skip - 1)
            return
        if tag == "br":
            self._buf.append("\x00")
            return
        if tag in _BLOK:
            self._flush()
            for i in range(len(self._stack) - 1, -1, -1):
                if self._stack[i][0] == tag:
                    self._stack.pop(i)
                    break

    def handle_data(self, data):
        if not self._skip:
            self._buf.append(data)

    def close(self) -> None:
        super().close()
        self._flush()

    def blokken(self) -> list[tuple[str, bool]]:
        self.close()
        uit: list[tuple[str, bool]] = []
        for raw, center in self.raw:
            t = raw.replace("\r", " ").replace("\n", " ").replace("\xa0", " ")
            t = re.sub(r"[ \t]+", " ", t).replace("\x00", "\n")
            if center:
                for regel in t.split("\n"):
                    regel = _norm(regel)
                    if regel:
                        uit.append((regel, True))
            else:
                for alinea in re.split(r"\n\s*\n+", t):
                    s = _norm(alinea.replace("\n", " "))
                    if s:
                        uit.append((s, False))
        return uit


_ART = re.compile(
    r"^(?:ART[IÍ]CULO|Art[íi]culo|Art\.)\s*(\d+(?:\s+(?:bis|ter|qu[aá]ter|quater|quinquies|quinqu[ií]es|"
    r"sexies|septies|octies|nonies|decies))?)\s*[°º]?\s*(?:[.\-—–]+\s*)?(.*)$",
    re.I | re.S)


def _kop_levels(wet_id: str) -> list[tuple[re.Pattern, int]]:
    if str(wet_id) == "804":
        volgorde = [("PARTE", 0), ("T[IÍ]TULO", 1), ("SECCI[OÓ]N", 2), ("CAP[IÍ]TULO", 3)]
    else:
        volgorde = [("PARTE", 0), ("LIBRO", 1), ("T[IÍ]TULO", 2), ("CAP[IÍ]TULO", 3),
                    ("SECCI[OÓ]N", 4), ("PAR[ÁA]GRAFO", 5)]
    return [(re.compile(rf"^{pat}\b", re.I), rang) for pat, rang in volgorde]


def _kop(tekst: str, levels: list[tuple[re.Pattern, int]]) -> tuple[int | None, str]:
    for pat, rang in levels:
        if pat.match(tekst):
            return rang, tekst
    return None, ""


def _opschrift_inline(rest: str) -> tuple[str | None, str]:
    m = re.match(r"^([A-ZÁÉÍÓÚÑ][^.:]{1,100}?)\.\s+(?=[A-ZÁÉÍÓÚÑ¡¿“\"])", rest, re.S)
    if m:
        titel = _norm(m.group(1))
        return titel, _norm(rest[m.end():])
    return None, _norm(rest)


def _is_rubriek(tekst: str) -> bool:
    """Korte regel in kapitalen zonder eindpunt, zoals `CARACTER` in het CPCC."""
    if not tekst or len(tekst) > 120 or tekst.endswith((".", ":", ";")):
        return False
    letters = [c for c in tekst if c.isalpha()]
    return len(letters) >= 3 and all(c.isupper() for c in letters)


def _is_noot(tekst: str) -> bool:
    return bool(re.match(r"^\(?(?:Nota\s+Infoleg|Art[ií]culo\s+(?:sustituido|incorporado|derogado)|"
                         r"\(?T[ií]tulo\s+incorporado|\(?Numeraci[oó]n)", tekst, re.I))


def parse(html: str | bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    if isinstance(html, bytes):
        html = _decode(html)
    lezer = _Lezer()
    lezer.feed(html)
    blokken = lezer.blokken()
    const = str(wet_id) == "804"

    # Begin van de eigenlijke tekst.
    start = 0
    if const:
        for i, (t, _) in enumerate(blokken):
            if t.upper() == "PREÁMBULO":
                start = i
                break
    elif str(wet_id) in ("235975", "239340"):
        for i, (t, c) in enumerate(blokken):
            if c and t.upper() == "ANEXO I":
                start = i + 1
                break
    elif str(wet_id) in ("16546", "16547"):
        for i, (t, _) in enumerate(blokken):
            if re.search(r"Antecedentes Normativos$", t, re.I) and i < 200:
                start = i + 1
                break

    levels = _kop_levels(wet_id)
    koppen: dict[int, str] = {}
    laatste_kop = False
    pending_opschrift: str | None = None
    artikelen: list[Artikel] = []
    huidig: dict | None = None
    gezien_artikel = False

    def pad() -> str | None:
        return " › ".join(koppen[n] for n in sorted(koppen)) or None

    def sluit() -> None:
        nonlocal huidig
        if huidig is not None:
            tekst = "\n\n".join(x for x in huidig["delen"] if x)
            if tekst or huidig["nummer"]:
                artikelen.append(Artikel(nummer=huidig["nummer"], tekst=tekst or "(sin texto)",
                                         opschrift=huidig["opschrift"], pad=huidig["pad"]))
            huidig = None

    for tekst, center in blokken[start:]:
        if not tekst:
            continue
        if gezien_artikel and (
            (center and re.fullmatch(r"ANEXO\s+II.*", tekst, re.I))
            or re.match(r"^Antecedentes\s+Normativos\b", tekst, re.I)
            or re.match(r"^FE\s+DE\s+ERRATAS", tekst, re.I)
            or (const and re.match(r"^DADA EN LA SALA DE SESIONES DE LA CONVENCI", tekst))
        ):
            break
        if re.match(r"^(?:InfoLEG|Copyright|Ministerio de Justicia|Aviso Legal|Biblioteca)\b", tekst, re.I):
            continue
        if _is_noot(tekst):
            continue
        if const and re.match(r"^ARTICULO\s+2[º°]?\.-\s*El texto transcripto", tekst, re.I):
            break

        if tekst.upper() == "PREÁMBULO" and center:
            sluit()
            koppen = {}
            huidig = {"nummer": "Preamble", "opschrift": None, "pad": "PREÁMBULO", "delen": []}
            laatste_kop = False
            pending_opschrift = None
            continue

        rang, _ = _kop(tekst, levels)
        # `PARTE GENERAL` / `PARTE ESPECIAL` is in de CCyC en het CPPF een ondertitel van
        # het boek of de eerste parte, geen eigen niveau.
        if rang == 0 and re.fullmatch(r"PARTE\s+(?:GENERAL|ESPECIAL)", tekst, re.I):
            if koppen and any(koppen.get(n, "").upper().startswith(("LIBRO ", "PRIMERA PARTE", "SEGUNDA PARTE"))
                              for n in koppen):
                hoogste = max(koppen)
                koppen[hoogste] = f"{koppen[hoogste]} · {tekst}"
                laatste_kop = True
                continue
            if not koppen:
                rang = None
        if rang is not None:
            sluit()
            koppen = {n: k for n, k in koppen.items() if n < rang}
            koppen[rang] = tekst
            laatste_kop = True
            pending_opschrift = None
            continue

        if center:
            if re.match(r"^(?:C[OÓ]DIGO|TEXTO\s+ACTUALIZADO|LEY\s+)", tekst):
                laatste_kop = False
                continue
            if _is_noot(tekst) or tekst.startswith(("-", "—")):
                laatste_kop = False
                continue
            if laatste_kop and koppen and len(tekst) <= 180 and not _ART.match(tekst):
                hoogste = max(koppen)
                koppen[hoogste] = f"{koppen[hoogste]} · {tekst}"
                continue
            # losse gecentreerde regel in kapitalen zonder kop: laten vallen
            laatste_kop = False
            continue

        m = _ART.match(tekst)
        if m:
            sluit()
            nummer = _norm(m.group(1)).lower()
            rest = m.group(2)
            opschrift: str | None = None
            if str(wet_id) in ("235975", "239340"):
                opschrift, rest = _opschrift_inline(rest)
            elif pending_opschrift:
                opschrift = pending_opschrift
            pending_opschrift = None
            huidig = {"nummer": nummer, "opschrift": opschrift, "pad": pad(),
                      "delen": [rest] if rest else []}
            # een artikel in een voorafgaande alinea van dezelfde regel (zonder kop) telt niet
            if not koppen and not const and str(wet_id) in ("235975", "239340") and not bron_url:
                pass
            gezien_artikel = True
            laatste_kop = False
            continue

        if str(wet_id) == "16547" and _is_rubriek(tekst) and huidig is not None:
            pending_opschrift = tekst
            laatste_kop = False
            continue

        if huidig is not None:
            huidig["delen"].append(tekst)
            laatste_kop = False

    sluit()
    titel = titel or _titel_uit(html) or wet_id
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie or _versie(html),
                      bron_url=bron_url or WEB.format(id=wet_id), artikelen=artikelen,
                      ruw=html.encode("utf-8"), ruw_extensie="html")


def _titel_uit(html: str) -> str | None:
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    if m:
        t = _norm(re.sub(r"<[^>]+>", " ", m.group(1)))
        if t and not t.lower().startswith("infoleg"):
            return t
    return None


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=180.0) as c:
        meta_url = WEB.format(id=wet_id)
        r = c.get(meta_url)
        r.raise_for_status()
        meta = r.text
        if "no se encuentra registrada" in meta:
            raise ValueError(f"InfoLEG kent id {wet_id} niet")
        links = re.findall(r'href=["\']([^"\']+)["\']', meta, re.I)
        kandidaten = [l for l in links if re.search(r"anexos/\d+-\d+/\d+/(?:texact|norma)\.htm", l, re.I)]
        if not kandidaten:
            raise ValueError(f"Geen tekstlink op InfoLEG voor id {wet_id}")
        tekst_link = next((l for l in kandidaten if l.lower().endswith("texact.htm")), kandidaten[0])
        tekst_url = urljoin(meta_url, tekst_link)
        rr = c.get(tekst_url)
        rr.raise_for_status()
    tekst = _norm(re.sub(r"<[^>]+>", " ", meta))
    datum = None
    m = re.search(r"Publicada en el Bolet[ií]n Oficial del\s+([^.;]+)", tekst, re.I)
    if m:
        datum = _datum(m.group(1))
    if not datum:
        datum = _datum(tekst)
    return parse(rr.content, wet_id, tekst_url, titel, datum)
