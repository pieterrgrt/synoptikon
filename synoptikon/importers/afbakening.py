"""Welk deel van een groot wettenregister meetelt (#279): meting en aanvullen gebruiken dezelfde afbakening.

De regels kijken alleen naar de titel (NFKD, zonder accenten, kleine letters, witruimte samengevoegd); de eerste
treffer telt. Stelsels zonder regels worden niet gefilterd.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field

# Gedeeld door IT, BR en CL: wetboeken en kaderwetten blijven, tenzij de titel met een wijzigingswoord begint.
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
    "BR": _Regels(_r(
        ("krediet en begroting", r"""^(abre|autoriza .*(abr(ir|e|indo)|abertura)|autoriza a abertura|estima a receita|orca|fixa a despesa|altera(, sem aumento)?.*orcamento|cancela|suplementa|retifica.*(credito|orcamento|lei n)|transfere.*(dotac|credito))|\bcreditos? (especia|suplementar|extraordinar|adiciona)|orcament(o|os|aria)\b.*(exercicio|uniao)|diretrizes (para a elaboracao|orcamentarias)|plano plurianual"""),
        ("persoon of instelling", r"""\b(concede|concedendo|conceder|eleva|reajusta|autoriza a concessao d[ea]) .*(pensao|pensoes)|^(concede|autoriza).*(isencao|auxilio|subvenc|anistia|indulto|premio)|^isenta|^releva|^concede"""),
        ("herdenking, naam of titel", r"""^(institui|cria|declara|estabelece|fixa) .*\b(dia|semana|mes|ano|feriado)s? (nacional|d[aeo]|mund|municip)|^(da|altera) (o )?(nome|a denominacao|denominacao)|denomina|inscreve|confere|^declara .*(patron|capital|patrimonio|utilidade publica|manifestacao)|^reconhece|livro dos herois|capital nacional|monumento nacional"""),
        ("wijzigingswet", r"""^(altera\w*(?!, atualiza e consolida)|acrescenta\w*|acresce\w*|da nova redac\w*|modifica\w*|revoga\w*|prorroga\w*|inclui|insere|substitui|retifica\w*|suprime\w*|restabelece|restaura|suspende|torna|amplia|estende|adia|corrige|introduz)"""),
        ("overheidsvermogen, gebied, project", r"""^(autoriza|faculta|permite|manda|aprova|ratifica|doa|transfere|incorpora|vincula|desvincula|equipara|federaliza|encampa|considera|limita|reverte)\b"""),
        ("organisatie en personeel overheid", r"""\b(quadros?|carreiras?|cargos?|vencimentos?|remunerac\w*|func(ao|oes) gratificada\w*|gratificac\w*|coletorias?|efetivos?|forcas? (naval|naval|terrestre|armadas|policia\w*)|oficiais|sargentos|pracas|servidores|funcionari\w*|promoc\w*|magisterio|varas?|juntas? de conciliacao|tabelas?|lotac\w*|vagas|soldos?|militares|escola|universidade|faculdade|instituto federal|tribunal regional|tribunais regionais|ministerio publico|defensoria)\b"""),
        ("gebied of tijdelijk", r"""distrito federal|territorios? (federa|d[oe] (acre|amapa|rond|rorai|guapor|ponta|igua))|municipio de|prefeit|estado d[aeo]s? (?!direito)|exercicio de \d|guerra\b"""),
    ), 1946, re.compile(r"""\bcodigo\b|consolidacao|estatuto d|lei organica|contrato|propriedade|condomini|locac|inquilinat|sociedades? (por acoes|anonima|cooperativ|limitad)|cooperativ|duplicata|cheque|cambi|falenc|recuperacao judicial|divorcio|casamento|uniao estavel|paternidade|adocao|alimentos|registros? publicos|direitos? autora|propriedade industrial|alienacao fiduciaria|cedula|hipotec|penhor|arbitragem|mandado de seguranca|acao (popular|civil publica|direta)|processo (administrativo|judicial)|introducao as normas|desapropriac|loteamento|patrimonio historico|incorporac(ao|oes) imobiliaria|parcelamento do solo|falimentar|crimes?\b|contraven""")),
    "CL": _Regels(_r(
        ("persoon (por gracia, nationaliteit, tijd)", r"""por gracia|\b(don|dona|senor\w*|viuda|hij[ao]s? de)\b|^(concede|otorga|aumenta|reconoce|abona|reajusta)\b.*(pension|nacionalidad|tiempo|montepio|jubila|grado)|nacionaliza|amnistia"""),
        ("begroting en uitgave", r"""^(presupuesto|suplement|autoriza.*(inversion|invert|empresti|contrat|gast|recurs|fondos|contribucion)|conced\w+.*(fondos|suplemento|recursos|subvenc)|destina|aumenta.*(item|presupuesto)|apr[uo]e?ba.*(presupuesto|calculo|cuenta))|ley(es)? de presupuestos?|presupuesto (de |del |para )|calculo de entradas|\bitem\b|suplementos?\b"""),
        ("organisatie en personeel overheid", r"""\b(plantas?|escalafon\w*|cargos?|adecua\w* (y|, modifica|planta)|encasillam\w*|grados?|sueldos?|remuneraciones|personal|reorganizacion|dotacion\w*|bonificacion|aguinaldo|reajuste|asignacion(es)? (especial|de |que )|oficiales|carabineros|ejercito|armada|fuerza aerea|funcionarios|servicio de salud)\b"""),
        ("vrijstelling, goed, gebied, eerbetoon", r"""^(libera\w*|autoriza\w*(?! el establecimiento de empresas)|faculta\w*|declara\w*|crea (la|el|una?|las|los)? ?(comuna|provincia|departamento|municipalidad|region)|erige|erij|transfiere|cede|dispone (la transferencia|que el fisco)|denomina|establece (el )?(dia|feriado)|instituye|otorga|concede|permuta|vende|exime|condona|exencion|ap?rueba(?! (nueva )?ley)|designa|dona|ordena|traslada|fija (los )?limites|prorroga)\b|\b(comunas? de|municipalidad|monumento|estatua|feriado|plaza)\b"""),
        ("wijzigingswet", r"""^(modific\w*|introduc\w*|adecua\w*|deroga\w*|sustitu\w*|reemplaza\w*|agrega\w*|suprime\w*|prorroga\w*|aclara\w*|interpreta\w*|rectific\w*|complementa\w*|incorpora\w*|restablece\w*|suspende\w*|enmienda|amplia\w*|extiende|hace extensiv\w*|elimina|perfecciona|posterga|deja sin efecto|en materia)|^(modifica|reforma)|reforma constitucional"""),
        ("verdrag", r"""\b(convenio|tratado|convencion|protocolo)\b.*(entre|con |suscrit|internacional)"""),
        ("zonder titel", r"""^(sin titulo.*|)$|^(decreto con fuerza de ley|decreto ley|ley)?[ n°\d.,/-]*$"""),
    ), 1925, re.compile(r"""\bcodigo\b|texto refundido|estatuto (organico|administrativo)|contrato|propiedad|copropiedad|arrendamiento|sociedades? anonima|sociedades|cooperativa|letras? de cambio|cheque|pagare|quiebra|insolvencia|matrimonio|filiacion|adopcion|registro civil|union civil|prenda|hipotec|arbitra|bases generales|procedimiento|expropiac|delito|penas|consumidor|efecto retroactivo|libre competencia""")),
    "EN": _Regels(_r(
        ("volgens de titel ingetrokken", r"""\(repealed|\(rep\.|repealed \d"""),
        ("begroting en jaarlijks", r"""consolidated fund|appropriation|expiring laws|public works loans|\(annual\)|isle of man loans|supply and approp|army and air force \(ann|ways and means"""),
        ("intrekken en wijzigen zonder eigen inhoud", r"""statute law (revision|repeals|\(rep)|\(repeals?\)|\(amendment\)|amendment act|\(commencement\)|\(continuance\)|\(temporary provisions\)|\(extension\)"""),
        ("alleen Schotland, Ierland of overzee", r"""\(scotland\)|scottish|\(northern ireland|northern ireland \(|\(ireland\)|\bindia\b|\(isle of man\)|\bcolon(y|ies|ial)|independence act|\b(republic|kenya|ghana|malta|cyprus|nigeria|zimbabwe|rhodesia|canada|australia|new zealand|south africa|pakistan|burma|ceylon|malaysia|bermuda|falkland|hong kong|gibraltar)\b"""),
    ), gedeeld=False),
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
    "BR": {
        "urn:lex:br:federal:lei:1990-09-19;8080": "Sistema Único de Saúde (SUS)",
        "urn:lex:br:federal:lei:2013-05-16;12813": "Conflito de interesses",
        "urn:lex:br:federal:lei:2016-06-30;13303": "Estatuto das empresas estatais",
        "urn:lex:br:federal:lei:2018-10-08;13726": "Desburocratização",
    },
    "CL": {
        "24349": "Sociedades de responsabilidad limitada (Ley 3.918)",  # het register geeft „Sin Titulo”
        "24928": "Registro Civil (Ley 4.808)",
        "30078": "Transporte público de pasajeros (Ley 18.696)",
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
