"""Register voor Australië (federaal; regio-uitbreiding, zie `plugins.py`).

* AU: Federal Register of Legislation (legislation.gov.au), open OData-API `https://api.prod.legislation.gov.au/v1/`.
  De metadata van de laatste compilation komt uit `versions/Find(..., asAtSpecification='Latest')`, de tekst als
  Word (`documents/find`, `format='Word'`), per volume. Geconsolideerd: de laatste compilation
  (`Compilation No. …`). robots.txt van www.legislation.gov.au vraagt `Crawl-delay: 10`; de importer wacht tien
  seconden tussen twee downloads binnen één `haal_op`. Licentie: CC BY 4.0 (© Commonwealth of Australia), zie
  https://www.legislation.gov.au/about/copyright. De Australian Consumer Law (schedule 2 van de Competition and
  Consumer Act 2010) en de Constitution ontbreken nog.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    # AU: de federale wetten die het contracten-, consumenten-, handels- en faillissementsrecht dragen (FRL)
    Wet("AU", "CCA 2010 (Cth)", "legau", "C2004A00109", "Competition and Consumer Act 2010", systematiek=True),
    Wet("AU", "Corporations Act 2001 (Cth)", "legau", "C2004A00818", "Corporations Act 2001", systematiek=True),
    Wet("AU", "Bankruptcy Act 1966 (Cth)", "legau", "C1966A00033", "Bankruptcy Act 1966", systematiek=True),
    Wet("AU", "Insurance Contracts Act 1984 (Cth)", "legau", "C2004A02944", "Insurance Contracts Act 1984", systematiek=True),
    Wet("AU", "Copyright Act 1968 (Cth)", "legau", "C1968A00063", "Copyright Act 1968", systematiek=True),
]
