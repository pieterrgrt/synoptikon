"""SK: Slov-Lex (Zbierka zákonov Slovenskej republiky), open data.

De geconsolideerde tekst van een Slowaakse wet staat als statische HTML op
`https://static.slov-lex.sk/static/SK/ZZ/{jaar}/{nummer}/{versie}.portal` (het
officiële open-data-portaal van Slov-Lex; de nieuwere webapp verwijst ernaar).
Welke versie vandaag geldt, geeft de open-data-API van de Slowaakse overheid:
`GET https://api-gateway.slov-lex.sk/vyhladavanie/predpisZbierky/znenie?zodpovedajucaUcinnost=jjjj-mm-dd&predpis=/SK/ZZ/{jaar}/{nummer}`
levert de IRI `/SK/ZZ/{jaar}/{nummer}/{datum}` van de op die dag geldende
versie. De statische HTML is jarenlang dezelfde opbouw (divs met klassen):
`cast` (deel), `hlava` (hoofdstuk), `oddiel` (afdeling), `skupinaParagrafov`,
`paragraf` (§-artikel met `paragrafNadpis`) of `ustavnyclanok` (artikel "Čl. 1").
De inhoud zit in `text`-divs onder `odsek`, `pismeno` en `bod`. Een `clanok`
boven `cast`/`paragraf` is de indeling van een gemengde wijzigingswet (Čl. I bevat
de nieuwe wet, de volgende Čl. wijzigen andere wetten); alleen de eerste met
de eigenlijke delen (`cast`) doet mee. Voetnootverwijzingen
(`citacnyOdkazJednoduchy`) vallen weg.

`robots.txt` van www.slov-lex.sk staat alles toe (`Allow` zonder uitsluitingen,
nagekeken 18-12-2026); de statische opslag kent geen robots.txt. De teksten zijn
officiële publicaties (úradné dielo); de voorwaarden van de API zijn nagelezen in
de openbare API (geen sleutel nodig).
"""
from __future__ import annotations

import json
import re
from datetime import date
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import Ongewijzigd, client

API = "https://api-gateway.slov-lex.sk/vyhladavanie/predpisZbierky"
ZOEK = API + "/znenie"
STATIC = "https://static.slov-lex.sk/static"
WWW = "https://www.slov-lex.sk/ezbierky/pravne-predpisy"

_HEAD = ("cast", "hlava", "oddiel", "skupinaParagrafov", "diel")
_RANG = {naam: i for i, naam in enumerate(_HEAD)}
_BLOK = {"odsek", "pismeno", "bod", "oznacenaPolozka", "blokTextu"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
         "param", "source", "track", "wbr"}


class _Node:
    __slots__ = ("tag", "attrs", "children")

    def __init__(self, tag: str, attrs: dict) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: list = []

    @property
    def classes(self) -> set[str]:
        return set((self.attrs.get("class") or "").split())


