"""CN: de Chinese Wikisource (#485). Opmaak zoals de pagina's op 26-12-2026."""
import pytest

from synoptikon.importers import bronnen_wereld, register, wikisource_zh as zh
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

_IN = '<span style="display:inline-block; inline-size:2em;"></span>'


def _kop(n, tekst):
    return (f'<div class="mw-heading mw-heading{n}"><h{n} id="x"><span id="y"></span>{tekst}</h{n}><span class="mw-editsection">'
            '<a href="/w/index.php?title=x"><span>编辑</span></a></span></div>')


def _pagina(*blokken, hoofd="有效期：2021年1月1日至今 （2020年5月28日第十三届全国人民代表大会第三次会议通过）"):
    licentie = '<div class="licenseContainer licenseBanner"><p>本作品来自中华人民共和国法律。</p></div>'
    return f'<div class="mw-parser-output"><p>{hoofd}</p>{"".join(blokken)}{licentie}</div>'.encode()


def _art(nr, tekst):
    return f"<p>{_IN}<b>第{nr}条</b>　{tekst}\n</p>"


GOED = _pagina(
    "<h2>目录</h2><p>第一编 总则</p>", _kop(2, "第一编　总则"), _kop(3, "第一章　基本<span>规</span>定"),
    _art("一", '根据<a href="/wiki/x">宪法</a>，制定本法。'), f"<p>{_IN}第二款。</p><p>\u200b</p>",
    f'<p>{_IN}<span id="Art-1-1"><b>第一条之一</b></span>　插入。</p>',
    _kop(3, "第二章　自然人"), _art("二", "依照本法第一条的规定。"),
    _kop(3, '<span style="letter-spacing: 2em;">附</span>则'), _art("三", "施行。"), "<h2>附件一</h2><p>1. 条例</p>")


def test_parse():
    g = zh.parse(GOED, "中华人民共和国民法典")
    assert [(a.nummer, a.pad, a.tekst) for a in g.artikelen] == [
        ("1", "第一编 总则 › 第一章 基本规定", "根据宪法，制定本法。\n\n第二款。"),
        ("1-1", "第一编 总则 › 第一章 基本规定", "插入。"),
        ("2", "第一编 总则 › 第二章 自然人", "依照本法第一条的规定。"),
        ("3", "附则", "施行。")]
    assert g.versie == "2020-05-28"  # aangenomen, niet de inwerkingtreding
    assert g.bron_url.startswith("https://zh.wikisource.org/wiki/%E4%B8%AD")


def test_versie_is_de_laatste_wijziging():
    hoofd = "（1993年12月29日第八届全国人民代表大会常务委员会第五次会议通过 根据2018年10月26日第十三届全国人民代表大会常务委员会第六次会议第四次修正）"
    assert zh.parse(_pagina(_art("一", "x"), hoofd=hoofd), "x").versie == "2018-10-26"


@pytest.mark.parametrize("blokken", [
    [], [_art("一", "x"), _art("三", "y")], [_art("一", "x"), _art("一", "y")], [_art("二", "x")], [_art("一", "")],
    [_art("一", "x"), "<h2>注释</h2>", _art("二", "y"), _art("三", "z")]])
def test_beschadigde_pagina_wordt_geweigerd(blokken):
    with pytest.raises(ValueError):
        zh.parse(_pagina(*blokken), "x")


def test_pagina_zonder_datum_wordt_geweigerd():
    with pytest.raises(ValueError, match="datum"):
        zh.parse(_pagina(_art("一", "x"), hoofd="法律"), "x")


@pytest.mark.parametrize("tekst,getal", [("十", 10), ("十二", 12), ("一百零五", 105), ("一百二十", 120), ("一千二百六十", 1260), ("一千〇一", 1001)])
def test_getal(tekst, getal):
    assert zh.getal(tekst) == getal


def test_register_en_bron():
    wetten = [w for w in register.WETTEN if w.stelsel == "CN"]
    assert [w.wet for w in wetten] == [None, "宪法", "公司法", "消法", "民诉法", "刑法", "法律适用法"]
    assert {w.importer for w in wetten} == {"wikisource_zh"}
    assert bronnen_wereld.status(bronnen_wereld.per_code()["CN"]) == "importer"
    assert [b.tweede for b in gegevensbronnen.BRONNEN if b.stelsel == "CN"] == [True]
    assert ("CN", None, "1165") in [(r.stelsel, r.wet, r.nummer) for r in herken("中华人民共和国民法典第一千一百六十五条")]
