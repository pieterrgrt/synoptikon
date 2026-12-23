"""Registerregels voor Marokko (#203). Bron: Adala, zie `adala.py`; de id is "<map>/<documentnummer>".

Franse vertaling van het ministerie van Justitie, geconsolideerd tot de datum op het voorblad. Het IPR staat in het dahir
van 12 augustus 1913 over de burgerlijke staat van vreemdelingen (map 415, document 5959), nog niet opgenomen.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [Wet("MA", afk, "adala", id_, titel, systematiek=True) for afk, id_, titel in (
    (None, "415/2030", "Dahir formant Code des obligations et des contrats"),
    ("CstMA", "752/2045", "Constitution du Royaume du Maroc (2011)"),
    ("CCom", "423/2078", "Code de commerce"),
    ("LSA", "423/2080", "Loi n° 17-95 relative aux sociétés anonymes"),
    ("LSARL", "423/2081", "Loi n° 5-96 sur la société en nom collectif, la société en commandite, la SARL et la société en participation"),
    ("LPC", "423/2082", "Loi n° 31-08 édictant des mesures de protection du consommateur"),
    ("LConc", "423/2079", "Loi n° 104-12 relative à la liberté des prix et de la concurrence"),
    ("LSM", "423/2102", "Loi n° 21-18 relative aux sûretés mobilières"),
    ("CPC", "415/2031", "Code de procédure civile"),
    ("LArb", "415/9338", "Loi n° 95-17 relative à l'arbitrage et à la médiation conventionnelle"),
    ("CDR", "425/2122", "Code des droits réels"),
    ("CFam", "433/2166", "Code de la famille"),
    ("CT", "420/2069", "Code du travail"),
    ("CP", "424/2105", "Code pénal"),
    ("LDP", "781/2034", "Loi n° 09-08 relative à la protection des personnes physiques à l'égard du traitement des données à caractère personnel"),
)]
