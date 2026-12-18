"""Register van de Ierse kernwetten (electronic Irish Statute Book, regio "europa").

Bron: de ELI-XML per Act op irishstatutebook.ie (`/eli/{jaar}/act/{nr}/enacted/en/xml`),
de officieel bekendgemaakte tekst (niet geconsolideerd). De Constitution staat
als aparte HTML-pagina (`/eli/cons/en/html`). De geconsolideerde Revised Acts
van de Law Reform Commission zijn toegestaan (zelfde PSI-licentie) maar worden
hier niet gebruikt; de dekking meet tegen de Classified List of In-Force
Legislation van de LRC.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("IE", "Constitution", "irish_statute", "cons", "Constitution of Ireland (Bunreacht na hÉireann)", systematiek=True),
    Wet("IE", "SGSA 1980", "irish_statute", "1980/act/16", "Sale of Goods and Supply of Services Act 1980", systematiek=True),
    Wet("IE", "CRA 2022", "irish_statute", "2022/act/37", "Consumer Rights Act 2022", systematiek=True),
    Wet("IE", "CPA 2007", "irish_statute", "2007/act/19", "Consumer Protection Act 2007", systematiek=True),
    Wet("IE", "CA 2014", "irish_statute", "2014/act/38", "Companies Act 2014", systematiek=True),
    Wet("IE", "CLA 1961", "irish_statute", "1961/act/41", "Civil Liability Act 1961", systematiek=True),
    Wet("IE", "LA 1957", "irish_statute", "1957/act/6", "Statute of Limitations 1957", systematiek=True),
    Wet("IE", "CSPA 1961", "irish_statute", "1961/act/39", "Courts (Supplemental Provisions) Act 1961", systematiek=True),
    Wet("IE", "COALA 1991", "irish_statute", "1991/act/8", "Contractual Obligations (Applicable Law) Act 1991", systematiek=True),
    Wet("IE", "ECA 2000", "irish_statute", "2000/act/27", "Electronic Commerce Act 2000", systematiek=True),
]
