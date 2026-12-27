from pathlib import Path

import pytest

from synoptikon.importers import ImportOvergeslagen, bwb, eurlex, gii, legifrance

FIX = Path(__file__).parent / "fixtures"


def test_bwb_parse():
    g = bwb.parse((FIX / "bwb_boek3.xml").read_bytes(), "BWBR0005291")
    assert g.titel == "Burgerlijk Wetboek Boek 3"
    assert g.versie == "2024-01-01"
    nummers = [a.nummer for a in g.artikelen]
    assert nummers == ["3:84", "3:85", "3:90"]
    a84 = g.artikelen[0]
    assert a84.tekst.startswith("1. Voor overdracht van een goed")
    assert "2. Bij de titel" in a84.tekst
    assert a84.pad == "Boek 3 Vermogensrecht in het algemeen › Titel 4 Verkrijging en verlies van goederen › Afdeling 2 Overdracht"
    assert g.artikelen[1].tekst == "Enkele alinea."


def test_gii_parse():
    g = gii.parse((FIX / "gii_bgb.xml").read_bytes(), "bgb")
    assert g.titel == "Bürgerliches Gesetzbuch"
    assert g.versie.startswith("2024-09-15")
    assert [a.nummer for a in g.artikelen] == ["929", "930"]
    a = g.artikelen[0]
    assert a.opschrift == "Einigung und Übergabe"
    assert a.pad == "Buch 3 Sachenrecht › Abschnitt 3 Eigentum"
    assert a.tekst.startswith("Zur Übertragung des Eigentums") and "\n\n" in a.tekst


def test_gii_parse_zip(tmp_path):
    import zipfile

    z = tmp_path / "xml.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.write(FIX / "gii_bgb.xml", "BJNR001950896.xml")
    g = gii.parse_zip(z.read_bytes(), "bgb")
    assert len(g.artikelen) == 2


def test_eurlex_parse():
    g = eurlex.parse((FIX / "eurlex_romeII.html").read_text(encoding="utf-8"), "32007R0864")
    assert "ROME II" in g.titel
    arts = {a.nummer: a for a in g.artikelen}
    assert set(arts) == {"12", "13", "14"}
    assert arts["12"].opschrift == "Culpa in contrahendo"
    assert arts["12"].tekst.startswith("1. The law applicable")
    assert "paragraph 1" in arts["12"].tekst
    # kop en titel van een hoofdstuk vormen samen één niveau
    assert arts["12"].pad == "CHAPTER III UNJUST ENRICHMENT, NEGOTIORUM GESTIO AND CULPA IN CONTRAHENDO"
    assert arts["14"].pad == "CHAPTER IV FREEDOM OF CHOICE"
    assert arts["14"].opschrift == "Freedom of choice"  # oude opmaak zonder eli-subdivision


def test_legifrance_slaat_over_zonder_sleutel(monkeypatch):
    monkeypatch.setattr(legifrance.settings, "legifrance_client_id", None)
    with pytest.raises(ImportOvergeslagen):
        legifrance.haal_op("LEGITEXT000006070721", ["1196"])


def test_legifrance_html_naar_tekst():
    t = legifrance.html_naar_tekst("<p>Dans les contrats&nbsp;…</p><p>Ce transfert peut être différé.</p>")
    assert t == "Dans les contrats\xa0…\n\nCe transfert peut être différé."


def test_store_en_zoekindex():
    from synoptikon import db as database
    from synoptikon.importers import store
    from synoptikon.services.zoeken import zoek

    g = gii.parse((FIX / "gii_bgb.xml").read_bytes(), "bgb")
    with database.session() as s:
        w = store.sla_op(s, "DE", g)
        assert w.bestand and (database.settings.wetteksten_dir / w.bestand).exists()
        assert len(w.artikelen) == 2
        res = zoek(s, "Besitzkonstitut")
        assert any("930" in t.titel for t in res.wetteksten)
        # opnieuw opslaan van dezelfde versie vervangt in plaats van dupliceert
        store.sla_op(s, "DE", g)
        from sqlalchemy import select

        from synoptikon.models import Wettekst

        assert len(s.scalars(select(Wettekst).where(Wettekst.wet_id == "bgb")).all()) == 1
        # Weer weg: met een BGB van twee artikelen "bestaat" § 823 in latere testbestanden niet.
        s.delete(s.scalar(select(Wettekst).where(Wettekst.wet_id == "bgb")))


