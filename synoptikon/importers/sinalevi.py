"""CR: SINALEVI (Sistema Nacional de Legislación Vigente, Procuraduría General de la República), geldende tekst per norm.

sinalevi.go.cr is een zoek-app; de tekst van een norm komt uit twee POST-verzoeken (zoals de eigen pagina ze doet):
`/ResultadosNormativa/_CargarTextoCompleto` met `idFichaNorma=<id>&version=-1` antwoordt met een doorverwijzing
(`{"redireccionar":true,"direccion":"/ResultadosNormativa/Informacion?param1=<id>&param2=<versie>&param3=1"}`);
hetzelfde verzoek met `version=<versie>` geeft `{"html": …}` met de volledige tekst (Constitución ca. 0,9 MB, Código Civil
ca. 3,7 MB). Id = het nummer van de norm (`param1`; 871 = Constitución Política, 15437 = Código Civil). robots.txt bestaat
niet (404).

Opbouw van de tekst (Word-export, regels hard afgebroken): per artikel `ARTÍCULO 1º.-` of `ARTÍCULO 1º.` gevolgd door de
tekst, daarna de annotatie `(Así reformado por Ley …)` en de regel ` Ficha Artículo N`. Vóór een artikel staan de koppen
(`TITULO I`, `Capítulo Único`, `SECCIÓN II`) met hun naam op de volgende regel(s). Annotaties vallen weg; van een
vervallen artikel blijft de annotatie `(Derogado …)` als tekst staan.
"""
from __future__ import annotations

import html
import json
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.sinalevi.go.cr"
_TEKST = BASIS + "/ResultadosNormativa/_CargarTextoCompleto"
_FICHA = re.compile(r"^\s*Ficha Art[ií]culo\b.*$", re.M)
# Koppen staan in de bron in hoofdletters (of als "Capítulo Único"). De tekst is hard afgebroken, dus een gewone zin die
# na een regeleinde met "artículo 73" of "título, ese derecho" verdergaat is geen kop: daarom niet hoofdletterongevoelig.
# Een artikelkop is "ARTÍCULO 5" of "Artículo 5" met een punt of streep erna ("Artículo 38.—", "Artículo 522-", "Artículo78.-",
# "Artículo.530-").
_ARTIKELKOP = (r"(?:ART[ÍI]CULO\s+(?=\d)|Art[íi]culo\.?\s*(?=\d+(?:\s*(?:bis|ter|quater|quinquies|sexies))?\s*[º°o]?\s*[-.–—]))")
# Zonder leesteken ("Artículo 339 Sera reprimido") alleen na de regel die het vorige artikel afsluit, met hooguit een
# opschrift ertussen: anders kan het een verwijzing zijn die de bron midden in een zin afbreekt.
_KALE_KOP = re.compile(r"^([ \t]*Ficha Art[ií]culo\b.*\n\s*(?:[A-ZÁÉÍÓÚÑ][^\W\d_]*(?:[ \t]+[^\W\d_]+){0,8}[ \t\r]*\n\s*)?Art[íi]culo[ \t]+\d+)(?=[ \t]+[A-ZÁÉÍÓÚÑ][a-záéíóúñ])", re.M)
_ARTIKEL = re.compile(rf"^\s*{_ARTIKELKOP}(\d+(?:\s*(?:bis|ter|quater|quinquies|sexies|BIS|TER))?)\s*[º°o]?\s*[-.–—]*\s*", re.M)
# Een kop in kleine letters ("Capítulo Único") staat alleen op zijn regel, met hooguit een nummer en leesteken.
_NR = (r"(?=[ \t]*(?:(?:[IVXL]+|\d+|[ÚUúu](?:nico|NICO)|[Pp]rimer[oa]?|[Ss]egund[oa])(?!\w))?[ \t]*[.:]?[ \t\r]*$)")
_WOORD = (r"(?:T[ÍI]TULO|LIBRO|PARTE|SECCI[ÓO]N|CAP[ÍI]TULO|DISPOSICIONES|"
          rf"(?:T[íi]tulo|Libro|Secci[óo]n|Cap[íi]tulo){_NR})(?!\w)")
# Een overgangsbepaling: "TRANSITORIO", of "Transitorio" met wat een kop erachter heeft (".-", "(artículo 171)", "I").
_TRANSITORIO = (r"(?:TRANSITORIOS?\b|Transitorios?(?=[ \t]*(?:[.:(\-–—]|(?:[IVXL]+|\d+|[ÚUúu]nico)[ \t]*[.:\-–—]?[ \t\r]*$"
                r"|de la ley|\r?$)))")
