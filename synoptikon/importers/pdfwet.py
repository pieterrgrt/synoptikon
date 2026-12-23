"""Wetten die als pdf met tekstlaag op een officiële site staan (#315).

Eén importer voor meerdere landen: de pdf-adressen staan in ``BRONNEN``, de
artikelkoppen verschillen alleen in het woord (Artículo, Artigo, Article). Een
nieuw land is een regel in ``BRONNEN`` plus registerregels.

Een kop telt alleen als het nummer op het vorige volgt (met hooguit een kleine
sprong): zo worden verwijzingen aan het begin van een regel en de inhoudsopgave
niet voor artikelen gehouden.
"""
from __future__ import annotations

import re
import ssl
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from . import Artikel, Geparseerd, pdftekst
from .http import client

# id -> (pdf-adres, versie zoals de bron of de tekst die noemt)
BRONNEN: dict[str, tuple[str, str]] = {
    "do-constitucion": (
        "https://consultoria.gov.do/uploads/1786127298458-819263307.pdf",
        "Constitución 2024"),
    "pa-constitucion": (
        "https://ministeriopublico.gob.pa/wp-content/uploads/2016/09/constitucion-politica-con-indice-analitico.pdf",
        "Texto de 2004, edición de 2016"),
    "pe-constitucion": (
        "https://cdn.www.gob.pe/uploads/document/file/9139522/7498785-constitucion-politica_2025-final-dic-2025.pdf",
        "21.ª edición oficial (MINJUS), actualizada al 5 de diciembre de 2025"),
    "pe-civil": ("https://cdn.www.gob.pe/uploads/document/file/3621140/C%C3%93DIGO%20CIVIL.pdf.pdf",
                 "14.ª edición oficial (MINJUS), stand augustus 2014: latere wijzigingen ontbreken"),
    "sv-constitucion": (
        "https://www.asamblea.gob.sv/sites/default/files/2026-05/1.%20CONSTITUCI%C3%93N%20DE%20LA%20REP%C3%9ABLICA.pdf",
        "Texto consolidado, reformas hasta mayo de 2026"),
    "hn-constitucion": ("https://www.tsc.gob.hn/web/leyes/Constitucion_de_la_republica.pdf",
                        "tekst van 1982 met hervormingen tot 2004"),
    "hn-familia": ("https://www.tsc.gob.hn/web/leyes/codigo_de_familia.pdf", "gepubliceerde tekst (TSC-bibliotheek)"),
    "hn-procesal-civil": ("https://www.tsc.gob.hn/web/leyes/Codigo_Procesal%20Civil_.pdf", "gepubliceerde tekst (TSC-bibliotheek)"),
    "hn-trabajo": ("https://www.tsc.gob.hn/web/leyes/codigo_de_trabajo.pdf", "gepubliceerde tekst (TSC-bibliotheek)"),
    "hn-tributario": ("https://www.tsc.gob.hn/web/leyes/Decreto_No_170_2016_Codigo_Tributario.pdf", "Decreto 170-2016"),
    "ec-constitucion": ("https://www.asambleanacional.gob.ec/sites/default/files/private/asambleanacional/filesasambleanacionalnameuid-20/transparencia-2015/literal-a/a2/Const-Enmienda-2015.pdf",
                        "tekst met de enmiendas van 2015"),
    "gq-ley-fundamental": ("https://boe.gob.gq/files/LEY%20FUNDAMENTAL.pdf", "Ley Núm. 1/2012"),
    "tl-constituicao": ("https://www.mj.gov.tl/jornal/public/docs/ConstituicaoRDTL_Portugues.pdf", "tekst van 2002"),
    "kh-companies": ("https://cdc.gov.kh/wp-content/uploads/2022/04/Law-on-Commercial-Enterprises_English_050517.pdf",
                     "Engelse vertaling van de wet van 2005 (CDC)"),
    "kh-contract": ("https://cdc.gov.kh/wp-content/uploads/2022/04/DECREE-38-REFERRING-TO-CONTRACT-AND-OTHER-LIABILITIES_881028.pdf",
                    "Engelse vertaling van Decree 38 van 1988 (CDC)"),
    "tl-civil": ("https://www.mj.gov.tl/jornal/files/Codigo_Civil.pdf", "Lei n.º 10/2011"),
    "bf-constitution": ("https://legiburkina.gov.bf/documents/b157d74c-23a1-4025-a8d6-0061e83df0c2/visualiser",
                        "tekst van 1991 met herzieningen tot 2015; sinds 2022 geldt daarnaast het overgangshandvest"),
    "cv-constituicao": ("https://presidencia.cv/wp-content/uploads/2018/06/"
                        "Constitui%C3%A7%C3%A3o-da-Rep%C3%BAblica-de-Cabo-verde-2010.pdf",
                        "tekst met de herziening van 2010"),
}