def test_bwb_parse_huidig_formaat():
    """Zoals wetten.overheid.nl het nu levert: inwerkingtreding op de wortel, meta-data in de elementen, boek 7a."""
    xml = b"""<?xml version="1.0" encoding="UTF-8"?><toestand bwb-id="BWBR0006000" inwerkingtreding="2025-07-01">
<wetgeving><citeertitel status="officieel">Burgerlijk Wetboek Boek 7A<meta-data><jcis/>196925728</meta-data></citeertitel>
<wet-besluit><wettekst><boek><kop><label>Boek</label><nr>7a</nr><titel>Bijzondere overeenkomsten; vervolg</titel></kop>
<titeldeel><kop><label>titel</label><nr>Negende</nr><titel>Van maatschap</titel></kop>
<artikel status="goed"><kop><label>Artikel</label><nr>1655</nr></kop><al>Maatschap is eene overeenkomst.</al>
<meta-data><jcis><jci verwijzing="jci1.3:c:BWBR0006000"/></jcis>2025-07-01</meta-data></artikel>
</titeldeel></boek></wettekst></wet-besluit></wetgeving></toestand>"""
    g = bwb.parse(xml, "BWBR0006000")
    assert g.titel == "Burgerlijk Wetboek Boek 7A" and g.versie == "2025-07-01"
    (a,) = g.artikelen
    assert a.nummer == "7A:1655" and a.tekst == "Maatschap is eene overeenkomst."
    assert a.pad == "Boek 7a Bijzondere overeenkomsten; vervolg › titel Negende Van maatschap"


def test_bwb_boek_zonder_cijfer_nummert_door():
    """Rv, Sr, Sv en WvK hebben "Boek Eerste" en nummeren door: art. 12 Rv, niet EERSTE:12. Sv Boek 6 draagt het boek al."""
    xml = b"""<?xml version="1.0" encoding="UTF-8"?><toestand bwb-id="BWBR0001827" inwerkingtreding="2026-07-14">
<wetgeving><citeertitel>Wetboek van Burgerlijke Rechtsvordering</citeertitel><wet-besluit><wettekst>
<boek><kop><label>Boek</label><nr>Eerste</nr><titel>De wijze van procederen</titel></kop>
<artikel><kop><label>Artikel</label><nr>12</nr></kop><al>Indien een zaak aanhangig is gemaakt.</al></artikel></boek>
<boek><kop><label>Boek</label><nr>6</nr><titel>Tenuitvoerlegging</titel></kop>
<artikel><kop><label>Artikel</label><nr>6:1:1</nr></kop><al>Het openbaar ministerie.</al></artikel></boek>
</wettekst></wet-besluit></wetgeving></toestand>"""
    g = bwb.parse(xml, "BWBR0001827")
    assert [a.nummer for a in g.artikelen] == ["12", "6:1:1"]


def test_gii_pad_uit_documentvolgorde():
    """Zoals gesetze-im-internet.de het nu levert: paragrafen zonder eigen gliederungseinheit."""
    xml = b"""<?xml version="1.0" encoding="UTF-8"?><dokumente builddate="20260926">
<norm><metadaten><jurabk>BGB</jurabk><langue>B\xc3\xbcrgerliches Gesetzbuch</langue></metadaten></norm>
<norm><metadaten><gliederungseinheit><gliederungskennzahl>030</gliederungskennzahl><gliederungsbez>Buch 3</gliederungsbez><gliederungstitel>Sachenrecht</gliederungstitel></gliederungseinheit></metadaten></norm>
<norm><metadaten><gliederungseinheit><gliederungskennzahl>030030</gliederungskennzahl><gliederungsbez>Abschnitt 3</gliederungsbez><gliederungstitel>Eigentum</gliederungstitel></gliederungseinheit></metadaten></norm>
<norm><metadaten><enbez>\xc2\xa7 929</enbez><titel>Einigung und \xc3\x9cbergabe</titel></metadaten><textdaten><text><Content><P>Tekst.</P></Content></text></textdaten></norm>
</dokumente>"""
    g = gii.parse(xml, "bgb")
    assert g.titel == "Bürgerliches Gesetzbuch"
    (a,) = g.artikelen
    assert a.nummer == "929" and a.pad == "Buch 3 Sachenrecht › Abschnitt 3 Eigentum"