_GRENS = rf"(?:{_WOORD}|{_TRANSITORIO})"
_KOP = re.compile(rf"^\s*({_WOORD})", re.M)
_EINDE = re.compile(rf"^\s*(?:{_ARTIKELKOP}|{_GRENS}|De la vigencia)", re.M)
_STOP = re.compile(rf"^\s*(?:Ficha Art[ií]culo\b|{_GRENS})", re.M)
# "inciso c), de la Ley …": dat haakje sluit de annotatie niet
_LID = r"\b(?:incisos?|aparte|punto)\s+[0-9a-zñ]{1,2}\)(?:\s*(?:,|y)\s*[0-9a-zñ]{1,2}\))*(?=\s*[,;]|\s+(?:de|del|y|es|incisos?)\b)"
# Ook: "(NOTA: …)" en wat het constitutioneel hof wijzigde, "(Texto modificado por resolución de la Sala …)".
_OPMERKING = (r"NOTA\s*:|As[ií]\s+variada\s+su\s+numeraci|Texto\s+(?:as[ií]\s+)?modificado\s+por|Por\s+Resoluci[óo]n\s+de\s+la\s+Sala|"
              r"Por\s+Ley\s+N\s*[°º.o]|El\s+art[íi]culo\s+transitorio\s+de\s+la\s+Ley")
_ANNOTATIE = re.compile(r"\(+\s*(?:As[ií]\s+(?:reformad|adicionad|modificad|derogad|corrid)|Reformad|Adicionad|Modificad|Derogad|Corrid|"
                        rf"Anteriormente|Interpretad|Declarad|Corregid|{_OPMERKING})(?:{_LID}|[^()]|\([^()]*\))*"
                        # soms ontbreekt het sluithaakje en begint meteen de volgende opmerking
                        rf"(?:\)(?:[ \t]*\.(?=[ \t\r]*$))?|(?=\(\s*(?:{_OPMERKING})))", re.I | re.S | re.M)
# Een redactienoot of uitleg van het constitutioneel hof citeert soms een hele wetswijziging, met "Artículo 417- (…)" aan het begin van een regel.
_NOTA = re.compile(rf"\(\s*(?:Nota\s+(?:de\s+)?Sinalevi|La Sala Constitucional,?\s+mediante|Mediante\s+resoluci[óo]n\s+de\s+la\s+Sala|V[ée]ase\s+el\s+estudio|Interpretado\s+por\s+la\s+Sala)(?:{_LID}|(?<=[\s\"“.…:;])(?:\d{{1,2}}|[a-z])\)(?=\s)|(?!Ficha Art)[^()]|\([^()]*\))*\)", re.I)
_TITEL = re.compile(r'id="h1-Size">\s*(.*?)\s*</h1>', re.S)


def _platte_tekst(h: str) -> str:
    h = re.sub(r"<style.*?</style>|<script.*?</script>", "", h, flags=re.S)
    t = re.sub(r"<(?:p|div|br|h\d|li|tr)\b[^>]*>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    t = re.sub(r"[ \t]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t)


