"""Routers. `render` is de gedeelde template-helper; hij haalt de
Jinja-omgeving lui op om kringimporten met main.py te vermijden."""
from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse

from ..config import settings


def render(request: Request, naam: str, status_code: int = 200, **context: Any) -> HTMLResponse:
    from ..main import templates

    context.setdefault("request", request)
    profiel = getattr(request.state, "profiel", None)
    context.setdefault("profiel", profiel)
    context.setdefault("mag_bewerken", profiel is None or profiel.mag_bewerken)
    # Koppeling met Wunderkammer aan voor dit profiel: dan pas verwijzen de pagina's ernaar. Zonder profiel
    # (AUTH_MODE=none) is het de eigenaar.
    context.setdefault("wk", settings.wk_ingesteld if profiel is None else settings.wk_aan(profiel))
    context.setdefault("aanmelden", bool(settings.aanmeldcode))
    from ..auth import is_demo

    context.setdefault("demo", is_demo(profiel))
    # Mijn stelsels (services/stelselkeuze.py): de macro's in _stelsels.html zetten de rest onder 'meer stelsels…'.
    context.setdefault("mijn", profiel.stelsel_codes if profiel is not None else None)
    context.setdefault("wk_url", settings.wk_url)
    from ..services import vakken
    from ..services.vakken import actief_van

    if profiel is None:  # zonder inloggen (AUTH_MODE=none) is het profiel 1, net als in de routes (_pid)
        from ..db import session

        with session() as s:
            mijn_vakken = vakken.mijn(s, 1)
    else:
        mijn_vakken = vakken.van(profiel)

    context.setdefault("vak_nu", actief_van(profiel))  # de lopende keuze: ☆ bewaart daar zonder te vragen
    context.setdefault("vakken_keuze", mijn_vakken)  # voor het vak wisselen onder 'bewaard' (routes/opzoeken.py)
    return templates.TemplateResponse(request, naam, context, status_code=status_code)
