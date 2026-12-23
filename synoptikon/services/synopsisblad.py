"""Het synopsisblad: één vraag op één liggend A4, met hooguit drie stelsels naast elkaar (identiteit, B-023).

Twee rijen: de hoofdregel, en de rol die de gekozen stelsels verder het vaakst delen. Eronder het antwoord per stelsel.
Op een A4 past zelden een heel artikel; dan staan er de eerste leden of zinnen, met […] erachter. Er wordt alleen op
een grens van lid of zin geknipt, nooit herschreven."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..models import Antwoord, AntwoordBron, Bron, Vraag

MAX_STELSELS = 3
HOOFDREGEL = "hoofdregel"
RUIMTE = {1: 1100, 2: 620, 3: 380}  # tekens per vakje, bij zoveel stelsels
KNIP = " […]"
# Mogelijk einde van een zin: een punt met een hoofdletter erna. Een kort woord ervoor telt alleen als het geen afkorting is
# en met een kleine letter begint ("is." wel, "ff.", "Abs." en "Ltd." niet). Bij twijfel geen einde: dan wordt er later geknipt.
PUNT = re.compile(r"([^\W\d_]+)[.]\s+(?=[«„\"(]|[^\W\d_a-zß-ÿ])")
AFKORTINGEN = {"abs", "al", "art", "bijv", "buchst", "bzw", "ca", "cass", "cf", "civ", "co", "com", "cons", "etc", "evtl", "ex", "ff", "gem", "ggf", "halbs", "inc", "incl", "jo", "lit",
               "ltd", "no", "nr", "op", "par", "proc", "red", "resp", "seg", "sent", "sig", "sigs", "sog", "ss", "urt", "vgl"}


@dataclass
class Vak:
    bron: Bron
    rol: str | None         # alleen als die afwijkt van de rij
    tekst: str
    vertaling: str | None
    ingekort: bool


@dataclass
class Rij:
    rol: str
    vakken: list[Vak | None] = field(default_factory=list)


@dataclass
class Blad:
    antwoorden: list[Antwoord]
    rijen: list[Rij]
    krap: bool = False      # kleinere letter

    @property
    def vakken(self) -> list[Vak]:
        return [v for r in self.rijen for v in r.vakken if v]


def _rol(ab: AntwoordBron) -> str:
    """De rol zonder toevoeging: "hoofdregel (alleen bijlage-I-vormen)" is een hoofdregel."""
    return (ab.rol or "").split("(")[0].strip().lower()


def _zinnen(lid: str) -> list[str]:
    """Knipt achter elke zin; de stukken samen zijn weer precies het lid."""
    uit, van = [], 0
    for m in PUNT.finditer(lid):
        woord = m[1]
        if woord.lower() not in AFKORTINGEN and (len(woord) > 4 or (woord.islower() and len(woord) > 1)):
            uit.append(lid[van:m.end()])
            van = m.end()
    return [*uit, lid[van:]]


def _leden(tekst: str) -> list[list[str]]:
    """De leden, elk als lijst van zinnen."""
    return [_zinnen(lid) for lid in re.split(r"\n\s*\n", tekst.strip())]


def _eerste(leden: list[list[str]], n: int) -> str:
    """De eerste n zinnen, met de leden als alinea's; met KNIP erachter als er meer was."""
    uit, over = [], n
    for lid in leden:
        if over <= 0:
            break
        uit.append("".join(lid[:over]).rstrip())
        over -= len(lid)
    return "\n\n".join(uit) + (KNIP if n < sum(map(len, leden)) else "")


def _passend(leden: list[list[str]], ruimte: int) -> int:
    """Hoeveel zinnen erin passen: liefst hele leden, anders zinnen uit het eerste lid, en altijd minstens één."""
    n = tot = 0
    for lid in leden:
        tot += sum(map(len, lid))
        if tot > ruimte:
            break
        n += len(lid)
    if n:
        return n
    tot = 0
    for zin in leden[0]:
        tot += len(zin)
        if tot > ruimte:
            break
        n += 1
    return max(n, 1)


def inkorten(tekst: str, vertaling: str | None, ruimte: int) -> tuple[str, str | None, bool]:
    """Tekst en vertaling tot dezelfde zin. Tellen ze niet evenveel zinnen, dan wordt de vertaling los geknipt; dat zegt de
    vlag ook, want dan hoort de uitleg bij […] erbij."""
    leden = _leden(tekst)
    n, alle = _passend(leden, ruimte), sum(map(len, leden))
    if vertaling:
        vl = _leden(vertaling)
        vertaling = _eerste(vl, n if sum(map(len, vl)) == alle else _passend(vl, ruimte))
    return _eerste(leden, n), vertaling, n < alle or bool(vertaling and vertaling.endswith(KNIP))


def stelsels_voor(vraag: Vraag, gevraagd: list[str]) -> list[Antwoord]:
    """De gevraagde stelsels in die volgorde, anders de eerste; alleen als er een wettekst of een antwoord staat."""
    gevuld = {a.stelsel_code: a for a in vraag.antwoorden if a.kern or any(ab.bron.tekst for ab in a.bronnen)}
    gekozen = [gevuld[c] for c in dict.fromkeys(gevraagd) if c in gevuld]
    return (gekozen or list(gevuld.values()))[:MAX_STELSELS]


def maak(vraag: Vraag, gevraagd: list[str], vertaal_taal: str | None, krap: float = 1) -> Blad:
    """`krap` onder 1 kort verder in, als het blad anders niet op één pagina past."""
    antwoorden = stelsels_voor(vraag, gevraagd)
    bronnen = [[ab for ab in a.bronnen if ab.bron.tekst] for a in antwoorden]
    eerste = [next((ab for ab in bb if _rol(ab) == HOOFDREGEL), bb[0] if bb else None) for bb in bronnen]
    rest = [[ab for ab in bb if ab is not e and _rol(ab) not in ("", HOOFDREGEL)] for bb, e in zip(bronnen, eerste)]

    vertaald = any(b.bron.taal != vertaal_taal and b.bron.vertaling(vertaal_taal) for bb in bronnen for b in bb) if vertaal_taal else False
    ruimte = int(RUIMTE[len(antwoorden) or 1] * krap * (.7 if vertaald else 1))  # een vertaling vraagt ook plaats

    def vak(ab: AntwoordBron | None, rol: str) -> Vak | None:
        if ab is None:
            return None
        b = ab.bron
        v = b.vertaling(vertaal_taal) if vertaal_taal and b.taal != vertaal_taal else None
        tekst, vertaling, kort = inkorten(b.tekst, v.tekst if v else None, ruimte)
        return Vak(b, ab.rol if _rol(ab) != rol else None, tekst, vertaling, kort)

    rijen = [Rij(HOOFDREGEL, [vak(ab, HOOFDREGEL) for ab in eerste])] if any(eerste) else []
    # Tweede rij: wat minstens twee stelsels delen; bij gelijke stand wat het eerst komt.
    rollen = list(dict.fromkeys(_rol(ab) for bb in rest for ab in bb))
    telling = {r: sum(any(_rol(ab) == r for ab in bb) for bb in rest) for r in rollen}
    if rollen and telling[beste := max(rollen, key=telling.__getitem__)] >= 2:
        rijen.append(Rij(beste, [vak(next((ab for ab in bb if _rol(ab) == beste), None), beste) for bb in rest]))
    return Blad(antwoorden, rijen, krap < 1)
