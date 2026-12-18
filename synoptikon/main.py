"""FastAPI-applicatie: templates, authenticatie en routers."""
from __future__ import annotations

import threading
from urllib.parse import quote
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape
from starlette.middleware.base import BaseHTTPMiddleware

from . import __version__, i18n, md
from .auth import COOKIE, DEMO_DICHT, DEMO_POST, huidig_profiel, is_demo, is_ingelogd, maak_sessie_token, profiel_uit_sso
from .config import settings
from .db import init_db
from .models import RECHTSFAMILIES, RELATIE_TYPES
from .routes import auth as auth_routes
from .routes import artikelen, begrippen, bewaard, bronnen, eu, gedeeld, geschiedenis, invoer, klausur, leessets, leren, markeringen as markeringen_routes, openbaar, opzoeken, profielen, stelsels, vertalingen, vragen, wachtlijst, wetteksten, wunderkammer
from .routes import uitspraken as uitspraken_routes
from .services import citeren, export, markeringen, partijen, stelselkeuze, wetboek, wijzigingen
from .services.artikelen import ref_uit_bron, wetnaam
from .services.helpers import extra_titel, per_familie

HIER = Path(__file__).parent

# Vlaggen staan als SVG in static/vlaggen/<code>.svg; een stelsel zonder vlag krijgt alleen zijn code.
VLAGGEN = {p.stem.upper() for p in (HIER / "static" / "vlaggen").glob("*.svg")}


def vlag(code: str | None) -> Markup:
    if not code or code.upper() not in VLAGGEN:
        return Markup("")
    return Markup('<img class="vlag vlag-{0}" src="/static/vlaggen/{0}.svg" alt="" aria-hidden="true">').format(code.lower())


def stelsel_code(code: str | None) -> Markup:
    """Vlag plus code, zoals in lijsten en badges."""
    return vlag(code) + Markup('<span class="stelsel-code">{}</span>').format(escape(code or ""))


templates = Jinja2Templates(directory=str(HIER / "templates"))
templates.env.filters["md"] = md.render
templates.env.filters["md_inline"] = md.render_inline
templates.env.filters["platte_tekst"] = md.platte_tekst
templates.env.filters["md_lid"] = md.render_lid
templates.env.filters["markeer"] = markeringen.markeer_html
templates.env.globals["verweesd"] = markeringen.verweesd
templates.env.globals["RELATIE_TYPES"] = RELATIE_TYPES
templates.env.globals["versie"] = __version__
templates.env.globals["ui_lang"] = settings.ui_lang
templates.env.globals["auth_mode"] = settings.auth_mode
templates.env.globals["artikel_ref"] = ref_uit_bron
templates.env.globals["vlag"] = vlag
templates.env.globals["sc"] = stelsel_code
templates.env.globals["wetnaam"] = wetnaam
templates.env.globals["wetref"] = wetboek.ref
templates.env.globals["wet_titel"] = wetboek.toon_titel
templates.env.globals["wet_afk"] = wetboek.toon_afkorting
templates.env.globals["peil"] = wetboek.peil
templates.env.globals["partijregels"] = partijen.regels
templates.env.globals["extra_titel"] = extra_titel
templates.env.globals["citaat_bron"] = citeren.bron
templates.env.globals["peil_bron"] = export.peil_bron
templates.env.globals["geexporteerd"] = export.geexporteerd
templates.env.globals["toon_datum"] = wetboek.toon_datum
templates.env.globals["RECHTSFAMILIES"] = RECHTSFAMILIES
templates.env.globals["per_familie"] = per_familie
templates.env.globals["per_regio"] = stelselkeuze.per_regio
templates.env.globals["splits_stelsels"] = stelselkeuze.splits
# Versie van css/js voor de cache: nginx bewaart /static/ zeven dagen als immutable.
templates.env.globals["sv"] = str(max(int(f.stat().st_mtime) for d in ("css", "js") for f in (HIER / "static" / d).iterdir()))
templates.env.globals["_"] = i18n._
templates.env.globals["n_"] = i18n.n_
templates.env.globals["vt"] = i18n.vt
templates.env.globals["TALEN"] = i18n.TALEN
templates.env.globals["huidige_taal"] = i18n.taal
templates.env.globals["rechtstaal"] = i18n.rechtstaal
templates.env.globals["toont_origineel"] = i18n.toont_origineel


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    global _gewarmd
    if not _gewarmd:
        _gewarmd = True
        threading.Thread(target=_warm, daemon=True).start()
    yield


_gewarmd = False


def _warm() -> None:
    """Plaatsing van de artikelen in de systematiek alvast berekenen (enkele seconden per groot stelsel); één keer per proces."""
    from .db import session_factory
    from .models import Stelsel

    try:
        from .services import zoeken
        from .services.artikelen import herken, laad_wetnamen
        # De templates vertalen (een seconde of meer voor opzoeken.html op een drukke server) en de patronen van
        # de wetnamen opbouwen, anders betaalt de eerste aanvraag daarvoor.
        for t in sorted((HIER / "templates").glob("*.html")):
            templates.env.get_template(t.name)
        with session_factory()() as db:
            laad_wetnamen(db)
            herken("Art. 1 GG")
            zoeken.reeksen(db)  # welke artikelen bij welke wet horen, voor de eerste zoekopdracht
            for s in db.query(Stelsel).all():
                wetboek.plaatsing(db, s.code)
    except Exception:  # alleen een versnelling; de pagina's rekenen het anders zelf uit
        pass


app = FastAPI(title="Synoptikon", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=str(HIER / "static")), name="static")

