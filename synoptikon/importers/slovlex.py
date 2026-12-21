"""SK: geconsolideerde wetgeving van Slov-Lex (Ministerstvo spravodlivosti SR).

De statische HTML staat op `static.slov-lex.sk/static/SK/ZZ/<jaar>/<nummer>/<versie>.html`.
De versiehistorie op `.../<jaar>/<nummer>/index.portal` kiest de op de peildatum
geldende versie. robots.txt staat de statische teksten toe; § 5 ods. 1 písm. b van
wet 185/2015 Z. z. sluit wetteksten van auteursrecht uit. De HTML is informatief;
de gelinkte pdf is de rechtsbindende publicatie. Bevindingen van 21-12-2026.

Artikelen zijn `div.paragraf`, bij de grondwet `div.ustavnyclanok` en bij de
Základné princípy van het CSP `div.clanok`. Koppen van cast › hlava › diel ›
oddiel › skupinaParagrafov vormen het pad. De consumentenwet 108/2024 is een
wijzigingswet: alleen haar eigen tekst in `predpis.clanok-1` wordt gelezen, niet
de wijzigingen van andere wetten in de volgende články.
"""
from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser

from . import Artikel, Geparseerd, ImportOvergeslagen
from .http import client

STATIC = "https://static.slov-lex.sk/static/SK/ZZ"
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
_BLOKKEN = {"odsek", "pismeno", "bod", "oznacenaPolozka"}
_KOPPEN = {"cast": 0, "hlava": 1, "diel": 2, "oddiel": 3, "skupinaParagrafov": 4, "skupinaElementov": 5}
_LABELS = {
    "paragrafOznacenie", "paragrafNadpis", "ustavnyclanokOznacenie", "ustavnyclanokNadpis",
    "clanokOznacenie", "clanokNadpis", "odsekOznacenie", "pismenoOznacenie", "bodOznacenie",
    "oznacenaPolozkaOznacenie",
}
_VOORVOEGSELS = {"odsekOznacenie", "pismenoOznacenie", "bodOznacenie", "oznacenaPolozkaOznacenie"}


class _Node:
    __slots__ = ("tag", "attrs", "children")

    def __init__(self, tag: str, attrs: dict[str, str] | None = None) -> None:
        self.tag = tag
        self.attrs = attrs or {}
        self.children: list[_Node | str] = []

    @property
    def klassen(self) -> set[str]:
        return set(self.attrs.get("class", "").split())

    def met_id(self, id_: str) -> _Node | None:
        if self.attrs.get("id") == id_:
            return self
        for kind in self.children:
            if isinstance(kind, _Node) and (gevonden := kind.met_id(id_)) is not None:
                return gevonden
        return None

    def eerste(self, klasse: str) -> _Node | None:
        if klasse in self.klassen:
            return self
        for kind in self.children:
            if isinstance(kind, _Node) and (gevonden := kind.eerste(klasse)) is not None:
                return gevonden
        return None


