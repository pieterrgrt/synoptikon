from __future__ import annotations

from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_session
from ..i18n import _, vt
from ..models import Antwoord, AntwoordBron, Begrip, Bron, Concordantie, Notitie, Stelsel, Vraag, VraagBegrip
from ..auth import huidig_profiel, mag_bewerken
from ..services import bibliotheek, claude, vergelijking_delen, doorsnede, export, gelezen, onderzoek, synopsisblad, wijzigingen
from ..services.helpers import actieve_stelsels, leeg_naar_none, unieke_slug
from ..services.stelselkeuze import ook_uit, stelselkeuze
from . import render

router = APIRouter()


def _laad_vraag(db: Session, slug: str) -> Vraag:
    vraag = db.scalar(
        select(Vraag)
        .where(Vraag.slug == slug)
        .options(
            selectinload(Vraag.antwoorden).selectinload(Antwoord.bronnen).selectinload(AntwoordBron.bron).selectinload(Bron.vertalingen),
            selectinload(Vraag.antwoorden).selectinload(Antwoord.bronnen).selectinload(AntwoordBron.bron).selectinload(Bron.systematiek),
            selectinload(Vraag.antwoorden).selectinload(Antwoord.stelsel),
            selectinload(Vraag.begrippen).selectinload(VraagBegrip.begrip).selectinload(Begrip.relaties_uit),
            selectinload(Vraag.begrippen).selectinload(VraagBegrip.begrip).selectinload(Begrip.relaties_in),
            selectinload(Vraag.notities),
        )
    )
    if vraag is None:
        raise HTTPException(404, "Vraag niet gevonden")
    return vraag


def _concordanties_voor(db: Session, vraag: Vraag) -> list[Concordantie]:
    """Concordanties waarvan oud of nieuw nummer in een citeertitel van de vraag voorkomt."""
    alle = db.scalars(select(Concordantie)).all()
    citeertitels = {ab.bron.citeertitel for a in vraag.antwoorden for ab in a.bronnen}
    treffers = []
    for c in alle:
        for ct in citeertitels:
            if (c.nieuw and c.nieuw in ct and c.wet in ct) or (c.oud in ct and c.wet in ct):
                treffers.append(c)
                break
    return treffers


@router.get("/")
def index(request: Request, db: Session = Depends(get_session)):
    vragen = db.scalars(select(Vraag).order_by(Vraag.gewijzigd.desc()).options(selectinload(Vraag.antwoorden))).all()
    gebieden: dict[str, list[Vraag]] = {}
    for v in vragen:
        gebieden.setdefault(v.rechtsgebied or "Overig", []).append(v)
    p = huidig_profiel(request)
    return render(request, "index.html", gebieden=gebieden, aantal=len(vragen),
                  gelezen=gelezen.laatste(db, p.id) if p is not None else [],
                  bib=bibliotheek.overzicht(db), bol=bibliotheek.bol_aanwezig(),
                  huizen=doorsnede.huizen(db))


@router.get("/vragen/nieuw")
def vraag_nieuw(request: Request, db: Session = Depends(get_session)):
    if not mag_bewerken(request):  # een lezer maakt geen vragen: niet eerst een formulier laten invullen
        raise HTTPException(403, _("Dit profiel mag alleen lezen."))
    return render(request, "vraag_form.html", vraag=None, stelsels=actieve_stelsels(db), claude_aan=claude.beschikbaar(),
                  standaard_stelsels=_standaard(db, request))


