"""AO: LEX.AO-importer (kleine fixture, geen netwerk), registerregels en citeerregels (#317)."""
from pathlib import Path

from synoptikon.importers import bronnen_wereld, lexao, register
from synoptikon.services import gegevensbronnen
from synoptikon.services.artikelen import herken

FIX = Path(__file__).parent / "fixtures"


def test_wetboek_zonder_goedkeuringswet():
    a = lexao.parse((FIX / "lexao_kort.md").read_bytes(), "x").artikelen
    assert [x.nummer for x in a] == ["1", "2", "3"]
    assert a[0].opschrift == "Âmbito" and a[0].pad == "CAPÍTULO I DISPOSIÇÕES GERAIS"
    assert a[0].tekst.startswith("1. O Código") and a[0].tekst.endswith("a)- Primeiro caso;")
    assert a[1].opschrift == "Preceitos Aplicáveis nos Casos dos Contratos Especiais"
    assert a[2].tekst == "1. É punido quem tomar reféns."


def test_register_bron_inventaris_en_citeerregel():
    w = [w for w in register.WETTEN if w.stelsel == "AO"]
    assert len(w) == 7 and all(x.importer == "lexao" for x in w)
    assert any(b.stelsel == "AO" for b in gegevensbronnen.BRONNEN)
    assert bronnen_wereld.status(bronnen_wereld.per_code()["AO"]) == "importer"
    assert [(r.stelsel, r.wet, r.nummer) for r in herken("art. 14 LGT")] == [("AO", "LGT", "14")]


def test_kopjes_in_de_tekst_downloadregel_en_dubbel_artikel():
    tekst = "\n".join(["### Artigo 1.º (Um)", "Afgebroken", "### Artigo 1.º (Um)", "1. As pessoas do", "### artigo 137.º, que sejam inquiridas.",
                       "Para descarregar o PDF do diploma oficial clique [aqui](x)."])
    a = lexao.artikelen(tekst)
    assert [x.nummer for x in a] == ["1"] and a[0].tekst == "1. As pessoas do artigo 137.º, que sejam inquiridas."


def test_ingetrokken_artikel_en_voetnootcijfer_in_de_kop():
    a = lexao.artikelen("\n".join(["### Artigo 1.º (Vice-Presidente)(13)", "Tekst.", "### Artigo 2.º (Revogado)(30)", "### Artigo 3.º (Advocacia)", "Tekst."]))
    assert [(x.nummer, x.opschrift, x.tekst) for x in a] == [("1", "Vice-Presidente", "Tekst."), ("2", None, "(Revogado)"), ("3", "Advocacia", "Tekst.")]