# Pictogrammen ook zonder login: startpagina's, dashboards en telefoons halen
# ze op vaste paden op, zonder sessiecookie.
# /api/wk/ heeft een eigen token (routes/wunderkammer.py) in plaats van de sessiecookie.
_OPEN_PADEN = ("/login", "/aanmelden", "/wachtlijst", "/demo", "/impressum", "/datenschutz", "/licenties", "/static/", "/gezond", "/favicon.ico", "/apple-touch-icon", "/api/wk/", "/taal")
# Wat een lezer mag posten: zijn eigen spullen. Profiel, taal, leerlijsten (ook delen, liken, reageren, overnemen),
# markeringen, Klausuren en opzoekingen, en uitloggen. Gedeelde inhoud (vragen, begrippen, bronnen, stelsels, thema's)
# blijft voor een redacteur. Waar een eigen actie gedeelde inhoud raakt, kijkt de route zelf naar de rol: een
# voorbeeldcasus (routes/klausur.py) en de Bron achter een opzoeking (routes/opzoeken.py). Het CSS-blok `.alleen-lezen`
# (static/css/app.css) toont dezelfde formulieren.
_LEZER_POST = ("/logout", "/profiel/", "/taal", "/leren", "/gedeeld/", "/markeringen", "/klausur/", "/opzoeken/")


def _taal_van(request: Request) -> str:
    """Profiel → cookie → Accept-Language."""
    p = getattr(request.state, "profiel", None)
    if p is not None and p.taal in i18n.TALEN and not is_demo(p):  # de demo volgt de bezoeker, niet het profiel
        return p.taal
    cookie = request.cookies.get("taal")
    if cookie in i18n.TALEN:
        return cookie
    return i18n.kies_taal(request.headers.get("accept-language"))


def _eerst_welkom(request: Request, profiel) -> bool:
    """Een profiel zonder eigen stelselkeuze krijgt bij de eerste pagina die de browser opent de stap /welkom. Alleen
    bij het openen van een pagina (Accept: text/html), niet bij fragmenten, JSON of formulieren."""
    return (profiel is not None and profiel.stelsels is None and request.method == "GET"
            and "text/html" in request.headers.get("accept", "") and not request.headers.get("hx-request")
            and not request.url.path.startswith(("/welkom", "/profiel", "/logout", "/api/", "/taal", "/beheer")))


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        pad = request.url.path
        open_pad = pad.startswith(_OPEN_PADEN)
        ingelogd = not open_pad and is_ingelogd(request)
        via_sso = None
        if not open_pad and not ingelogd:
            via_sso = profiel_uit_sso(request)  # elders op het domein ingelogd (Wunderkammer)
            ingelogd = via_sso is not None
        if open_pad and not pad.startswith(("/static/", "/api/wk/")):
            huidig_profiel(request)  # voor de taal op /login en /taal
        i18n.zet_taal(_taal_van(request), origineel=request.cookies.get("inhoud") == "origineel")
        profiel = getattr(request.state, "profiel", None)
        # Juridische inhoud mag een andere taal hebben dan de interface (Profiel.rechtstaal).
        i18n.zet_rechtstaal(getattr(profiel, "rechtstaal", None))
        if ingelogd:
            wijzigingen.zet_auteur(profiel)  # wie gedeelde inhoud wijzigt, komt in de geschiedenis
        if ingelogd and is_demo(profiel) and (pad.startswith(DEMO_DICHT) if request.method in ("GET", "HEAD")
                                              else not pad.startswith(DEMO_POST)):
            response = PlainTextResponse(i18n._("In de demo kun je alleen lezen."), status_code=403)
        elif ingelogd and request.method not in ("GET", "HEAD") and not pad.startswith(_LEZER_POST) \
                and profiel is not None and not profiel.mag_bewerken:
            response = PlainTextResponse(i18n._("Dit profiel mag alleen lezen."), status_code=403)
        elif ingelogd and _eerst_welkom(request, profiel):
            volgende = pad + (f"?{request.url.query}" if request.url.query else "")
            response = RedirectResponse(f"/welkom?volgende={quote(volgende)}", status_code=303)
        elif open_pad or ingelogd:
            response = await call_next(request)
        elif pad == "/" and not request.url.query:
            response = RedirectResponse("/wachtlijst", status_code=303)  # wie nog geen account heeft
        else:
            volgende = pad + (f"?{request.url.query}" if request.url.query else "")
            response = RedirectResponse(f"/login?volgende={volgende}", status_code=303)
        if via_sso is not None:
            response.set_cookie(COOKIE, maak_sessie_token(via_sso), max_age=settings.session_days * 86400, httponly=True,
                                secure=settings.cookie_secure, samesite="lax", path="/")
        # Bescheiden beveiligingskoppen; nginx mag ze overschrijven.
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; font-src 'self'",
        )
        return response


app.add_middleware(AuthMiddleware)


@app.get("/gezond")
def gezond():
    return {"status": "ok", "versie": __version__}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(HIER / "static" / "favicon.ico")


@app.get("/apple-touch-icon.png", include_in_schema=False)
@app.get("/apple-touch-icon-precomposed.png", include_in_schema=False)
def apple_touch_icon():
    return FileResponse(HIER / "static" / "apple-touch-icon.png")


for router in (auth_routes.router, profielen.router, vragen.router, bewaard.router, bronnen.router, begrippen.router, stelsels.router, artikelen.router, opzoeken.router, invoer.router, wetteksten.router, eu.router, vertalingen.router, gedeeld.router, geschiedenis.router, klausur.router, leessets.router, leren.router, markeringen_routes.router, wunderkammer.router, wachtlijst.router, openbaar.router, uitspraken_routes.router):
    app.include_router(router)