# Kop van een artikel aan het begin van een regel. Alleen met hoofdletter: in lopende tekst
# staat "artículo 5" in kleine letters.
_KOP = re.compile(
    r"^\s*(?:[\da-z]{1,2}(?=Art))?(?:ART[ÍI]CULO|Art[íi]culo|ARTIGO|Artigos?|ARTICLE|Article|A[rl]t(?=\.))\.?\s*(\d{1,6})(?!\d)"
    # bis/ter, of een letter ("119-A", "123 A"), eventueel met een voetnootcijfer erachter ("119-A12.")
    r"(\s*(?:bis|ter|quater|BIS|TER)\b|(?:\s?-\s?|\s)?[A-K](?=\d{0,3}\s*[.\-–])\d{0,3})?\s*(.*)$"
)
# Voetnootteken dat de pdf aan het nummer plakt: "ARTICULO 51.5 Para …".
_VOETTEKEN = re.compile(r"^\s*[.º°o]{0,2}\d{0,2}(?=\s|$)")
_NIVEAU = re.compile(r"^\s*(CHAPTER|Chapter|PARTE|LIBRO|LIVRO|LIVRE|T[ÍI]TULO|TITRE|SUBT[ÍI]TULO|CAP[ÍI]TULO|CHAPITRE|SUBSEC[CÇ][ÃA]O|SUBSECCI[ÓO]N|"
                     r"T[íi]tulo(?=\s+[IVX]+\s*$)|SUBDIVIS[ÃA]O|DIVIS[ÃA]O|SEC[CÇ][IÃ]?[ÓO]?N?|SECÇÃO|SECCIÓN|SECTION)"
                     r"\s+([IVXLC\d]+|PRIMER[OA]|SEGUND[OA]|TERCER[OA]|CUART[OA]|QUINT[OA]|SEXT[OA]|S[ÉE]PTIM[OA]|OCTAV[OA]|NOVEN[OA]|D[ÉE]CIM[OA]|UND[ÉE]CIM[OA]|DUOD[ÉE]CIM[OA]|DECIMO[A-ZÉ]+|FINAL|PRELIMINAR|GERAL|ESPECIAL|[ÚU]NICO)\b\.?\s*(.*)$")
_RANG = {"PARTE": -1, "LIBRO": 0, "LIVRO": 0, "LIVRE": 0, "TITULO": 1, "TÍTULO": 1, "TITRE": 1, "SUBTITULO": 2, "SUBTÍTULO": 2,
         "CAPITULO": 3, "CAPÍTULO": 3, "CHAPITRE": 3, "CHAPTER": 3, "SUBSECÇÃO": 5, "SUBSECCIÓN": 5, "SUBSECCÃO": 5, "DIVISÃO": 6, "SUBDIVISÃO": 7}
_PAGINA = re.compile(r"^\s*(?:-\s*)?(?:1\s+)?\d{1,4}(?:\s*-|\s+1)?\s*$")  # "125 1": paginanummer in de EC-grondwet
# Slotbepalingen na het laatste artikel, niet bij dat artikel.
_SLOTKOP = re.compile(r"^(?:DISPOSICI[ÓO]N(?:ES)?\s+(?:TRANSITORIAS?|DEROGATORIAS?|FINAL(?:ES)?)\s*:?|R[ÉE]GIMEN DE TRANSICI[ÓO]N)$")
# Voetnoot onderaan een pagina: cijfer, spatie en dan wat er met een artikel gebeurde. Onderdelen van de wet zelf
# zijn "1)" of "1." genummerd.
_VOETNOOT = re.compile(
    r"^\s*(?:_{8,}\s*)?(?:\d{1,3}(?:/\d{1,3})*\.?\s*(?:"
    r"(?:Los?|El|Las?)\s+Art[íi]culos?\b"
    r"|Art[íi]culos?\s+\d+.{0,60}?(?:[Rr]eformad|[Dd]erogad|[Aa]dicionad|[Ii]nterpretad|L[ée]ase)"
    r"|(?:Reformado|Derogado|Adicionado|Interpretado|Ratificado)\b|Reforma del art|Mediante Decreto))"
    r"|^\s*(?:=\s*)?\d{0,2}\s*(?:[ÚU]ltimo\s+)?(?:[Nn]umeral|Art[íi]culo|[Ii]nciso|Literal)\s+"
    r"(?:sustituido|agregado|incorporado|suprimido|reformado|eliminado|derogado)\b")