@router.post("/vragen/nieuw")
def vraag_maak(
    request: Request,
    titel: str = Form(...),
    omschrijving: str = Form(""),
    rechtsgebied: str = Form(""),
    tags: str = Form(""),
    laat_onderzoeken: str = Form(""),
    stelsel: list[str] = Form([]),
    db: Session = Depends(get_session),
):
    vraag = Vraag(
        titel=titel.strip(),
        slug=unieke_slug(db, titel),
        omschrijving=leeg_naar_none(omschrijving),
        rechtsgebied=leeg_naar_none(rechtsgebied),
        tags=leeg_naar_none(tags),
    )
    for st in actieve_stelsels(db):
        vraag.antwoorden.append(Antwoord(stelsel_code=st.code))
    db.add(vraag)
    db.flush()
    if laat_onderzoeken == "1" and claude.beschikbaar():
        actief = {s.code for s in actieve_stelsels(db)}
        codes = [c for c in stelsel if c in actief] or _standaard(db, request)
        onderzoek.start(db, vraag, codes)
        return RedirectResponse(f"/vragen/{vraag.slug}#onderzoek", status_code=303)
    return RedirectResponse(f"/vragen/{vraag.slug}", status_code=303)


STANDAARD = ("NL", "DE", "FR", "EU")


def _standaard(db: Session, request: Request) -> list[str]:
    """Voorgevinkt bij Claudes onderzoek: NL, DE, FR en EU voor zover het mijn stelsels zijn, anders de eerste vier."""
    mijn = stelselkeuze(db, request).codes
    return [c for c in STANDAARD if c in mijn] or mijn[:4]


def _onderzoek_context(db: Session, vraag: Vraag, request: Request) -> dict:
    gevuld = [a.stelsel_code for a in vraag.antwoorden if a.analyse and not a.analyse.startswith(onderzoek.MARKERING)]
    return dict(ok=onderzoek.laatste(db, vraag), claude_aan=claude.beschikbaar(), standaard_stelsels=_standaard(db, request), vraag_gevuld=gevuld)


@router.post("/vragen/{slug}/onderzoek")
async def onderzoek_start(request: Request, slug: str, db: Session = Depends(get_session)):
    form = await request.form()
    vraag = _laad_vraag(db, slug)
    if not claude.beschikbaar():
        raise HTTPException(503, _("Claude staat uit: er is geen API-sleutel ingesteld."))
    lopend = onderzoek.laatste(db, vraag)
    if lopend is None or lopend.status not in ("wacht", "bezig"):
        actief = {s.code for s in actieve_stelsels(db)}
        codes = [str(c) for c in form.getlist("stelsel") if str(c) in actief] or _standaard(db, request)
        onderzoek.start(db, vraag, codes, str(form.get("opdracht") or ""))
    return RedirectResponse(f"/vragen/{vraag.slug}#onderzoek", status_code=303)


