"""ES-CT en de forale stelsels: BOE-parsers, register, citeerregels en dekking."""
from datetime import date
from pathlib import Path

from synoptikon.importers import boe, boe_register, register
from synoptikon.importers.bijwerken import _wet_id
from synoptikon.services import dekking
from synoptikon.services.artikelen import herken, lees, sleutel

FIX = Path(__file__).parent / "fixtures"


def _herken(t: str) -> list[tuple]:
    return [(r.stelsel, r.nummer, r.wet) for r in herken(t)]


def test_es_ct_codi_civil_llibres_six():
    g = boe.parse((FIX / "es_ct_ccc6.xml").read_bytes(), "BOE-A-2017-2466", titel="Código Civil de Cataluña · Libro sexto")
    assert [a.nummer for a in g.artikelen] == ["621-1", "621-2"]
    a6211 = g.artikelen[0]
    assert a6211.opschrift == "Contrato de compraventa"
    assert a6211.pad == (
        "LIBRO SEXTO Obligaciones y contratos › TÍTULO II Tipos contractuales › CAPÍTULO I Contratos con finalidad transmisora › "
        "Sección primera. Contrato de compraventa › Subsección primera. Disposiciones generales"
    )
    assert "ARTÍCULO" not in a6211.pad
    assert a6211.tekst.startswith("La compraventa es el contrato")
    assert g.artikelen[1].opschrift == "Compraventa de consumo"
    assert g.artikelen[1].tekst.startswith("1. La compraventa es de consumo")
    assert g.versie == "2022-01-01"


def _xml(*blokken: tuple[str, list[tuple[str, str, str]]]) -> bytes:
    """Kleine BOE-tekst: per blok het type en de versies (datum van ingang, klasse van de kopregel, kopregel)."""
    uit = "".join(
        f'<bloque id="b{i}" tipo="{tipo}">' + "".join(
            f'<version fecha_vigencia="{d}"><p class="{klasse}">{kop}</p><p class="parrafo">Tekst van {d}.</p></version>'
            for d, klasse, kop in versies) + "</bloque>"
        for i, (tipo, versies) in enumerate(blokken))
    return f"<response><data><texto>{uit}</texto></data></response>".encode()


def test_boe_neemt_de_versie_die_al_geldt():
    data = _xml(("precepto", [("20110101", "articulo", "Artículo 1. Oud."), ("20270204", "articulo", "Artículo 1. Nieuw.")]),
                ("precepto", [("20270204", "articulo", "Artículo 2. Nog niet van kracht.")]),
                # een later gepubliceerde versie met terugwerkende kracht staat achteraan en wint
                ("precepto", [("20180101", "articulo", "Artículo 3. Eerst."), ("20170614", "articulo", "Artículo 3. Hersteld.")]))
    nu = boe.parse(data, "X", peildatum=date(2026, 12, 23))
    assert [(a.nummer, a.opschrift) for a in nu.artikelen] == [("1", "Oud"), ("3", "Hersteld")]
    assert nu.versie == "2017-06-14"
    straks = boe.parse(data, "X", peildatum=date(2027, 2, 4))
    assert [(a.nummer, a.opschrift) for a in straks.artikelen] == [("1", "Nieuw"), ("2", "Nog niet van kracht"), ("3", "Hersteld")]


def test_artikelen_van_de_goedkeuringswet_vallen_weg():
    kop = ("encabezado", [("20030202", "libro_num", "LIBRO I")])
    data = _xml(("precepto", [("20030202", "articulo", "Artículo 1. Objeto.")]), kop,
                ("precepto", [("20030202", "articulo", "Artículo 111-1. Derecho civil.")]),
                ("precepto", [("20030202", "articulo", "Artículo 111-2. Interpretación.")]))
    assert [a.nummer for a in boe.parse(data, "X").artikelen] == ["111-1", "111-2"]