def test_normattiva_bijlagen():
    from synoptikon.importers import normattiva

    g = normattiva.parse((FIX / "normattiva_cc.xml").read_bytes(), "urn:nir:stato:regio.decreto:1942-03-16;262")
    assert g.versie == "2026-08-12"
    per = {a.nummer: a for a in g.artikelen}
    assert set(per) == {"1", "5", "42-bis", "1337"}
    assert per["1337"].opschrift == "Trattative e responsabilita' precontrattuale"
    assert per["1337"].tekst.startswith("Le parti, nello svolgimento")
    # opschrift met wijzigingshaken, voetnootnummers en het blok AGGIORNAMENTO verdwijnen
    assert per["42-bis"].opschrift == "Trasformazione, fusione e scissione"
    assert "((" not in per["42-bis"].tekst
    assert "AGGIORNAMENTO" not in per["5"].tekst and "(3a)" not in per["5"].tekst


def test_normattiva_body_en_latijnse_nummers():
    from synoptikon.importers import normattiva

    g = normattiva.parse((FIX / "normattiva_consumo.xml").read_bytes(), "c. cons.", deel=None)
    assert [a.nummer for a in g.artikelen] == ["33", "135-vicies-ter"]
    a33 = g.artikelen[0]
    assert a33.opschrift == "Clausole vessatorie nel contratto tra professionista e consumatore"
    assert a33.pad == "Parte III IL RAPPORTO DI CONSUMO Titolo I DEI CONTRATTI DEL CONSUMATORE IN GENERALE"
    assert a33.tekst.startswith("1. Nel contratto concluso")
    assert g.artikelen[1].pad == "Parte IV Capo I-bis Dei contratti di fornitura di contenuto digitale"


_AKN = '<akomaNtoso xmlns="http://docs.oasis-open.org/legaldocml/ns/akn/3.0"><act><body>{}</body></act></akomaNtoso>'


def _akn_artikelen(*artikelen: str):
    from synoptikon.importers import normattiva

    return {a.nummer: a for a in normattiva.parse(_AKN.format("".join(artikelen)).encode(), "x", deel=None).artikelen}


def test_normattiva_onderdelen_op_eigen_regel_met_letter():
    per = _akn_artikelen(
        '<article><num>Art. 3.</num><heading>Definizioni</heading><paragraph><num>1.</num><list>'
        "<intro><p>Ai fini del presente codice si intende per:</p></intro>"
        "<point><num>a)</num><content><p>consumatore: la persona fisica;</p></content></point>"
        "<point><num>b)</num><content><p>professionista: la persona</p></content>"
        "<list><point><num>1)</num><content><p>che agisce;</p></content></point></list></point>"
        "</list></paragraph></article>")
    assert per["3"].tekst == ("1. Ai fini del presente codice si intende per:\na) consumatore: la persona fisica;"
                              "\nb) professionista: la persona\n1) che agisce;")


def test_normattiva_noten_en_nootnummers_verdwijnen():
    per = _akn_artikelen(
        # blok in eigen <paragraph>, met streepjes ervoor
        '<article><num>Art. 5.</num><heading>Uno (3)</heading><paragraph><num>1.</num><content><p>Testo <ins>((94))</ins> uno (12).</p></content></paragraph>'
        '<paragraph><content><p>-------------</p><p>AGGIORNAMENTO (94)</p><p>Il D.Lgs. ha disposto.</p></content></paragraph></article>',
        # blok midden in de <p> van het laatste lid, met een nootnummer ervoor
        '<article><num>Art. 6.</num><heading>Due</heading><paragraph><num>2.</num><content><p>Testo due. (81) <ins>((345))</ins> ----------------- '
        'AGGIORNAMENTO (81) La Corte ha dichiarato <ref href="x">art. 6</ref>. ----------------- AGGIORNAMENTO (345) Altro.</p></content></paragraph></article>')
    assert per["5"].opschrift == "Uno" and per["5"].tekst == "1. Testo uno."
    assert per["6"].tekst == "2. Testo due."


