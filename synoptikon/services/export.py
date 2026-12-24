"""Export van een Vraag naar Markdown en PDF, en van begrippenparen naar JSON.

PDF gaat via WeasyPrint uit dezelfde HTML als de printweergave. WeasyPrint
wordt pas geïmporteerd bij gebruik; ontbreekt het, dan geeft de app een
nette foutmelding en blijft de rest werken.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

from ..i18n import _, vt
from ..models import Begrip, BegripRelatie, Bron, Vraag


def _bron_kop(b: Bron) -> str:
    kop = b.citeertitel
    from .helpers import extra_titel

    if extra_titel(b.citeertitel, b.titel):
        kop += f" — {b.titel}"
    return kop


def _bron_meta(b: Bron) -> str:
    delen = []
    if b.vindplaats:
        delen.append(f"{b.vindplaats_type or _('vindplaats')}: {b.vindplaats}")
    if b.geldig_van or b.geldig_tot:
        van = b.geldig_van.isoformat() if b.geldig_van else "…"
        tot = b.geldig_tot.isoformat() if b.geldig_tot else _("heden")
        delen.append(f"{_('geldig')} {van} – {tot}")
    delen.append(peil_bron(b))
    if b.url:
        delen.append(f"<{b.url}>")
    return "; ".join(d for d in delen if d)


def peil_bron(b: Bron) -> str:
    """Welke tekst een wetsbron toont: die van de gekoppelde import (met haar peildatum), anders de datum van invoer."""
    from .wetboek import peil, toon_datum

    if b.soort != "wet" or not b.tekst:
        return ""
    if b.wettekst_artikel is not None:
        return peil(b.wettekst_artikel.wettekst)
    return _("tekst ingevoerd of bijgewerkt op {datum}", datum=toon_datum(b.gewijzigd)) if b.gewijzigd else ""


def geexporteerd() -> str:
    from .wetboek import toon_datum

    return _("Geëxporteerd uit Synoptikon op {datum}.", datum=toon_datum(date.today()))


def vraag_naar_markdown(vraag: Vraag, stelsels: list[str] | None = None, vertaal_taal: str | None = "nl") -> str:
    regels: list[str] = [f"# {vt(vraag.titel)}", "", f"*{geexporteerd()}*", ""]
    meta = []
    if vraag.rechtsgebied:
        meta.append(f"**{_('Rechtsgebied')}:** {vt(vraag.rechtsgebied)}")
    if vraag.tag_list:
        meta.append(f"**{_('Tags')}:** " + ", ".join(vt(t) for t in vraag.tag_list))
    if meta:
        regels += ["  ".join(meta), ""]
    if vraag.omschrijving:
        regels += [vt(vraag.omschrijving).strip(), ""]

    for antwoord in vraag.antwoorden:
        if stelsels and antwoord.stelsel_code not in stelsels:
            continue
        regels += [f"## {vt(antwoord.stelsel.naam)}", ""]
        if antwoord.kern:
            regels += [f"> {vt(antwoord.kern)}", ""]
        if antwoord.bronnen:
            regels += [f"### {_('Bronnen')}", ""]
            for ab in antwoord.bronnen:
                b = ab.bron
                rol = f" *({vt(ab.rol)})*" if ab.rol else ""
                regels += [f"#### {_bron_kop(b)}{rol}", ""]
                m = _bron_meta(b)
                if m:
                    regels += [f"<small>{m}</small>", ""]
                if b.tekst:
                    regels += ["> " + b.tekst.strip().replace("\n", "\n> "), ""]
                if vertaal_taal and b.taal != vertaal_taal:
                    v = b.vertaling(vertaal_taal)
                    if v:
                        regels += [f"*{_('vertaling').capitalize()} ({'Claude, ' + _('niet geverifieerd') if v.herkomst == 'claude' else _(v.herkomst)}):* " + v.tekst.strip().replace("\n", " "), ""]
                if ab.notitie:
                    regels += [vt(ab.notitie).strip(), ""]
        if antwoord.analyse:
            regels += [f"### {_('Analyse')}", "", vt(antwoord.analyse).strip(), ""]

    begrippen = [vb.begrip for vb in vraag.begrippen]
    if begrippen:
        regels += [f"## {_('Begrippen')}", ""]
        for g in sorted(begrippen, key=lambda g: (g.stelsel.volgorde, g.term)):
            regels.append(f"- **{g.term}** ({g.stelsel_code})" + (f": {vt(g.definitie).strip()}" if g.definitie else ""))
            for r in g.relaties:
                ander = r.andere(g)
                regels.append(f"  - {r.type_label} → {ander.term} ({ander.stelsel_code})" + (f": {vt(r.toelichting)}" if r.toelichting else ""))
        regels.append("")

    if vraag.notities:
        regels += [f"## {_('Notities')}", ""]
        for n in vraag.notities:
            kop = n.aangemaakt.strftime("%Y-%m-%d") + (f" · {n.stelsel_code}" if n.stelsel_code else "")
            regels += [f"**{kop}** — {vt(n.tekst).strip()}", ""]

    if any(ab.bron.soort == "wet" for a in vraag.antwoorden if a.stelsel_code == "CH" and (not stelsels or "CH" in stelsels) for ab in a.bronnen):
        from .wetboek import FEDLEX_VOORBEHOUD

        regels += [f"*{_('Zwitserse wettekst (Fedlex):')} {FEDLEX_VOORBEHOUD}*", ""]
    from .wetboek import vermeldingen

    codes = [a.stelsel_code for a in vraag.antwoorden if (not stelsels or a.stelsel_code in stelsels) and any(ab.bron.soort == "wet" for ab in a.bronnen)]
    for v in vermeldingen(vraag, codes):
        regels += [f"*{v}*", ""]
    regels += ["---", f"*Synoptikon, {_('geëxporteerd')} {date.today().isoformat()}*", ""]
    return "\n".join(regels)


def html_naar_pdf(html: str, base_url: str) -> bytes:
    return html_naar_document(html, base_url).write_pdf()


def html_naar_document(html: str, base_url: str):
    """Het opgemaakte WeasyPrint-document; `len(document.pages)` zegt hoeveel pagina's het zijn."""
    try:
        from weasyprint import HTML  # type: ignore
    except ImportError as e:  # pragma: no cover - afhankelijk van systeembibliotheken
        raise RuntimeError(_("WeasyPrint is niet geïnstalleerd; gebruik de Markdown-export of print de pagina.")) from e
    return HTML(string=html, base_url=base_url).render()