def test_es_ct_register_en_citeerregels():
    es_ct = [w for w in register.WETTEN if w.stelsel == "ES-CT"]
    assert len(es_ct) == 8
    assert all(w.importer == "boe" for w in es_ct)
    assert all(_wet_id(w) == w.id for w in es_ct)
    assert [w.id for w in es_ct[:6]] == [
        "BOE-A-2003-2410", "BOE-A-2010-13312", "BOE-A-2008-9293",
        "BOE-A-2008-13533", "BOE-A-2006-11130", "BOE-A-2017-2466",
    ]
    assert {w.wet for w in es_ct} == {None, "CConsum", "LACC"}
    assert _herken("art. 621-1 CCCat") == [("ES-CT", "621-1", None)]
    assert lees("ES-CT", "art. 621-1 CCCat").citeer == "art. 621-1 CCCat"
    assert _herken("art. 111-1 CConsum") == [("ES-CT", "111-1", "CConsum")]
    assert sleutel("ES-CT", "621-1") < sleutel("ES-CT", "621-2") < sleutel("ES-CT", "622")


def test_regionale_dekking_filtert_op_deelstaat():
    rijen = [
        {"identificador": "BOE-A-2010-13312", "ambito": {"texto": "Autonómico"},
         "departamento": {"texto": "Comunidad Autónoma de Cataluña"}, "rango": {"codigo": "1300"}, "vigencia_agotada": "N"},
        {"identificador": "BOE-A-1999-20001", "ambito": {"texto": "Autonómico"},
         "departamento": {"texto": "Comunidad Autónoma de Cataluña"}, "rango": {"codigo": "1300"}, "vigencia_agotada": "S"},
        {"identificador": "BOE-A-2011-90002", "ambito": {"texto": "Autonómico"},
         "departamento": {"texto": "Comunidad Autónoma de Cataluña"}, "rango": {"codigo": "1370"}, "vigencia_agotada": "N"},
        {"identificador": "BOE-A-2015-90003", "ambito": {"texto": "Estatal"},
         "departamento": {"texto": "Jefatura del Estado"}, "rango": {"codigo": "1300"}, "vigencia_agotada": "N"},
        {"identificador": "BOE-A-2007-3601", "ambito": {"texto": "Autonómico"},
         "departamento": {"texto": "Comunidad Autónoma de Aragón"}, "rango": {"codigo": "1300"}, "vigencia_agotada": "N"},
    ]
    assert boe_register.geldende_regionale_wetten("ES-CT", lambda offset: {"data": rijen}, limit=10) == {"BOE-A-2010-13312"}
    assert boe_register.geldende_regionale_wetten("ES-AR", lambda offset: {"data": rijen}, limit=10) == {"BOE-A-2007-3601"}
    # de Compilación van Navarra is een staatswet, maar telt bij Navarra
    navarra = [{"identificador": "BOE-A-1973-330", "ambito": {"texto": "Estatal"}, "departamento": {"texto": "Jefatura del Estado"},
                "rango": {"codigo": "1300"}, "vigencia_agotada": "N"}]
    assert boe_register.geldende_regionale_wetten("ES-NC", lambda offset: {"data": navarra}, limit=10) == {"BOE-A-1973-330"}


def test_nachtronde_vult_de_deelstaten_aan(monkeypatch):
    from synoptikon.importers import bijwerken

    monkeypatch.setattr(boe_register, "geldende_regionale_wetten", lambda stelsel: {f"{stelsel}-2", f"{stelsel}-1"})
    for code in ("ES-CT", "ES-AR", "ES-NC", "ES-PV", "ES-GA", "ES-IB"):
        assert code in bijwerken.AANVULLEN_STELSELS
        lijst, haal = bijwerken._aanvullen_bron(code)
        assert lijst() == [f"{code}-1", f"{code}-2"] and haal is boe.haal_op


def test_es_ct_dekking_tegen_boe(monkeypatch):
    monkeypatch.setattr(boe_register, "geldende_regionale_wetten", lambda stelsel: {"BOE-A-2017-2466", "BOE-A-2010-13312"})
    monkeypatch.setattr(dekking, "_aanwezig", lambda db, st: {"BOE-A-2017-2466"})
    from synoptikon.db import session

    with session() as s:
        r = dekking.meet(s, "ES-CT")
        assert r.methode == "register" and (r.totaal, r.aanwezig) == (2, 1)
        s.rollback()


