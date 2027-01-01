"""FastAPI-applicatie: templates, authenticatie en routers."""
from __future__ import annotations

import threading
from http import HTTPStatus
from urllib.parse import quote
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from . import __version__, i18n, md, verborgen
from .auth import COOKIE, DEMO_DICHT, DEMO_POST, huidig_profiel, is_demo, is_ingelogd, maak_sessie_token, profiel_uit_sso
from .config import settings
from .db import init_db
from .models import RECHTSFAMILIES, RELATIE_TYPES
from .routes import auth as auth_routes
from .routes import delen_vergelijking, artikelen, eigen_wetten, begrippen, bewaard, bronnen, contact, eu, gedeeld, geschiedenis, invoer, klausur, leessets, leren, markeringen as markeringen_routes, openbaar, opzoeken, profielen, stelsels, vertalingen, vragen, wachtlijst, wetteksten, wunderkammer
from .routes import uitspraken as uitspraken_routes
from .services import gegevensbronnen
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
templates.env.filters["md_wet"] = md.render_wet
templates.env.filters["md_bron"] = md.render_bron
templates.env.filters["markeer"] = markeringen.markeer_html
templates.env.globals["verweesd"] = markeringen.verweesd
templates.env.globals["RELATIE_TYPES"] = RELATIE_TYPES
templates.env.globals["versie"] = __version__
templates.env.globals["ui_lang"] = settings.ui_lang
templates.env.globals["auth_mode"] = settings.auth_mode
templates.env.globals["publieke_url"] = settings.publieke_url  # het deelbeeld wil een volledig adres
templates.env.globals["artikel_ref"] = ref_uit_bron
templates.env.globals["vlag"] = vlag
templates.env.globals["sc"] = stelsel_code
templates.env.globals["wetnaam"] = wetnaam
templates.env.globals["wetref"] = wetboek.ref
templates.env.globals["wet_titel"] = wetboek.toon_titel
templates.env.globals["wet_afk"] = wetboek.toon_afkorting
templates.env.globals["peil"] = wetboek.peil
templates.env.globals["FEDLEX_VOORBEHOUD"] = wetboek.FEDLEX_VOORBEHOUD
templates.env.globals["vermeldingen"] = wetboek.vermeldingen
templates.env.globals["tweede_bron"] = gegevensbronnen.is_tweede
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
        _warm_tellingen()
    except Exception:  # alleen een versnelling; de pagina's rekenen het anders zelf uit
        pass


def _warm_tellingen() -> None:
    """De tellingen van de voorpagina en `/stelsels` voor beide varianten (alles, en zonder de verborgen stelsels), na
    elkaar, zodat geen bezoeker op de eerste berekening wacht."""
    from .db import session_factory
    from .services import bibliotheek, doorsnede, stelselkeuze

    for codes in dict.fromkeys(((), verborgen.voor_anderen())):
        with verborgen.als(codes), session_factory()() as db:
            stelselkeuze.aantallen(db)
            bibliotheek.overzicht(db)
            doorsnede.huizen(db)


app = FastAPI(title="Synoptikon", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=str(HIER / "static")), name="static")

# Pictogrammen ook zonder login: startpagina's, dashboards en telefoons halen
# ze op vaste paden op, zonder sessiecookie.
# /api/wk/ heeft een eigen token (routes/wunderkammer.py) in plaats van de sessiecookie.
_OPEN_PADEN = ("/login", "/aanmelden", "/wachtlijst", "/demo", "/contact", "/impressum", "/datenschutz", "/licenties", "/delen/", "/static/", "/gezond", "/favicon.ico", "/apple-touch-icon", "/api/wk/", "/taal")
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