def _alinea(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def _tekst(body: str) -> str:
    body = _ANNOTATIE.sub("", body)
    # een artikel eindigt waar een volgende kop of een overgangsbepaling begint
    body = _EINDE.split(body, maxsplit=1)[0]
    # een lid begint na een regel die op een punt eindigt en zelf met een cijfer of letter plus haakje of punt opent
    alineas: list[str] = []
    for regel in body.split("\n"):
        if not regel.strip():
            continue
        if alineas and re.match(r"\s*(?:\d{1,2}|[a-z])\s*[).-]\s", regel) and alineas[-1].rstrip().endswith((".", ":", ";")):
            alineas.append(regel)
        else:
            alineas[-1:] = [alineas[-1] + " " + regel] if alineas else [regel]
    tekst = "\n\n".join(a for a in (_alinea(x) for x in alineas) if a)
    return re.sub(r"(?<=\.)\s+\.$", "", tekst)  # de punt die na een weggehaalde annotatie overblijft


# rang van een kop: een nieuwe kop vervangt alles vanaf zijn eigen rang
_RANGEN = (("LIBRO", 0), ("PARTE", 0), ("T", 1), ("D", 1), ("CAP", 2), ("SEC", 3))


def _rang(kop: str) -> int:
    return next((n for begin, n in _RANGEN if kop.upper().startswith(begin)), 2)


def _met_kop(pad: list[str], kop: str) -> list[str]:
    return [k for k in pad if _rang(k) < _rang(kop)] + [kop]


def _volgt(ms: list[re.Match]) -> list[re.Match]:
    """Zonder de artikelen van andere wetten die een wijzigingsbepaling aanhaalt ("Artículo 543.- …" tussen 184 en 185):
    een sprong van meer dan honderd, of terug, die verderop gewoon weer wordt opgepakt. Staan twee artikelen in de bron
    verwisseld (5 vóór 4 in het Código Penal), dan blijven ze allebei staan."""
    nummers = [int(re.match(r"\d+", m.group(1)).group()) for m in ms]
    uit: list[re.Match] = []
    gehad: set[int] = set()
    vorige = 0
    for i, m in enumerate(ms):
        n = nummers[i]
        terug = any(vorige <= x <= vorige + 5 for x in nummers[i + 1:i + 40])
        verwisseld = vorige - 5 <= n < vorige and n not in gehad
        if uit and terug and not verwisseld and not vorige <= n <= vorige + 100:
            continue
        uit.append(m)
        gehad.add(n)
        vorige = n
    return uit


def _koppen(blok: str) -> list[str]:
    """Koppen uit het blok tussen twee artikelen: een regel die met TITULO/CAPÍTULO/… begint, plus de naamregels erna."""
    items: list[list[str]] = []
    for regel in blok.split("\n"):
        r = regel.strip()
        if not r:
            continue
        # "CAPÍTULO I" met daaronder "DISPOSICIONES GENERALES": dat is de naam van het hoofdstuk, geen eigen kop
        naam = items and len(items[-1]) == 1 and r.upper().startswith("DISPOSICIONES") and len(items[-1][0].split()) <= 2
        if _KOP.match(r) and not naam:
            items.append([r])
        elif items and len(items[-1]) < 3 and len(r) < 90 and "(" not in r:
            items[-1].append(r)
    return [_alinea(" ".join(i)) for i in items]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    j = json.loads(data)
    h = j["html"]
    t = _platte_tekst(h)
    kop = _TITEL.findall(h)
    versie_m = re.search(r"Versi[oó]n de la Norma:\s*(\d+) de (\d+)", t)
    naam = titel or (html.unescape(kop[-1]).strip() if kop else wet_id)
    # de overgangsbepalingen van een norm volgen op het laatste artikel en zijn geen artikelen van de hoofdtekst
    t = re.split(r"^\s*DISPOSICIONES TRANSITORIAS\b", t, maxsplit=1, flags=re.M)[0]
    t = _KALE_KOP.sub(r"\1.-", _NOTA.sub("", t.replace("(*)", "")))
    ms = _volgt(list(_ARTIKEL.finditer(t)))
    pad: list[str] = []
    artikelen: list[Artikel] = []
    gezien: set[str] = set()
    voor = t[:ms[0].start()] if ms else ""
    for k in _koppen(_ANNOTATIE.sub("", voor)):
        pad = _met_kop(pad, k)
    for i, m in enumerate(ms):
        eind = ms[i + 1].start() if i + 1 < len(ms) else len(t)
        segment = t[m.end():eind]
        # het segment is tekst van het artikel, dan (soms) de Ficha-regel, dan de koppen van wat volgt
        stop = _STOP.search(segment)
        body, rest = (segment[:stop.start()], segment[stop.start():]) if stop else (segment, "")
        nummer = re.sub(r"\s+", " ", m.group(1)).strip().lower()
        tekst = _tekst(body)
        # vervallen: alleen de annotatie staat er nog (soms met de aanhef van een opsomming ervoor), en die zegt dat
        if not tekst or tekst.endswith(":"):
            vervallen = next((a for a in _ANNOTATIE.findall(body) if re.match(r"\(\s*(?:As[ií]\s+)?derogad", a, re.I)), "")
            tekst = f"{tekst} {_alinea(vervallen)}".strip()
        if tekst and nummer not in gezien:
            gezien.add(nummer)
            artikelen.append(Artikel(nummer=nummer, tekst=tekst, pad=" › ".join(pad) or None))
        for k in _koppen(_FICHA.sub("", _ANNOTATIE.sub("", rest))):
            pad = _met_kop(pad, k)
    versie = date.today().isoformat()
    ruw = data
    g = Geparseerd(wet_id=wet_id, titel=naam, versie=versie, bron_url=bron_url or f"{BASIS}/ResultadosNormativa/Informacion?param1={wet_id}",
                   artikelen=artikelen, ruw=ruw, ruw_extensie="json")
    if versie_m:
        g.versie = f"{date.today().isoformat()} (versie {versie_m.group(1)} van {versie_m.group(2)})"
    return g


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=240.0) as c:
        r = c.post(_TEKST, data={"idFichaNorma": wet_id, "version": "-1", "busqueda": ""})
        r.raise_for_status()
        m = re.search(r"param2=(\d+)", r.json().get("direccion", ""))
        if not m:
            raise ValueError(f"SINALEVI: geen versie voor norm {wet_id}")
        r = c.post(_TEKST, data={"idFichaNorma": wet_id, "version": m.group(1), "busqueda": ""})
        r.raise_for_status()
    return parse(r.content, wet_id, f"{BASIS}/ResultadosNormativa/Informacion?param1={wet_id}&param2={m.group(1)}&param3=1", titel)