class _Boom(HTMLParser):
    """Eenvoudige DOM voor de vaste Slov-Lex-opmaak."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.wortel = _Node("#document", {})
        self._stapel = [self.wortel]
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        self._start(tag, attrs, void=tag in _VOID)

    def handle_startendtag(self, tag, attrs):
        self._start(tag, attrs, void=True)

    def _start(self, tag, attrs, *, void: bool) -> None:
        if self._skip:
            if tag not in _VOID:
                self._skip += 1
            return
        node = _Node(tag, dict(attrs))
        self._stapel[-1].children.append(node)
        if tag in ("script", "style"):
            self._skip = 1
        if not void:
            self._stapel.append(node)
        elif tag == "br":
            pass

    def handle_endtag(self, tag):
        if self._skip:
            if tag not in _VOID:
                self._skip -= 1
            return
        for i in range(len(self._stapel) - 1, 0, -1):
            if self._stapel[i].tag == tag:
                del self._stapel[i:]
                return

    def handle_data(self, data):
        if self._skip or not data.strip():
            return
        self._stapel[-1].children.append(data)


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _tekst(node) -> str:
    if isinstance(node, str):
        return node
    if node.tag in ("script", "style"):
        return ""
    if "citacnyOdkazJednoduchy" in node.classes:
        return ""
    if node.tag == "br":
        return " "
    return "".join(_tekst(c) for c in node.children)


def _kind(node, *namen: str) -> bool:
    return isinstance(node, _Node) and bool(node.classes & set(namen))


def _eerste(node, *klassen: str) -> _Node | None:
    for c in node.children:
        if isinstance(c, _Node) and c.classes & set(klassen):
            return c
    return None


def _vind(node, attr: str, waarde: str) -> _Node | None:
    if isinstance(node, _Node):
        if node.attrs.get(attr) == waarde:
            return node
        for c in node.children:
            r = _vind(c, attr, waarde)
            if r is not None:
                return r
    return None


def _nummer(tekst: str) -> str:
    return re.sub(r"\s+", "", re.sub(r"^(?:Čl\.?|§)\s*", "", _norm(tekst), flags=re.I))


def _blok_paragrafen(node: _Node) -> list[str]:
    """Tekstblokken van één odsek/pismeno/bod, in documentvolgorde."""
    uit: list[str] = []
    for c in node.children:
        if isinstance(c, str):
            continue
        if any(k.endswith("Oznacenie") for k in c.classes):
            continue
        if c.classes & _BLOK:
            uit.extend(_blok_paragrafen(c))
        elif "text" in c.classes:
            t = _norm(_tekst(c))
            if t:
                uit.append(t)
        else:
            t = _norm(_tekst(c))
            if t:
                uit.append(t)
    return uit


def _paragrafen(artikel: _Node) -> list[str]:
    """Alle alinea's van een artikel, met "(1)", "a)", "1." ervoor."""
    uit: list[str] = []

    def blok(node: _Node) -> None:
        prefix_node = next((c for c in node.children if isinstance(c, _Node)
                            and any(k.endswith("Oznacenie") for k in c.classes)), None)
        prefix = _norm(_tekst(prefix_node)) if prefix_node is not None else ""
        eigen: list[str] = []
        for c in node.children:
            if isinstance(c, str):
                continue
            if any(k.endswith("Oznacenie") for k in c.classes):
                continue
            if c.classes & _BLOK:
                if eigen:
                    tekst = " ".join(eigen).strip()
                    if tekst:
                        uit.append(f"{prefix} {tekst}".strip())
                    eigen = []
                    prefix = ""  # de prefix hoort bij het eerste blok
                blok(c)
            else:
                t = _norm(_tekst(c))
                if t:
                    eigen.append(t)
        if eigen:
            tekst = " ".join(eigen).strip()
            if tekst:
                uit.append(f"{prefix} {tekst}".strip())

    for c in artikel.children:
        if isinstance(c, str):
            continue
        if any(k.endswith("Oznacenie") for k in c.classes):
            continue
        if c.classes & _BLOK:
            blok(c)
        elif "text" in c.classes:
            t = _norm(_tekst(c))
            if t:
                uit.append(t)
        elif c.tag == "div":
            blok(c)
    return uit


def _artikel(node: _Node, klasse: str, pad: str | None) -> Artikel | None:
    nummer_node = _eerste(node, klasse + "Oznacenie")
    if nummer_node is None:
        return None
    nummer = _nummer(_tekst(nummer_node))
    if not nummer:
        return None
    opschrift_node = _eerste(node, klasse + "Nadpis")
    opschrift = _norm(_tekst(opschrift_node)) if opschrift_node is not None else None
    paragrafen = _paragrafen(node)
    return Artikel(nummer=nummer, tekst="\n\n".join(paragrafen), opschrift=opschrift or None, pad=pad)


def _titel_uit(predpis: _Node) -> str | None:
    def met(klasse: str) -> str:
        for c in predpis.children:
            if isinstance(c, _Node) and klasse in c.classes:
                return _norm(_tekst(c))
        return ""
    typ, pod, nad = met("predpisTyp"), met("predpisPodnadpis"), met("predpisNadpis")
    if not typ and not nad:
        return None
    delen = [typ.capitalize() if typ else "", pod, nad]
    return " ".join(d for d in delen if d) or None


def _kies_wortel(predpis: _Node) -> _Node:
    """Bij een gemengde wijzigingswet alleen het eerste Čl. met de eigenlijke delen (Čl. I)."""
    top = [c for c in predpis.children if isinstance(c, _Node) and "clanok" in c.classes]
    if len(top) > 1 and any("cast" in c.classes or "paragraf" in c.classes
                            for c in top[0].children if isinstance(c, _Node)):
        return top[0]
    return predpis