# asamblea.gob.sv stuurt zijn tussencertificaat niet mee; dat is openbaar (crt.sectigo.com, geldig tot 2036).
# De controle blijft volledig aan: alleen de ontbrekende schakel komt uit de repo.
_TUSSENCERTIFICATEN = {"www.asamblea.gob.sv": "sectigo-ov-r36.pem"}


def _transport(url: str) -> dict:
    naam = _TUSSENCERTIFICATEN.get(urlsplit(url).hostname or "")
    if not naam:
        return {}
    context = ssl.create_default_context()
    context.load_verify_locations(Path(__file__).parent / "certs" / naam)
    return {"transport": httpx.HTTPTransport(verify=context)}


def _haal(url: str) -> bytes:
    with client(timeout=180.0, **_transport(url)) as c:
        r = c.get(url)
        r.raise_for_status()
        return r.content


# HN, Código de Familia: voetnoten staan onderaan als los nummer plus "Artículo 39. Reformado mediante …".
_VOETNOOT_ARTIKEL = re.compile(r"^\s*Art[íi]culo\s+\d+.{0,20}?\b(?:Reformado|Derogado|Adicionado|Interpretado)\b.{0,30}?"
                              r"\b(?:mediante|expresamente|por|seg[úu]n)\b")
_VOETNOTEN_PER_ARTIKEL = {"hn-familia"}


# HN, arbeidswet: kopjes in kapitalen zonder "CAPÍTULO" ervoor ("CONTRATO VERBAL"), en voetnootcijfers aan de zin vast
# ("trabajo.2", "Derogado5").
_KOPJES = {"hn-trabajo"}
_VOETCIJFER = re.compile(r"(?:(?<=[a-záéíóúñ]{2}[.;:”])|(?<=Derogado)|(?<=\d{4}”)|(?<=culo \d{3}\.))\s?(\d{1,2})\s*$")


def _zonder_voetcijfers(regels: list[str]) -> list[str]:
    """Alleen cijfers die de doorlopende voetnootnummering voortzetten; andere cijfers aan het eind blijven staan."""
    vorige = 0
    uit = []
    for regel in regels:
        m = _VOETCIJFER.search(regel)
        if m and vorige < int(m[1]) <= vorige + 4:
            vorige, regel = int(m[1]), regel[:m.start()]
        uit.append(regel)
    return uit


def _is_kopje(regel: str) -> bool:
    return (regel == regel.upper() and sum(t.isalpha() for t in regel) > 3
            and not _KOP.match(regel) and not _NIVEAU.match(regel))


# BF, grondwet: voetnoten onderaan de pagina, en het voetnootcijfer plakt aan woorden en aan het artikelnummer.
_BF_VOETNOOT = re.compile(r"^\s*\d{1,2}\s*-?\s*(?:(?:La|Les)\s+(?:loi|modification)|Idem|Cette|Cet\s|Ce\s|L’article|Modification|"
                          r"Deux\s+lois|Quatre\s|Cinq\s|Sur\s+cet|Dans\s+cet)")
_BF_CIJFER = re.compile(r"(?<=[a-zàâçéèêîïôûü’'»])\d{1,2}(?=[\s,;.:)]|$)")
_BF_KOP = re.compile(r"^\s*Article\s+(premier|\d+(?:\.\d+)?)\s*:?\s*$")


