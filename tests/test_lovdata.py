"""NO: Lovdata-dataset "Gjeldende lover"."""
from synoptikon.importers import lovdata


def test_geldende_ids_uit_de_dataset(monkeypatch):
    monkeypatch.setattr(lovdata, "_dataset", lambda: {
        "nl/nl-19180531-004.xml": b"",
        "nl/nl-18140517-000.xml": b"",
        "sf/sf-20200101-001.xml": b"",
    })
    assert lovdata.geldende_ids() == {"1918-05-31-4", "1814-05-17-0"}