def test_normattiva_opschrift_en_tekst_in_heading():
    per = _akn_artikelen(
        # geldend artikel waarvan de bron alles in <heading> zet
        "<article><num>Art. 334-bis.</num><heading><ins>(( (Esclusione dell'obbligo di denuncia) 1. Il difensore non ha obbligo di denuncia ))</ins></heading></article>",
        # alleen een noot als tekst: het opschrift is het artikel zelf
        "<article><num>Art. 549.</num><heading><ins>(( (Norme applicabili) 1. Si osservano le norme dei libri che precedono.))</ins></heading>"
        "<paragraph><content><p>---------------</p><p>AGGIORNAMENTO (90)</p><p>Il D.Lgs. ha disposto.</p></content></paragraph></article>",
        # een lang opschrift zonder "1." blijft opschrift
        "<article><num>Art. 652.</num><heading>Efficacia della sentenza penale di assoluzione nel giudizio civile</heading>"
        "<paragraph><num>1.</num><content><p>Testo.</p></content></paragraph></article>")
    assert per["334-bis"].opschrift == "Esclusione dell'obbligo di denuncia"
    assert per["334-bis"].tekst == "1. Il difensore non ha obbligo di denuncia"
    assert per["549"].opschrift == "Norme applicabili" and per["549"].tekst == "1. Si osservano le norme dei libri che precedono."
    assert per["652"].opschrift == "Efficacia della sentenza penale di assoluzione nel giudizio civile"


def test_normattiva_gradenteken_en_haakje_van_onderdeel():
    per = _akn_artikelen(
        "<article><num>Art. 1.</num><heading>Angolo</heading><paragraph><num>1.</num><content><p>Un angolo di 60&#140; e piu'.</p></content></paragraph></article>",
        "<article><num>Art. 2.</num><heading>((  (L) Permesso di costruire ))</heading><paragraph><num>1.</num><content><p>Testo.</p></content></paragraph></article>")
    assert "60° e piu'" in per["1"].tekst
    assert per["2"].opschrift == "(L) Permesso di costruire"


def test_boe_pad_uit_koppen():
    from synoptikon.importers import boe

    g = boe.parse((FIX / "boe_cc.xml").read_bytes(), "BOE-A-1889-4763", titel="Código Civil")
    [a] = g.artikelen
    assert a.nummer == "1902"
    assert a.pad.startswith("LIBRO CUARTO De las obligaciones y contratos › TÍTULO XVI")
    assert a.tekst.startswith("El que por acción u omisión causa daño a otro")


def test_boe_artikelkop_varianten():
    from synoptikon.importers.boe import _ART

    assert _ART.match("Artículo 94 bis.").group(1, 2) == ("94", "bis")
    assert _ART.match("Artículo 1º.").group(1) == "1"
    assert _ART.match("Art. 50.").group(1) == "50"
    assert _ART.match("Artículo 10 octies.").group(1, 2) == ("10", "octies")
    m = _ART.match("Artículo 621-1. Contrato de compraventa.")
    assert m.group(1, 2, 3) == ("621-1", None, "Contrato de compraventa.")
    m = _ART.match("Ley 2. Prelación de fuentes")
    assert m.group(1, 3) == ("2", "Prelación de fuentes")
    assert _ART.match("Ley 1/1973, de 1 de marzo") is None


def test_fedlex_randtitels_en_voetnoten():
    from synoptikon.importers import fedlex

    g = fedlex.parse((FIX / "fedlex_zgb.xml").read_bytes(), "eli/cc/24/233_245_233")
    assert g.titel == "Schweizerisches Zivilgesetzbuch"
    a641, a641a = g.artikelen
    assert (a641.nummer, a641a.nummer) == ("641", "641a")
    assert a641.opschrift == "Inhalt des Eigentums › Im Allgemeinen"
    assert a641.pad == "Vierter Teil Das Sachenrecht › Erste Abteilung Das Eigentum › Achtzehnter Titel Allgemeine Bestimmungen"
    assert a641a.tekst == "1 Tiere sind keine Sachen.\n\n2 Soweit für Tiere keine besonderen Regelungen bestehen, gelten für sie die auf Sachen anwendbaren Vorschriften."
    assert "Eingefügt" not in a641a.tekst