def _bf_opschonen(paginas: list[list[str]]) -> list[list[str]]:
    """Voetnoten weg en de koppen hersteld: "Article 1410 :" is artikel 14 met voetnoot 10."""
    vorige, uit = 0, []
    for pagina in paginas:
        nieuw, voetnoot = [], False
        for regel in pagina:
            kop = _BF_KOP.match(regel)
            if _BF_VOETNOOT.match(regel):
                voetnoot = True
            # Een voetnoot loopt tot de witregel; soms staat het volgende artikel er direct onder.
            elif not regel.strip() or kop or regel.lstrip().startswith(("TITRE", "Chapitre")):
                voetnoot = False
            if voetnoot:
                continue
            if kop:
                cijfers = "1" if kop[1] == "premier" else kop[1]
                if cijfers.startswith(str(vorige + 1)):
                    vorige += 1
                    regel = f"Article {vorige}"
                elif cijfers.startswith(f"{vorige}."):
                    regel = f"Article {vorige}-A."  # ingevoegd artikel ("13.1"); de punt laat _KOP de letter herkennen
            else:
                regel = re.sub(r"^\s*Chapitre\b", "CHAPITRE", re.sub(r"^(\s*TITRE\s+[IVXL]+)\d+", r"\1", regel))
                regel = _BF_CIJFER.sub("", regel)
            nieuw.append(regel)
        uit.append(nieuw)
    return uit


def _cv_opschonen(paginas: list[list[str]]) -> list[list[str]]:
    """De opmaakregel van de drukker en de witregels aan de paginaranden weg (anders breekt een afgebroken woord in
    twee alinea's), en na het laatste artikel de ondertekening en de bijlagen met het volkslied."""
    uit: list[list[str]] = []
    for pagina in paginas:
        nieuw = []
        for regel in pagina:
            if len(uit) >= len(paginas) // 2 and re.match(r"^\s*(?:ANEXOS?\b|O Presidente da Assembleia Nacional Popular,)", regel):
                return [*uit, nieuw]
            if ".indd" not in regel and not re.fullmatch(r"\s*(?:\d{1,3}|.*CONSTITUIÇÃO DA REPÚBLICA DE CABO VERDE.*)\s*", regel):
                nieuw.append(regel)
        while nieuw and not nieuw[0].strip():
            nieuw.pop(0)
        while nieuw and not nieuw[-1].strip():
            nieuw.pop()
        uit.append(nieuw)
    return uit


def _sv_opschonen(paginas: list[list[str]]) -> list[list[str]]:
    """Na het slotartikel volgen de ondertekening en de lijst van hervormingsdecreten: die horen niet bij art. 274."""
    uit: list[list[str]] = []
    for pagina in paginas:
        for i, regel in enumerate(pagina):
            if regel.strip().startswith("DADO EN EL SAL"):
                return [*uit, pagina[:i]]
        uit.append(pagina)
    return uit


def _pa_opschonen(paginas: list[list[str]]) -> list[list[str]]:
    """Na artikel 328 volgt de slotformule met de ondertekening."""
    uit: list[list[str]] = []
    for pagina in paginas:
        for i, regel in enumerate(pagina):
            if regel.strip().lstrip('“"').startswith("Dada en la ciudad de Panam"):
                return [*uit, pagina[:i]]
        uit.append(pagina)
    return uit


# Peru, edities van MINJUS. `pdftekst.grote_regels` laat voetnoten en kopregels al weg (kleiner korps); wat vet
# is, is een kop of het opschrift boven een artikel.
_PE_KOPREGEL = re.compile(r"^(?:CÓDIGO CIVIL\b.{0,6}DECRETO LEGISLATIVO.*|MINISTERIO DE JUSTICIA Y DERECHOS HUMANOS|"
                          r"CONSTITUCIÓN POLÍTICA DEL PERÚ\s*\d*)$", re.I)
_PE_CIJFER = re.compile(r"(?<=[a-záéíóúñ”)][.,;:])\d{1,3}(?=\s|$)|(?<=[º°]\.)\d{1,3}(?=\s|$)|"
                        r"(?<=[a-záéíóúñ]{3})\d{1,3}(?=[\s.,;:]|$)|(?<=DEROGADO)\d{1,3}|(?<=DEROGADO\.)\d{1,3}|(?<=\d\.)\d{2,3}$")
_PE_ARTIKEL = re.compile(r"^(Art[íi]culo\s+\d+(?:-[A-K])?)\s*\.?\s*[º°]?\s*\.?\s*-\s*(.*)$")
_PE_GESCHRAPT = re.compile(r"^Art[íi]culos\s+(\d+)\s*[º°]?\s+(al?|y)\s+(\d+)\s*[º°]?\s*\.?\s*-?\s*DEROGADOS")
_PE_SLOT = re.compile(r"^(?:DISPOSICIONES FINALES Y TRANSITORIAS$|CUADRO DE MODIFICACIONES)")


