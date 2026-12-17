"""CA: dekkingsmeting tegen de geconsolideerde federale Acts uit de Justice Laws-mirror."""
import json

from synoptikon.db import session
from synoptikon.importers import justicelaws_register
from synoptikon.services import dekking

XML = b"""<?xml version="1.0" encoding="utf-8"?>
<Database>
  <Statutes>
    <Statute id="1">
      <ChapterNumber>A-1</ChapterNumber>
      <Language>en</Language>
      <ShortTitle>Interpretation Act</ShortTitle>
      <ConsolidateFlag>True</ConsolidateFlag>
    </Statute>
    <Statute id="2">
      <ChapterNumber>A-1</ChapterNumber>
      <Language>fr</Language>
      <ShortTitle>Loi d'interpretation</ShortTitle>
      <ConsolidateFlag>True</ConsolidateFlag>
    </Statute>
    <Statute id="3">
      <ChapterNumber>C-46</ChapterNumber>
      <Language>en</Language>
      <ShortTitle>Criminal Code</ShortTitle>
      <ConsolidateFlag>True</ConsolidateFlag>
    </Statute>
  </Statutes>
  <Regulations>
    <Regulation id="4">
      <ChapterNumber>R-1</ChapterNumber>
      <Language>en</Language>
      <ConsolidateFlag>True</ConsolidateFlag>
    </Regulation>
  </Regulations>
</Database>
"""


def test_geldende_acts_alleen_engelse_geconsolideerde_statutes():
    assert justicelaws_register.geldende_acts(XML) == {"A-1", "C-46"}


def test_dekking_ca_tegen_register(monkeypatch):
    monkeypatch.setattr(justicelaws_register, "geldende_acts", lambda: {"A-1", "C-46"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"C-46"})
    with session() as s:
        r = dekking.meet(s, "CA")
        assert r.methode == "register"
        assert r.bron == "Justice Laws (laws-lois-xml): geconsolideerde federale Acts; zonder de Constitution Acts"
        assert (r.totaal, r.aanwezig) == (2, 1)
        assert json.loads(r.ontbrekend) == ["A-1"]
        s.rollback()