def test_clml_sections():
    from synoptikon.importers import legislation_uk

    g = legislation_uk.parse((FIX / "clml_sga.xml").read_bytes(), "ukpga/1979/54")
    assert g.titel == "Sale of Goods Act 1979"
    per = {a.nummer: a for a in g.artikelen}
    assert per["17"].opschrift == "Property passes when intended to pass"
    assert per["17"].tekst.startswith("(1) Where there is a contract for the sale of specific or ascertained goods")
    assert per["21"].pad == "Part III Effects of the Contract › Transfer of title"
    assert "20A" in per


def test_etaamb_koppen_en_opschriften():
    from synoptikon.importers import etaamb

    g = etaamb.parse((FIX / "etaamb_boek5.html").read_text(encoding="utf-8"), "wet-van-28-april-2022_n2022032058")
    assert g.versie == "bekendmaking 2022-07-01"
    per = {a.nummer: a for a in g.artikelen}
    assert per["5.1"].opschrift == "Verbintenis"
    assert per["5.1"].tekst.startswith("Een verbintenis is een rechtsband")
    assert per["5.69"].opschrift == "Beginsel van de overeenkomst-wet"
    assert per["5.69"].pad.endswith("Afdeling 4 Gevolgen van het contract tussen partijen › Onderafdeling 1 Bindende kracht")


def test_legi_geldende_versie_en_pad():
    from datetime import date

    from synoptikon.importers import legi

    g = legi.parse_map(FIX / "legi", "LEGITEXT000006070721")
    [a] = g.artikelen
    assert a.nummer == "1240"
    assert a.tekst.startswith("Tout fait quelconque de l'homme")
    assert a.pad == "Livre III : Des différentes manières dont on acquiert la propriété › Titre III : Des sources d'obligations"
    # Op een peildatum vóór 2016 geldt de oude tekst onder de oude titre
    oud = legi.parse_map(FIX / "legi", "LEGITEXT000006070721", peildatum=date(2010, 1, 1))
    assert oud.artikelen == []  # de oude titre verwijst in deze fixture niet naar artikelen


def test_cellar_nummer_uit_titel():
    from synoptikon.importers.cellar import _nummer, _rep_code

    ai = ("Verordening (EU) 2024/1689 van het Europees Parlement en de Raad van 13 juni 2024 tot vaststelling van geharmoniseerde regels "
          "betreffende artificiële intelligentie en tot wijziging van de Verordeningen (EG) nr. 300/2008, (EU) nr. 167/2013")
    assert _nummer("32024R1689", ai) == "2024/1689"
    assert _nummer("32008R0593", "Verordening (EG) nr. 593/2008 van het Europees Parlement") == "593/2008"
    assert _nummer("31993L0013", "Richtlijn 93/13/EEG van de Raad") == "93/13"
    assert _rep_code("http://publications.europa.eu/resource/authority/dir-eu-legal-act/13301420") == "13.30.14.20"


def test_eurlex_drie_vormen():
    """Geconsolideerd (title-article-norm + div.norm), Publicatieblad met klassen, en oude HTML zonder klassen."""
    cons = eurlex.parse((FIX / "eu" / "01993L0013-20220528.xhtml").read_text(encoding="utf-8"), "31993L0013")
    a = {x.nummer: x for x in cons.artikelen}
    assert cons.titel.startswith("RICHTLINIE 93/13/EWG")
    assert a["1"].tekst.startswith("(1) Zweck dieser Richtlinie") and "(2) Vertragsklauseln" in a["1"].tekst
    assert "a) mißbräuchliche Klauseln" in a["2"].tekst
    assert "Anhang" in a
    charta = eurlex.parse((FIX / "eu" / "12016P.xhtml").read_text(encoding="utf-8"), "12016P")
    c = {x.nummer: x for x in charta.artikelen}
    assert list(c)[0] == "Präambel" and len([n for n in c if n.isdigit()]) == 54
    assert c["1"].opschrift == "Würde des Menschen" and c["1"].pad.startswith("TITEL I")
    oud = eurlex.parse((FIX / "eu" / "31985L0374.html").read_text(encoding="utf-8", errors="replace"), "31985L0374")
    o = {x.nummer: x for x in oud.artikelen}
    assert o["1"].tekst.startswith("Der Hersteller eines Produkts haftet") and "22" in o