def _pe_opschonen(paginas: list[list[str]]) -> list[list[str]]:
    """Het opschrift komt tussen haakjes achter het nummer te staan, waar `artikelen` het als opschrift leest.

    Een verwijzing die toevallig vooraan de regel staat ("Artículo 6º.", zonder streepje) hoort bij de regel ervoor.
    """
    regels: list[str] = []
    vet: list[bool] = []

    def zet(regel: str, is_vet: bool = False) -> None:
        regels.append(regel)
        vet.append(is_vet)

    for pagina in paginas:
        concordantie, begin = False, True
        # staat de kopregel niet bovenaan, dan gaat er margetekst (boek en boektitel) aan vooraf
        kop_op = next((i for i, r in enumerate(pagina[:6]) if _PE_KOPREGEL.match(" ".join(r.replace(pdftekst.VET, "").split()))), -1)
        for ruw in pagina[kop_op + 1:]:
            is_vet = ruw.startswith(pdftekst.VET)
            regel = " ".join(ruw.replace(pdftekst.VET, "").split())
            if _PE_KOPREGEL.match(regel) or (begin and (regel.isdigit() or (not is_vet and re.match(r"^LIBRO [IVX]+$", regel)))):
                continue  # paginanummer, en de marge die het boek herhaalt
            if begin and not is_vet and regel == regel.upper() and regel != "DEROGADO" and not _NIVEAU.match(regel) \
                    and any(c.isalpha() for c in regel):
                continue  # de boektitel in de marge
            begin = False
            concordantie = regel.startswith("CONCORDANCIA") or (concordantie and not is_vet)
            if concordantie:
                continue
            regel = _PE_CIJFER.sub("", regel)
            if _PE_SLOT.match(regel) and len(regels) > 200:
                return [regels]
            if weg := _PE_GESCHRAPT.match(regel):
                # elk geschrapt nummer apart, anders is de sprong te groot om de telling te volgen
                eerste, laatste = int(weg[1]), int(weg[3])
                for nummer in range(eerste, laatste + 1):
                    zet(f"Artículo {nummer}.-")
                    zet("DEROGADO")
                continue
            regel = re.sub(r"^SUB-?CAPÍTULO\b", "SUBSECCIÓN", regel)
            kop = _PE_ARTIKEL.match(regel)
            if not kop:
                if not is_vet and regels and _KOP.match(regel):
                    regels[-1] += " " + regel
                else:
                    zet(regel, is_vet)
                continue
            opschrift: list[str] = []
            while regels and vet[-1] and len(opschrift) < 3:
                vorige = regels[-1]
                if vorige == vorige.upper() or _NIVEAU.match(vorige) or (len(regels) > 1 and _NIVEAU.match(regels[-2])):
                    break
                opschrift.insert(0, regels.pop())
                vet.pop()
            zet(kop[1] + ".-")
            if opschrift:
                zet(f"({' '.join(opschrift)})")
            if kop[2]:
                zet(kop[2])
    return [regels]


def _kh_contract_opschonen(paginas: list[list[str]]) -> list[list[str]]:
    """Decree 38 schrijft twee koppen als "Article : 114:" en "Article l 118:"."""
    return [[re.sub(r"^(\s*Article)\s*[:l]\s*(?=\d)", r"\1 ", r) for r in p] for p in paginas]


# "Part 2. Limited Partnerships" en "B. Relations of Partners to One Another": tussenkoppen zonder eigen artikel
_KH_TUSSENKOP = re.compile(r"^\s*(?:Part\s+\d+\b.*|[A-M]\.\s+[A-Z][^.;:]*)$")


def _kh_companies_opschonen(paginas: list[list[str]]) -> list[list[str]]:
    return [[r for r in p if not _KH_TUSSENKOP.match(r)] for p in paginas]


_OPSCHONEN = {"pe-constitucion": _pe_opschonen, "pe-civil": _pe_opschonen, "sv-constitucion": _sv_opschonen, "pa-constitucion": _pa_opschonen, "kh-contract": _kh_contract_opschonen, "kh-companies": _kh_companies_opschonen, "bf-constitution": _bf_opschonen, "cv-constituicao": _cv_opschonen}


