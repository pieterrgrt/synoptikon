"""Eén HTTP-client voor alle importers, beleefd tegenover de bronnen.

* Throttle per host: tussen twee verzoeken aan dezelfde host minstens `SYNOPTIKON_HTTP_TUSSENTIJD` seconden
  (standaard 1; per host hoger waar robots.txt om een `Crawl-delay` vraagt, zie `HOST_TUSSENTIJD`), over alle
  clients en threads heen. Een bulkimport met vier threads haalt dus nog steeds één document per seconde per host;
  parallel loont alleen over verschillende hosts.
* Opnieuw bij 429 en 5xx (`SYNOPTIKON_HTTP_POGINGEN`, standaard 4), met oplopende wachttijd; een `Retry-After` van de
  server gaat voor (tot vijf minuten; langer = opgeven).
* Conditional GET, alleen binnen `with conditioneel() as c:`: dan gaan `If-None-Match`/`If-Modified-Since` mee uit
  het bewaarde ETag/Last-Modified van die URL, en een 304 wordt de uitzondering `Ongewijzigd`. Nieuwe validators
  komen eerst in `c.gezien` en worden pas bewaard met `bevestig(c)`, als de tekst echt is opgeslagen; anders zou een
  mislukte import de volgende keer voor ongewijzigd doorgaan. Opslag: `<datamap>/http_validators.json`.

Het werkt als transport onder httpx, zodat ook doorverwijzingen en `client.stream()` erdoor gaan.
"""
from __future__ import annotations

import json
import logging
import os
import random
import re
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx

UA = "Synoptikon/0.1 (persoonlijke rechtsvergelijkingsapp; httpx)"
# Wikimedia wil in de User-Agent een manier om de beheerder te bereiken, anders kan het zonder waarschuwing een 403
# geven (User-Agent-beleid; "bot" in de naam volgens dezelfde pagina). Het adres van de site is genoeg.
UA_WIKIMEDIA = "SynoptikonBot/0.1 (https://synoptikon.regoort.me) httpx"
_WIKIMEDIA = (".wikisource.org", ".wikipedia.org", ".wikimedia.org", ".wikidata.org")
_OPNIEUW = {429, 500, 502, 503, 504}
_MAX_WACHT = 300.0


# Een API-sleutel in de query (LeyChile: `secret=`) hoort niet in logs of in het validatorbestand.
_GEHEIM = re.compile(r"(?<=[?&]secret=)[^&\s\"']+")


def zonder_geheim(tekst: str) -> str:
    return _GEHEIM.sub("***", tekst)


class _Verberg(logging.Filter):
    """httpx logt op INFO elke volledige URL."""

    def filter(self, record: logging.LogRecord) -> bool:
        melding = record.getMessage()
        if _GEHEIM.search(melding):
            record.msg, record.args = zonder_geheim(melding), ()
        return True


logging.getLogger("httpx").addFilter(_Verberg())


class Ongewijzigd(Exception):
    """304: de bron is niet veranderd sinds de vorige keer (alleen binnen `conditioneel()`)."""


# Sommige bronnen vragen in robots.txt om een langere pauze (Crawl-delay): seconds per host.
HOST_TUSSENTIJD = {"treaties.un.org": 2.0, "data.bka.gv.at": 2.0, "ris.bka.gv.at": 2.0, "www.legislation.gov.uk": 5.0,
                   "www.irishstatutebook.ie": 5.0,
                   "www.parliament.gov.zm": 10.0, "data.gov.lt": 5.0, "get.data.gov.lt": 5.0, "www.donneesquebec.ca": 10.0, "www.flsenate.gov": 10.0, "www.palegis.us": 5.0, "iga.in.gov": 5.0, "legislature.vermont.gov": 30.0, "le.utah.gov": 10.0, "law.lis.virginia.gov": 10.0, "www.impo.com.uy": 10.0,
                   "matsne.gov.ge": 10.0,
                   "he.wikisource.org": 5.0, "zh.wikisource.org": 5.0, "manshurat.org": 10.0, "collections.concourt.org.za": 2.0,
                   "www.argentina.gob.ar": 10.0,
                   "legislation.sa.gov.au": 10.0, "www.legislation.sa.gov.au": 10.0,  # Crawl-delay 10 in robots.txt (01-01-2027, #517)
                   "zenodo.org": 10.0,  # Crawl-delay 10 in robots.txt (27-12-2026)
                   "kremlin.ru": 10.0,  # geen Crawl-delay, maar na een paar honderd snelle verzoeken een 403 (23-12-2026)
                   "data.capitol.hawaii.gov": 3.0,  # na ruim tweehonderd verzoeken met een seconde ertussen even onbereikbaar (24-12-2026)
                   "reg.pravno-informacioni-sistem.rs": 0.5,  # geen Crawl-delay; honderden verzoeken voor de rubriekenboom en ELI-paden (02-01-2027, #550)
                   "www.veritaszim.net": 10.0, "ncz.tj": 10.0, "fsmlaw.org": 30.0,
                   "api.prod.legislation.gov.au": 10.0}  # als www.legislation.gov.au; de API-host heeft zelf geen robots.txt


