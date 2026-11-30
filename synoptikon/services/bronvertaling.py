"""Een bron (wettekst, uitspraak) door Claude laten vertalen, op verzoek en per taal.

De vertaling komt in `Vertaling` met herkomst "claude": niet geverifieerd, en zo gemarkeerd tot iemand hem als eigen
vertaling opslaat. Een vertaling met een andere herkomst (eigen, officieel, literatuur) wordt nooit vervangen.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from ..i18n import TALEN, _
from ..models import Bron, Vertaling
from . import claude

HERKOMST = "claude"
MAX_TEKENS = 60000  # langer gaat niet in één antwoord; zulke bronnen zijn vrijwel altijd hele wetten of arresten

SYSTEEM = """Je vertaalt juridische bronteksten (wetsartikelen, uitspraken) voor een student die rechtsstelsels vergelijkt.

- Vertaal getrouw en volledig, zin voor zin; vat niet samen, laat niets weg en voeg niets toe.
- Behoud de opbouw: leden, nummering, opsommingen en Markdown zoals in de bron.
- Laat artikelnummers, afkortingen van wetten (BGB, BW, TFEU …), eigennamen en vindplaatsen staan zoals ze zijn.
- Een vakterm zonder precieze tegenhanger in de doeltaal vertaal je zo letterlijk als leesbaar is, met de oorspronkelijke
  term tussen haakjes de eerste keer dat hij voorkomt. Vervang geen begrip door het nabijgelegen begrip uit een ander
  stelsel.
- Geen toelichting, geen inleiding: alleen de vertaling."""

SCHEMA = {
    "type": "object",
    "properties": {"vertaling": {"type": "string", "description": "De vertaalde tekst, in Markdown zoals de bron."}},
    "required": ["vertaling"],
    "additionalProperties": False,
}


class KanNiet(ValueError):
    pass


def vertaal(db: Session, bron: Bron, taal: str, profiel_id: int | None) -> Vertaling:
    """Vertaal `bron.tekst` in `taal` en sla het op. → de vertaling. `KanNiet` of `claude.ClaudeFout` bij een probleem."""
    if taal not in TALEN or taal == bron.taal:
        raise KanNiet(_("Kies een andere taal dan die van de bron."))
    if not (bron.tekst or "").strip():
        raise KanNiet(_("Deze bron heeft geen tekst om te vertalen."))
    if len(bron.tekst) > MAX_TEKENS:
        raise KanNiet(_("Deze tekst is te lang om in één keer te vertalen."))
    bestaand = bron.vertaling(taal)
    if bestaand is not None and bestaand.herkomst != HERKOMST:
        raise KanNiet(_("Er staat al een eigen, officiële of literatuurvertaling in deze taal; die wordt niet vervangen."))
    prompt = (f"Bron: {bron.citeertitel} ({bron.stelsel_code}). Brontaal: {bron.taal}. "
              f"Doeltaal: {taal} ({TALEN[taal]}).\n\n{bron.tekst}")
    antwoord, _usd = claude.loop(db, "bronvertaling", SYSTEEM, prompt, SCHEMA, effort="low", max_rondes=0,
                                 max_zoekacties=0, max_tokens=64000, profiel_id=profiel_id)
    tekst = (antwoord.get("vertaling") or "").strip()
    if not tekst:
        raise claude.ClaudeFout("Claude gaf een lege vertaling.")
    if bestaand is None:
        bestaand = Vertaling(taal=taal, tekst=tekst, herkomst=HERKOMST)
        bron.vertalingen.append(bestaand)
    else:
        bestaand.tekst = tekst
    return bestaand