def _versie_uit_html(h: str) -> str | None:
    m = re.search(r'class="ucinnost_header"[^>]*data-from="(\d{4})-(\d{2})-(\d{2})"', h)
    if not m:
        m = re.search(r'<div[^>]*class="ucinnost_header"[^>]*data-from="([^"]+)"', h)
        if m:
            return m.group(1)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return None


def parse(data: bytes | str, wet_id: str, bron_url: str | None = None, titel: str | None = None,
          versie: str | None = None) -> Geparseerd:
    h = data.decode("utf-8", "replace") if isinstance(data, bytes) else str(data)
    ruw = data if isinstance(data, bytes) else h.encode("utf-8")
    boom = _Boom()
    boom.feed(h)
    boom.close()
    predpis = _vind(boom.wortel, "id", "predpis")
    artikelen: list[Artikel] = []
    gevonden = _versie_uit_html(h) or versie or ""
    if predpis is None:
        titel_uit = titel or wet_id
        return Geparseerd(wet_id=wet_id, titel=titel_uit, versie=gevonden, bron_url=bron_url,
                          artikelen=artikelen, ruw=ruw, ruw_extensie="html")
    wortel = _kies_wortel(predpis)
    stapel: list[tuple[int, str]] = []

    def loop(node: _Node) -> None:
        for c in node.children:
            if not isinstance(c, _Node):
                continue
            cls = c.classes
            if "paragraf" in cls:
                a = _artikel(c, "paragraf", " › ".join(t for _, t in stapel) or None)
                if a is not None:
                    artikelen.append(a)
                continue
            if "ustavnyclanok" in cls:
                a = _artikel(c, "ustavnyclanok", " › ".join(t for _, t in stapel) or None)
                if a is not None:
                    artikelen.append(a)
                continue
            head = next((head for head in _HEAD if head in cls), None)
            if head is not None:
                rang = _RANG[head]
                ozn = _eerste(c, head + "Oznacenie")
                nad = _eerste(c, head + "Nadpis")
                delen = [_norm(_tekst(x)) for x in (ozn, nad) if x is not None and _norm(_tekst(x))]
                kop = " · ".join(delen)
                while stapel and stapel[-1][0] >= rang:
                    stapel.pop()
                if kop:
                    stapel.append((rang, kop))
                loop(c)
                continue
            loop(c)

    loop(wortel)
    if not titel:
        m = re.search(r'<meta property="og:title" content="([^"]*)"', h)
        titel = (m.group(1) if m else None) or _titel_uit(predpis) or wet_id
    return Geparseerd(wet_id=wet_id, titel=titel, versie=gevonden, bron_url=bron_url,
                      artikelen=artikelen, ruw=ruw, ruw_extensie="html")


def _haal(url: str, params: dict | None = None) -> bytes:
    with client(timeout=120.0) as c:
        r = c.get(url, params=params)
        r.raise_for_status()
        return r.content


def _iri(wet_id: str, datum: str | None = None) -> str:
    antwoord = json.loads(_haal(ZOEK, {
        "zodpovedajucaUcinnost": datum or date.today().isoformat(),
        "predpis": f"/SK/ZZ/{wet_id}",
    }))
    docs = antwoord.get("docs") or []
    if not docs or not docs[0].get("iri"):
        raise ValueError(f"Slov-Lex: geen geldende versie voor {wet_id}")
    return docs[0]["iri"]


def _versie_van_iri(iri: str) -> str:
    m = re.search(r"/(\d{4})(\d{2})(\d{2})$", iri)
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""


def haal_op(wet_id: str, titel: str | None = None, *, bestaande_versie: str | None = None) -> Geparseerd:
    iri = _iri(wet_id)
    versie = _versie_van_iri(iri)
    if bestaande_versie and versie and bestaande_versie == versie:
        raise Ongewijzigd(wet_id)
    url = f"{STATIC}{iri}.portal"
    data = _haal(url)
    return parse(data, wet_id, bron_url=f"{WWW}{iri}", titel=titel, versie=versie)
