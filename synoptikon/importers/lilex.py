"""LI: Liechtensteinisches Landesgesetzblatt, konsolidiertes Recht op gesetze.li (Lilex).

De wetspagina `<https://www.gesetze.li/konso/{LGBl-Nr}>` noemt de titel, de nieuwste versie
(`<option selected value="45">01.01.2026</option>`) en een iframe
`/konso/html/{id}?version=45` met de geconsolideerde tekst als HTML. Die HTML heeft een
eenvoudige opmaak:

* artikelen staan in `<div class="art">`, met een anker `name="art:N"` of `name="par:N"`
  (artikelen respectievelijk paragrafen); de alinea's zijn `<div class="abs">`, met
  daarbinnen `<div class="ziff">` en `<div class="bst1">`;
* de koppen zijn `<div class="tit1m">I. Hauptstück</div>` + `<div class="tit1">Das Fürstentum</div>`
  (en `tit2`/`tit3`/`tit4`, met `m`-variant als nummer-aanhef) en `tit1ue` als verlengstuk;
  samen vormen ze het `pad`;
* `<div class="sacht">` is het roepwoord boven of in een artikel (het `opschrift`);
* de inhoudsopgave (`inheintrag`), voetnoten (`fntext`) en superscript-nootnummers (`sup`)
  vallen weg; na `<div class="tits">` (overgangs- en slotbepalingen als bijlage) stoppen we.

`robots.txt` bestaat niet op gesetze.li (404, 18-12-2026). Het impressum noemt de Rechtsdienst
der Regierung als uitgever; een openbare licentie staat er niet. De HTML-pagina's zijn direct
bereikbaar zonder cookies (het `MC`-script van de site wordt niet gebruikt).
"""
from __future__ import annotations

import html as htmlmodule
import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.gesetze.li"
WEB = BASIS + "/konso/{id}"
HTML = BASIS + "/konso/html/{id}?version={version}"
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
         "source", "track", "wbr"}
_SKIP_TAGS = {"sup", "script", "style", "head", "table"}
_SKIP_CLASSES = {"inheintrag", "fntext", "gezr", "gezf"}
_KOP = re.compile(r"^h?tit([1-4])(m|ue)?$")
_BLOK = re.compile(r"^(?:abs|ziff|bst1|lit|roem|zent|ab)$")


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ").replace("\u200b", "")).strip()