# --- Wunderkammer ---------------------------------------------------------
#
# Formaat (versie 1), bewust eenvoudig en los van Wunderkammer-internals:
#
# {
#   "format": "synoptikon-begrippenparen",
#   "version": 1,
#   "exported": "2026-10-25T12:00:00Z",
#   "pairs": [
#     {
#       "id": "nl:levering|de:Übergabe",
#       "front": {"term": "levering", "system": "NL", "lang": "nl", "definition": "…", "reference": "art. 3:84, 3:90 BW"},
#       "back":  {"term": "Übergabe", "system": "DE", "lang": "de", "definition": "…", "reference": "§ 929 BGB"},
#       "relation": "deels",                       # equivalent | deels | faux_ami | geen
#       "relation_label": "deels overlappend",
#       "note": "…",                               # toelichting bij de relatie
#       "questions": ["eigendomsoverdracht-roerende-zaken"],
#       "tags": ["NL", "DE", "deels", "goederenrecht"]
#     }
#   ]
# }
#
# Een importer maakt per paar één kaart (front → back) of twee (ook omgekeerd);
# `id` is stabiel zolang termen en stelsels niet veranderen.


def _begrip_dict(g: Begrip) -> dict:
    return {
        "term": g.term,
        "system": g.stelsel_code,
        "lang": g.taal,
        "definition": (g.definitie or "").strip() or None,
        "reference": g.vindplaats,
    }


def begrippenparen_json(relaties: list[BegripRelatie]) -> str:
    pairs = []
    for r in relaties:
        vragen = sorted({vb.vraag.slug for vb in r.van.vragen} | {vb.vraag.slug for vb in r.naar.vragen})
        gebieden = sorted({vb.vraag.rechtsgebied for vb in [*r.van.vragen, *r.naar.vragen] if vb.vraag.rechtsgebied})
        pairs.append(
            {
                "id": f"{r.van.taal}:{r.van.term}|{r.naar.taal}:{r.naar.term}",
                "front": _begrip_dict(r.van),
                "back": _begrip_dict(r.naar),
                "relation": r.type,
                "relation_label": r.type_label,
                "note": (r.toelichting or "").strip() or None,
                "questions": vragen,
                "tags": sorted({r.van.stelsel_code, r.naar.stelsel_code, r.type, *gebieden}),
            }
        )
    doc = {
        "format": "synoptikon-begrippenparen",
        "version": 1,
        "exported": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "pairs": pairs,
    }
    return json.dumps(doc, ensure_ascii=False, indent=2)
