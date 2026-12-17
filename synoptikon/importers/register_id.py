"""ID: kernwetten als oorspronkelijke *salinan* van JDIH Kemensetneg.

De reeks begint in 1983: UUD 1945 en het oude Burgerlijk Wetboek staan er niet
in. UU 37/2004 (Kepailitan) ontbrak op 17-12-2026 eveneens in het API-register
en kan daarom niet via deze bron worden opgehaald. Alle teksten zijn de
oorspronkelijke bekendmaking, niet de geconsolideerde geldende stand.
"""
from __future__ import annotations

from .register import Wet

WETTEN: list[Wet] = [
    Wet("ID", "UU 1/2023", "jdih_id", "uu/2023/1", "Kitab Undang-Undang Hukum Pidana"),
    Wet("ID", "UU 40/2007", "jdih_id", "uu/2007/40", "Perseroan Terbatas"),
    Wet("ID", "UU 8/1999", "jdih_id", "uu/1999/8", "Perlindungan Konsumen"),
    Wet("ID", "UU 27/2022", "jdih_id", "uu/2022/27", "Pelindungan Data Pribadi"),
    Wet("ID", "UU 30/1999", "jdih_id", "uu/1999/30", "Arbitrase dan Alternatif Penyelesaian Sengketa"),
    Wet("ID", "UU 13/2003", "jdih_id", "uu/2003/13", "Ketenagakerjaan"),
    Wet("ID", "UU 11/2008", "jdih_id", "uu/2008/11", "Informasi dan Transaksi Elektronik"),
]
