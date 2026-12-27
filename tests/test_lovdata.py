"""NO: Lovdata-dataset "Gjeldende lover"."""
from synoptikon.importers import lovdata


def test_geldende_ids_uit_de_dataset(monkeypatch):
    monkeypatch.setattr(lovdata, "_dataset", lambda: {
        "nl/nl-19180531-004.xml": b"",
        "nl/nl-18140517-000.xml": b"",
        "sf/sf-20200101-001.xml": b"",
    })
    assert lovdata.geldende_ids() == {"1918-05-31-4", "1814-05-17-0"}


def _wet(*koppen: str) -> bytes:
    return ("<html><body><main>" + "".join(
        f'<article class="legalArticle"><h3 class="legalArticleHeader"><span class="legalArticleValue">{k}</span></h3>'
        f'<article class="legalP">Tekst {k}.</article></article>' for k in koppen) + "</main></body></html>").encode()


def test_verdrag_met_artikelen_in_plaats_van_paragrafen():
    g = lovdata.parse(_wet("Artikkel 1", "Art. 2", "Art 3 a", "Artikel 4"), "1934-11-19-0")
    assert [a.nummer for a in g.artikelen] == ["1", "2", "3 a", "4"]
    assert g.stijl == "Art" and g.artikelen[1].tekst == "Tekst Art. 2."


def test_artikelen_van_een_bijlage_botsen_niet_met_de_wet():
    g = lovdata.parse(_wet("§ 1", "§ 2", "Artikkel 1"), "1999-05-21-30")
    assert [a.nummer for a in g.artikelen] == ["1", "2"] and g.stijl is None


def _paragraaf(inhoud: str, extra: str = "") -> bytes:
    return (f'<html><header><dd class="title">Lov om noe</dd>{extra}</header><main><article class="legalArticle"><h3 class="legalArticleHeader">'
            f'<span class="legalArticleValue">§ 1</span></h3>{inhoud}</article></main></html>').encode()


def _punt(naam: str, tekst: str) -> str:
    return f'<li data-name="{naam}"><article class="listArticle"><article class="legalP">{tekst}</article></article></li>'


def _tekst(inhoud: str) -> str:
    return lovdata.parse(_paragraaf(inhoud), "2000-01-01-1").artikelen[0].tekst


def test_onderdelen_houden_hun_letter_en_het_slot_staat_erna():
    assert _tekst(f'<article class="legalP">Summen av<ol>{_punt("a.", "skatt")}{_punt("b.", "avgift")}</ol>'
                  '<p class="leddfortsettelse">ikke mer enn 55 prosent.</p></article>') == (
        "Summen av\na. skatt\nb. avgift\nikke mer enn 55 prosent.")


def test_lijst_direct_onder_de_paragraaf_en_lijst_in_lijst():
    # samordningsloven § 24 c, atomenergiloven § 22: stond er niet of als "(Opphevet)"
    genest = f'Skjer:<ol>{_punt("a.", "her")}{_punt("b.", "der")}</ol>'
    assert _tekst(f'<ol>{_punt("1.", genest)}{_punt("2.", "Ellers.")}</ol>') == "1. Skjer:\n    a. her\n    b. der\n2. Ellers."
    assert _tekst(f'<ol><li data-name="1."><ol>{_punt("a.", "her")}</ol></li></ol>') == "1.\n    a. her"


def test_tabel_wijziging_van_andere_wet_en_exponent():
    assert _tekst('<article class="legalP">Grunnlag:<table><tr><td>10.000<br/>kroner</td><td>23</td></tr></table></article>'
                  '<article class="document-change"><article class="defaultP">§ 3 skal lyde:</article><article class="legalP">Ny.</article></article>'
                  ) == "Grunnlag:\n10.000 kroner | 23\n\n§ 3 skal lyde:\nNy."
    assert _tekst('<article class="legalP">100 m<sup>2</sup> areal<sup class="footnotereference">1</sup>.'
                  '</article><article class="futureLegalArticle">Ny § 1.</article>') == "100 m2 areal."


def test_oude_lezer_en_nieuwe_versie_worden_opnieuw_gelezen(monkeypatch):
    from datetime import timedelta

    from sqlalchemy import select

    from synoptikon import db as database
    from synoptikon.importers import bijwerken
    from synoptikon.models import Wettekst

    ids = [f"2098-01-01-{n}" for n in (1, 2, 3)]
    gewijzigd = '<dd class="lastChangedBy">lov/2026</dd>'
    monkeypatch.setattr(lovdata, "_dataset", lambda: {lovdata._bestand(i): _paragraaf("", gewijzigd) for i in ids})
    ronde = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["NO"], melder=lambda t: None)
    na = lovdata.LEZER_SINDS + timedelta(hours=1)
    try:
        with database.session() as s:
            for i, versie, gezien in ((ids[0], "endret ved lov/2026", na), (ids[1], "endret ved lov/2025", na),
                                      (ids[2], "endret ved lov/2026", lovdata.LEZER_SINDS - timedelta(days=1))):
                s.add(Wettekst(stelsel_code="NO", wet_id=i, titel="x", versie=versie, taal="no", gecontroleerd=gezien))
            s.commit()
        assert bijwerken._no_verouderd(ronde, ids) == {ids[1], ids[2]}
        assert bijwerken._no_verouderd(ronde, ids[:1]) == set()
        # zelfde tekst onder een nieuwe versie: vastgelegd, dus de volgende nacht niet weer
        with database.session() as s:
            for i in ids[1:]:
                w = s.scalar(select(Wettekst).where(Wettekst.wet_id == i))
                bijwerken.vergelijk(s, "NO", lovdata.parse(_paragraaf("", gewijzigd), i), None, w, kern=False, historie=False)
                uitkomst, w = bijwerken.vergelijk(s, "NO", lovdata.parse(_paragraaf("", gewijzigd), i), None, w, kern=False, historie=False)
                assert uitkomst == "ongewijzigd"
                w.gecontroleerd = na
            s.commit()
        assert bijwerken._no_verouderd(ronde, ids) == set()
    finally:
        with database.session() as s:
            for w in s.scalars(select(Wettekst).where(Wettekst.wet_id.in_(ids))):
                s.delete(w)
            s.commit()


def test_italiaanse_wetten_van_een_oude_lezer_gaan_opnieuw(monkeypatch):
    from datetime import timedelta

    from sqlalchemy import select

    from synoptikon import db as database
    from synoptikon.importers import bijwerken, normattiva
    from synoptikon.models import Wettekst

    ids = [f"urn:nir:test:2098-01-01;{n}" for n in (1, 2)]
    monkeypatch.setattr(bijwerken, "_oudste_eerst", lambda r, stelsel, ids: [])
    ronde = bijwerken.Ronde(database.session_factory(), bronnen=["aanvullen"], stelsels=["IT"], melder=lambda t: None)
    try:
        with database.session() as s:
            for i, gezien in zip(ids, (normattiva.LEZER_SINDS + timedelta(hours=1), normattiva.LEZER_SINDS - timedelta(days=1))):
                s.add(Wettekst(stelsel_code="IT", wet_id=i, titel="x", versie="2026-01-01", taal="it", gecontroleerd=gezien))
            s.commit()
        assert bijwerken._it_verouderd(ronde, ids) == {ids[1]}
        assert bijwerken._it_verouderd(ronde, ids[:1]) == set()
    finally:
        with database.session() as s:
            for w in s.scalars(select(Wettekst).where(Wettekst.wet_id.in_(ids))):
                s.delete(w)
            s.commit()
