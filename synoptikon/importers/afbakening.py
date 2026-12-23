"""Welk deel van een groot wettenregister meetelt (#279): meting en aanvullen gebruiken dezelfde afbakening.

De regels kijken alleen naar de titel (NFKD, zonder accenten, kleine letters, witruimte samengevoegd); de eerste
treffer telt. Stelsels zonder regels worden niet gefilterd.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

# Gedeeld door IT en BR: wetboeken en kaderwetten blijven, tenzij de titel met een wijzigingswoord begint.
_ALTIJD_BINNEN = re.compile(r"\bcodice\b|test[oi] unic|\bcodigo\b|consolidacao das leis|\bestatuto d[aeo]|lei organica (nacional|da mag)|texto refundido|direito financeiro|bases generales|estatuto administrativo|ley organica constitucional|lobby")
_ANDER = re.compile(r"^(modific|altera|introduc|integrazion|proroga|prorroga|sostitu|sustitu|reemplaza|agrega|deroga|abroga|revoga|acrescenta|da nova|disposizioni (integr|corr|modif)|interpreta|aclara|complementa|incorpora|adecua|autoriz|delega|conversione|conver|ratifica|suspende|suprim|restab|adapta|rectif|corrig|inclui|aplica|exten|estend|hace ext|faculta|abre|cria carg|dispoe sobre a adapt)")
_OOK_BINNEN = re.compile(r"^(nuova disciplina|riforma) |consolida a legislacao|^sustituye (el regimen|la ley)")


@dataclass(frozen=True)
class _Regels:
    buiten: tuple[tuple[str, re.Pattern], ...]
    jaargrens: int | None = None  # ouder: alleen binnen als `kern` past
    kern: re.Pattern | None = None
    gedeeld: bool = True  # _ALTIJD_BINNEN, _ANDER en _OOK_BINNEN gelden


def _r(*paren: tuple[str, str]) -> tuple[tuple[str, re.Pattern], ...]:
    return tuple((reden, re.compile(patroon)) for reden, patroon in paren)


REGELS: dict[str, _Regels] = {
    "IT": _Regels(_r(
        ("conversie van decreto-legge", r"""^(conver(sione|te|tito|titi|tono|tite)|ratifica(, con modificazion[ie],)? (del|dei) decret|ratifica del|convalida|ratifica, con)"""),
        ("goedkeuring verdrag", r"""^(ratifica|approvazione ed esecuzione|adesione|esecuzione|accettazione|piena ed intera|da'? (piena )?esecuzione|autorizzazione alla ratifica|approva(zione)? (de|il|la|l)[^ ]* ?(convenzion|accord|trattat|protocoll))|\b(convenzione|accordo|protocollo|trattato|scambio di note)\b.*\b(firmat|conclus|stipulat|tra (l'italia|il governo|la repubblica))"""),
        ("begroting en rekening", r"""stat[oi] di previsione|bilanci[oi]? (di previsione|dello stato|pluriennale)|rendiconto|assestamento|legge finanziaria|(maggiori|nuove|eccedenz\w*)( e diminuzioni)?( di)? (spes|assegnazion|impegni)|eccedenze|esercizio (provvisorio|finanziario)|variazion[ei] .*bilancio|legge di stabilita'?|disposizioni per la formazione del bilancio|prelevazion|entrat[ae] e (della )?spes[ae] """),
        ("uitgave, lening of steun", r"""^(autorizz\w+|maggiore|nuova|ulteriore|ulteriori|aumento|elevazione|aument\w+|concessione|concede|concessione di un|assegnazion\w+|stanziament\w+|contribut\w+|erogazione|finanziament\w+|rifinanziament\w+|assunzione a carico|integrazione del (fondo|contributo)|provvidenze|provvediment\w+ (a favore|per (l'esecuzione|il completamento|la costruzione))|interventi (a favore|straordinari|urgenti)|partecipazione (dell'italia|italiana)|costruzione|completamento|riguardante la costruzione|spes[ae])\b"""),
        ("gebied, gemeente, persoon", r"""^(aggreg|distacc|costituzione (in|del) comun|erezione|eleva\w* a comune|modific\w* della circoscrizione|istituzione (di|del|della|delle) (una? )?(nuov[ao] )?(pretura|tribunale|provincia|comune|universit|corte|sezion|lotteri)|dichiarazione di monumento|pension|vendita|cessione|alienazione|permuta|celebrazion|onoranze|proclama|dichiara |tombola|pareggia)|\b(comune|comuni|provincia) di [a-z]+|terremot|alluvion|danneggiat"""),
        ("wijzigingswet", r"""^(modific\w*|integrazion\w*|abrogazion\w*|proroga\w*|sostitu\w*|interpretazione autentica|interpretazione|soppressione|aggiunt\w*|variant\w*|variazion\w*|disposizioni (integrative|correttive|modificative)|norme (integrative|modificative|correttive)|estensione|riapertura|differiment\w*|ulteriori (modific|disposizioni integr|disposizioni corr)|nuove modific|rettific|correzion|deroga|disposizioni modific|parziale modific|attuazione .*disposizioni (integrative|correttive))"""),
        ("organisatie en personeel overheid", r"""\b(ruol[oi] organic|organic[oi] d|organico|ruoli|stipend|trattamento economico|avanzament|sottufficial|ufficiali|reclutament|personale (de|dip|civ|mil|inseg|dir|non)|indennita'?|uniform|graduatori|concors[oi]|arma dei carabinieri|guardia di finanza|assegni familiari)"""),
    ), 1948, re.compile(r"""\bcodice\b|codic[ei] civil|testo unico|testi unici|obbligazion|contratt|propriet|condomini|successioni|adozion|divorzi|scioglimento del matrimonio|matrimon|filiazion|cittadinanza|societa'? (per azioni|cooperative|commerciali)|cooperativ|cambial|assegno bancario|ipotec|locazion|diritto d'autore|brevett|marchi|fallim|procedimento amministrativ|contenzioso amministrativ|procedura (civile|penale)|ordinamento giudiziario|statuto dei lavoratori|liberta'? e dignita'? dei lavoratori|licenziament|corte costituzionale|arbitrat|notari|espropriazion|unificazione amministrativa|trascrizion|libro fondiario|usi civici|avvocat""")),
}