@router.get("/vragen/{slug}/onderzoek")
def onderzoek_stand(request: Request, slug: str, db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    return render(request, "_onderzoek.html", vraag=vraag, stelsels=actieve_stelsels(db), **_onderzoek_context(db, vraag, request))


@router.get("/vragen/{slug}")
def synopse(request: Request, slug: str, vertaling: str | None = None, db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    profiel = huidig_profiel(request)
    # Kolommen: mijn stelsels, de stelsels waar deze vraag al iets heeft, en wat via 'meer stelsels…' (?ook=) erbij kwam.
    gevuld = [a.stelsel_code for a in vraag.antwoorden if a.kern or a.analyse or a.bronnen]
    ook = ook_uit(request)
    keuze = stelselkeuze(db, request, [*gevuld, *ook])
    # Stelsels met inhoud eerst; een lege kolom staat standaard uit (aan te zetten in de kolombalk), behalve wat via
    # ?ook= gevraagd is. Zonder enige inhoud blijft alles aan: dan is de synopse een invulformulier.
    vol = set(gevuld) | set(ook)
    stelsels = sorted(keuze.eigen, key=lambda s: s.code not in vol)
    leeg_uit = {s.code for s in stelsels if s.code not in vol} if vol else set()
    # Alle bronnen, voor het koppelformulier; gegroepeerd per stelsel.
    alle_bronnen = db.scalars(select(Bron).order_by(Bron.stelsel_code, Bron.soort, Bron.citeertitel)).all()
    gekoppeld = {ab.bron_id for a in vraag.antwoorden for ab in a.bronnen}
    alle_begrippen = db.scalars(select(Begrip).order_by(Begrip.stelsel_code, Begrip.term)).all()
    gekoppelde_begrippen = {vb.begrip_id for vb in vraag.begrippen}
    # Begrippen in de synopsis: per gekoppeld begrip de tegenhangers uit de andere stelsels (synopse.js).
    begrippen_synopsis = []
    for vb in sorted(vraag.begrippen, key=lambda vb: (vb.begrip.stelsel_code, vb.begrip.term)):
        g = vb.begrip
        tegen = []
        for r in g.relaties:
            ander = r.andere(g)
            tegen.append({
                "id": ander.id,
                "stelsel": ander.stelsel_code,
                "term": ander.term,
                "taal": ander.taal,
                "type": r.type,
                "label": r.type_label,
                "toelichting": vt(r.toelichting) or "",
            })
        begrippen_synopsis.append({
            "id": g.id,
            "stelsel": g.stelsel_code,
            "term": g.term,
            "taal": g.taal,
            "tegen": tegen,
        })
    return render(
        request,
        "synopse.html",
        vraag=vraag,
        stelsels=stelsels,
        leeg_uit=leeg_uit,
        overige_stelsels=keuze.overig,
        alle_stelsels=keuze.alle,
        ook=ook,
        vertaal_taal=vertaling,
        delen_aan=vergelijking_delen.aan() and (profiel is None or profiel.mag_bewerken),
        alle_bronnen=[b for b in alle_bronnen if b.id not in gekoppeld],
        alle_begrippen=[g for g in alle_begrippen if g.id not in gekoppelde_begrippen],
        begrippen_synopsis=begrippen_synopsis,
        concordanties=_concordanties_voor(db, vraag),
        # wie wat het laatst wijzigde (services/wijzigingen.py)
        laatst=wijzigingen.laatste(db, "antwoord", [a.id for a in vraag.antwoorden]),
        schrijvers=wijzigingen.eerste(db, "notitie", [n.id for n in vraag.notities]),
        vraag_w=wijzigingen.laatste(db, "vraag", [vraag.id]).get(vraag.id),
        **_onderzoek_context(db, vraag, request),
    )


@router.get("/vragen/{slug}/bewerken")
def vraag_bewerken(request: Request, slug: str, db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    return render(request, "vraag_form.html", vraag=vraag, stelsels=actieve_stelsels(db))


@router.post("/vragen/{slug}/bewerken")
def vraag_opslaan(
    request: Request,
    slug: str,
    titel: str = Form(...),
    omschrijving: str = Form(""),
    rechtsgebied: str = Form(""),
    tags: str = Form(""),
    db: Session = Depends(get_session),
):
    vraag = _laad_vraag(db, slug)
    vraag.titel = titel.strip()
    vraag.omschrijving = leeg_naar_none(omschrijving)
    vraag.rechtsgebied = leeg_naar_none(rechtsgebied)
    vraag.tags = leeg_naar_none(tags)
    # Zorg dat elk actief stelsel een (leeg) antwoord heeft.
    bestaand = {a.stelsel_code for a in vraag.antwoorden}
    for st in actieve_stelsels(db):
        if st.code not in bestaand:
            vraag.antwoorden.append(Antwoord(stelsel_code=st.code))
    return RedirectResponse(f"/vragen/{vraag.slug}", status_code=303)


@router.post("/vragen/{slug}/verwijderen")
def vraag_verwijderen(slug: str, db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    db.delete(vraag)
    return RedirectResponse("/", status_code=303)


@router.get("/vragen/{slug}/antwoord/{code}")
def antwoord_bewerken(request: Request, slug: str, code: str, db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    antwoord = vraag.antwoord_voor(code)
    if antwoord is None:
        stelsel = db.get(Stelsel, code)
        if stelsel is None:
            raise HTTPException(404)
        antwoord = Antwoord(vraag=vraag, stelsel_code=code)
        db.add(antwoord)
        db.flush()
    w = wijzigingen.laatste(db, "antwoord", [antwoord.id]).get(antwoord.id)
    return render(request, "antwoord_form.html", vraag=vraag, antwoord=antwoord, w=w)


@router.post("/vragen/{slug}/antwoord/{code}")
def antwoord_opslaan(
    slug: str,
    code: str,
    kern: str = Form(""),
    analyse: str = Form(""),
    db: Session = Depends(get_session),
):
    vraag = _laad_vraag(db, slug)
    antwoord = vraag.antwoord_voor(code)
    if antwoord is None:
        antwoord = Antwoord(vraag=vraag, stelsel_code=code)
        db.add(antwoord)
    antwoord.kern = leeg_naar_none(kern)
    antwoord.analyse = leeg_naar_none(analyse)
    return RedirectResponse(f"/vragen/{slug}#{code}", status_code=303)


@router.post("/vragen/{slug}/bron/koppel")
def bron_koppel(
    slug: str,
    bron_id: int = Form(...),
    rol: str = Form(""),
    notitie: str = Form(""),
    db: Session = Depends(get_session),
):
    vraag = _laad_vraag(db, slug)
    bron = db.get(Bron, bron_id)
    if bron is None:
        raise HTTPException(404, "Bron niet gevonden")
    antwoord = vraag.antwoord_voor(bron.stelsel_code)
    if antwoord is None:
        antwoord = Antwoord(vraag=vraag, stelsel_code=bron.stelsel_code)
        db.add(antwoord)
        db.flush()
    if not any(ab.bron_id == bron.id for ab in antwoord.bronnen):
        antwoord.bronnen.append(
            AntwoordBron(bron=bron, rol=leeg_naar_none(rol), notitie=leeg_naar_none(notitie), volgorde=len(antwoord.bronnen))
        )
    return RedirectResponse(f"/vragen/{slug}#{bron.stelsel_code}", status_code=303)


@router.post("/vragen/{slug}/bron/{ab_id}/bewerken")
def bron_koppeling_bewerken(
    slug: str,
    ab_id: int,
    rol: str = Form(""),
    notitie: str = Form(""),
    volgorde: int = Form(0),
    db: Session = Depends(get_session),
):
    ab = db.get(AntwoordBron, ab_id)
    if ab is None or ab.antwoord.vraag.slug != slug:
        raise HTTPException(404)
    ab.rol = leeg_naar_none(rol)
    ab.notitie = leeg_naar_none(notitie)
    ab.volgorde = volgorde
    return RedirectResponse(f"/vragen/{slug}#{ab.antwoord.stelsel_code}", status_code=303)


@router.post("/vragen/{slug}/bron/{ab_id}/ontkoppel")
def bron_ontkoppel(slug: str, ab_id: int, db: Session = Depends(get_session)):
    ab = db.get(AntwoordBron, ab_id)
    if ab is None or ab.antwoord.vraag.slug != slug:
        raise HTTPException(404)
    code = ab.antwoord.stelsel_code
    db.delete(ab)
    return RedirectResponse(f"/vragen/{slug}#{code}", status_code=303)


@router.post("/vragen/{slug}/begrip/koppel")
def begrip_koppel(slug: str, begrip_id: int = Form(...), db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    if db.get(Begrip, begrip_id) is None:
        raise HTTPException(404)
    if not any(vb.begrip_id == begrip_id for vb in vraag.begrippen):
        vraag.begrippen.append(VraagBegrip(begrip_id=begrip_id))
    return RedirectResponse(f"/vragen/{slug}#begrippen", status_code=303)


@router.post("/vragen/{slug}/begrip/{begrip_id}/ontkoppel")
def begrip_ontkoppel(slug: str, begrip_id: int, db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    for vb in list(vraag.begrippen):
        if vb.begrip_id == begrip_id:
            db.delete(vb)
    return RedirectResponse(f"/vragen/{slug}#begrippen", status_code=303)


@router.post("/vragen/{slug}/notitie")
def notitie_toevoegen(slug: str, tekst: str = Form(...), stelsel_code: str = Form(""), db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    vraag.notities.append(Notitie(tekst=tekst.strip(), stelsel_code=leeg_naar_none(stelsel_code)))
    return RedirectResponse(f"/vragen/{slug}#notities", status_code=303)


@router.post("/vragen/{slug}/notitie/{notitie_id}/verwijderen")
def notitie_verwijderen(slug: str, notitie_id: int, db: Session = Depends(get_session)):
    n = db.get(Notitie, notitie_id)
    if n is None or n.vraag.slug != slug:
        raise HTTPException(404)
    db.delete(n)
    return RedirectResponse(f"/vragen/{slug}#notities", status_code=303)


# --- export ---------------------------------------------------------------


@router.get("/vragen/{slug}/export.md")
def export_md(slug: str, vertaling: str | None = "nl", db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    inhoud = export.vraag_naar_markdown(vraag, vertaal_taal=vertaling)
    return PlainTextResponse(
        inhoud,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{vraag.slug}.md"'},
    )


@router.get("/vragen/{slug}/print")
def print_weergave(request: Request, slug: str, vertaling: str | None = "nl", db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    return render(request, "print.html", vraag=vraag, vertaal_taal=vertaling, concordanties=_concordanties_voor(db, vraag), pdf=False)


@router.get("/vragen/{slug}/export.pdf")
def export_pdf(request: Request, slug: str, vertaling: str | None = "nl", db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    from ..main import templates

    html = templates.get_template("print.html").render(
        request=request, vraag=vraag, vertaal_taal=vertaling, concordanties=_concordanties_voor(db, vraag), pdf=True
    )
    try:
        pdf = export.html_naar_pdf(html, base_url=str(request.base_url))
    except RuntimeError as e:
        raise HTTPException(501, str(e))
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{vraag.slug}.pdf"'})


def _synopsisblad(vraag: Vraag, stelsels: str, vertaling: str | None, pdf: bool, krap: float = 1) -> dict:
    codes = [c.strip().upper() for c in stelsels.split(",") if c.strip()]
    blad = synopsisblad.maak(vraag, codes, vertaling, krap)
    vraagdeel = urlencode({"stelsels": ",".join(a.stelsel_code for a in blad.antwoorden), "vertaling": vertaling or ""})
    return {"vraag": vraag, "blad": blad, "vertaal_taal": vertaling, "pdf": pdf,
            "pdf_url": f"/vragen/{vraag.slug}/synopsisblad.pdf?{vraagdeel}"}


@router.get("/vragen/{slug}/synopsisblad")
def synopsisblad_pagina(request: Request, slug: str, stelsels: str = "", vertaling: str | None = "nl", db: Session = Depends(get_session)):
    """Hooguit drie stelsels op één liggend A4; `stelsels=NL,DE,FR` kiest welke en in welke volgorde."""
    return render(request, "synopsisblad.html", **_synopsisblad(_laad_vraag(db, slug), stelsels, vertaling, False))


@router.get("/vragen/{slug}/synopsisblad.pdf")
def synopsisblad_pdf(request: Request, slug: str, stelsels: str = "", vertaling: str | None = "nl", db: Session = Depends(get_session)):
    vraag = _laad_vraag(db, slug)
    from ..main import templates

    sjabloon = templates.get_template("synopsisblad.html")
    try:
        for krap in (1, .6, 0):  # tot het op één blad past; 0 is overal één zin. Past ook dat niet, dan liever een tweede blad dan een halve zin
            html = sjabloon.render(request=request, **_synopsisblad(vraag, stelsels, vertaling, True, krap))
            document = export.html_naar_document(html, base_url=str(request.base_url))
            if len(document.pages) == 1:
                break
        pdf = document.write_pdf()
    except RuntimeError as e:
        raise HTTPException(501, str(e))
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{vraag.slug}-synopsisblad.pdf"'})
