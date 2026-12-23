"""US-CA: dekkingslijst van geldende codes in `CODES_TBL.dat`.

De zip is zip64 en bevat meer dan 160.000 afzonderlijke lob-bestanden. Voor
alleen de kleine codestabel is een nieuwe complete download onnodig: met een
leesbaar Range-bestand haalt `zipfile` de centrale directory en daarna alleen
`CODES_TBL.dat` op. De wettekstimport gebruikt daarentegen één stream.
"""
from __future__ import annotations

import io
import zipfile

from .california import INDEX, _rijen, nieuwste_zip
from .http import client


class _OpAfstand(io.RawIOBase):
    """Leesbaar en doorzoekbaar Range-bestand; elke read vraagt alleen de benodigde bytes."""

    def __init__(self, c, url: str) -> None:
        self.c, self.url, self.pos = c, url, 0
        r = c.head(url)
        r.raise_for_status()
        self.lengte = int(r.headers["content-length"])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = 0) -> int:
        self.pos = {0: offset, 1: self.pos + offset, 2: self.lengte + offset}[whence]
        return self.pos

    def readinto(self, b) -> int:
        if not len(b) or self.pos >= self.lengte:
            return 0
        eind = min(self.lengte, self.pos + len(b)) - 1
        r = self.c.get(self.url, headers={"Range": f"bytes={self.pos}-{eind}"})
        if r.status_code != 206:
            raise ValueError(f"California PUBINFO: geen Range-antwoord ({r.status_code})")
        b[:len(r.content)] = r.content
        self.pos += len(r.content)
        return len(r.content)


def geldende_codes() -> set[str]:
    """De afkortingen van alle geldende Californische codes (dezelfde vorm als `wet_id`)."""
    with client(timeout=180.0) as c:
        r = c.get(INDEX)
        r.raise_for_status()
        url = nieuwste_zip(r.text)
        z = zipfile.ZipFile(io.BufferedReader(_OpAfstand(c, url), buffer_size=1 << 18))
        with z:
            return {rij[0] for rij in _rijen(z, "CODES_TBL.dat") if len(rij) > 1 and rij[0]}