class _El:
    __slots__ = ("tag", "attrs", "cls", "inhoud")

    def __init__(self, tag: str, attrs: dict[str, str]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.cls = (attrs.get("class") or "").strip()
        self.inhoud: list[_El | str] = []


class _Boom(HTMLParser):
    """Bouwt de eenvoudige div-boom van een Lilex-tekstpagina."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _El("root", {})
        self._stack = [self.root]

    def handle_starttag(self, tag, attrs):
        if tag in _VOID:
            if tag == "br":
                self._stack[-1].inhoud.append(" ")
            return
        el = _El(tag, {k: (v or "") for k, v in attrs})
        self._stack[-1].inhoud.append(el)
        self._stack.append(el)

    def handle_startendtag(self, tag, attrs):
        if tag == "br":
            self._stack[-1].inhoud.append(" ")

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        for i in range(len(self._stack) - 1, 0, -1):
            if self._stack[i].tag == tag:
                del self._stack[i:]
                return

    def handle_data(self, data):
        self._stack[-1].inhoud.append(data)


def _overslaan(el: _El) -> bool:
    return el.tag in _SKIP_TAGS or el.cls in _SKIP_CLASSES


def _tekst_van(el: _El) -> str:
    """Inline tekst van een element zonder underscores/voetnoten."""
    delen: list[str] = []

    def loop(n: _El) -> None:
        for x in n.inhoud:
            if isinstance(x, str):
                delen.append(x)
            elif _overslaan(x):
                continue
            elif x.tag == "br":
                delen.append(" ")
            else:
                loop(x)

    loop(el)
    return _norm("".join(delen))


def _blok_tekst(el: _El) -> str:
    """Tekst van een blok met nieuwe regels voor geneste blokken (ziff, bst1, ...)."""
    delen: list[str] = []

    def loop(n: _El) -> None:
        for x in n.inhoud:
            if isinstance(x, str):
                delen.append(x)
            elif _overslaan(x):
                continue
            elif x.tag == "br":
                delen.append("\n")
            elif x.tag == "div" and (x.cls or x.inhoud):
                delen.append("\n")
                loop(x)
                delen.append("\n")
            else:
                loop(x)

    loop(el)
    regels = [_norm(r) for r in "".join(delen).replace("\r", "").split("\n")]
    return "\n".join(r for r in regels if r)


def _vind_anker(el: _El, patroon: re.Pattern) -> str | None:
    for x in el.inhoud:
        if isinstance(x, str):
            continue
        if _overslaan(x):
            continue
        if x.tag == "a":
            m = patroon.match(x.attrs.get("name") or "")
            if m:
                return m.group(1).strip()
        gevonden = _vind_anker(x, patroon)
        if gevonden:
            return gevonden
    return None


_ANKER = re.compile(r"^(?:art|par):([^;]+)$")
_LABEL = re.compile(r"^(?:Art\.?|§)\s*(\d+[A-Za-z]*)")


def _artikel(el: _El, pad: str | None) -> Artikel | None:
    nummer = _vind_anker(el, _ANKER)
    opschrift: str | None = None
    blokken: list[str] = []
    kop_tekst: list[str] = []

    for x in el.inhoud:
        if isinstance(x, str):
            kop_tekst.append(x)
            continue
        if _overslaan(x):
            continue
        if x.cls == "sacht":
            t = _tekst_van(x)
            if t and opschrift is None:
                opschrift = t.rstrip(".")
                continue
            if t:
                blokken.append(t)
            continue
        if _BLOK.match(x.cls) or x.tag == "div":
            t = _blok_tekst(x)
            if t:
                blokken.append(t)
            continue
        # inline element (a, b, ...): tekst ervan bij de directe tekst
        t = _tekst_van(x)
        if t:
            kop_tekst.append(t)

    if nummer is None:
        m = _LABEL.match(_norm("".join(kop_tekst)))
        if m:
            nummer = m.group(1)
    if not nummer:
        return None
    tekst = re.sub(r"\n{3,}", "\n\n", "\n\n".join(b for b in blokken if b)).strip()
    return Artikel(nummer=nummer, tekst=tekst, opschrift=opschrift, pad=pad)


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    h = data.decode("utf-8", "replace") if isinstance(data, bytes) else str(data)
    ruw = data if isinstance(data, bytes) else h.encode("utf-8")
    boom = _Boom()
    boom.feed(h)
    boom.close()

    if titel is None:
        m = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', h, re.I)
        titel = _norm(htmlmodule.unescape(m.group(1))) if m else wet_id

    artikelen: list[Artikel] = []
    gezien: set[str] = set()
    koppen: dict[int, str] = {}
    markering: set[int] = set()
    stop = False

    def pad() -> str | None:
        return " › ".join(koppen[r] for r in sorted(koppen)) or None

    def loop(el: _El) -> None:
        nonlocal stop
        for x in el.inhoud:
            if stop or isinstance(x, str):
                continue
            if _overslaan(x):
                continue
            if x.cls == "tits":
                stop = True
                return
            m = _KOP.match(x.cls)
            if m:
                rang, soort = int(m.group(1)), m.group(2)
                t = _tekst_van(x)
                if t:
                    if soort == "m":
                        koppen[rang] = t
                        markering.add(rang)
                    elif soort == "ue" and rang in koppen:
                        koppen[rang] = f"{koppen[rang]} · {t}"
                        markering.discard(rang)
                    elif rang in markering and rang in koppen:
                        koppen[rang] = f"{koppen[rang]} · {t}"
                        markering.discard(rang)
                    else:
                        koppen[rang] = t
                        markering.discard(rang)
                    for r in [r for r in koppen if r > rang]:
                        del koppen[r]
                        markering.discard(r)
                continue
            if x.cls == "art":
                a = _artikel(x, pad())
                if a is not None and a.nummer not in gezien:
                    # Ingevoegde aanhangsels (Mietvertrag, Stiftungen …) nummeren opnieuw vanaf 1;
                    # de databank wil per wet unieke nummers, dus de eerste reeks (de kern) wint.
                    gezien.add(a.nummer)
                    artikelen.append(a)
                continue
            loop(x)

    loop(boom.root)
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie or date.today().isoformat(),
                      bron_url=bron_url or WEB.format(id=wet_id), artikelen=artikelen,
                      ruw=ruw, ruw_extensie="html", stijl="Art")


def _haal(url: str) -> bytes:
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def _datum(label: str) -> str | None:
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", label)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = WEB.format(id=wet_id)
    pagina = _haal(url).decode("utf-8", "replace")
    m = re.search(r'<h2\b[^>]*class="law-title[^"]*"[^>]*>(.*?)</h2>', pagina, re.I | re.S)
    if titel is None and m:
        titel = _norm(htmlmodule.unescape(re.sub(r"<[^>]+>", "", m.group(1))))
    m_html = re.search(r'src="(/konso/html/[^"]+)"', pagina)
    if not m_html:
        raise ValueError(f"geen tekst-iframe op {url}")
    src = m_html.group(1).replace("&amp;", "&")
    m_ver = re.search(r'<option\s+selected="selected"\s+value="(\d+)">([^<]+)</option>', pagina)
    versie = _datum(m_ver.group(2)) if m_ver else None
    if versie is None and m_ver:
        versie = m_ver.group(1)
    html = _haal(urljoin(BASIS, src))
    return parse(html, wet_id, bron_url=url, titel=titel, versie=versie)