def _regels(paginas: list[list[str]], voetnoot_artikel: bool = False) -> list[str]:
    """Alle regels achter elkaar, zonder paginanummers, terugkerende kopregels en voetnoten."""
    tellen: dict[str, int] = {}
    for pagina in paginas:
        for regel in {r.strip() for r in pagina if r.strip()}:
            tellen[regel] = tellen.get(regel, 0) + 1
    drempel = max(5, len(paginas) // 3)
    uit: list[str] = []
    for pagina in paginas:
        # "simple.\t SECCIÓN SEXTA": in de EC-pdf staat een kop soms achter de laatste zin.
        pagina = [deel for r in pagina for deel in re.split(r"\t\s*(?=(?:SECCIÓN|CAPÍTULO|TÍTULO) )", r)]
        for i, regel in enumerate(pagina):
            kaal = regel.strip()
            if voetnoot_artikel and _PAGINA.match(regel) and _VOETNOOT_ARTIKEL.match(next(
                    (v for v in pagina[i + 1:] if v.strip()), "")):
                break
            if kaal.startswith("Documento firmado"):
                continue  # GQ: ondertekeningsregel op elke pagina, met een eigen code
            if kaal and not kaal.strip("_"):
                continue  # een losse streeplijn staat ook midden in een tabel (HN arbeidswet art. 454)
            if _VOETNOOT.match(regel):
                break  # de rest van de pagina is het voetnootblok
            if _PAGINA.match(regel) or (tellen.get(kaal, 0) > drempel and not _KOP.match(regel) and not _NIVEAU.match(regel)):
                continue
            uit.append(kaal)
    return uit


_WOORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
_AFGEBROKEN = re.compile(r"([^\W\d_]+(?:-[^\W\d_]+)*)-$")


class Koppeltekens:
    """Is het streepje aan het eind van een regel een afbreking ("prescrip-/tion") of hoort het erbij ("procès-/verbal")?

    De wet zegt het zelf: staat het woord elders in één stuk, dan telt de vorm die daar het vaakst staat. Voor de rest
    telt wat de bron meestal doet, want een pdf breekt woorden af of doet dat nergens (#380).
    """

    def __init__(self, regels: list[str]) -> None:
        self.woorden = Counter(w for r in regels for w in _WOORD.findall(r.lower()))
        self.breekt_af = sum(self._elders(a, b) for a, b in zip(regels, regels[1:]) if a.endswith("-") and b[:1].islower()) <= 0

    def _delen(self, voor: str, na: str) -> tuple[str, str]:
        links, rechts = _AFGEBROKEN.search(voor.lower()), _WOORD.match(na.lower())
        return (links[1] if links else "", rechts[0] if rechts else "")

    def _elders(self, voor: str, na: str) -> int:
        """1: elders met streepje, -1: elders aan elkaar, 0: niet te zeggen."""
        links, rechts = self._delen(voor, na)
        met, zonder = self.woorden[f"{links}-{rechts}"], self.woorden[links + rechts]
        return (met > zonder) - (met < zonder) if links and rechts else 0

    def echt(self, voor: str, na: str) -> bool:
        if not _AFGEBROKEN.search(voor):  # een los streepje ("la peine -") hoort bij geen woord
            return False
        elders = self._elders(voor, na)
        return elders > 0 if elders else not self.breekt_af


def _tekst(regels: list[str], koppeltekens: Koppeltekens | None = None) -> str:
    """Alinea's: een lege regel of een genummerd onderdeel begint een nieuwe."""
    koppeltekens = koppeltekens or Koppeltekens(regels)
    alineas: list[str] = []
    nieuw = True
    for regel in regels:
        if not regel:
            nieuw = True
            continue
        # "alíneas b) e" + "c) do artigo 178º" is een verwijzing, geen nieuw onderdeel
        verwijzing = bool(alineas) and re.search(r"(?:alíneas?|[a-z]\)\s+(?:e|ou))$", alineas[-1])
        if nieuw or (not verwijzing and re.match(r"^(?:\d{1,2}(?:[).]|\.-)|\d{1,2}\s*[-–—]|[a-z]\))\s", regel)):
            alineas.append(regel)
        elif alineas[-1].endswith("-") and regel[:1].islower():
            alineas[-1] = (alineas[-1] if koppeltekens.echt(alineas[-1], regel) else alineas[-1][:-1]) + regel
        else:
            alineas[-1] += " " + regel
        nieuw = False
    return "\n\n".join(re.sub(r"[ \t]{2,}", " ", a) for a in alineas)


def _opschrift_en_rest(rest: str, volgende: list[str]) -> tuple[str | None, str, int]:
    """(opschrift, eerste tekst, aantal verbruikte vervolgregels) na het nummer van een kop.

    TSC (HN) zet het opschrift in hoofdletters achter het nummer; de Portugese wetboeken zetten
    het tussen haakjes op de volgende regel.
    """
    rest = _VOETTEKEN.sub("", rest).lstrip(" .-–—:")
    if rest and rest == rest.upper() and any(t.isalpha() for t in rest):
        woorden, n = rest, 0
        while n < len(volgende) and volgende[n] and volgende[n] == volgende[n].upper() and not _KOP.match(volgende[n]):
            woorden += " " + volgende[n]
            n += 1
        return woorden.strip(" .-"), "", n
    # Opschrift in hoofdletters met de tekst er op dezelfde regel achter, soms over twee regels.
    for n in range(3):
        samen = " ".join([rest, *volgende[:n]])
        kop = re.match(r"^([A-ZÁÉÍÓÚÑÜ][A-ZÁÉÍÓÚÑÜ ,;]{5,})\.\s*(.*)$", samen)
        if kop:
            return kop.group(1).strip(), kop.group(2), n
    if not rest:
        start = next((n for n, v in enumerate(volgende) if v), None)
        # Portugees wetboek: een korte regel zonder punt vóór "1." is het opschrift.
        if start is not None and start + 1 < len(volgende) and len(volgende[start]) < 90 \
                and volgende[start][-1] not in ".:;,(" and re.match(r"^1\s*[.\-–—]", volgende[start + 1]) \
                and not volgende[start].startswith("("):
            return volgende[start], "", start + 1
        if start is not None and volgende[start].startswith("("):
            for n in range(start + 1, start + 4):
                samen = " ".join(v for v in volgende[start:n] if v)
                if samen.endswith(")"):
                    return samen[1:-1].strip(), "", n
    return None, rest, 0


def _niveautitel(titel: str, volgende: list[str]) -> tuple[str, int]:
    """(titel, aantal verbruikte regels) van een boek- of hoofdstukkop: hoofdletterregels, of in een
    Portugees wetboek een paar gewone regels vlak voor de volgende kop."""
    start = 0
    while start < len(volgende) and not volgende[start]:
        start += 1
    blok: list[str] = []
    for regel in volgende[start:]:
        if not regel or _KOP.match(regel) or _NIVEAU.match(regel):
            break
        blok.append(regel)
    hoofd = 0
    while hoofd < len(blok) and blok[hoofd] == blok[hoofd].upper() and any(t.isalpha() for t in blok[hoofd]):
        hoofd += 1
    na = start + len(blok)
    gewoon = (not titel and 0 < len(blok) <= 3 and na < len(volgende) and blok[0][0] not in "(0123456789"
              and bool(_KOP.match(volgende[na]) or _NIVEAU.match(volgende[na])))
    n = len(blok) if gewoon else hoofd
    if not n:
        return titel, 0
    return " ".join([titel, *blok[:n]]).strip(" .-–"), start + n


def artikelen(regels: list[str], sprong: int = 10, kopjes: bool = False) -> list[Artikel]:
    """De artikelen in volgorde. Staat een wetboek na een inhoudsopgave of promulgatiewet die ook
    'Artigo 1' telt, dan wint de langste reeks."""
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    niveaus: dict[int, str] = {}
    vorige: tuple[int, str] | None = None
    lopend: list[str] | None = None
    i = 0
    while i < len(regels):
        regel = regels[i]
        kop = _KOP.match(regel)
        # Een verwijzing die toevallig vooraan de regel staat ("Artigo 1006º;", "artikel 5 de …") is geen kop.
        if kop and not re.match(r"^\s*[.º°]{0,2}\s*[;,)a-z]", kop.group(3)):
            nummer, achter = int(kop.group(1)), (kop.group(2) or "").strip(" -").lower().rstrip("0123456789")
            if nummer == 1 and not achter and vorige and vorige[0] > 1:
                reeksen.append([])
                vorige = None
            if vorige and nummer > vorige[0] + sprong:  # voetnootcijfer aan het nummer: "Artículo 395" is 39
                nummer = next((nummer // m for m in (10, 100, 1000) if vorige[0] < nummer // m <= vorige[0] + 2), nummer)
            volgt = (vorige is None and nummer == 1) or (vorige is not None and (
                vorige[0] < nummer <= vorige[0] + sprong or (nummer == vorige[0] and achter and achter > vorige[1])))
            if volgt:
                opschrift, eerste, n = _opschrift_en_rest(kop.group(3), regels[i + 1:i + 7])
                pad = " › ".join(niveaus[r] for r in sorted(niveaus)) or None
                lopend = [eerste] if eerste else []
                label = f"{nummer}-{achter.upper()}" if len(achter) == 1 else f"{nummer} {achter}".strip()
                reeksen[-1].append((Artikel(nummer=label, opschrift=opschrift, tekst="", pad=pad), lopend))
                vorige = (nummer, achter)
                i += 1 + n
                continue
        if kopjes and _is_kopje(regel):
            na = i + 1
            while na < len(regels) and (not regels[na] or _is_kopje(regels[na])):
                na += 1
            if na < len(regels) and _KOP.match(regels[na]):
                niveaus[8] = " ".join(" ".join(regels[i:na]).split())
                lopend = None
                i = na
                continue
        niveau = None if re.search(r"\t\s*\d+$", regel) else _NIVEAU.match(regel)  # inhoudsopgave
        if niveau:
            woord, telwoord = niveau.group(1).upper(), niveau.group(2)
            rang = _RANG.get(woord, 4)
            if woord == "PARTE" and telwoord in ("GERAL", "ESPECIAL"):
                rang = 0.5  # deel binnen een boek: het volgende boek wist het
            titel, n = _niveautitel(niveau.group(3).strip(" .-–"), regels[i + 1:i + 7])
            i += n
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = f"{niveau.group(1)} {telwoord} {titel}".strip()
            lopend = None
        elif _SLOTKOP.match(regel):
            lopend = None
        elif lopend is not None:
            lopend.append(regel)
        i += 1
    # Een inhoudsopgave telt net zoveel artikelen als het wetboek; de meeste tekst wint.
    beste = max(reeksen, key=lambda reeks: sum(len(r) for _, tekstregels in reeks for r in tekstregels))
    uit = []
    koppeltekens = Koppeltekens(regels)
    for artikel, tekstregels in beste:
        artikel.tekst = _tekst(tekstregels, koppeltekens) or (artikel.opschrift or "")
        if artikel.tekst:
            uit.append(artikel)
    return uit


# kleinste korps (in punten) van de wettekst zelf; alles kleiner is voetnoot of kopregel
_KORPS = {"pe-constitucion": 7.4, "pe-civil": 9.0}


def _kop_als_eerste_alinea(lijst: list[Artikel]) -> list[Artikel]:
    """KH: "Article 5: Use of Khmer name", met de tekst na een witregel."""
    for a in lijst:
        kop, sep, rest = a.tekst.partition("\n\n")
        if sep and len(kop) < 120 and kop[-1] not in ".;:":
            a.opschrift, a.tekst = kop, rest
    return lijst


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    url, versie = BRONNEN[wet_id]
    if wet_id in _KORPS:
        paginas = pdftekst.grote_regels(data, _KORPS[wet_id])
    else:
        paginas = pdftekst.regels(data, opmaak=wet_id == "cv-constituicao")  # anders verschuiven de letters a), b)
    if wet_id in _OPSCHONEN:
        paginas = _OPSCHONEN[wet_id](paginas)
    regels = _regels(paginas, wet_id in _VOETNOTEN_PER_ARTIKEL)
    if wet_id in _KOPJES:
        regels = _zonder_voetcijfers(regels)
    lijst = artikelen(regels, kopjes=wet_id in _KOPJES)
    if wet_id == "kh-companies":
        lijst = _kop_als_eerste_alinea(lijst)
    return Geparseerd(
        wet_id=wet_id,
        titel=titel or wet_id,
        versie=versie,
        bron_url=url,
        artikelen=lijst,
        ruw=data,
        ruw_extensie="pdf",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    return parse(_haal(BRONNEN[wet_id][0]), wet_id, titel=titel)
