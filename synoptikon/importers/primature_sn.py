"""SN: Primature du Sénégal (primature.sn), de grondwet als HTML.

`https://primature.sn/publications/lois-et-reglements/{id}` geeft de geconsolideerde tekst van de Constitution
(loi n° 2001-03 van 22 januari 2001, met latere herzieningen) in één Drupal-pagina; de inhoud staat in
`<div class="field field--name-body">`. robots.txt (22-12-2026) sluit alleen /core/, /profiles/, /admin/,
/search/ en enkele Drupal-paden uit; /publications/lois-et-reglements/ is toegestaan. Id = het pad onder
/publications/lois-et-reglements/ (`loi-ndeg-2001-03-du-22-janvier-2001-portant-constitution-modifiee`).

Opbouw: elk artikel staat in een `<p>` met `<strong>Article N</strong>` (of `Article premier`, dat wordt 1;
ingevoegde artikelen zoals `25-1` en `66-1` dragen in de bron guillemets en een non-breaking space). De titel- en
afdelingskoppen zijn ook `<strong>`-alinea's: `TITRE …` (soms met de ondertitel in dezelfde alinea, soms op een
losse regel erna) en binnen een titel kapitalenkoppen als `MARIAGE ET FAMILLE` als afdeling. De overige `<p>`-
en `<li>`-blokken zijn de tekst van het artikel, gescheiden door lege regels. De preambule, wijzigingsnoten
buiten een artikel en de voettekst vallen weg.

Versie: de eerste JORS-regel `(JORS, numéro spécial 5963 du 22 janvier 2001, p. 27)` als `2001-01-22`; ontbreekt
die, dan de datum van vandaag.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://primature.sn/publications/lois-et-reglements/"
_BODY = re.compile(r'<div\b[^>]*class="[^"]*\bfield--name-body\b[^"]*"[^>]*>(.*?)</div>', re.S | re.I)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_BLOK = re.compile(r"<(p|ul|ol|h[1-6])\b[^>]*>(.*?)</\1>", re.S | re.I)
_ARTIKEL = re.compile(r"^Article\s+(premier|\d+(?:-\d+)?)$", re.I)
_TITRE = re.compile(r"^(TITRE\s+(?:premier|[IVXLCDM]+(?:-\d+)?|\d+)(?:\s+BIS)?)\b(.*)$", re.I)
_GUILLEMETS = re.compile(r"^[\s«]+|[\s»]+$")
_JORS = re.compile(r"JORS[^)]*?\bdu\s+(\d{1,2})\s+(janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|"
                   r"septembre|octobre|novembre|décembre|decembre)\s+(\d{4})", re.I)
_MAANDEN = {"janvier": 1, "février": 2, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
            "août": 8, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12}


def _schoon(inner: str) -> str:
    inner = re.sub(r"<br\s*/?>", " ", inner, flags=re.I)
    tekst = html.unescape(re.sub(r"<[^>]+>", " ", inner))
    return re.sub(r"\s+", " ", tekst.replace("\xa0", " ").replace("\u200b", "")).strip()


def _kop(tekst: str) -> str:
    """Kop zonder omringende guillemets (ingevoegde artikelen en titels staan in de bron tussen « »)."""
    return re.sub(r"\s+", " ", _GUILLEMETS.sub("", tekst)).strip()


def _kapitalen(tekst: str) -> bool:
    return bool(tekst) and len(tekst) <= 160 and tekst == tekst.upper() and any(c.isalpha() for c in tekst)


def _versie(pagina: str) -> str:
    m = _JORS.search(pagina)
    if not m:
        return date.today().isoformat()
    dag, maand, jaar = int(m.group(1)), _MAANDEN[m.group(2).lower()], int(m.group(3))
    return f"{jaar:04d}-{maand:02d}-{dag:02d}"


class _Grondwet:
    def __init__(self) -> None:
        self.artikelen: list[Artikel] = []
        self.titel: str | None = None
        self.sectie: str | None = None
        self.nummer: str | None = None
        self.pad: str | None = None
        self.alineas: list[str] = []
        self.onder_titel = False
        self.gezien_titel = False

    def sluit_artikel(self) -> None:
        if self.nummer is None:
            return
        tekst = "\n\n".join(self.alineas)
        if tekst:
            self.artikelen.append(Artikel(nummer=self.nummer, tekst=tekst, pad=self.pad))
        self.nummer = self.pad = None
        self.alineas = []

    def alinea(self, tekst: str) -> None:
        if self.nummer is not None and tekst:
            self.alineas.append(tekst)

    def kop(self, inner: str) -> bool:
        """Verwerkt een `<p>` die met `<strong>` begint; True als het een kop was, anders tekst."""
        tekst = _schoon(inner)
        if not tekst:
            return True
        kaal = _kop(tekst)
        m = _ARTIKEL.match(kaal)
        if m:
            self.sluit_artikel()
            self.nummer = "1" if m.group(1).lower() == "premier" else m.group(1)
            self.pad = " › ".join(d for d in (self.titel, self.sectie) if d) or None
            self.onder_titel = False
            return True
        m = _TITRE.match(kaal)
        if m:
            self.sluit_artikel()
            rest = m.group(2).strip(" -–—·")
            self.titel = f"{m.group(1).strip()} · {rest}" if rest else m.group(1).strip()
            self.sectie = None
            self.onder_titel = not rest
            self.gezien_titel = True
            return True
        if not self.gezien_titel or not _kapitalen(kaal):
            return False
        if self.onder_titel:
            self.titel = f"{self.titel} · {kaal}" if self.titel else kaal
            self.onder_titel = False
        else:
            self.sectie = kaal
        return True


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    pagina = _COMMENT.sub("", data.decode("utf-8", errors="replace"))
    body = _BODY.search(pagina)
    inhoud = body.group(1) if body else ""
    g = _Grondwet()
    for m in _BLOK.finditer(inhoud):
        tag, inner = m.group(1).lower(), m.group(2)
        if tag == "p":
            if inner.lstrip().lower().startswith("<strong"):
                if not g.kop(inner):
                    g.alinea(_schoon(inner))
            else:
                g.alinea(_schoon(inner))
        elif tag in ("ul", "ol"):
            for li in re.findall(r"<li\b[^>]*>(.*?)</li>", inner, re.S | re.I):
                g.alinea(_schoon(li))
        else:
            g.alinea(_schoon(inner))
    g.sluit_artikel()
    titel = titel or "Constitution de la République du Sénégal"
    return Geparseerd(wet_id=wet_id, titel=titel, versie=_versie(_schoon(pagina)), bron_url=bron_url or BASIS + wet_id,
                      artikelen=g.artikelen, ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BASIS + wet_id
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
