"""UY: IMPO (Centro de Información Oficial, Normativa y Avisos Legales del Uruguay), de Constitución als HTML.

`https://www.impo.com.uy/bases/constitucion/1967-1967` geeft de geldende tekst van de Constitución de la República
(1967, met de wijzigingen tot en met 2004) in één pagina van ca. 340 kB; de server is traag (ca. 20 s). robots.txt
vraagt Crawl-delay 10 (`http.HOST_TUSSENTIJD`) en sluit /bases/ niet uit. Id = het pad onder /bases/ (`constitucion/1967-1967`).

Opbouw: kopregels in `<h3 class="resultado"><pre>SECCION I - DE LA NACION Y SU SOBERANIA<br>CAPITULO I<br></pre></h3>`, daarna per
artikel `<a name="N"></a><h4><a href=…> Artículo N</a></h4><pre>tekst</pre>` en daarna `<pre class="italica">` met noten
en verwijzingen (die vallen weg). De tekst staat in vaste regelbreedte met inspringing: een alinea of lid begint met
een nieuwe regel na een lege regel of met een letter of cijfer als `A)`, `1°)`. De pagina is iso-8859-1 terwijl de
meta-tag utf-8 zegt; de bytes worden eerst als utf-8 geprobeerd.

De Código Civil staat niet als open tekst op IMPO (de pagina /codigo-civil/ is een verkoopfolder van de betaalde
uitgave); die ontbreekt dus.
"""
from __future__ import annotations

import html
import re
from datetime import date

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://www.impo.com.uy/bases/"
_KOP = re.compile(r'<h3 class="resultado">\s*<pre>(.*?)</pre>\s*</h3>', re.S)
_ARTIKEL = re.compile(r'<a name="[^"]*" id="[^"]*"></a>\s*<h4><a [^>]*>\s*(?:Art[ií]culo|Art\.)\s*([^<]*?)\s*</a></h4>\s*<pre>(.*?)</pre>', re.S | re.I)
_TEL = re.compile(r"<(?:h3 class=\"resultado\"|a name=)")
_PUBLICATIE = re.compile(r"Fecha de Publicaci[oó]n:\s*(\d\d)/(\d\d)/(\d{4})")


def _decodeer(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _tekst(pre: str) -> str:
    pre = re.sub(r"<br\s*/?>", "\n", pre)
    pre = html.unescape(re.sub(r"<[^>]+>", "", pre)).replace("\xa0", " ")
    alineas: list[str] = []
    huidig: list[str] = []
    for regel in pre.split("\n"):
        if not regel.strip():
            if huidig:
                alineas.append(" ".join(huidig))
                huidig = []
            continue
        # een nieuw lid: een letter of cijfer met haakje, zoals `A)` of `1°)`
        if huidig and re.match(r"\s*(?:[A-Z]|\d{1,2}[°º]?)\)\s", regel):
            alineas.append(" ".join(huidig))
            huidig = []
        huidig.append(regel.strip())
    if huidig:
        alineas.append(" ".join(huidig))
    return "\n\n".join(re.sub(r"\s+", " ", a) for a in alineas)


def _kop(pre: str) -> list[str]:
    regels = [re.sub(r"\s+", " ", html.unescape(r)).strip() for r in re.split(r"<br\s*/?>", pre)]
    return [r for r in regels if r]


def parse(data: bytes, wet_id: str, bron_url: str | None = None, titel: str | None = None) -> Geparseerd:
    t = _decodeer(data)
    pad: list[str] = []
    artikelen: list[Artikel] = []
    # lopen langs koppen en artikelen in documentvolgorde
    gebeurtenissen = sorted([(m.start(), "kop", m) for m in _KOP.finditer(t)] + [(m.start(), "art", m) for m in _ARTIKEL.finditer(t)],
                            key=lambda x: x[0])
    for _, soort, m in gebeurtenissen:
        if soort == "kop":
            regels = _kop(m.group(1))
            # "SECCION I - …" start een nieuwe sectie; "CAPITULO II" vervangt alleen het hoofdstuk
            if regels and regels[0].upper().startswith(("SECCION", "SECCIÓN")):
                pad = [regels[0]] + regels[1:2]
            else:
                pad = pad[:1] + regels[:1]
        else:
            nummer = re.sub(r"\s+", " ", m.group(1)).strip().lower().replace("º", "").replace("°", "")
            tekst = _tekst(m.group(2))
            if nummer and tekst:
                artikelen.append(Artikel(nummer=nummer, tekst=tekst, pad=" › ".join(pad) or None))
    d = _PUBLICATIE.search(t)
    versie = f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else date.today().isoformat()
    titel = titel or "Constitución de la República Oriental del Uruguay"
    return Geparseerd(wet_id=wet_id, titel=titel, versie=versie, bron_url=bron_url or BASIS + wet_id, artikelen=artikelen,
                      ruw=data, ruw_extensie="html")


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    url = BASIS + wet_id
    with client(timeout=180.0) as c:
        r = c.get(url)
        r.raise_for_status()
    return parse(r.content, wet_id, url, titel)