class _Boom(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("root")
        self.stapel = [self.root]

    def handle_starttag(self, tag, attrs) -> None:
        node = _Node(tag, {k: v or "" for k, v in attrs})
        self.stapel[-1].children.append(node)
        if tag not in _VOID:
            self.stapel.append(node)

    def handle_startendtag(self, tag, attrs) -> None:
        self.stapel[-1].children.append(_Node(tag, {k: v or "" for k, v in attrs}))

    def handle_endtag(self, tag) -> None:
        for i in range(len(self.stapel) - 1, 0, -1):
            if self.stapel[i].tag == tag:
                del self.stapel[i:]
                return

    def handle_data(self, data) -> None:
        self.stapel[-1].children.append(data)


def _boom(data: bytes | str) -> _Node:
    html = data.decode("utf-8", "replace") if isinstance(data, bytes) else data
    p = _Boom()
    p.feed(html)
    p.close()
    return p.root


def _norm(tekst: str) -> str:
    return re.sub(r"\s+", " ", tekst.replace("\xa0", " ")).strip()


def _is_blok(node: _Node) -> bool:
    return bool(node.klassen & _BLOKKEN)


def _heeft_blok(node: _Node) -> bool:
    return any(isinstance(kind, _Node) and (_is_blok(kind) or _heeft_blok(kind)) for kind in node.children)


def _tekst(node: _Node | str, *, binnen: bool = False) -> str:
    """Tekst zonder koplabels, voetnootlinks en geneste blokken (die krijgen een eigen alinea)."""
    if isinstance(node, str):
        return node
    if node.tag == "br":
        return " "
    klassen = node.klassen
    if "citacnyOdkazJednoduchy" in klassen or (binnen and (klassen & _LABELS or _is_blok(node) or _heeft_blok(node))):
        return ""
    return "".join(_tekst(kind, binnen=True) for kind in node.children)


def _prefix(node: _Node) -> str:
    for kind in node.children:
        if isinstance(kind, _Node) and kind.klassen & _VOORVOEGSELS:
            return _norm(_tekst(kind))
    return ""


def _alineas(node: _Node, uit: list[str]) -> None:
    eigen = _norm(_tekst(node))
    if eigen:
        uit.append(f"{_prefix(node)} {eigen}".strip())
    for kind in node.children:
        if isinstance(kind, _Node) and (_is_blok(kind) or _heeft_blok(kind)):
            _alineas(kind, uit)


def _kop(node: _Node) -> tuple[int, str] | None:
    soort = next((k for k in _KOPPEN if k in node.klassen), None)
    if soort is None:
        return None
    delen = []
    for kind in node.children:
        if not isinstance(kind, _Node):
            continue
        klassen = kind.klassen
        if f"{soort}Oznacenie" in klassen or f"{soort}Nadpis" in klassen:
            tekst = _norm(_tekst(kind))
            if tekst and tekst not in delen:
                delen.append(tekst)
    return (_KOPPEN[soort], " · ".join(delen)) if delen else None


def _artikel(node: _Node, pad: str | None) -> Artikel | None:
    klassen = node.klassen
    id_ = node.attrs.get("id", "")
    if "paragraf" in klassen and (m := re.fullmatch(r"paragraf-([^/]+)", id_)):
        nummer = m.group(1)
        titelklasse = "paragrafNadpis"
    elif "ustavnyclanok" in klassen and (m := re.fullmatch(r"ustavnyclanok-([^/]+)", id_)):
        nummer = f"Čl. {m.group(1)}"
        titelklasse = "ustavnyclanokNadpis"
    elif "clanok" in klassen and (m := re.search(r"(?:^|\.)clanok-([^/]+)$", id_)):
        # Het voorvoegsel voorkomt dat Čl. 1 en § 1 van het CSP elkaar bij opslag overschrijven.
        nummer = f"Čl. {m.group(1)}"
        titelklasse = "clanokNadpis"
    else:
        return None
    titelnode = node.eerste(titelklasse)
    opschrift = _norm(_tekst(titelnode)) if titelnode is not None else None
    delen: list[str] = []
    for kind in node.children:
        if isinstance(kind, _Node) and not kind.klassen & _LABELS:
            if _is_blok(kind) or _heeft_blok(kind) or "text" in kind.klassen:
                _alineas(kind, delen)
            elif not kind.klassen & set(_KOPPEN):
                tekst = _norm(_tekst(kind))
                if tekst:
                    delen.append(tekst)
    return Artikel(nummer=nummer, tekst="\n\n".join(delen), opschrift=opschrift or None, pad=pad)


def _artikelen(basis: _Node) -> list[Artikel]:
    uit: list[Artikel] = []
    koppen: dict[int, str] = {}

    def loop(node: _Node) -> None:
        nonlocal koppen
        if art := _artikel(node, " › ".join(koppen[n] for n in sorted(koppen)) or None):
            uit.append(art)
            return  # een artikel bevat geen verdere artikelen of padkoppen
        vorige = koppen.copy()
        if kop := _kop(node):
            rang, tekst = kop
            koppen = {n: t for n, t in koppen.items() if n < rang}  # noqa: F823
            koppen[rang] = tekst  # noqa: F823
        for kind in node.children:
            if isinstance(kind, _Node):
                loop(kind)
        koppen = vorige  # noqa: F823

    for kind in basis.children:
        if isinstance(kind, _Node):
            loop(kind)
    return uit


def _delen(wet_id: str) -> tuple[str, str, str]:
    m = re.fullmatch(r"(?:SK/ZZ/)?(\d{4})/(\d+)", wet_id.strip("/"))
    if not m:
        raise ValueError(f"Ongeldig Slov-Lex-id {wet_id!r}; verwacht SK/ZZ/<jaar>/<nummer>")
    jaar, nummer = m.groups()
    return jaar, nummer, f"SK/ZZ/{jaar}/{nummer}"


def parse(data: bytes | str, wet_id: str, *, titel: str | None = None, bron_url: str | None = None,
          versie: str | None = None) -> Geparseerd:
    _jaar, _nummer, norm_id = _delen(wet_id)
    root = _boom(data)
    basis = root.met_id("predpis")
    if basis is None:
        raise ValueError("Slov-Lex: geen div#predpis gevonden")
    if norm_id == "SK/ZZ/2024/108":
        basis = basis.met_id("predpis.clanok-1")
        if basis is None:
            raise ValueError("Slov-Lex 108/2024: eigen wettekst predpis.clanok-1 ontbreekt")
    header = root.eerste("ucinnost_header")
    gevonden_versie = header.attrs.get("data-from") if header is not None else None
    titelnode = basis.eerste("predpisNadpis")
    titel_html = _norm(_tekst(titelnode)) if titelnode is not None else ""
    versiepad = (versie or gevonden_versie or "").replace("-", "")
    return Geparseerd(
        wet_id=norm_id,
        titel=titel or titel_html or norm_id,
        versie=gevonden_versie or versie or "",
        bron_url=bron_url or f"{STATIC}/{_jaar}/{_nummer}/{versiepad}.html",
        artikelen=_artikelen(basis),
        ruw=data if isinstance(data, bytes) else data.encode("utf-8"),
        ruw_extensie="html",
        stijl="§",
    )


def kies_versie(data: bytes | str, datum: str | date | None = None) -> str | None:
    """Versie-IRI van de laatste historierij die op de peildatum geldt."""
    peil = datum.isoformat() if isinstance(datum, date) else str(datum or date.today())
    geldig = []
    root = _boom(data)

    def loop(node: _Node) -> None:
        if "effectivenessHistoryItem" in node.klassen:
            van = node.attrs.get("data-ucinnostod", "")
            tot = node.attrs.get("data-ucinnostdo", "")
            iri = node.attrs.get("data-iri", "")
            if van and van <= peil and (not tot or peil <= tot) and iri:
                geldig.append((van, iri.rstrip("/").rsplit("/", 1)[-1]))
        for kind in node.children:
            if isinstance(kind, _Node):
                loop(kind)

    loop(root)
    return max(geldig)[1] if geldig else None


def _haal(url: str) -> bytes:
    with client(timeout=120.0) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


def haal_op(wet_id: str, titel: str | None = None, *, datum: str | date | None = None) -> Geparseerd:
    jaar, nummer, norm_id = _delen(wet_id)
    basis = f"{STATIC}/{jaar}/{nummer}"
    versie = kies_versie(_haal(f"{basis}/index.portal"), datum)
    if versie is None:
        peil = datum.isoformat() if isinstance(datum, date) else str(datum or date.today())
        raise ImportOvergeslagen(f"{norm_id}: geen Slov-Lex-versie geldig op {peil}")
    url = f"{basis}/{versie}.html"
    return parse(_haal(url), norm_id, titel=titel, bron_url=url, versie=versie)