def test_gii_nummers_en_afkorting():
    g = gii.parse((FIX / "gii_bgb.xml").read_bytes(), "bgb")
    assert g.afkorting == "BGB"


def test_lawspot_parse():
    """GR: geneste hoofdstukken als pad, kop "Άρθρο 914 - Αστικός Κώδικας - Έννοια" → nummer en opschrift."""
    from synoptikon.importers import lawspot

    html = (FIX / "lawspot_ak.html").read_text(encoding="utf-8")
    g = lawspot.parse(html, "astikos-kodikas")
    assert g.titel == "Αστικός Κώδικας" and g.versie == "2023-02-17"
    a = g.artikelen[0]
    assert (a.nummer, a.opschrift) == ("914", "Έννοια")
    assert a.pad == "ΒΙΒΛΙΟ ΔΕΥΤΕΡΟ ΕΝΟΧΙΚΟ ΔΙΚΑΙΟ › ΚΕΦΑΛΑΙΟ ΤΡΙΑΚΟΣΤΟ ΕΝΑΤΟ ΑΔΙΚΟΠΡΑΞΙΕΣ"
    assert a.tekst == "Όποιος ζημιώσει άλλον παράνομα και υπαίτια έχει υποχρέωση να τον αποζημιώσει.\n\nΔεύτερη παράγραφος."


def test_griekse_verwijzingen():
    from synoptikon.services.artikelen import herken

    assert [(r.stelsel, r.nummer, r.wet) for r in herken("άρθρο 914 ΑΚ")] == [("GR", "914", None)]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("Art. 1033 AK")] == [("GR", "1033", None)]
    assert [(r.stelsel, r.nummer, r.wet) for r in herken("άρθρο 5 Συντ.")] == [("GR", "5", "Συντ.")]


def test_mevzuat_kantkoppen_en_structuur():
    from synoptikon.importers import mevzuat

    g = mevzuat.parse((FIX / "mevzuat_tmk.html").read_bytes(), "4721")
    assert g.titel == "TÜRK MEDENİ KANUNU"
    assert g.versie == "2026-01-01"  # laatste inwerkingtreding uit de tabel, niet de ophaaldatum
    a1, a2, a8, g1 = g.artikelen
    assert (a1.nummer, a1.opschrift, a1.pad) == ("1", "A. Hukukun uygulanması ve kaynakları", None)
    assert (a2.opschrift, a2.pad) == ("I. Dürüst davranma", "B. Hukukî ilişkilerin kapsamı")
    assert a2.tekst.endswith("hukuk düzeni korumaz.")
    assert a8.pad == "BİRİNCİ KİTAP · KİŞİLER HUKUKU › BİRİNCİ KISIM · GERÇEK KİŞİLER"
    assert "(Değişik: 13/2/2011" in a8.tekst
    assert g1.nummer == "Geçici 1"
    assert "TABLO" not in g1.tekst


def _legi_versie(map_: Path, naam: str, titel: str, etat: str, eind: str) -> None:
    map_.mkdir(parents=True, exist_ok=True)
    (map_ / f"{naam}.xml").write_text(
        '<?xml version="1.0"?><TEXTE_VERSION><META><META_TEXTE_VERSION>'
        f"<TITREFULL>{titel}</TITREFULL><ETAT>{etat}</ETAT><DATE_FIN>{eind}</DATE_FIN>"
        "</META_TEXTE_VERSION></META></TEXTE_VERSION>", encoding="utf-8")