def _foutpagina(request: Request, status: int, uitleg: str | None = None) -> Response | None:
    """De foutpagina voor wie een pagina opent. None voor een script (fetch, htmx, /api/): dat houdt zijn JSON."""
    if ("text/html" not in request.headers.get("accept", "") or request.headers.get("hx-request")
            or request.url.path.startswith("/api/")):
        return None
    _ = i18n._
    if status == 404:
        titel, standaard = _("Deze pagina bestaat niet"), _("Het adres klopt niet, of de pagina is verwijderd.")
    elif status in (401, 403):
        titel, standaard = _("Dit mag niet met dit profiel"), _("Voor deze pagina of actie heb je andere rechten nodig.")
    elif status >= 500:
        titel, standaard = _("Er ging iets mis"), _("De fout ligt bij Synoptikon. Probeer het over een minuut opnieuw.")
    else:
        titel, standaard = _("Dit lukte niet"), _("Ga terug en controleer wat je hebt ingevuld.")
    return templates.TemplateResponse(request, "fout.html", {
        "status": status, "titel": titel, "uitleg": uitleg or standaard,
        "zoeken": status == 404 and is_ingelogd(request)}, status_code=status)


def _geweigerd(request: Request, reden: str) -> Response:
    return _foutpagina(request, 403, reden) or PlainTextResponse(reden, status_code=403)


def _beveilig(response: Response) -> Response:
    # Bescheiden beveiligingskoppen; nginx mag ze overschrijven.
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; font-src 'self'",
    )
    return response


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
        # Zonder login (wachtlijst, gedeelde link) ook verborgen; /api/wk/ is de eigen koppeling van de beheerder.
        verborgen.zet(settings.auth_mode == "none" or pad.startswith("/api/wk/") or (profiel is not None and profiel.is_beheerder))
        # Juridische inhoud mag een andere taal hebben dan de interface (Profiel.rechtstaal).
        i18n.zet_rechtstaal(getattr(profiel, "rechtstaal", None))
        if ingelogd:
            wijzigingen.zet_auteur(profiel)  # wie gedeelde inhoud wijzigt, komt in de geschiedenis
        if ingelogd and is_demo(profiel) and (pad.startswith(DEMO_DICHT) if request.method in ("GET", "HEAD")
                                              else not pad.startswith(DEMO_POST)):
            response = _geweigerd(request, i18n._("In de demo kun je alleen lezen."))
        elif ingelogd and request.method not in ("GET", "HEAD") and not pad.startswith(_LEZER_POST) \
                and profiel is not None and not profiel.mag_bewerken:
            response = _geweigerd(request, i18n._("Dit profiel mag alleen lezen."))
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
        return _beveilig(response)


app.add_middleware(AuthMiddleware)


@app.exception_handler(HTTPException)
async def _http_fout(request: Request, fout: HTTPException):
    # De reden van een 404 is voor scripts ("Vraag niet gevonden", niet vertaald); een lege reden is de Engelse statustekst.
    eigen = fout.status_code != 404 and fout.detail != HTTPStatus(fout.status_code).phrase
    pagina = _foutpagina(request, fout.status_code, str(fout.detail) if eigen else None)
    if pagina is None:
        return await http_exception_handler(request, fout)
    pagina.headers.update(fout.headers or {})
    return pagina


@app.exception_handler(RequestValidationError)
async def _ongeldig(request: Request, fout: RequestValidationError):
    return _foutpagina(request, 422 if request.method != "GET" else 404) or await request_validation_exception_handler(request, fout)


@app.exception_handler(Exception)
async def _kapot(request: Request, _fout: Exception):
    # Draait buiten AuthMiddleware om, dus de taal en de koppen opnieuw zetten. Starlette geeft de fout daarna door aan het log.
    i18n.zet_taal(_taal_van(request))
    return _beveilig(_foutpagina(request, 500) or PlainTextResponse("Internal Server Error", status_code=500))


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


for router in (auth_routes.router, profielen.router, vragen.router, bewaard.router, bronnen.router, begrippen.router, stelsels.router, eigen_wetten.router, artikelen.router, opzoeken.router, invoer.router, wetteksten.router, eu.router, vertalingen.router, gedeeld.router, delen_vergelijking.router, geschiedenis.router, klausur.router, leessets.router, leren.router, markeringen_routes.router, wunderkammer.router, wachtlijst.router, contact.router, openbaar.router, uitspraken_routes.router):
    app.include_router(router)