def _tussentijd(host: str = "") -> float:
    env = os.environ.get("SYNOPTIKON_HTTP_TUSSENTIJD")
    if env:
        return float(env)
    return HOST_TUSSENTIJD.get(host, 1.0)


def _pogingen() -> int:
    return max(1, int(os.environ.get("SYNOPTIKON_HTTP_POGINGEN") or 4))


# --- throttle --------------------------------------------------------------------------

_slot = threading.Lock()
_volgende: dict[str, float] = {}  # host → vroegste tijdstip (monotonic) voor het volgende verzoek


def _wacht_op(host: str) -> None:
    """Reserveert een tijdvak voor deze host en slaapt tot het zover is (buiten het slot, zodat andere hosts doorgaan)."""
    with _slot:
        nu = time.monotonic()
        moment = max(nu, _volgende.get(host, 0.0))
        _volgende[host] = moment + _tussentijd(host)
    if moment > nu:
        time.sleep(moment - nu)


def _retry_after(r: httpx.Response) -> float | None:
    waarde = r.headers.get("retry-after")
    if not waarde:
        return None
    try:
        return max(0.0, float(waarde))
    except ValueError:
        pass
    try:
        return max(0.0, parsedate_to_datetime(waarde).timestamp() - time.time())
    except (TypeError, ValueError):
        return None


# --- validators (ETag / Last-Modified) -----------------------------------------------------

class Conditioneel:
    def __init__(self) -> None:
        self.gezien: dict[str, dict[str, str]] = {}


_actief: ContextVar[Conditioneel | None] = ContextVar("synoptikon_conditioneel", default=None)
_cache: dict[str, dict[str, str]] | None = None
_cache_slot = threading.Lock()
_vuil = False


def _cache_pad() -> Path:
    from ..config import settings
    return settings.data_dir / "http_validators.json"


def _validators() -> dict[str, dict[str, str]]:
    global _cache
    with _cache_slot:
        if _cache is None:
            try:
                _cache = json.loads(_cache_pad().read_text())
            except (OSError, ValueError):
                _cache = {}
        return _cache


@contextmanager
def conditioneel():
    c = Conditioneel()
    token = _actief.set(c)
    try:
        yield c
    finally:
        _actief.reset(token)


def bevestig(c: Conditioneel) -> None:
    """De validators van een geslaagde import onthouden (in het geheugen; `bewaar()` schrijft ze weg)."""
    global _vuil
    if not c.gezien:
        return
    v = _validators()
    with _cache_slot:
        v.update(c.gezien)
        _vuil = True


def vergeet(url: str) -> None:
    global _vuil
    v = _validators()
    with _cache_slot:
        if v.pop(url, None) is not None:
            _vuil = True


def bewaar() -> None:
    global _vuil
    if not _vuil or _cache is None:
        return
    pad = _cache_pad()
    with _cache_slot:
        tijdelijk = pad.with_suffix(".tmp")
        tijdelijk.write_text(json.dumps(_cache, separators=(",", ":")))
        tijdelijk.replace(pad)
        _vuil = False


# --- transport -------------------------------------------------------------------------

class Beleefd(httpx.BaseTransport):
    def __init__(self, onder: httpx.BaseTransport) -> None:
        self.onder = onder

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        cond = _actief.get() if request.method == "GET" else None
        url = zonder_geheim(str(request.url))
        if request.url.host.endswith(_WIKIMEDIA):
            request.headers["User-Agent"] = UA_WIKIMEDIA
        if cond is not None:
            bekend = _validators().get(url) or {}
            if bekend.get("etag"):
                request.headers["If-None-Match"] = bekend["etag"]
            if bekend.get("last_modified"):
                request.headers["If-Modified-Since"] = bekend["last_modified"]
        pogingen = _pogingen()
        for poging in range(pogingen):
            _wacht_op(request.url.host)
            try:
                r = self.onder.handle_request(request)
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.RemoteProtocolError):
                if poging == pogingen - 1:
                    raise
                time.sleep(min(_MAX_WACHT, 2 ** poging * 5 + random.random()))
                continue
            if r.status_code in _OPNIEUW and poging < pogingen - 1:
                wacht = _retry_after(r)
                if wacht is None:
                    wacht = 2 ** poging * 5 + random.random()
                if wacht > _MAX_WACHT:
                    return r
                r.close()
                time.sleep(wacht)
                continue
            if cond is not None:
                if r.status_code == 304:
                    r.close()
                    raise Ongewijzigd(url)
                if r.status_code == 200:
                    v = {k: r.headers[h] for k, h in (("etag", "etag"), ("last_modified", "last-modified")) if r.headers.get(h)}
                    if v:
                        cond.gezien[url] = v
            return r
        raise AssertionError("onbereikbaar")

    def close(self) -> None:
        self.onder.close()


def client(**kw) -> httpx.Client:
    kw.setdefault("timeout", 60.0)
    kw.setdefault("follow_redirects", True)
    kw.setdefault("headers", {"User-Agent": UA})
    kw["transport"] = Beleefd(kw.pop("transport", None) or httpx.HTTPTransport(retries=0))
    return httpx.Client(**kw)