def test_legi_codes_neemt_de_map_als_id_niet_de_versie(tmp_path):
    """Een code waarvan de geldende versie een andere LEGITEXT-id heeft (Code rural) telt onder de map."""
    from synoptikon.importers import legi

    tekst = tmp_path / legi.VIGUEUR / "LEGI" / "TEXT"
    gewoon = tekst / "00/00/06/07/21/LEGITEXT000006070721" / "texte" / "version"
    _legi_versie(gewoon, "LEGITEXT000006070721", "Code civil", "VIGUEUR", "2999-01-01")
    dubbel = tekst / "00/00/06/07/13/LEGITEXT000006071367" / "texte" / "version"
    _legi_versie(dubbel, "LEGITEXT000006071367", "Code rural (nouveau)", "MODIFIE", "2010-05-08")
    _legi_versie(dubbel, "LEGITEXT000022197698", "Code rural et de la pêche maritime", "VIGUEUR", "2999-01-01")
    vervallen = tekst / "00/00/06/07/99/LEGITEXT000006070999" / "texte" / "version"
    _legi_versie(vervallen, "LEGITEXT000006070999", "Code abrogé", "ABROGE", "2001-01-01")

    assert legi.codes(tmp_path) == [
        ("LEGITEXT000006070721", "Code civil"),
        ("LEGITEXT000006071367", "Code rural et de la pêche maritime"),
    ]


def test_legifrance_vernieuwt_verlopen_token(monkeypatch):
    import httpx

    monkeypatch.setattr(legifrance.settings, "legifrance_client_id", "id")
    monkeypatch.setattr(legifrance.settings, "legifrance_client_secret", "geheim")
    monkeypatch.setattr(legifrance.settings, "legifrance_sandbox", False)
    tokens = iter(["oud", "nieuw"])
    gezien = []

    def antwoord(req: httpx.Request) -> httpx.Response:
        if req.url.host == "oauth.piste.gouv.fr":
            return httpx.Response(200, json={"access_token": next(tokens)})
        auth = req.headers["Authorization"]
        gezien.append((req.url.path.rsplit("/", 1)[-1], auth))
        if req.url.path.endswith("tableMatieres"):
            return httpx.Response(200, json={"title": "Code civil", "sections": [
                {"title": "Livre III : Des différentes manières dont on acquiert la propriété", "articles": [], "sections": [
                    {"title": "Titre III : Des sources d'obligations", "sections": [], "articles": [
                        {"id": "LEGIARTI1", "num": "1196", "etat": "VIGUEUR"},
                        {"id": "LEGIARTI2", "num": "1197", "etat": "ABROGE"},
                    ]}]}]})
        if auth == "Bearer oud":  # het eerste token is inmiddels verlopen
            return httpx.Response(401)
        return httpx.Response(200, json={"article": {"texteHtml": "<p>Dans les contrats ayant pour objet…</p>"}})

    monkeypatch.setattr(legifrance, "client", lambda: httpx.Client(transport=httpx.MockTransport(antwoord)))
    g = legifrance.haal_op("LEGITEXT000006070721", datum="2026-11-08")
    assert [a.nummer for a in g.artikelen] == ["1196"]
    assert g.artikelen[0].pad == "Livre III : Des différentes manières dont on acquiert la propriété › Titre III : Des sources d'obligations"
    assert gezien == [("tableMatieres", "Bearer oud"), ("getArticle", "Bearer oud"), ("getArticle", "Bearer nieuw")]


def _gii_norm(bez="", titel="", tekst="", enbez="", kz="010"):
    g = (f"<gliederungseinheit><gliederungskennzahl>{kz}</gliederungskennzahl><gliederungsbez>{bez}</gliederungsbez>"
         f"<gliederungstitel>{titel}</gliederungstitel></gliederungseinheit>") if bez else ""
    e = f"<enbez>{enbez}</enbez>" if enbez else ""
    inhoud = f"<text><Content><P>{tekst}</P></Content></text>" if tekst else ""
    return f"<norm><metadaten>{e}{g}</metadaten><textdaten>{inhoud}</textdaten></norm>"


def _gii(*normen, kop=""):
    k = _gii_norm(tekst=kop).replace("<metadaten>", "<metadaten><jurabk>TESTG</jurabk>")
    return gii.parse(f'<dokumente builddate="20261216">{k}{"".join(normen)}</dokumente>'.encode(), "testg")


