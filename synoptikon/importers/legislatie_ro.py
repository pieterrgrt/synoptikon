"""RO: Portal Legislativ (Ministerul Justiției), forma consolidată als HTML.

De geconsolideerde tekst van de Roemeense kernwetten staat op
`https://legislatie.just.ro/Public/DetaliiDocument/{id}` (id: 109884 Codul civil, 47355
Constituția, 140271 CPC, 109855 CP, 120611 CPP, 798 LSC, 41627 CM). Zonder sessiecookie
antwoordt het document met HTTP 500: eerst `GET /`, dan het document met dezelfde client
(één `httpx.Client` bewaart de cookie binnen het `with`-blok).

Toegang (23-12-2026): het portaal zit achter Cloudflare en weigert Synoptikon (HTTP 403 of 429). `robots.txt`
geeft `Content-Signal: search=yes,ai-train=no,use=reference` als voorbehoud (art. 4 richtlijn 2019/790). We
sturen de gewone User-Agent van `http.py` en omzeilen niets: bij een weigering faalt de import (#373).

Opbouw: geneste `<span>`s met klassen. Koppen zijn `S_CRT` (Cartea), `S_TTL` (Titlul),
`S_CAP` (Capitolul) en `S_SEC` (Secțiunea), elk met `…_TTL` ("Capitolul I") en `…_DEN`
(" Dispoziții generale"); samen "Capitolul I · Dispoziții generale". Een kop van een niveau
vervangt die van hetzelfde en lagere niveaus (CRT > TTL > CAP > SEC). Artikelen zijn
`S_ART` met `S_ART_TTL` ("Articolul 1", ook "Articolul 2.029^1"), `S_ART_DEN` (opschrift,
vaak leeg) en `S_ART_BDY`. In de body wordt elke `S_PAR` (alinea zonder nummer), `S_ALN`
(`S_ALN_TTL` "(1)" + `S_ALN_BDY`), `S_LIT` ("a)" + `S_LIT_BDY`) en `S_PCT` ("1." +
`S_PCT_BDY`) één alinea met het nummer ervoor.

Noten (`S_NTA`), ingeklapte samenvattingen (`S_*_SHORT`), de "+" (`TAG_COLLAPSED`) en
`display: none` vallen weg; verwijzingen (`S_LGI`) blijven gewone tekst. Bij het Cod civil
staat het opschrift van artikelen als eerste `S_PAR` in de body ("Izvoarele dreptului
civil"): is die korter dan 150 tekens en eindigt hij niet op "." of ":", dan wordt hij het
opschrift en valt hij uit de tekst.

Versie: de datum van de rode link `Consolidarea din dd.mm.jjjj` (de huidige consolidatie) als
`jjjj-mm-dd`; ontbreekt die, de datum in `<title>` ("COD CIVIL 17/07/2009 - Portal Legislativ").
"""
from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser

from . import Artikel, Geparseerd
from .http import client

WEB = "https://legislatie.just.ro/Public/DetaliiDocument/{id}"
START = "https://legislatie.just.ro/"
_KOPPEN = {"S_CRT": 0, "S_TTL": 1, "S_CAP": 2, "S_SEC": 3}
_BLOKKEN = {"S_PAR", "S_ALN", "S_LIT", "S_PCT"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
         "source", "track", "wbr"}


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", t.replace("\xa0", " ")).strip()


def _kopnorm(t: str) -> str:
    """Kop zonder voetnoottekens als `**)`."""
    return _norm(re.sub(r"\*+\)", "", t))


def _nummer(t: str) -> str:
    t = _norm(t)
    m = re.match(r"^Articolul\s+(.+)$", t, re.I)
    return (m.group(1) if m else t).strip()


def _is_cod_civil(wet_id: str, titel: str | None, titel_html: str) -> bool:
    if str(wet_id).strip() == "109884":
        return True
    return any(re.search(r"\bCOD(?:UL)?\s+CIVIL\b", _norm(t).upper())
               for t in (titel or "", titel_html))


def _versie(h: str, titel_html: str) -> str:
    for tag in re.findall(r"<a\b[^>]*>", h, re.I):
        if not re.search(r"color\s*:\s*red", tag, re.I):
            continue
        m = re.search(r"Consolidarea din\s+(\d{2})\.(\d{2})\.(\d{4})", tag, re.I)
        if m:
            dag, maand, jaar = m.groups()
            return f"{jaar}-{maand}-{dag}"
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", titel_html)
    if m:
        dag, maand, jaar = m.groups()
        return f"{jaar}-{maand}-{dag}"
    return date.today().isoformat()


