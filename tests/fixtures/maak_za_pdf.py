"""Maakt tests/fixtures/za_voorbeeld.pdf: een verzonnen wet met de opmaakkenmerken van de pdf's van justice.gov.za.

    python tests/fixtures/maak_za_pdf.py

De wet, de nummers en de uitgever bestaan niet; er staat geen tekst van een ander in. Wat de importer (importers/za.py)
moet kunnen lezen zit er wel in: een kop met `as amended by`, een redactionele voetnoot als ingesprongen blok, hoofdstukken
met een sectiebereik, een hoofdstukkop en een sectiekop onderaan een pagina, een vervallen sectie zonder opschrift,
wijzigingsnoten, een los paginanummer, een voetregel met downloaddatum en een schedule met losse cijfers.
Alleen de standaardbibliotheek, en elke keer hetzelfde bestand."""
from pathlib import Path

VOET = "© 2025 Juta Testuitgever (verzonnen). Downloaded: T hu May 29 2025 12:00:00 GMT +0200 (South Afric a Standard T ime)"

PAGINAS = [
    """Lighthouse Lamps Act 3 of 1901

[ASSENTED TO 4 MARCH 1901]

[DATE OF COMMENCEMENT: 1 APRIL 1901]

(English text signed by the Keeper of Lamps)
as amended by
Lighthouse Lamps Amendment Act 8 of 1910
Harbour Bells Act 12 of 1922
ACT
To regulate the lighting of lamps in lighthouses.

CHAPTER I
LIGHTING OF LAMPS (ss 1-3)
1  Lighting of lamps at dusk
Subject to the provisions of this Chapter, a keeper shall light every lamp at dusk and shall keep it burning
    1    The powers entrusted by this Act were transferred to the Keeper of Bells
by a notice that was never published

without interruption until dawn.
2  Lamps in fog
(1) If fog hides the lamp from the harbour, the keeper shall-
   (a)   ring the bell once in every period of five minutes; and
   (b)   record the time at which the fog came and went.
[Para. (b) substituted by s. 2 of Act 8 of 1910.]
(2) A keeper who cannot see the harbour is deemed to be in fog.
3  Transitional provision
A lamp that was burning at the commencement of this Act is governed by the provisions of this Chapter.
CHAPTER II
1""",
    """CARE OF LAMPS (ss 4-6)
4  Cleaning of the glass
The keeper shall clean the glass on the first day of every month, and shall do so by day-
   (a)   with water; or
   (b)   if the water is frozen, with a dry cloth.
5  ......
[S. 5 repealed by s. 4 of Act 12 of 1922.]
6  Spare lamps""",
    """(1) Every lighthouse shall have at least 2 spare lamps.
(2) A spare lamp may be lent to a neighbouring lighthouse: Provided that it is returned within 30 days.
CHAPTER III
GENERAL (ss 7-8)
7  This Act binds the harbour
This Act shall bind the harbour and everyone in it.
8  Short title and commencement
This Act shall be called the Lighthouse Lamps Act, 1901, and shall come into operation on a date fixed by the
Keeper of Lamps by notice at the harbour gate.
Schedule
RULES REPEALED

NO AND YEAR OF RULE

EXTENT OF REPEAL

Rule 9 of 1899

Sections 27, 28 and
30

Rule 11 of
1900

The whole
""",
]


def _inhoud(tekst: str) -> bytes:
    regels = (tekst + "\n" + VOET).split("\n")
    uit = ["BT /F1 8 Tf 11 TL 40 800 Td"]
    for r in regels:
        r = r.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        uit.append(f"({r or ' '}) Tj T*")
    return "\n".join([*uit, "ET"]).encode("cp1252")


def maak() -> bytes:
    n = len(PAGINAS)
    objecten = [b"<< /Type /Catalog /Pages 2 0 R >>",
                f"<< /Type /Pages /Count {n} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(n))}] >>".encode(),
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    for i, tekst in enumerate(PAGINAS):
        inhoud = _inhoud(tekst)
        objecten.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {5 + 2 * i} 0 R "
                        "/Resources << /Font << /F1 3 0 R >> >> >>".encode())
        objecten.append(f"<< /Length {len(inhoud)} >>\nstream\n".encode() + inhoud + b"\nendstream")
    pdf, plekken = b"%PDF-1.4\n", []
    for i, o in enumerate(objecten, 1):
        plekken.append(len(pdf))
        pdf += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(pdf)
    pdf += f"xref\n0 {len(objecten) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{p:010d} 00000 n \n".encode() for p in plekken)
    return pdf + f"trailer\n<< /Size {len(objecten) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()


if __name__ == "__main__":
    Path(__file__).with_name("za_voorbeeld.pdf").write_bytes(maak())
