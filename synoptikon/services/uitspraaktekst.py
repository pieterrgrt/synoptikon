"""De tekst van een uitspraak als leesbare HTML: koppen, genummerde overwegingen (met een anker) en voetnoten.

De importers bewaren platte tekst met een lege regel tussen de alinea's. De opbouw volgt uit het nummer vooraan:
"3 Beoordeling van het middel" is een kop, "3.1 Het middel …" en "12. The appellant …" een overweging, en "[2] Vgl. …" een
voetnoot als er in de tekst naar [2] verwezen wordt.
"""
from __future__ import annotations

import html as htmllib
import re
from dataclasses import dataclass, field

from markupsafe import Markup

_KOP = re.compile(r"(\d{1,2})\.?\s+([^\W\d_][^\n]{1,100})")
_OVERWEGING = re.compile(r"(\d{1,3}(?:\.\d{1,3})+\.?|\d{1,3}\.)\s+(?=\S)")
_NOOT = re.compile(r"\[(\d{1,3})\]\s+")


@dataclass
class Leestekst:
    html: Markup
    koppen: list[tuple[str, str]] = field(default_factory=list)  # (anker, kop)


def _is_kop(alinea: str) -> re.Match | None:
    m = _KOP.fullmatch(alinea)
    return m if m and m[2][0].isupper() and alinea[-1] not in ".;:," else None


def _veilig(tekst: str) -> str:
    return htmllib.escape(tekst, quote=False).replace("\n", "<br>")


def opmaak(tekst: str | None) -> Leestekst:
    alineas = [a.strip() for a in (tekst or "").split("\n\n") if a.strip()]
    verwezen = {n for a in alineas for n in re.findall(r"(?<=\S)\[(\d{1,3})\]", a)}
    uit, koppen, ankers = [], [], set()

    def anker(nummer: str) -> str:
        """Alleen het eerste voorkomen krijgt het anker: een geciteerd vonnis kan dezelfde nummers hebben."""
        a = "r-" + nummer.rstrip(".")
        if a in ankers:
            return ""
        ankers.add(a)
        return a

    for a in alineas:
        if m := _is_kop(a):
            plek = anker(m[1])
            if plek:
                koppen.append((plek, a))
            uit.append(f'<h3{f" id={chr(34)}{plek}{chr(34)}" if plek else ""}>{_veilig(a)}</h3>')
        elif m := _OVERWEGING.match(a):
            plek = anker(m[1])
            uit.append(f'<p class="overweging"{f" id={chr(34)}{plek}{chr(34)}" if plek else ""}>'
                       f'<span class="overweging-nr">{m[1]}</span> {_veilig(a[m.end():])}</p>')
        elif (m := _NOOT.match(a)) and m[1] in verwezen:
            uit.append(f'<p class="voetnoot">{_veilig(a)}</p>')
        else:
            uit.append(f"<p>{_veilig(a)}</p>")
    return Leestekst(Markup("\n".join(uit)), koppen)