def test_es_ar_codigo_del_derecho_foral():
    g = boe.parse((FIX / "es_ar_cdfa.xml").read_bytes(), "BOA-d-2011-90007", titel="Código del Derecho Foral de Aragón")
    assert [a.nummer for a in g.artikelen] == ["1", "3", "3-1", "3-2"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].opschrift == "Fuentes jurídicas"
    assert per["1"].pad == "TÍTULO PRELIMINAR Las normas en el Derecho civil de Aragón"
    assert per["3-1"].opschrift == "Igual dignidad, personalidad y capacidad jurídica"
    assert per["3-2"].tekst.startswith("1. Toda persona tiene capacidad jurídica")


def test_es_ar_register_en_citeerregels():
    ar = [w for w in register.WETTEN if w.stelsel == "ES-AR"]
    assert [w.id for w in ar] == ["BOA-d-2011-90007", "BOE-A-2007-3601", "BOE-A-2005-14405"]
    assert {w.wet for w in ar} == {None, "Ley 16/2006", "Ley 4/2005"}
    assert all(w.importer == "boe" and _wet_id(w) == w.id for w in ar)
    assert _herken("art. 3-1 CDFA") == [("ES-AR", "3-1", None)]
    assert lees("ES-AR", "art. 3-1 CDFA").citeer == "art. 3-1 CDFA"
    assert _herken("art. 12 Ley 16/2006") == [("ES-AR", "12", "Ley 16/2006")]
    assert sleutel("ES-AR", "3-1") < sleutel("ES-AR", "3-2") < sleutel("ES-AR", "4")


def test_es_nc_fuero_nuevo():
    g = boe.parse((FIX / "es_nc_fn.xml").read_bytes(), "BOE-A-1973-330",
                  titel="Compilación del Derecho Civil Foral de Navarra (Fuero Nuevo)")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    a1, a2 = g.artikelen
    assert a1.pad == "LIBRO PRELIMINAR › TÍTULO I De las fuentes del derecho navarro"
    assert a1.tekst.startswith("Compilación. Esta Compilación del Derecho privado foral")
    assert a2.tekst.startswith("Prelación de fuentes.")
    assert g.versie == "2019-10-16"


def test_es_nc_register_en_citeerregels():
    nc = [w for w in register.WETTEN if w.stelsel == "ES-NC"]
    assert [w.id for w in nc] == ["BOE-A-1973-330", "BOE-A-2023-470"]
    assert {w.wet for w in nc} == {None, "Ley Foral 34/2022"}
    assert all(w.importer == "boe" and _wet_id(w) == w.id for w in nc)
    assert _herken("art. 1 FN") == [("ES-NC", "1", None)]
    assert _herken("Ley 1 FN") == [("ES-NC", "1", None)]
    assert lees("ES-NC", "Ley 1 FN").citeer == "Ley 1 FN"
    assert _herken("art. 5 Ley Foral 34/2022") == [("ES-NC", "5", "Ley Foral 34/2022")]


def test_es_pv_derecho_civil_vasco():
    g = boe.parse((FIX / "es_pv_ldcv.xml").read_bytes(), "BOE-A-2015-8273",
                  titel="Ley 5/2015, de 25 de junio, de Derecho Civil Vasco")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    a1, a2 = g.artikelen
    assert a1.opschrift == "Fuentes jurídicas"
    assert a1.pad == "TÍTULO PRELIMINAR › CAPÍTULO I De las fuentes del Derecho Civil Vasco"
    assert a1.tekst.startswith("1. Constituyen el Derecho civil de la Comunidad Autónoma del País Vasco")
    assert a2.opschrift == "La jurisprudencia"


