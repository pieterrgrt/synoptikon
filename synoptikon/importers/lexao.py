"""AO: wetten van Angola als markdown van LEX.AO, een gratis openbare verzameling (#317).

``<pagina>.md`` is door de site zelf voor machines bedoeld (lex.ao/llms.txt; robots.txt sluit alleen pdf's uit,
23-12-2026). Het id is het pad onder ``/docs/``.
"""
from __future__ import annotations

import re

from . import Artikel, Geparseerd
from .http import client

BASIS = "https://lex.ao/docs"
_KOP = re.compile(r"^(?:#{1,6}\s*)?\**\s*(?:Artigo|ARTIGO)\s+(\d{1,4})\.?\s*[º°o]?(\s*-\s*[A-Z])?\s*\.?\**\s*(?:\((.*?)\)\.?)?(?:\(\d{1,3}\))?\**\s*$")
# "### Artigo 176.º (Tomada de Reféns) 1. É punido…": kop en eerste lid op één regel
_KOP_MET_TEKST = re.compile(r"^#{1,6}\s*Artigo\s+(\d{1,4})\.?\s*[º°o]?(\s*-\s*[A-Z])?\s*\((.*?)\)\s+(\S.*)$")
_SITEKOP = re.compile(r"^#{1,6}\s+(?:LIVRO|PARTE|TÍTULO|CAPÍTULO|SECÇÃO|SUBSECÇÃO|LEI|CÓDIGO|ANEXO|Artigos com|Detalhes|Assunto|Conteúdo|Lei n|Descarregar|Download)", re.I)
_NIVEAUS = {"LIVRO": 0, "PARTE": 0, "TÍTULO": 1, "CAPÍTULO": 2, "SECÇÃO": 3, "SUBSECÇÃO": 4}
_NIVEAU = re.compile(r"^(?:#{1,6}\s*)?\**\s*(LIVRO|PARTE|TÍTULO|CAPÍTULO|SECÇÃO|SUBSECÇÃO)\s+[IVXLC\d]+\b[\s—–.:-]*(.*?)\**$")


def artikelen(tekst: str) -> list[Artikel]:
    """Voor een wetboek staat de goedkeuringswet, met een eigen "Artigo 1.º": de reeks met de meeste tekst telt."""
    # een lang opschrift loopt soms door op de volgende regel
    tekst = re.sub(r"(?m)^(#{1,6}\s*Artigo[^\n]*\([^)\n]*)\n+(?:#{1,6}\s*)?(?=[^\n]*\))", r"\1 ", tekst)
    reeksen: list[list[tuple[Artikel, list[str]]]] = [[]]
    niveaus: dict[int, str] = {}
    lopend: list[str] | None = None
    open_niveau: int | None = None
    for regel in tekst.split("\n"):
        regel = regel.strip()
        if not regel or regel == "---":
            continue
        kop = _KOP.match(regel) or _KOP_MET_TEKST.match(regel)
        if kop:
            nummer = kop.group(1) + (kop.group(2) or "").replace(" ", "")
            lopend = []
            pad = " › ".join(niveaus[r] for r in sorted(niveaus)) or None
            if nummer == "1" and reeksen[-1]:
                reeksen.append([])
            reeksen[-1].append((Artikel(nummer=nummer, opschrift=(kop.group(3) or "").strip() or None, tekst="", pad=pad), lopend))
            open_niveau = None
            if kop.re is _KOP_MET_TEKST:
                lopend.append(kop.group(4))
            continue
        niveau = _NIVEAU.match(regel)
        if niveau:
            rang = _NIVEAUS[niveau.group(1)]
            for r in [r for r in niveaus if r >= rang]:
                del niveaus[r]
            niveaus[rang] = regel.strip("#* ")
            open_niveau = None if niveau.group(2) else rang
            lopend = None
            continue
        kaal = regel.strip("#* ")
        if open_niveau is not None and kaal == kaal.upper():
            niveaus[open_niveau] += " " + kaal
        elif lopend is not None:
            # de ondertekening sluit de wet af; wat volgt zijn bijlagen
            if kaal.startswith(("Vista e aprovada", "Visto e aprovado", "Publique-se")):
                lopend = None
            elif not regel.startswith("Para descarregar o PDF") and not _SITEKOP.match(regel):
                schoon = re.sub(r"^(?:#{1,6}\s+|- )", "", regel.replace("**", ""))
                if regel.startswith("#") and lopend:  # een afgebroken zin die als kopje is opgemaakt
                    lopend[-1] += " " + schoon
                else:
                    lopend.append(schoon)
    beste = max(reeksen, key=lambda reeks: sum(len(x) for _, t in reeks for x in t))
    for artikel, regels in beste:
        artikel.tekst = "\n\n".join(regels)
        if not artikel.tekst and (artikel.opschrift or "").lower() == "revogado":  # "Artigo 192.º (Revogado)(30)"
            artikel.opschrift, artikel.tekst = None, "(Revogado)"
    # een artikel dat twee keer in de bron staat (eerst afgebroken): het volledigste telt
    uniek: dict[str, Artikel] = {}
    for a, _ in beste:
        if a.tekst and len(a.tekst) > len(uniek[a.nummer].tekst if a.nummer in uniek else ""):
            uniek[a.nummer] = a
    return list(uniek.values())


def parse(data: bytes, wet_id: str, titel: str | None = None) -> Geparseerd:
    tekst = data.decode("utf-8")
    # na de aanhef: de wet begint na "## Conteúdo do Diploma"
    tekst = tekst.split("## Conteúdo do Diploma", 1)[-1]
    return Geparseerd(
        wet_id=wet_id, titel=titel or wet_id, versie="zoals gepubliceerd (LEX.AO)", bron_url=f"{BASIS}/{wet_id}/",
        artikelen=artikelen(tekst), ruw=data, ruw_extensie="md",
    )


def haal_op(wet_id: str, titel: str | None = None) -> Geparseerd:
    with client(timeout=120.0) as c:
        r = c.get(f"{BASIS}/{wet_id}.md")
        r.raise_for_status()
        return parse(r.content, wet_id, titel=titel)
