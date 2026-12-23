"""QC: na een paar wetten de hele zip één keer ophalen in plaats van zes verzoeken per wet."""
import io
import zipfile
from pathlib import Path

import httpx
import pytest

from synoptikon.importers import quebec

FIX = Path(__file__).parent / "fixtures"


def _zip() -> bytes:
    uit = io.BytesIO()
    with zipfile.ZipFile(uit, "w") as z:
        z.writestr("Statutes_FR_Status.txt", (FIX / "quebec_status.txt").read_text())
        z.writestr("Statutes\\C-12\\FR\\C-12_FR.xml", (FIX / "quebec_charte.xml").read_bytes())
    return uit.getvalue()


class _Antwoord:
    status_code = 200

    def __init__(self, content: bytes) -> None:
        self.content = content

    def raise_for_status(self) -> None:
        pass


class _Client:
    def __init__(self, inhoud: bytes, verzoeken: list[str]) -> None:
        self.inhoud, self.verzoeken = inhoud, verzoeken

    def __enter__(self):
        return self

    def __exit__(self, *a) -> None:
        pass

    def get(self, url: str) -> _Antwoord:
        self.verzoeken.append(url)
        return _Antwoord(self.inhoud)


@pytest.fixture
def bron(monkeypatch):
    def zet(inhoud: bytes) -> list[str]:
        verzoeken: list[str] = []
        monkeypatch.setattr(quebec, "client", lambda **k: _Client(inhoud, verzoeken))
        return verzoeken

    monkeypatch.setattr(quebec, "_zip", None)
    monkeypatch.setattr(quebec, "_opgehaald", 0)
    monkeypatch.setattr(quebec, "lois_zip_url", lambda c: "zip")
    return zet


def test_eerst_ranges_dan_een_keer_de_hele_zip(bron, monkeypatch):
    verzoeken = bron(_zip())
    ranges: list[str] = []
    monkeypatch.setattr(quebec, "_OpAfstand", lambda c, url: ranges.append(url) or io.BytesIO(_zip()))
    for _ in range(quebec.HELE_ZIP_VANAF + 3):
        g = quebec.haal_op("C-12")
        assert [a.nummer for a in g.artikelen] == ["1", "2"]
    assert len(ranges) == quebec.HELE_ZIP_VANAF - 1 and verzoeken == ["zip"]


def test_afgebroken_download_blijft_niet_hangen(bron, monkeypatch):
    monkeypatch.setattr(quebec, "_opgehaald", quebec.HELE_ZIP_VANAF)
    bron(_zip()[:200])
    with pytest.raises(httpx.TransportError):
        quebec.haal_op("C-12")
    assert quebec._zip is None
    bron(_zip())
    assert quebec.haal_op("C-12").artikelen