def test_es_pv_register_en_citeerregels():
    pv = [w for w in register.WETTEN if w.stelsel == "ES-PV"]
    assert [w.id for w in pv] == ["BOE-A-2015-8273", "BOE-A-2023-13537", "BOE-A-2022-9851"]
    assert {w.wet for w in pv} == {None, "Ley 4/2023", "Ley 4/2022"}
    assert all(w.importer == "boe" and _wet_id(w) == w.id for w in pv)
    assert _herken("art. 2 LDCV") == [("ES-PV", "2", None)]
    assert lees("ES-PV", "art. 2 LDCV").citeer == "art. 2 LDCV"
    assert _herken("art. 3 Ley 4/2022") == [("ES-PV", "3", "Ley 4/2022")]


def test_es_ga_derecho_civil_de_galicia():
    g = boe.parse((FIX / "es_ga_ldcg.xml").read_bytes(), "BOE-A-2006-14563",
                  titel="Ley 2/2006, de 14 de junio, de derecho civil de Galicia")
    assert [a.nummer for a in g.artikelen] == ["1", "2"]
    a1, a2 = g.artikelen
    assert a1.pad == "TÍTULO PRELIMINAR"
    assert a1.tekst.startswith("1. Las fuentes del derecho civil de Galicia")
    assert a2.tekst.startswith("1. Los usos y costumbres notorios")


def test_es_ga_register_en_citeerregels():
    ga = [w for w in register.WETTEN if w.stelsel == "ES-GA"]
    assert [w.id for w in ga] == ["BOE-A-2006-14563", "BOE-A-2012-5595", "BOE-A-2005-9401"]
    assert {w.wet for w in ga} == {None, "Ley 2/2012", "Ley 5/2005"}
    assert all(w.importer == "boe" and _wet_id(w) == w.id for w in ga)
    assert _herken("art. 1 LDCG") == [("ES-GA", "1", None)]
    assert lees("ES-GA", "art. 1 LDCG").citeer == "art. 1 LDCG"
    assert _herken("art. 4 Ley 2/2012") == [("ES-GA", "4", "Ley 2/2012")]


def test_es_ib_compilacion_illes_balears():
    g = boe.parse((FIX / "es_ib_cdc.xml").read_bytes(), "BOIB-i-1990-90001",
                  titel="Compilación del Derecho Civil de las Illes Balears")
    assert [a.nummer for a in g.artikelen] == ["1", "3", "7 bis"]
    per = {a.nummer: a for a in g.artikelen}
    assert per["1"].pad == "COMPILACIÓN DEL DERECHO CIVIL DE BALEARES › TÍTULO PRELIMINAR De la aplicación del Derecho civil de Baleares"
    assert per["1"].tekst.startswith("1. El Derecho civil de las Illes Balears")
    assert per["3"].opschrift == "El régimen económico matrimonial"
    assert per["3"].pad == "LIBRO I DE LAS DIPOSICIONES APLICABLES EN LA ISLA DE MALLORCA › TÍTULO I DEL RÉGIMEN ECONÓMICO CONYUGAL"
    assert per["7 bis"].pad == per["3"].pad
    assert per["7 bis"].tekst.startswith("1. Son indignos para suceder")


def test_es_ib_register_en_citeerregels():
    ib = [w for w in register.WETTEN if w.stelsel == "ES-IB"]
    assert [w.id for w in ib] == ["BOIB-i-1990-90001", "BOE-A-2022-20278", "BOE-A-2014-8820"]
    assert {w.wet for w in ib} == {None, "Ley 8/2022", "Ley 7/2014"}
    assert all(w.importer == "boe" and _wet_id(w) == w.id for w in ib)
    assert _herken("art. 7 bis CDCIB") == [("ES-IB", "7 bis", None)]
    assert lees("ES-IB", "art. 7 bis CDCIB").citeer == "art. 7 bis CDCIB"
    assert _herken("art. 2 Ley 8/2022") == [("ES-IB", "2", "Ley 8/2022")]


def test_zes_sluitstelsels_hebben_importer_en_inventaris():
    from synoptikon.importers import bronnen_wereld as bw

    per_code = bw.per_code()
    for code in ("ES-CT", "ES-AR", "ES-NC", "ES-PV", "ES-GA", "ES-IB"):
        assert bw.status(per_code[code]) == "importer", code
        assert (per_code[code].soort, per_code[code].ouder) == ("deelstaat", "ES"), code