def _titel_uit_html(titel_html: str, wet_id: str) -> str:
    t = re.sub(r"\s*-\s*Portal Legislativ\s*$", "", _norm(titel_html), flags=re.I)
    return t or wet_id


class _Blok:
    __slots__ = ("soort", "prefix", "body", "emitted")

    def __init__(self, soort: str) -> None:
        self.soort = soort
        self.prefix: list[str] = []
        self.body: list[str] = []
        self.emitted = False


class _Frame:
    __slots__ = ("rol", "data", "vorige")

    def __init__(self, rol: str, data=None, vorige: list[str] | None = None) -> None:
        self.rol = rol
        self.data = data
        self.vorige = vorige


class _Portal(HTMLParser):
    """Streamt de geneste spans van een geconsolideerd document naar artikelen."""

    def __init__(self, cod_civil: bool = False) -> None:
        super().__init__(convert_charrefs=True)
        self.cod_civil = cod_civil
        self.artikelen: list[Artikel] = []
        self._spans: list[_Frame | None] = []
        self._skip = 0
        self._in_title = False
        self._title: list[str] = []
        self._koppen: dict[int, str] = {}
        self._headings: list[dict] = []
        self._artikel: dict | None = None
        self._blokken: list[_Blok] = []
        self._actief: list[str] | None = None

    @staticmethod
    def _overslaan(a: dict) -> bool:
        klassen = (a.get("class") or "").split()
        if "S_NTA" in klassen or "TAG_COLLAPSED" in klassen:
            return True
        if any(k.startswith("S_") and k.endswith("_SHORT") for k in klassen):
            return True
        style = (a.get("style") or "").replace(" ", "").lower()
        return "display:none" in style

    def handle_starttag(self, tag, attrs):
        if self._skip:
            if tag not in _VOID:
                self._skip += 1
            return
        if tag == "title":
            self._in_title = True
            return
        a = dict(attrs)
        if tag != "span":
            if tag == "br" and self._actief is not None:
                self._bijdrage(" ")
            elif self._overslaan(a) and tag not in _VOID:
                self._skip = 1
            return
        if self._overslaan(a):
            self._skip = 1
            return
        self._start_span(a)

    def handle_startendtag(self, tag, attrs):
        if self._skip:
            return
        if tag == "br" and self._actief is not None:
            self._bijdrage(" ")

    def handle_endtag(self, tag):
        if self._skip:
            if tag not in _VOID:
                self._skip -= 1
            return
        if tag == "title":
            self._in_title = False
            return
        if tag != "span" or not self._spans:
            return
        frame = self._spans.pop()
        if frame is None:
            return
        if frame.rol == "cap":
            self._actief = frame.vorige
        elif frame.rol == "block":
            blok: _Blok = frame.data
            self._flush(blok)
            if self._blokken and self._blokken[-1] is blok:
                self._blokken.pop()
            self._actief = frame.vorige
        elif frame.rol == "article":
            self._sluit_artikel(frame.data)
            self._actief = frame.vorige
        elif frame.rol == "heading":
            info = frame.data
            self._commit_kop(info)
            if self._headings and self._headings[-1] is info:
                self._headings.pop()
            elif info in self._headings:
                self._headings.remove(info)

    def _start_span(self, a: dict) -> None:
        klasse = (a.get("class") or "").strip()
        if klasse in _KOPPEN:
            info = {"rang": _KOPPEN[klasse], "ttl": [], "den": [], "committed": False}
            self._headings.append(info)
            self._spans.append(_Frame("heading", info))
            return
        m = re.fullmatch(r"S_(?:CRT|TTL|CAP|SEC)_(TTL|DEN)", klasse)
        if m:
            target = None
            if self._headings:
                target = self._headings[-1]["ttl" if m.group(1) == "TTL" else "den"]
            self._spans.append(_Frame("cap", vorige=self._actief))
            if target is not None:
                self._actief = target
            return
        if klasse in ("S_CRT_BDY", "S_TTL_BDY", "S_CAP_BDY", "S_SEC_BDY"):
            if self._headings:
                self._commit_kop(self._headings[-1])
            self._spans.append(None)
            return
        if klasse == "S_ART":
            data = {"nummer": [], "opschrift": [], "paragrafen": [], "pad": self._pad()}
            self._artikel = data
            self._blokken = []
            self._spans.append(_Frame("article", data, vorige=self._actief))
            self._actief = None
            return
        if klasse in ("S_ART_TTL", "S_ART_DEN"):
            target = None
            if self._artikel is not None:
                target = self._artikel["nummer" if klasse == "S_ART_TTL" else "opschrift"]
            self._spans.append(_Frame("cap", vorige=self._actief))
            if target is not None:
                self._actief = target
            return
        if klasse in _BLOKKEN:
            if self._blokken:
                self._flush(self._blokken[-1])
            blok = _Blok(klasse)
            self._blokken.append(blok)
            self._spans.append(_Frame("block", blok, vorige=self._actief))
            self._actief = blok.body
            return
        m = re.fullmatch(r"S_(ALN|LIT|PCT|PAR)_(TTL|BDY)", klasse)
        if m and self._blokken:
            blok = self._blokken[-1]
            target = blok.prefix if m.group(2) == "TTL" else blok.body
            self._spans.append(_Frame("cap", vorige=self._actief))
            self._actief = target
            return
        self._spans.append(None)

    def _bijdrage(self, data: str) -> None:
        if self._actief is not None:
            if self._blokken and self._blokken[-1].emitted:
                return
            self._actief.append(data)

    def handle_data(self, data):
        if self._skip:
            return
        if self._in_title:
            self._title.append(data)
            return
        self._bijdrage(data)

    def _commit_kop(self, info: dict) -> None:
        if info["committed"]:
            return
        info["committed"] = True
        ttl = _kopnorm("".join(info["ttl"]))
        den = _kopnorm("".join(info["den"]))
        kop = " · ".join(x for x in (ttl, den) if x)
        if not kop:
            return
        rang = info["rang"]
        self._koppen = {n: k for n, k in self._koppen.items() if n < rang}
        self._koppen[rang] = kop

    def _pad(self) -> str | None:
        return " › ".join(self._koppen[n] for n in sorted(self._koppen)) or None

    def _flush(self, blok: _Blok) -> None:
        if blok.emitted:
            return
        blok.emitted = True
        if self._artikel is None:
            return
        pre = _norm("".join(blok.prefix))
        body = _norm("".join(blok.body))
        if blok.soort == "S_PAR":
            tekst = body
        else:
            tekst = f"{pre} {body}".strip() if pre and body else (pre or body)
        if tekst:
            self._artikel["paragrafen"].append((blok.soort, tekst))

    def _sluit_artikel(self, data: dict) -> None:
        if data.get("gesloten"):
            return
        data["gesloten"] = True
        while self._blokken:
            self._flush(self._blokken.pop())
        nummer = _nummer("".join(data["nummer"]))
        opschrift = _norm("".join(data["opschrift"])) or None
        paragrafen: list[tuple[str, str]] = data["paragrafen"]
        if opschrift is None and self.cod_civil:
            eerste = next((i for i, (soort, _) in enumerate(paragrafen) if soort == "S_PAR"), None)
            if eerste is not None:
                kandidaat = paragrafen[eerste][1]
                if len(kandidaat) < 150 and not kandidaat.endswith((".", ":")):
                    opschrift = kandidaat
                    del paragrafen[eerste]
        tekst = "\n\n".join(t for _, t in paragrafen)
        if nummer:
            self.artikelen.append(Artikel(nummer=nummer, tekst=tekst, opschrift=opschrift, pad=data["pad"]))
        if self._artikel is data:
            self._artikel = None
            self._blokken = []

    def rond_af(self) -> None:
        while self._blokken:
            self._flush(self._blokken.pop())
        if self._artikel is not None:
            self._sluit_artikel(self._artikel)


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    h = data.decode("utf-8", "replace") if isinstance(data, bytes) else str(data)
    ruw = data if isinstance(data, bytes) else h.encode("utf-8")
    tm = re.search(r"<title\b[^>]*>(.*?)</title>", h, re.I | re.S)
    titel_html = re.sub(r"<[^>]+>", "", tm.group(1)) if tm else ""
    p = _Portal(cod_civil=_is_cod_civil(wet_id, titel, titel_html))
    p.feed(h)
    p.close()
    p.rond_af()
    titel_uit = titel if titel is not None else _titel_uit_html("".join(p._title) or titel_html, wet_id)
    return Geparseerd(wet_id=wet_id, titel=titel_uit, versie=_versie(h, titel_html),
                      bron_url=bron_url or WEB.format(id=wet_id), artikelen=p.artikelen,
                      ruw=ruw, ruw_extensie="html", stijl="Art")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = WEB.format(id=wet_id)
    with client(timeout=180.0) as c:
        c.get(START).raise_for_status()
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
