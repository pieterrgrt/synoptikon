"""Register van de Europese stelsels die niet in het basisregister staan (regio "europa").

Per stelsel alleen de kern: grondwet, burgerlijk wetboek, handels- en consumentenrecht, burgerlijke
rechtsvordering, strafwetboek en IPR, voor zover er een open, machineleesbare bron is.

Bronnen per stelsel en waarom:

* AT: RIS (Bundeskanzleramt), geltende Fassung van de hele wet op één pagina, de URL die de OGD-API
  (data.bka.gv.at) zelf als `GesamteRechtsvorschriftUrl` geeft; geconsolideerd.
* DK: Retsinformation, LexDania-XML via ELI. Geconsolideerd per lovbekendtgørelse (LBK): het register wijst
  naar de laatste LBK; wijzigingswetten van daarna zijn pas verwerkt in de volgende LBK, en dan moet de id
  hier mee. Denemarken heeft geen burgerlijk wetboek (Danske Lov 1683 geldt nog in enkele artikelen); het
  vermogensrecht staat in losse wetten, dus geen hoofdwet.
* FI: Finlex open data (opendata.finlex.fi, Oikeusministeriö), Akoma Ntoso, geconsolideerd (*ajantasa*);
  vrij herbruikbaar (CC BY 4.0). Ook Finland heeft geen burgerlijk wetboek. De oude *kaaret* uit het Zweedse
  Rijkswetboek van 1734 en de rikoslaki hebben een id met achtervoegsel ("1734/4-000", "1889/39-001").
* NO: Lovdata, de gratis dataset "Gjeldende lover" (api.lovdata.no, NLOD 2.0): één tar.bz2 van ±6 MB met
  alle geldende wetten als XHTML, bijgewerkt; geconsolideerd. De pagina's op lovdata.no zelf niet (daar is
  automatisch ophalen niet de bedoeling). Geen burgerlijk wetboek; Christian V's Norske Lov (1687) geldt nog
  in enkele artikelen en is niet opgenomen.
* SE: Riksdagens öppna data (data.riksdagen.se), SFS in de geconsolideerde stand van Regeringskansliet
  (SFST), als JSON met HTML; versie is de ondertitel "t.o.m. SFS …". Geen burgerlijk wetboek; de balkar
  (rättegångsbalken, brottsbalken) zijn de resten van het Rijkswetboek van 1734 en zijn opvolgers.
* PT: Procuradoria-Geral Distrital de Lisboa (pgdlisboa.pt), versão actualizada als HTML, 100 artikelen per
  pagina; geconsolideerd, maar geen officiële bron. Het Diário da República heeft geconsolideerde wetgeving
  alleen in een JavaScript-toepassing zonder open API. Het Código Civil is 24 pagina's (±12 MB verkeer).
* HR: Narodne novine (nn.hr), ELI-HTML per uitgave (`/eli/sluzbeni/jaar/nummer/akt`), met de
  metadata ook als JSON-LD/RDF. Van de kernwetten zijn de apart uitgegeven pročišćeni tekst-varianten
  genomen waar die bestaan (Ustav 2010, ZPP 2011, ZTD 2011); ZOO, ZZP en ZMPP zijn de bekendmakingen zelf.
  robots.txt staat alles toe behalve enkele losse pagina's; de data-accesspagina vraagt om hoogstens drie
  verzoeken per seconde. Er is geen machineleesbare lijst van geldende wetten (het kazalo-bestand geeft
  404). BG heeft geen importer: zie `bronnen_wereld.py`.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    # AT: ABGB en de wetten eromheen (RIS, Gesetzesnummer)
    Wet("AT", None, "ris", "10001622", "Allgemeines bürgerliches Gesetzbuch"),
    *[Wet("AT", afk, "ris", nr, t, systematiek=True) for afk, nr, t in [
        ("B-VG", "10000138", "Bundes-Verfassungsgesetz"),
        ("UGB", "10001702", "Unternehmensgesetzbuch"),
        ("KSchG", "10002462", "Konsumentenschutzgesetz"),
        ("ZPO", "10001699", "Zivilprozessordnung"),
        ("IPRG", "10002426", "Bundesgesetz über das internationale Privatrecht (IPR-Gesetz)"),
        ("StGB", "10002296", "Strafgesetzbuch"),
    ]],
    # DK: de wetten die het vermogensrecht dragen (Retsinformation, ELI van de laatste LBK)
    *[Wet("DK", afk, "retsinformation", eli, t, systematiek=True) for afk, eli, t in [
        ("grl.", "lta/1953/169", "Danmarks Riges Grundlov"),
        ("aftl.", "lta/2016/193", "Aftaleloven (lov om aftaler og andre retshandler på formuerettens område)"),
        ("kbl.", "lta/2021/1853", "Købeloven (lov om køb)"),
        ("forbrugeraftalel.", "lta/2025/1184", "Forbrugeraftaleloven (lov om forbrugeraftaler)"),
        ("EAL", "lta/2025/1080", "Erstatningsansvarsloven (lov om erstatningsansvar)"),
        ("forældelsesl.", "lta/2015/1238", "Forældelsesloven (lov om forældelse af fordringer)"),
        ("selskabsl.", "lta/2025/331", "Selskabsloven (lov om aktie- og anpartsselskaber)"),
        ("rpl.", "lta/2025/1298", "Retsplejeloven (lov om rettens pleje)"),
        ("strfl.", "lta/2025/1294", "Straffeloven"),
    ]],
    # FI: de wetten die het vermogensrecht dragen (Finlex, jaar/nummer van de oorspronkelijke wet)
    *[Wet("FI", afk, "finlex", id, t, systematiek=True) for afk, id, t in [
        ("PL", "1999/731", "Suomen perustuslaki"),
        ("OikTL", "1929/228", "Oikeustoimilaki (laki varallisuusoikeudellisista oikeustoimista)"),
        ("KL", "1987/355", "Kauppalaki"),
        ("KSL", "1978/38", "Kuluttajansuojalaki"),
        ("VahL", "1974/412", "Vahingonkorvauslaki"),
        ("VanhL", "2003/728", "Laki velan vanhentumisesta"),
        ("OYL", "2006/624", "Osakeyhtiölaki"),
        ("OK", "1734/4-000", "Oikeudenkäymiskaari"),
        ("RL", "1889/39-001", "Rikoslaki"),
    ]],
    # NO: de wetten die het vermogensrecht dragen (Lovdata, datumcode van de wet)
    *[Wet("NO", afk, "lovdata", id, t, systematiek=True) for afk, id, t in [
        ("Grl.", "1814-05-17-0", "Kongeriket Norges Grunnlov"),
        ("avtl.", "1918-05-31-4", "Avtaleloven (lov om avslutning av avtaler, om fuldmagt og om ugyldige viljeserklæringer)"),
        ("kjl.", "1988-05-13-27", "Kjøpsloven (lov om kjøp)"),
        ("fkjl.", "2002-06-21-34", "Forbrukerkjøpsloven (lov om forbrukerkjøp)"),
        ("skl.", "1969-06-13-26", "Skadeserstatningsloven (lov om skadeserstatning)"),
        ("foreldelsesl.", "1979-05-18-18", "Foreldelsesloven (lov om foreldelse av fordringer)"),
        ("asl.", "1997-06-13-44", "Aksjeloven (lov om aksjeselskaper)"),
        ("tvl.", "2005-06-17-90", "Tvisteloven (lov om mekling og rettergang i sivile tvister)"),
        ("strl.", "2005-05-20-28", "Straffeloven (lov om straff)"),
    ]],
    # SE: de wetten die het vermogensrecht dragen (Riksdagen, SFS-nummer)
    *[Wet("SE", afk, "riksdagen", id, t, systematiek=True) for afk, id, t in [
        ("RF", "1974:152", "Regeringsformen"),
        ("AvtL", "1915:218", "Avtalslagen (lag om avtal och andra rättshandlingar på förmögenhetsrättens område)"),
        ("KöpL", "1990:931", "Köplagen"),
        ("KKL", "2022:260", "Konsumentköplagen"),
        ("SkL", "1972:207", "Skadeståndslagen"),
        ("PreskL", "1981:130", "Preskriptionslagen"),
        ("ABL", "2005:551", "Aktiebolagslagen"),
        ("RB", "1942:740", "Rättegångsbalken"),
        ("BrB", "1962:700", "Brottsbalken"),
    ]],
    # PT: Código Civil en de wetten eromheen (PGDL, nid)
    *[Wet("PT", afk, "pgdl", nid, t, systematiek=afk is None) for afk, nid, t in [
        (None, "775", "Código Civil (Decreto-Lei n.º 47344/66)"),
        ("CRP", "4", "Constituição da República Portuguesa"),
        ("CSC", "524", "Código das Sociedades Comerciais"),
        ("LDC", "726", "Lei de Defesa do Consumidor (Lei n.º 24/96)"),
        ("CPC", "1959", "Código de Processo Civil (Lei n.º 41/2013)"),
        ("CP", "109", "Código Penal"),
    ]],
    # HR: de kernwetten (Narodne novine, ELI-adres; pročišćeni tekst waar uitgegeven)
    Wet("HR", None, "narodne_novine", "2005/35/707", "Zakon o obveznim odnosima"),
    *[Wet("HR", afk, "narodne_novine", id, t, systematiek=True) for afk, id, t in [
        ("Ustav", "2010/85/2422", "Ustav Republike Hrvatske (pročišćeni tekst)"),
        ("ZPP", "2011/148/2993", "Zakon o parničnom postupku (pročišćeni tekst)"),
        ("ZTD", "2011/152/3144", "Zakon o trgovačkim društvima (pročišćeni tekst)"),
        ("ZZP", "2022/19/203", "Zakon o zaštiti potrošača"),
        ("ZMPP", "2017/101/2319", "Zakon o međunarodnom privatnom pravu"),
    ]],
]
