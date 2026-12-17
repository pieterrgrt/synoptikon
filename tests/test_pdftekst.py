from pathlib import Path

from synoptikon.importers import pdftekst

FIX = Path(__file__).parent / "fixtures"


def test_regels_geeft_per_pagina_rstripte_tekst():
    paginas = pdftekst.regels((FIX / "pl_kc_kort.pdf").read_bytes())

    assert len(paginas) == 4
    assert any(regel.startswith("Art. 1.") for regel in paginas[2])
    assert all(regel == regel.rstrip() for pagina in paginas for regel in pagina)