# Wat de regels missen, of wat het register niet noemt: telt altijd mee. id → titel.
ERBIJ: dict[str, dict[str, str]] = {
    "IT": {
        "urn:nir:stato:legge:1942-08-17;1150": "Legge urbanistica",
        "urn:nir:stato:legge:1981-11-24;689": "Modifiche al sistema penale",
        "urn:nir:stato:legge:2010-12-30;240": "Organizzazione delle università",
        # De API-filter kent alleen legge en decreto legislativo.
        "urn:nir:stato:decreto.del.presidente.della.repubblica:1986-12-22;917": "Testo unico delle imposte sui redditi",
        "urn:nir:stato:decreto.del.presidente.della.repubblica:2001-06-06;380": "Testo unico dell'edilizia",
        "urn:nir:stato:regio.decreto:1933-12-14;1669": "Legge cambiaria",
    },
}


def normaal(titel: str) -> str:
    t = unicodedata.normalize("NFKD", titel or "")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t).strip().lower()


def buiten(stelsel: str, titel: str, jaar: int | None) -> str | None:
    """Waarom een wet niet meetelt, of None als ze meetelt."""
    regels = REGELS.get(stelsel)
    if regels is None:
        return None
    t = normaal(titel)
    if regels.gedeeld and (_OOK_BINNEN.search(t) or (_ALTIJD_BINNEN.search(t) and not _ANDER.search(t))):
        return None
    for reden, patroon in regels.buiten:
        if patroon.search(t):
            return reden
    if regels.jaargrens and jaar and jaar < regels.jaargrens and not regels.kern.search(t):
        return "van vóór de jaargrens, geen kernonderwerp"
    return None


@dataclass
class Selectie:
    binnen: set[str]
    redenen: Counter = field(default_factory=Counter)

    @property
    def aantal_buiten(self) -> int:
        return sum(self.redenen.values())


def afbaken(stelsel: str, wetten: dict[str, tuple[str, int | None]]) -> Selectie:
    """`wetten`: id → (titel, jaar), zoals het register ze geeft. De wetten uit `ERBIJ` komen er altijd bij."""
    erbij = ERBIJ.get(stelsel, {})
    uit = Selectie(set(erbij))
    for ident, (titel, jaar) in wetten.items():
        if ident in erbij:
            continue
        reden = buiten(stelsel, titel, jaar)
        if reden:
            uit.redenen[reden] += 1
        else:
            uit.binnen.add(ident)
    return uit


def getal(n: int) -> str:
    """29042 → '29.042', voor de `bron`-tekst op /dekking."""
    return f"{n:,}".replace(",", ".")