def test_gii_artikelwet_met_paragrafen():
    """EGBGB: artikelen zijn gliederingseenheden met tekst, en sommige hebben paragrafen (#65)."""
    g = _gii(_gii_norm("Erster Teil", "Allgemeines", kz="010"),
             _gii_norm("Art 1", "Inkrafttreten", "tekst 1", kz="010010"),
             _gii_norm("Art 2", "", "(weggefallen)", kz="010020"),
             _gii_norm("Art 3", "Anwendungsbereich", "tekst 3", kz="010030"),
             _gii_norm("Art 224", "Übergang", kz="010040"),
             _gii_norm(enbez="§ 3", tekst="tekst 224-3"))
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "tekst 1"), ("3", "tekst 3"), ("224 § 3", "tekst 224-3")]
    assert g.stijl == "Art"
    assert g.artikelen[1].opschrift == "Anwendungsbereich" and g.artikelen[1].pad == "Erster Teil Allgemeines"


def test_gii_paragrafenwet_houdt_haar_nummers():
    g = _gii(_gii_norm("Art 1", "Gesetz", kz="010"), _gii_norm(enbez="§ 1", tekst="a"), _gii_norm(enbez="§ 2", tekst="b"),
             _gii_norm("Art 2", "Übergang", kz="020"), _gii_norm(enbez="§ 1", tekst="c"),
             _gii_norm("Art 3", "Inkrafttreten", "d", kz="030"))
    assert [(a.nummer, a.tekst) for a in g.artikelen] == [("1", "a"), ("2", "b"), ("Art 2 § 1", "c"), ("Art 3", "d")]
    assert g.stijl is None


def test_gii_paragraaf_als_eenheid_en_tekst_in_de_kop():
    g = _gii(_gii_norm("§ 1", "Zuständigkeit", "a"), _gii_norm("§ 2", "Verarbeitung", "b", kz="020"))  # EuropolG
    assert [a.nummer for a in g.artikelen] == ["1", "2"] and g.stijl is None
    assert [(a.nummer, a.tekst) for a in _gii(kop="hiermit bekannt gemacht").artikelen] == [("Text", "hiermit bekannt gemacht")]
    assert _gii().artikelen == []  # alleen een titel


def test_paragraaf_binnen_een_artikel_lezen_en_citeren():
    from synoptikon.services.artikelen import lees
    r = lees("DE", "Art. 229 § 4 EGBGB")
    assert (r.nummer, r.wet) == ("229 § 4", "EGBGB") and r.citeer == "Art. 229 § 4 EGBGB"
    assert lees("DE", "Art. 3 EGBGB").nummer == "3"


def test_eurlex_zonder_beelden_over_stukgrenzen():
    from synoptikon.importers.eurlex import _zonder_beelden
    doc = b'<p>Artikel 1</p><img src="data:image/jpg;base64,' + b"QUJD" * 5000 + b'"/><p>Tekst</p>' * 3
    for maat in (1, 3, 7, 8, 9, 64, 1000):
        stukken = [doc[i:i + maat] for i in range(0, len(doc), maat)]
        uit = b"".join(_zonder_beelden(stukken))
        assert b"QUJD" not in uit and uit.count(b"<p>Tekst</p>") == 3 and b'base64,"/>' in uit


def test_eurlex_haakjes_worden_gecodeerd():
    import httpx

    from synoptikon.importers import eurlex, http
    gezien = []

    def antwoord(req):
        gezien.append(req.url.raw_path)
        return httpx.Response(200, content=b"<html><body><p>x</p></body></html>")
    c = http.client(transport=httpx.MockTransport(antwoord))
    assert eurlex.download("31958R0001(01)", "de", c)
    assert gezien[0].endswith(b"31958R0001%2801%29")


def test_cellar_nummer_niet_bij_haakjes():
    from synoptikon.importers.cellar import _nummer
    from synoptikon.services.eunamen import sleutel
    assert _nummer("32000Y1114(01)", "Overgangsverordening") is None
    assert sleutel("31958R0001(01)", "verordening", "1958/1") == "31958R0001(01)"
    assert sleutel("31958R0001", "verordening", "1958/1") == "Verordening 1958/1"
